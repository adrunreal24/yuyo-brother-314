"""
Validación de tokens de Firebase Auth y resolución de roles (RBAC).

Flujo:
  1. El frontend, después de loguearse con Firebase, obtiene un ID Token
     y lo manda en el header Authorization: Bearer <token>.
  2. Este módulo valida el token contra la API de Firebase (identitytoolkit).
  3. Para endpoints que requieren rol, se resuelve el rol desde Firestore
     (documento roles/{uid}) usando un service account de Google Cloud.
     Si no hay service account configurada, se falla explícitamente con 403
     en lugar de asumir 'admin' por defecto.

Variables de entorno necesarias:
  - FIREBASE_API_KEY (obligatoria para validar tokens)
  - FIREBASE_SERVICE_ACCOUNT_JSON (JSON completo de la service account)
    o GOOGLE_APPLICATION_CREDENTIALS_JSON (mismo JSON) o GOOGLE_APPLICATION_CREDENTIALS
    (ruta a archivo JSON)
  - FIREBASE_PROJECT_ID (opcional; si no está, se infiere del service account)

Diseño de cachés:
  - _tokens_validados: token → (expira, info). TTL 5 min. Limpieza selectiva
    de expirados cuando crece > 500 (no se hace .clear() global para no
    invalidar tokens vigentes de otros workers).
  - _roles_cache: uid → (expira, rol). TTL 60 s.
  - _access_token_cache: token OAuth2 de Google → (expira). Se renueva con
    margen de 60 s antes del vencimiento.
"""

import json
import os
import time
from functools import wraps

import jwt
import requests
from flask import request, jsonify


FIREBASE_LOOKUP_URL = "https://identitytoolkit.googleapis.com/v1/accounts:lookup"
FIRESTORE_BASE = "https://firestore.googleapis.com/v1"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"

# Cache de tokens Firebase validados (token → (expira_ts, info_usuario))
_tokens_validados = {}
_TOKEN_CACHE_TTL = 300  # 5 minutos

# Cache de roles por uid (uid → (expira_ts, rol))
_roles_cache = {}
_ROLE_CACHE_TTL = 60  # 1 minuto

# Cache del access token OAuth2 para Firestore
_access_token_cache = {"token": None, "exp": 0}


# ---------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------

def _obtener_api_key():
    key = os.environ.get("FIREBASE_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "Falta la variable de entorno FIREBASE_API_KEY. "
            "Configurala en Render (Settings → Environment)."
        )
    return key


def _service_account_info():
    """Carga la service account desde env var o archivo.

    Orden de preferencia:
      1. FIREBASE_SERVICE_ACCOUNT_JSON (JSON inline)
      2. GOOGLE_APPLICATION_CREDENTIALS_JSON (JSON inline, alias)
      3. GOOGLE_APPLICATION_CREDENTIALS (ruta a archivo .json)
    """
    raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        raw = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS_JSON", "").strip()
    if not raw:
        path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
        if path and os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = f.read()
            except Exception:
                return None
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
        return data
    except Exception:
        return None


def _get_access_token():
    """Obtiene un access token OAuth2 para Firestore vía JWT del service account.

    Devuelve (token, None) o (None, mensaje_error).
    """
    now = time.time()
    if _access_token_cache["token"] and _access_token_cache["exp"] > now + 60:
        return _access_token_cache["token"], None

    sa = _service_account_info()
    if not sa:
        return None, "Service account no configurada (FIREBASE_SERVICE_ACCOUNT_JSON)"

    try:
        client_email = sa["client_email"]
        private_key = sa["private_key"]
        token_uri = sa.get("token_uri") or GOOGLE_TOKEN_URL
    except KeyError as e:
        return None, f"Service account inválida: falta {e}"

    now_int = int(now)
    payload = {
        "iss": client_email,
        "scope": "https://www.googleapis.com/auth/datastore",
        "aud": token_uri,
        "iat": now_int,
        "exp": now_int + 3600,
    }
    try:
        assertion = jwt.encode(payload, private_key, algorithm="RS256")
    except Exception as e:
        return None, f"Error al firmar JWT: {e}"

    try:
        res = requests.post(
            token_uri,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
            timeout=5,
        )
    except requests.RequestException as e:
        return None, f"Error al pedir token OAuth: {e}"

    if res.status_code != 200:
        return None, f"Token OAuth falló ({res.status_code}): {res.text[:200]}"

    try:
        data = res.json()
    except Exception:
        return None, "Respuesta OAuth inválida"

    token = data.get("access_token")
    exp_in = int(data.get("expires_in", 3600))
    if not token:
        return None, "Token OAuth vacío"

    _access_token_cache["token"] = token
    _access_token_cache["exp"] = now + exp_in
    return token, None


