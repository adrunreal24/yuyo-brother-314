"""
Endpoints CRUD para las tablas de Supabase.

Este módulo expone una función `registrar_endpoints(app)` que recibe la
app de Flask y le agrega las rutas. Se llama desde app.py al arrancar.

Diseño:
  - Cada tabla tiene sus endpoints GET (listar) / POST (crear) /
    PATCH (actualizar) / DELETE (borrar).
  - Los errores de Supabase se traducen a respuestas HTTP claras:
      400 → datos inválidos enviados por el cliente
      404 → recurso no encontrado
      500 → error interno (Supabase caído, credenciales mal, etc.)
  - Todos los endpoints usan service_role key, así que RLS no bloquea.
    Esto es seguro porque el backend es el único que tiene esa key.

Nota sobre supabase-py:
  En la librería de Python (a diferencia del SDK de JavaScript), NO se
  puede encadenar .select() después de .insert() ni después de .update().
  Por eso, cuando necesitamos devolver la fila con su join embebido,
  hacemos el INSERT/UPDATE primero y luego un SELECT por id.
"""

from flask import jsonify, request
from supabase_client import get_client


# ---------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------

def _respuesta_error(mensaje, status=500):
    """Formato uniforme de error."""
    return jsonify({"error": mensaje}), status


def _manejar_excepcion(e, contexto=""):
    """Convierte excepciones de Supabase en respuestas HTTP legibles."""
    texto = str(e)
    prefijo = f"[{contexto}] " if contexto else ""
    if "PGRST116" in texto or "0 rows" in texto.lower():
        return _respuesta_error(prefijo + "Recurso no encontrado.", 404)
    if "duplicate" in texto.lower() or "23505" in texto:
        return _respuesta_error(prefijo + "Ya existe un registro con esos datos.", 409)
    if "violates foreign key" in texto.lower() or "23503" in texto:
        return _respuesta_error(prefijo + "Referencia inválida (el recurso relacionado no existe).", 400)
    return _respuesta_error(prefijo + f"Error interno: {texto}", 500)


# =====================================================================
# MEMBERS
# =====================================================================

def _fila_member_a_dict(fila):
    return {
        "id": fila.get("id"),
        "name": fila.get("name"),
        "cedula": fila.get("cedula"),
        "status": fila.get("status"),
        "date": fila.get("date"),
        "founder": fila.get("founder"),
        "role": fila.get("role"),
        "createdAt": fila.get("created_at"),
    }


def _dict_a_fila_member(datos):
    fila = {}
    if "name" in datos: fila["name"] = datos["name"]
    if "cedula" in datos: fila["cedula"] = datos["cedula"]
    if "status" in datos: fila["status"] = datos["status"]
    if "date" in datos: fila["date"] = datos["date"]
    if "founder" in datos: fila["founder"] = datos["founder"]
    if "role" in datos: fila["role"] = datos["role"]
    return fila


# =====================================================================
# DELIVERIES
# =====================================================================

def _fila_delivery_a_dict(fila):
    socio = fila.get("members") or {}
    return {
        "id": fila.get("id"),
        "memberId": fila.get("member_id"),
        "memberName": socio.get("name") if isinstance(socio, dict) else None,
        "date": fila.get("date"),
        "species": fila.get("species"),
        "grams": float(fila.get("grams")) if fila.get("grams") is not None else 0,
        "createdAt": fila.get("created_at"),
    }


def _dict_a_fila_delivery(datos):
    fila = {}
    if "memberId" in datos: fila["member_id"] = datos["memberId"]
    if "date" in datos: fila["date"] = datos["date"]
    if "species" in datos: fila["species"] = datos["species"]
    if "grams" in datos: fila["grams"] = datos["grams"]
    return fila


def _leer_delivery_con_join(delivery_id):
    res = (
        get_client()
        .table("deliveries")
        .select("*, members(name)")
        .eq("id", delivery_id)
        .execute()
    )
    if not res.data:
        return None
    return _fila_delivery_a_dict(res.data[0])


# =====================================================================
# PLANT_LOTS
# =====================================================================

def _fila_plant_lot_a_dict(fila):
    return {
        "id": fila.get("id"),
        "genetics": fila.get("genetics"),
        "plantCount": fila.get("plant_count"),
        "phase": fila.get("phase"),
        "sowDate": fila.get("sow_date"),
        "roomDesc": fila.get("room_desc"),
        "manager": fila.get("manager"),
        "estYieldPerPlant": float(fila.get("est_yield_per_plant")) if fila.get("est_yield_per_plant") is not None else 0,
        "harvested": bool(fila.get("harvested")),
        "harvestedGrams": float(fila.get("harvested_grams")) if fila.get("harvested_grams") is not None else 0,
        "substrate": fila.get("substrate") or [],
        "createdAt": fila.get("created_at"),
    }


