"""
Validación de tokens de Firebase Auth.

El frontend, después de loguearse con Firebase, obtiene un ID Token
y lo manda en el header Authorization: Bearer <token> en cada request
al backend. Este módulo valida ese token contra la API de Firebase.
"""

import os
import requests
from functools import lru_cache
from flask import request, jsonify


FIREBASE_LOOKUP_URL = "https://identitytoolkit.googleapis.com/v1/accounts:lookup"

# Cache simple: guardamos los tokens validados por 5 minutos para no
# pegarle a Firebase en cada request. Los tokens de Firebase duran 1 hora,
# así que 5 minutos de cache es seguro.
_tokens_validados = {}
_CACHE_TTL_SEGUNDOS = 300


def _obtener_api_key():
    key = os.environ.get("FIREBASE_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "Falta la variable de entorno FIREBASE_API_KEY. "
            "Configurala en Render (Settings → Environment)."
        )
    return key


def validar_token_firebase(id_token):
    """
    Valida un ID Token de Firebase.
    Devuelve (True, uid) si es válido, o (False, mensaje_error) si no.
    """
    if not id_token:
        return False, "Token ausente"

    # Cache: si ya validamos este token hace menos de 5 min, lo aceptamos
    import time
    ahora = time.time()
    if id_token in _tokens_validados:
        expira, uid = _tokens_validados[id_token]
        if expira > ahora:
            return True, uid
        else:
            del _tokens_validados[id_token]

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

    data = res.json()
    usuarios = data.get("users", [])
    if not usuarios:
        return False, "Token no corresponde a ningún usuario"

    uid = usuarios[0].get("localId")
    if not uid:
        return False, "Token sin uid"

    # Cachear el token validado
    _tokens_validados[id_token] = (ahora + _CACHE_TTL_SEGUNDOS, uid)

    # Limpieza ocasional del cache (si crece demasiado)
    if len(_tokens_validados) > 500:
        ahora_limpieza = time.time()
        _tokens_validados.clear()
        _tokens_validados[id_token] = (ahora_limpieza + _CACHE_TTL_SEGUNDOS, uid)

    return True, uid


def requerir_autenticacion(f):
    """
    Decorador para endpoints de Flask: valida el token de Firebase
    antes de ejecutar la función.
    """
    from functools import wraps

    @wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "Falta autenticación (header Authorization)"}), 401

        id_token = header[len("Bearer "):].strip()
        ok, resultado = validar_token_firebase(id_token)
        if not ok:
            return jsonify({"error": f"Autenticación inválida: {resultado}"}), 401

        # Guardamos el uid para que el endpoint lo pueda usar si quiere
        request.uid_autenticado = resultado
        return f(*args, **kwargs)

    return wrapper