def _leer_rol_firestore(uid):
    """Lee el documento roles/{uid} de Firestore vía REST.

    Devuelve (rol_str, None) o (None, mensaje_error).
    """
    project_id = os.environ.get("FIREBASE_PROJECT_ID", "").strip()
    if not project_id:
        sa = _service_account_info()
        if sa and sa.get("project_id"):
            project_id = sa["project_id"]
    if not project_id:
        return None, "FIREBASE_PROJECT_ID no configurado"

    access_token, err = _get_access_token()
    if err:
        return None, err

    url = (
        f"{FIRESTORE_BASE}/projects/{project_id}"
        f"/databases/(default)/documents/roles/{uid}"
    )
    try:
        res = requests.get(
            url,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=5,
        )
    except requests.RequestException as e:
        return None, f"Error al consultar Firestore: {e}"

    if res.status_code == 404:
        return None, "Rol no encontrado"
    if res.status_code != 200:
        return None, f"Firestore error {res.status_code}: {res.text[:200]}"

    try:
        data = res.json()
    except Exception:
        return None, "Respuesta Firestore inválida"

    fields = data.get("fields") or {}
    # Aceptamos los nombres de campo más comunes: role, rol, roleName
    campo = fields.get("role") or fields.get("rol") or fields.get("roleName")
    if not campo:
        return None, "Documento sin campo role"

    if "stringValue" in campo:
        return campo["stringValue"], None
    return None, "Campo role no es string"


# ---------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------

def validar_token_firebase(id_token):
    """Valida un ID Token de Firebase.

    Devuelve (True, {"uid": ..., "email": ..., "email_verified": bool}) si
    es válido, o (False, mensaje_error) si no.
    """
    if not id_token:
        return False, "Token ausente"

    ahora = time.time()
    if id_token in _tokens_validados:
        expira, info = _tokens_validados[id_token]
        if expira > ahora:
            return True, info
        _tokens_validados.pop(id_token, None)

    try:
        api_key = _obtener_api_key()
    except RuntimeError as e:
        return False, str(e)

    try:
        res = requests.post(
            f"{FIREBASE_LOOKUP_URL}?key={api_key}",
            json={"idToken": id_token},
            timeout=5,
        )
    except requests.RequestException as e:
        return False, f"Error al contactar Firebase: {e}"

    if res.status_code != 200:
        return False, "Token inválido o expirado"

    try:
        data = res.json()
    except Exception:
        return False, "Respuesta Firebase inválida"

    usuarios = data.get("users", [])
    if not usuarios:
        return False, "Token no corresponde a ningún usuario"

    usuario = usuarios[0]
    uid = usuario.get("localId")
    email = usuario.get("email")
    email_verified = bool(usuario.get("emailVerified", False))
    if not uid:
        return False, "Token sin uid"

    info = {
        "uid": uid,
        "email": email,
        "email_verified": email_verified,
    }
    _tokens_validados[id_token] = (ahora + _TOKEN_CACHE_TTL, info)

    # Limpieza selectiva: solo eliminamos los tokens ya expirados.
    # No hacemos .clear() global para no invalidar tokens vigentes
    # de otros workers ni perder la caché completa de golpe.
    if len(_tokens_validados) > 500:
        expirados = [
            k for k, (exp, _) in _tokens_validados.items() if exp <= ahora
        ]
        for k in expirados:
            _tokens_validados.pop(k, None)

    return True, info


def obtener_rol(uid):
    """Devuelve el rol del usuario (cacheado 60 s). None si no se puede resolver."""
    ahora = time.time()
    if uid in _roles_cache:
        expira, rol = _roles_cache[uid]
        if expira > ahora:
            return rol

    rol, err = _leer_rol_firestore(uid)
    if err:
        return None

    _roles_cache[uid] = (ahora + _ROLE_CACHE_TTL, rol)
    return rol


def usuario_actual():
    """Devuelve el dict del usuario autenticado (o None si no hay request auth)."""
    return getattr(request, "usuario_autenticado", None)


# ---------------------------------------------------------------------
# Decoradores
# ---------------------------------------------------------------------

def requerir_autenticacion(f):
    """Decorador: exige token de Firebase válido.

    Adjunta:
      - request.uid_autenticado (retrocompatibilidad)
      - request.usuario_autenticado = {"uid", "email", "email_verified"}
    """
    @wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "Falta autenticación (header Authorization)"}), 401

        id_token = header[len("Bearer "):].strip()
        ok, resultado = validar_token_firebase(id_token)
        if not ok:
            return jsonify({"error": f"Autenticación inválida: {resultado}"}), 401

        request.uid_autenticado = resultado["uid"]
        request.usuario_autenticado = resultado
        return f(*args, **kwargs)

    return wrapper


def requerir_rol(*roles_permitidos):
    """Decorador: exige token válido + email verificado + rol en roles_permitidos.

    Si el rol no se puede resolver (p. ej. falta service account), responde
    403 con mensaje explícito. Nunca otorga 'admin' por defecto.
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                return jsonify(
                    {"error": "Falta autenticación (header Authorization)"}
                ), 401

            id_token = header[len("Bearer "):].strip()
            ok, resultado = validar_token_firebase(id_token)
            if not ok:
                return jsonify(
                    {"error": f"Autenticación inválida: {resultado}"}
                ), 401

            if not resultado.get("email_verified"):
                return jsonify(
                    {"error": "Se requiere email verificado para esta operación."}
                ), 403

            uid = resultado["uid"]
            rol = obtener_rol(uid)

            if rol is None:
                return jsonify({
                    "error": (
                        "No se pudo resolver el rol del usuario. "
                        "Verificá la configuración de service account en el backend."
                    )
                }), 403

            if rol not in roles_permitidos:
                return jsonify({
                    "error": f"Requiere rol: {', '.join(roles_permitidos)}"
                }), 403

            request.uid_autenticado = uid
            request.usuario_autenticado = {**resultado, "role": rol}
            return f(*args, **kwargs)

        return wrapper

    return decorator
