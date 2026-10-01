"""
Módulo de conexión a Supabase.

Lee las credenciales desde variables de entorno:
  - SUPABASE_URL
  - SUPABASE_SERVICE_ROLE_KEY

La service_role key bypassa RLS. Solo se usa desde el backend Flask,
nunca desde el frontend. Si algún día migramos el frontend a Supabase
directo, va a usar la anon key y políticas RLS específicas.

Expone:
  - get_client(): devuelve una instancia de Client de supabase-py.
    Cachea la instancia para no reconectar en cada request.
  - hay_conexion(): chequeo rápido de que las variables están cargadas
    y el cliente se puede crear. Útil para el endpoint de salud.
"""

import os
from functools import lru_cache

from supabase import create_client, Client


class SupabaseConfigError(RuntimeError):
    """Se lanza cuando faltan las variables de entorno necesarias."""
    pass


@lru_cache(maxsize=1)
def get_client() -> Client:
    """
    Crea (y cachea) un cliente de Supabase.

    El cacheo evita crear una conexión nueva en cada request, lo cual
    sería lento y podría agotar el pool de conexiones de Supabase.

    Lanza SupabaseConfigError si las variables de entorno no están.
    """
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    if not url:
        raise SupabaseConfigError(
            "Falta la variable de entorno SUPABASE_URL. "
            "Configurala en el dashboard de Render (Settings → Environment)."
        )
    if not key:
        raise SupabaseConfigError(
            "Falta la variable de entorno SUPABASE_SERVICE_ROLE_KEY. "
            "Configurala en el dashboard de Render (Settings → Environment)."
        )
    if not url.startswith("https://"):
        raise SupabaseConfigError(
            f"SUPABASE_URL no parece válida (debe empezar con https://). "
            f"Valor recibido: {url[:20]}..."
        )

    return create_client(url, key)


def hay_conexion() -> tuple[bool, str]:
    """
    Chequeo liviano: intenta crear el cliente y hacer una consulta mínima.
    Devuelve (True, mensaje_ok) si todo funciona, o (False, mensaje_error).

    No lanza excepción: atrapa cualquier error y lo describe.
    """
    try:
        client = get_client()
    except SupabaseConfigError as e:
        return False, str(e)
    except Exception as e:
        return False, f"Error inesperado al crear el cliente: {e}"

    try:
        # Consulta mínima: contar filas de la tabla genetics (que existe
        # desde Fase 2). No trae datos, solo verifica que la conexión y
        # las credenciales funcionan.
        client.table("genetics").select("id", count="exact").limit(1).execute()
        return True, "Conexión a Supabase OK"
    except Exception as e:
        return False, f"Error al consultar Supabase: {e}"
