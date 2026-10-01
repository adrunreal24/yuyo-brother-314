from concurrent.futures import ThreadPoolExecutor

from flask import Flask, jsonify, request
from flask_cors import CORS

from scraper_cannaconnection import buscar_y_extraer_genetica, extraer_desde_url as extraer_desde_url_cc
from scraper_seedfinder import buscar_en_seedfinder, extraer_desde_url as extraer_desde_url_sf
from supabase_client import hay_conexion
from endpoints import registrar_endpoints

app = Flask(__name__)
CORS(app)
# Registrar todos los endpoints CRUD (members, deliveries, etc.)
registrar_endpoints(app)
# Ejemplo para restringir a un solo origen:
# CORS(app, origins=["https://registro.clubcannabicoyuyobrother314.workers.dev"])


def _buscar_cc_seguro(nombre):
    try:
        return buscar_y_extraer_genetica(nombre)
    except Exception:
        return None


def _buscar_sf_seguro(nombre):
    try:
        return buscar_en_seedfinder(nombre)
    except Exception:
        return None, []


def _extraer_cc_seguro(url, nombre):
    """Envoltura segura para extraer_desde_url de CannaConnection cuando el
    usuario pegó un link a mano. Si el link es inválido o la página falla,
    devolvemos None en vez de dejar que la excepción tumbe todo el request."""
    try:
        return extraer_desde_url_cc(url, nombre)
    except Exception:
        return None


def _extraer_sf_seguro(url, nombre):
    """Ídem para SeedFinder: el link manual puede ser inválido y romper el
    request entero si no lo atrapamos."""
    try:
        return extraer_desde_url_sf(url, nombre)
    except Exception:
        return None


@app.route("/api/extraer-genetica", methods=["POST"])
def extraer_genetica():
    """
    Devuelve SIEMPRE los dos links por separado (link_cannaconnection y
    link_seedfinder), consultando ambas fuentes en paralelo. Cada uno queda
    en null si esa fuente en particular no tiene la genética.

    Además acepta links manuales por separado para cada fuente
    (link_cannaconnection / link_seedfinder en el body): si vienen cargados,
    se usa ese link tal cual en vez de buscarlo automáticamente para esa
    fuente puntual.
    """
    data = request.json or {}
    nombre_ingresado = data.get("nombre", "").strip()
    link_cc_manual = (data.get("link_cannaconnection") or "").strip()
    link_sf_manual = (data.get("link_seedfinder") or "").strip()

    if not nombre_ingresado:
        return jsonify({"error": "El nombre de la genética es requerido."}), 400

    if link_cc_manual and "cannaconnection.com" not in link_cc_manual:
        return jsonify({"error": "El link de CannaConnection no parece válido."}), 400
    if link_sf_manual and "seedfinder.eu" not in link_sf_manual:
        return jsonify({"error": "El link de SeedFinder no parece válido."}), 400

    opciones_sf = []

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            if link_cc_manual:
                future_cc = executor.submit(_extraer_cc_seguro, link_cc_manual, nombre_ingresado)
            else:
                future_cc = executor.submit(_buscar_cc_seguro, nombre_ingresado)

            if link_sf_manual:
                future_sf = executor.submit(_extraer_sf_seguro, link_sf_manual, nombre_ingresado)
            else:
                future_sf = executor.submit(_buscar_sf_seguro, nombre_ingresado)

            resultado_cc = future_cc.result()
            sf_result = future_sf.result()

            if link_sf_manual:
                resultado_sf, opciones_sf = sf_result, []
            else:
                resultado_sf, opciones_sf = sf_result
    except Exception as e:
        return jsonify({"error": f"Error al conectar con las fuentes de información: {str(e)}"}), 500

    # Nota: usamos .get() en lugar de acceso directo a la clave "link" para
    # no reventar con KeyError si el scraper devolviera un dict sin esa clave.
    link_cannaconnection = None
    if resultado_cc and isinstance(resultado_cc, dict):
        link_cannaconnection = resultado_cc.get("link")
    if not link_cannaconnection:
        link_cannaconnection = link_cc_manual or None

    link_seedfinder = None
    if resultado_sf and isinstance(resultado_sf, dict):
        link_seedfinder = resultado_sf.get("link")
    if not link_seedfinder:
        link_seedfinder = link_sf_manual or None

    principal = resultado_cc or resultado_sf

    if not principal and not opciones_sf and not link_cc_manual and not link_sf_manual:
        return (
            jsonify(
                {
                    "error": (
                        f"No se encontró '{nombre_ingresado}' ni en CannaConnection ni en SeedFinder. "
                        "Puede estar catalogada con otro nombre. Si conocés algún link exacto, pegalo a mano."
                    )
                }
            ),
            404,
        )

    respuesta = {
        "nombre": nombre_ingresado,
        "tipo": principal.get("tipo") if isinstance(principal, dict) else None,
        "floracion": principal.get("floracion") if isinstance(principal, dict) else None,
        "descripcion": principal.get("descripcion") if isinstance(principal, dict) else None,
        "link_cannaconnection": link_cannaconnection,
        "link_seedfinder": link_seedfinder,
    }

    if opciones_sf:
        respuesta["opciones"] = opciones_sf
        respuesta["aviso"] = (
            f'Se encontraron {len(opciones_sf)} genéticas llamadas "{nombre_ingresado}" en SeedFinder, '
            "de distintos criadores. Elegí una, revisá el link y pegalo en el campo de SeedFinder."
        )

    return jsonify(respuesta)


@app.route("/api/salud", methods=["GET"])
def salud():
    """Endpoint simple para comprobar que el backend está corriendo (útil
    para verificar el despliegue en Render y para el monitor de UptimeRobot)."""
    return jsonify({"status": "ok"})

@app.route("/api/supabase-test", methods=["GET"])
def supabase_test():
    """
    Endpoint de verificación: confirma que el backend se puede conectar
    a Supabase. Se usa solo para test de Fase 3.2. En el futuro se puede
    borrar o dejar como diagnóstico.
    """
    ok, mensaje = hay_conexion()
    return jsonify({"conectado": ok, "detalle": mensaje}), (200 if ok else 500)
    
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
