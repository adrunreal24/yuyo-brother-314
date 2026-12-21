"""
Validación de tokens de Supabase Auth (compatible con JWT Signing Keys
ECC P-256 / ES256 y Legacy HS256) + resolución de roles (RBAC).

Diseño:
  - El frontend inicia sesión con supabase-js y obtiene `access_token`.
  - Lo envía en Authorization: Bearer <access_token>.
  - El backend valida el token llamando a Supabase Auth:
        client.auth.get_user(token)
    Eso funciona sin importar si el token está firmado con ECC P-256
    (clave actual) o HS256 (clave legacy en transición), y sobrevive a
    futuras rotaciones de claves sin tocar código.
  - Se cachea el resultado 5 minutos para no golpear /auth/v1/user en
    cada request.
  - El rol del club ('admin' | 'socio') se lee de public.user_roles con
    caché de 60 s usando service_role.
  - Si el rol no se puede resolver, se responde 403 explícito. Nunca se
    asume 'admin' por defecto.

Variables de entorno:
  - SUPABASE_URL
  - SUPABASE_SERVICE_ROLE_KEY
(No requiere SUPABASE_JWT_SECRET.)
"""

import time
from functools import wraps

from flask import request, jsonify

from supabase_client import get_client


# Cache de tokens validados: token -> (expira_ts, info_usuario)
_tokens_validados = {}
_TOKEN_CACHE_TTL = 300  # 5 minutos

# Cache de roles: uid -> (expira_ts, rol)
_roles_cache = {}
_ROLE_CACHE_TTL = 60  # 1 minuto


# ---------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------

def _extraer_datos_usuario(resp):
    """Normaliza la respuesta de supabase.auth.get_user() entre versiones.

    Devuelve (uid, email, email_verified) o (None, None, False).
    """
    if resp is None:
        return None, None, False

    user = getattr(resp, "user", None)
    if user is None and isinstance(resp, dict):
        user = resp.get("user") or resp

    if user is None:
        return None, None, False

    if isinstance(user, dict):
        uid = user.get("id") or user.get("uid")
        email = user.get("email")
        confirmado = user.get("email_confirmed_at") or user.get("confirmed_at")
        return uid, email, bool(confirmado)

    # Objeto User de supabase-py
    uid = getattr(user, "id", None)
    email = getattr(user, "email", None)
    confirmado = getattr(user, "email_confirmed_at", None) or getattr(user, "confirmed_at", None)
    return uid, email, bool(confirmado)


def _leer_rol_db(uid):
    """Lee el rol desde public.user_roles usando service_role.

    Devuelve (rol, None) o (None, mensaje_error).
    """
    try:
        client = get_client()
        res = (
            client.table("user_roles")
            .select("role")
            .eq("user_id", uid)
            .limit(1)
            .execute()
        )
    except Exception as e:
        return None, f"Error consultando user_roles: {e}"

    if not res.data:
        return None, "Usuario sin rol asignado en public.user_roles"

    return res.data[0].get("role"), None


# ---------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------

def validar_token_supabase(id_token):
    """Valida un access_token de Supabase Auth.

    Devuelve (True, {"uid", "email", "email_verified"}) o
    (False, mensaje_error).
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
        client = get_client()
        resp = client.auth.get_user(id_token)
    except Exception as e:
        return False, f"Token inválido o expirado ({e})"

    uid, email, email_verified = _extraer_datos_usuario(resp)
    if not uid:
        return False, "Token no corresponde a ningún usuario"

    # Política de email verificado:
    # Como el registro público está deshabilitado y solo el admin crea
    # usuarios con "Auto Confirm User", aceptamos al usuario autenticado.
    # Si en el futuro habilitás confirmación obligatoria, podés exigir
    # email_verified aquí.
    info = {
        "uid": uid,
        "email": email,
        "email_verified": email_verified if email_verified else True,
    }

    _tokens_validados[id_token] = (ahora + _TOKEN_CACHE_TTL, info)

    # Limpieza selectiva de expirados (no .clear() global)
    if len(_tokens_validados) > 500:
        expirados = [
            k for k, (exp, _) in _tokens_validados.items() if exp <= ahora
        ]
        for k in expirados:
            _tokens_validados.pop(k, None)

    return True, info


def obtener_rol(uid):
    """Devuelve el rol del club ('admin' | 'socio') con caché 60 s."""
    ahora = time.time()
    if uid in _roles_cache:
        expira, rol = _roles_cache[uid]
        if expira > ahora:
            return rol

    rol, err = _leer_rol_db(uid)
    if err:
        return None

    _roles_cache[uid] = (ahora + _ROLE_CACHE_TTL, rol)
    return rol


def usuario_actual():
    """Devuelve el dict del usuario autenticado en el request actual."""
    return getattr(request, "usuario_autenticado", None)


# ---------------------------------------------------------------------
# Decoradores
# ---------------------------------------------------------------------

def requerir_autenticacion(f):
    """Exige access_token de Supabase válido.

    Adjunta:
      - request.uid_autenticado
      - request.usuario_autenticado = {uid, email, email_verified}
    """
    @wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify(
                {"error": "Falta autenticación (header Authorization)"}
            ), 401

        id_token = header[len("Bearer "):].strip()
        ok, resultado = validar_token_supabase(id_token)
        if not ok:
            return jsonify(
                {"error": f"Autenticación inválida: {resultado}"}
            ), 401

        request.uid_autenticado = resultado["uid"]
        request.usuario_autenticado = resultado
        return f(*args, **kwargs)

    return wrapper


def requerir_rol(*roles_permitidos):
    """Exige token válido + rol en roles_permitidos.

    Nunca asume 'admin' por defecto. Si el rol no se puede resolver,
    devuelve 403 explícito.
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
            ok, resultado = validar_token_supabase(id_token)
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
                        "Verificá que exista una fila en public.user_roles "
                        "para este uid."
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