def _dict_a_fila_plant_lot(datos):
    fila = {}
    if "genetics" in datos: fila["genetics"] = datos["genetics"]
    if "plantCount" in datos: fila["plant_count"] = datos["plantCount"]
    if "phase" in datos: fila["phase"] = datos["phase"]
    if "sowDate" in datos: fila["sow_date"] = datos["sowDate"]
    if "roomDesc" in datos: fila["room_desc"] = datos["roomDesc"]
    if "manager" in datos: fila["manager"] = datos["manager"]
    if "estYieldPerPlant" in datos: fila["est_yield_per_plant"] = datos["estYieldPerPlant"]
    if "harvested" in datos: fila["harvested"] = datos["harvested"]
    if "harvestedGrams" in datos: fila["harvested_grams"] = datos["harvestedGrams"]
    if "substrate" in datos: fila["substrate"] = datos["substrate"]
    return fila


# =====================================================================
# HARVESTS
# =====================================================================

def _fila_harvest_a_dict(fila):
    return {
        "id": fila.get("id"),
        "lotId": fila.get("lot_id"),
        "genetics": fila.get("genetics"),
        "date": fila.get("date"),
        "grams": float(fila.get("grams")) if fila.get("grams") is not None else 0,
        "notes": fila.get("notes"),
        "createdAt": fila.get("created_at"),
    }


def _dict_a_fila_harvest(datos):
    fila = {}
    if "lotId" in datos: fila["lot_id"] = datos["lotId"]
    if "genetics" in datos: fila["genetics"] = datos["genetics"]
    if "date" in datos: fila["date"] = datos["date"]
    if "grams" in datos: fila["grams"] = datos["grams"]
    if "notes" in datos: fila["notes"] = datos["notes"]
    return fila


# =====================================================================
# GENETICS
# =====================================================================

def _fila_genetics_a_dict(fila):
    return {
        "id": fila.get("id"),
        "name": fila.get("name"),
        "dominance": fila.get("dominance"),
        "floweringDays": fila.get("flowering_days"),
        "notes": fila.get("notes"),
        "urlCannaConnection": fila.get("url_cannaconnection"),
        "urlSeedFinder": fila.get("url_seedfinder"),
        "createdAt": fila.get("created_at"),
    }


def _dict_a_fila_genetics(datos):
    fila = {}
    if "name" in datos: fila["name"] = datos["name"]
    if "dominance" in datos: fila["dominance"] = datos["dominance"]
    if "floweringDays" in datos: fila["flowering_days"] = datos["floweringDays"]
    if "notes" in datos: fila["notes"] = datos["notes"]
    if "urlCannaConnection" in datos: fila["url_cannaconnection"] = datos["urlCannaConnection"]
    if "urlSeedFinder" in datos: fila["url_seedfinder"] = datos["urlSeedFinder"]
    return fila


# =====================================================================
# REGISTRO DE ENDPOINTS
# =====================================================================

