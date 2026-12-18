"""
Validación de JWT de Supabase Auth y resolución de roles (RBAC).

Sin Firebase. Sin Firestore. Todo Supabase:

  - El frontend hace login con supabase-js y obtiene un access_token (JWT).
  - Lo envía en Authorization: Bearer <access_token>.
  - El backend verifica la firma del JWT con SUPABASE_JWT_SECRET (HS256).
  - El rol se lee de la tabla public.user_roles (uid → role) usando la
    service_role key, con caché corto (60 s).

Variables de entorno:
  - SUPABASE_JWT_SECRET: JWT Secret del proyecto Supabase (Project Settings →
    API → JWT Settings). Obligatoria.
  - SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY ya las usa supabase_client.py.

Flujo de resolución:
  1. Se valida el JWT contra SUPABASE_JWT_SECRET. Se extrae `sub` (uid),
     `email`, `role` (rol de Supabase, no el del club), `exp`.
  2. Si el token está expirado → 401.
  3. Para @requerir_rol, se consulta public.user_roles por `sub` (con caché
     de 60 s) para obtener el rol del club ('admin' o 'socio').
  4. Si el rol no se puede resolver → 403 explícito. Nunca se asume admin.
"""

import time
from functools import wraps

import jwt
from flask import request, jsonify

from supabase_client import get_client


# Cache de tokens validados (token → (expira_ts, info))
_tokens_validados = {}
_TOKEN_CACHE_TTL = 300  # 5 minutos

# Cache de roles por uid (uid → (expira_ts, rol))
_roles_cache = {}
_ROLE_CACHE_TTL = 60  # 1 minuto


# ---------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------

def _obtener_jwt_secret():
    import os
    secret = os.environ.get("SUPABASE_JWT_SECRET", "").strip()
    if not secret:
        raise RuntimeError(
            "Falta SUPABASE_JWT_SECRET. Copialo de Supabase → "
            "Project Settings → API → JWT Settings y cargalo en Render."
        )
    return secret


def _decodificar_jwt(id_token):
    """Decodifica y verifica la firma del JWT de Supabase.

    Supabase usa HS256 con el JWT Secret del proyecto.
    Devuelve el payload (dict) o lanza excepción.
    """
    secret = _obtener_jwt_secret()
    return jwt.decode(
        id_token,
        secret,
        algorithms=["HS256"],
        options={
            "verify_signature": True,
            "verify_exp": True,
            "verify_aud": False,  # el `aud` de Supabase es "authenticated", no lo exigimos
        },
    )


def _leer_rol_db(uid):
    """Lee el rol del club desde public.user_roles usando service_role.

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
        return None, "Usuario sin rol asignado en user_roles"

    return res.data[0].get("role"), None


# ---------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------

def validar_token_supabase(id_token):
    """Valida un access_token JWT de Supabase.

    Devuelve (True, {"uid": ..., "email": ..., "email_verified": bool})
    o (False, mensaje_error).

    Nota sobre email_verified:
      Supabase no emite un campo `email_verified` en el JWT por defecto.
      Si el proyecto tiene "Confirm email" ON, los usuarios no confirmados
      no pueden obtener token. Si está OFF, todos los que tienen token
      se consideran verificados a efectos prácticos. Usamos
      `email_confirmed_at` del user metadata si está presente, o True
      por defecto (el proyecto decidió la política con Confirm email).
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
        payload = _decodificar_jwt(id_token)
    except jwt.ExpiredSignatureError:
        return False, "Token expirado"
    except jwt.InvalidTokenError as e:
        return False, f"Token inválido: {e}"
    except RuntimeError as e:
        return False, str(e)

    uid = payload.get("sub")
    email = payload.get("email")
    if not uid:
        return False, "Token sin sub (uid)"

    # Email verificado: ver Supabase "Confirm email".
    # Si el proyecto lo tiene ON, los no confirmados no obtienen token.
    # Si está OFF, consideramos verificado = True.
    # El payload de Supabase incluye `email_confirmed_at` en algunos casos.
    email_verified = True
    if "email_confirmed_at" in payload:
        email_verified = bool(payload["email_confirmed_at"])
    elif "app_metadata" in payload and isinstance(payload["app_metadata"], dict):
        if "provider" in payload["app_metadata"]:
            # login por email/password: si tiene token, está confirmado
            email_verified = True

    info = {
        "uid": uid,
        "email": email,
        "email_verified": email_verified,
    }
    _tokens_validados[id_token] = (ahora + _TOKEN_CACHE_TTL, info)

    # Limpieza selectiva de expirados
    if len(_tokens_validados) > 500:
        expirados = [
            k for k, (exp, _) in _tokens_validados.items() if exp <= ahora
        ]
        for k in expirados:
            _tokens_validados.pop(k, None)

    return True, info


def obtener_rol(uid):
    """Devuelve el rol del club ('admin' | 'socio') con caché de 60 s.

    None si no se puede resolver.
    """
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
    """Devuelve el dict del usuario autenticado (o None)."""
    return getattr(request, "usuario_autenticado", None)


# ---------------------------------------------------------------------
# Decoradores
# ---------------------------------------------------------------------

def requerir_autenticacion(f):
    """Exige access_token de Supabase válido.

    Adjunta:
      - request.uid_autenticado (retrocompatibilidad)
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

    Si el rol no se puede resolver, responde 403 explícito. Nunca asume
    'admin' por defecto.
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
