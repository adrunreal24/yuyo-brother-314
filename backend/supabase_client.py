"""
Módulo de conexión a Supabase.

Lee las credenciales desde variables de entorno:
  - SUPABASE_URL
  - SUPABASE_SERVICE_ROLE_KEY

Normaliza SUPABASE_URL para aceptar tanto:
  - https://xxxx.supabase.co
  - https://xxxx.supabase.co/
  - https://xxxx.supabase.co/rest/v1  (error común al copiar del dashboard)

Expone:
  - get_client(): instancia cacheada de Client de supabase-py.
  - get_base_url(): URL normalizada https://xxxx.supabase.co (para llamadas
    HTTP directas a /auth/v1/user y /rest/v1).
  - hay_conexion(): chequeo liviano de conexión.
"""

import os
from functools import lru_cache
from urllib.parse import urlparse

from supabase import create_client, Client


class SupabaseConfigError(RuntimeError):
    """Se lanza cuando faltan las variables de entorno necesarias."""
    pass


def _normalizar_url(url: str) -> str:
    """Extrae solo el origen https://<host> sin path ni trailing slash."""
    url = (url or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return url.rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc}"


def get_base_url() -> str:
    """Devuelve la URL base normalizada de Supabase (https://<ref>.supabase.co)."""
    url = _normalizar_url(os.environ.get("SUPABASE_URL", ""))
    if not url:
        raise SupabaseConfigError(
            "Falta la variable de entorno SUPABASE_URL. "
            "Configurala en el dashboard de Render (Settings → Environment)."
        )
    if not url.startswith("https://"):
        raise SupabaseConfigError(
            f"SUPABASE_URL no parece válida (debe empezar con https://). "
            f"Valor recibido: {url[:20]}..."
        )
    return url


@lru_cache(maxsize=1)
def get_client() -> Client:
    """
    Crea (y cachea) un cliente de Supabase con URL normalizada.
    """
    url = get_base_url()
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    if not key:
        raise SupabaseConfigError(
            "Falta la variable de entorno SUPABASE_SERVICE_ROLE_KEY. "
            "Configurala en el dashboard de Render (Settings → Environment)."
        )

    return create_client(url, key)


def hay_conexion() -> tuple[bool, str]:
    """Chequeo liviano de conexión."""
    try:
        client = get_client()
    except SupabaseConfigError as e:
        return False, str(e)
    except Exception as e:
        return False, f"Error inesperado al crear el cliente: {e}"

    try:
        client.table("genetics").select("id", count="exact").limit(1).execute()
        return True, "Conexión a Supabase OK"
    except Exception as e:
        return False, f"Error al consultar Supabase: {e}"