def registrar_endpoints(app):
    """Registra todos los endpoints CRUD en la app de Flask."""

    # ================================================================
    # MEMBERS
    # ================================================================

    @app.route("/api/members", methods=["GET"])
    def listar_members():
        try:
            res = get_client().table("members").select("*").order("name").execute()
            return jsonify([_fila_member_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_members")

    @app.route("/api/members", methods=["POST"])
    def crear_member():
        datos = request.json or {}
        if not datos.get("name"):
            return _respuesta_error("El campo 'name' es obligatorio.", 400)
        try:
            fila = _dict_a_fila_member(datos)
            res = get_client().table("members").insert(fila).execute()
            if not res.data:
                return _respuesta_error("No se pudo crear el socio.", 500)
            return jsonify(_fila_member_a_dict(res.data[0])), 201
        except Exception as e:
            return _manejar_excepcion(e, "crear_member")

    @app.route("/api/members/<member_id>", methods=["PATCH"])
    def actualizar_member(member_id):
        datos = request.json or {}
        try:
            fila = _dict_a_fila_member(datos)
            res = get_client().table("members").update(fila).eq("id", member_id).execute()
            if not res.data:
                return _respuesta_error("Socio no encontrado.", 404)
            return jsonify(_fila_member_a_dict(res.data[0]))
        except Exception as e:
            return _manejar_excepcion(e, "actualizar_member")

    @app.route("/api/members/<member_id>", methods=["DELETE"])
    def borrar_member(member_id):
        try:
            res = get_client().table("members").delete().eq("id", member_id).execute()
            if not res.data:
                return _respuesta_error("Socio no encontrado.", 404)
            return jsonify({"ok": True, "id": member_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_member")

    # ================================================================
    # DELIVERIES
    # ================================================================

    @app.route("/api/deliveries", methods=["GET"])
    def listar_deliveries():
        try:
            res = (
                get_client()
                .table("deliveries")
                .select("*, members(name)")
                .order("date", desc=True)
                .execute()
            )
            return jsonify([_fila_delivery_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_deliveries")

    @app.route("/api/deliveries", methods=["POST"])
    def crear_delivery():
        datos = request.json or {}
        if not datos.get("memberId"):
            return _respuesta_error("El campo 'memberId' es obligatorio.", 400)
        if not datos.get("date"):
            return _respuesta_error("El campo 'date' es obligatorio.", 400)
        if datos.get("grams") is None:
            return _respuesta_error("El campo 'grams' es obligatorio.", 400)
        try:
            fila = _dict_a_fila_delivery(datos)
            res = get_client().table("deliveries").insert(fila).execute()
            if not res.data:
                return _respuesta_error("No se pudo crear el retiro.", 500)
            nuevo_id = res.data[0]["id"]
            delivery_completo = _leer_delivery_con_join(nuevo_id)
            if not delivery_completo:
                return _respuesta_error("No se pudo leer el retiro recién creado.", 500)
            return jsonify(delivery_completo), 201
        except Exception as e:
            return _manejar_excepcion(e, "crear_delivery")

    @app.route("/api/deliveries/<int:delivery_id>", methods=["PATCH"])
    def actualizar_delivery(delivery_id):
        datos = request.json or {}
        try:
            fila = _dict_a_fila_delivery(datos)
            res = (
                get_client()
                .table("deliveries")
                .update(fila)
                .eq("id", delivery_id)
                .execute()
            )
            if not res.data:
                return _respuesta_error("Retiro no encontrado.", 404)
            delivery_completo = _leer_delivery_con_join(delivery_id)
            if not delivery_completo:
                return _respuesta_error("No se pudo leer el retiro actualizado.", 500)
            return jsonify(delivery_completo)
        except Exception as e:
            return _manejar_excepcion(e, "actualizar_delivery")

    @app.route("/api/deliveries/<int:delivery_id>", methods=["DELETE"])
    def borrar_delivery(delivery_id):
        try:
            res = get_client().table("deliveries").delete().eq("id", delivery_id).execute()
            if not res.data:
                return _respuesta_error("Retiro no encontrado.", 404)
            return jsonify({"ok": True, "id": delivery_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_delivery")

    # ================================================================
    # PLANT_LOTS
    # ================================================================

    @app.route("/api/plant_lots", methods=["GET"])
    def listar_plant_lots():
        try:
            res = (
                get_client()
                .table("plant_lots")
                .select("*")
                .order("sow_date", desc=True)
                .execute()
            )
            return jsonify([_fila_plant_lot_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_plant_lots")

    @app.route("/api/plant_lots", methods=["POST"])
    def crear_plant_lot():
        datos = request.json or {}
        if not datos.get("genetics"):
            return _respuesta_error("El campo 'genetics' es obligatorio.", 400)
        if datos.get("plantCount") is None:
            return _respuesta_error("El campo 'plantCount' es obligatorio.", 400)
        if not datos.get("phase"):
            return _respuesta_error("El campo 'phase' es obligatorio.", 400)
        if not datos.get("sowDate"):
            return _respuesta_error("El campo 'sowDate' es obligatorio.", 400)
        try:
            fila = _dict_a_fila_plant_lot(datos)
            res = get_client().table("plant_lots").insert(fila).execute()
            if not res.data:
                return _respuesta_error("No se pudo crear el lote.", 500)
            return jsonify(_fila_plant_lot_a_dict(res.data[0])), 201
        except Exception as e:
            return _manejar_excepcion(e, "crear_plant_lot")

    @app.route("/api/plant_lots/<int:lot_id>", methods=["PATCH"])
    def actualizar_plant_lot(lot_id):
        datos = request.json or {}
        try:
            fila = _dict_a_fila_plant_lot(datos)
            res = get_client().table("plant_lots").update(fila).eq("id", lot_id).execute()
            if not res.data:
                return _respuesta_error("Lote no encontrado.", 404)
            return jsonify(_fila_plant_lot_a_dict(res.data[0]))
        except Exception as e:
            return _manejar_excepcion(e, "actualizar_plant_lot")

    @app.route("/api/plant_lots/<int:lot_id>", methods=["DELETE"])
    def borrar_plant_lot(lot_id):
        try:
            res = get_client().table("plant_lots").delete().eq("id", lot_id).execute()
            if not res.data:
                return _respuesta_error("Lote no encontrado.", 404)
            return jsonify({"ok": True, "id": lot_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_plant_lot")

    # ================================================================
    # HARVESTS
    # ================================================================

    @app.route("/api/harvests", methods=["GET"])
    def listar_harvests():
        try:
            res = (
                get_client()
                .table("harvests")
                .select("*")
                .order("date", desc=True)
                .execute()
            )
            return jsonify([_fila_harvest_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_harvests")

    @app.route("/api/harvests", methods=["POST"])
    def crear_harvest():
        datos = request.json or {}
        if not datos.get("genetics"):
            return _respuesta_error("El campo 'genetics' es obligatorio.", 400)
        if not datos.get("date"):
            return _respuesta_error("El campo 'date' es obligatorio.", 400)
        if datos.get("grams") is None:
            return _respuesta_error("El campo 'grams' es obligatorio.", 400)
        try:
            fila = _dict_a_fila_harvest(datos)
            res = get_client().table("harvests").insert(fila).execute()
            if not res.data:
                return _respuesta_error("No se pudo crear la cosecha.", 500)
            return jsonify(_fila_harvest_a_dict(res.data[0])), 201
        except Exception as e:
            return _manejar_excepcion(e, "crear_harvest")

    @app.route("/api/harvests/<int:harvest_id>", methods=["PATCH"])
    def actualizar_harvest(harvest_id):
        datos = request.json or {}
        try:
            fila = _dict_a_fila_harvest(datos)
            res = get_client().table("harvests").update(fila).eq("id", harvest_id).execute()
            if not res.data:
                return _respuesta_error("Cosecha no encontrada.", 404)
            return jsonify(_fila_harvest_a_dict(res.data[0]))
        except Exception as e:
            return _manejar_excepcion(e, "actualizar_harvest")

    @app.route("/api/harvests/<int:harvest_id>", methods=["DELETE"])
    def borrar_harvest(harvest_id):
        try:
            res = get_client().table("harvests").delete().eq("id", harvest_id).execute()
            if not res.data:
                return _respuesta_error("Cosecha no encontrada.", 404)
            return jsonify({"ok": True, "id": harvest_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_harvest")

    # ================================================================
    # GENETICS
    # ================================================================

    @app.route("/api/genetics", methods=["GET"])
    def listar_genetics():
        try:
            res = get_client().table("genetics").select("*").order("name").execute()
            return jsonify([_fila_genetics_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_genetics")

    @app.route("/api/genetics", methods=["POST"])
    def crear_genetics():
        datos = request.json or {}
        if not datos.get("name"):
            return _respuesta_error("El campo 'name' es obligatorio.", 400)
        try:
            fila = _dict_a_fila_genetics(datos)
            res = get_client().table("genetics").insert(fila).execute()
            if not res.data:
                return _respuesta_error("No se pudo crear la genética.", 500)
            return jsonify(_fila_genetics_a_dict(res.data[0])), 201
        except Exception as e:
            return _manejar_excepcion(e, "crear_genetics")

    @app.route("/api/genetics/<int:genetics_id>", methods=["PATCH"])
    def actualizar_genetics(genetics_id):
        datos = request.json or {}
        try:
            fila = _dict_a_fila_genetics(datos)
            res = get_client().table("genetics").update(fila).eq("id", genetics_id).execute()
            if not res.data:
                return _respuesta_error("Genética no encontrada.", 404)
            return jsonify(_fila_genetics_a_dict(res.data[0]))
        except Exception as e:
            return _manejar_excepcion(e, "actualizar_genetics")

    @app.route("/api/genetics/<int:genetics_id>", methods=["DELETE"])
    def borrar_genetics(genetics_id):
        try:
            res = get_client().table("genetics").delete().eq("id", genetics_id).execute()
            if not res.data:
                return _respuesta_error("Genética no encontrada.", 404)
            return jsonify({"ok": True, "id": genetics_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_genetics")
