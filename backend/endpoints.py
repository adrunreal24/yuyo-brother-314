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

Nota sobre supabase-py:
  En la librería de Python NO se puede encadenar .select() después de
  .insert() ni .update(). Por eso hacemos INSERT/UPDATE y luego SELECT.
"""

import os
import unicodedata

from flask import jsonify, request
from supabase_client import get_client
from auth_utils import requerir_autenticacion

# ---------------------------------------------------------------------
# Utilidades generales
# ---------------------------------------------------------------------

def _respuesta_error(mensaje, status=500):
    return jsonify({"error": mensaje}), status


def _manejar_excepcion(e, contexto=""):
    texto = str(e)
    prefijo = f"[{contexto}] " if contexto else ""
    if "PGRST116" in texto or "0 rows" in texto.lower():
        return _respuesta_error(prefijo + "Recurso no encontrado.", 404)
    if "duplicate" in texto.lower() or "23505" in texto:
        return _respuesta_error(prefijo + "Ya existe un registro con esos datos.", 409)
    if "violates foreign key" in texto.lower() or "23503" in texto:
        return _respuesta_error(prefijo + "Referencia inválida (el recurso relacionado no existe).", 400)
    return _respuesta_error(prefijo + f"Error interno: {texto}", 500)


def _normalizar_nombre(nombre):
    """Normaliza un nombre para comparar de forma tolerante:
    - Quita acentos (NFKD + ascii)
    - Pasa a minúsculas
    - Colapsa espacios múltiples
    Se usa para cruzar memberName de retiros contra name de socios."""
    if not nombre:
        return ""
    t = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode("ascii")
    t = t.lower().strip()
    t = " ".join(t.split())
    return t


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
# IMPORTACIÓN DE RESPALDO (Firestore → Supabase)
# =====================================================================

def _validar_token_import():
    """Verifica el header Authorization contra la variable de entorno
    IMPORT_TOKEN. Devuelve True si es válido, False si no."""
    token_esperado = os.environ.get("IMPORT_TOKEN", "").strip()
    if not token_esperado:
        return False
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return False
    token_recibido = header[len("Bearer "):].strip()
    return token_recibido == token_esperado


def _importar_socios(client, members):
    """Inserta todos los socios. Devuelve (mapa_nombre_normalizado → uuid,
    lista_de_socios_insertados)."""
    filas = []
    for m in members:
        fila = {
            "name": m.get("name", "").strip(),
            "cedula": (m.get("cedula") or "").strip() or None,
            "status": m.get("status") or "Miembro Activo",
            "date": m.get("date") or None,
            "founder": m.get("founder") or "No",
            "role": m.get("role") or None,
        }
        if fila["name"]:
            filas.append(fila)

    if not filas:
        return {}, []

    res = client.table("members").insert(filas).execute()
    insertados = res.data or []

    # Construimos el mapa normalizado → uuid para cruzar con retiros.
    # Si hay dos socios con el mismo nombre normalizado, nos quedamos con
    # el primero y avisamos (no debería pasar, pero por las dudas).
    mapa = {}
    duplicados = []
    for s in insertados:
        clave = _normalizar_nombre(s.get("name"))
        if clave in mapa:
            duplicados.append(s.get("name"))
        else:
            mapa[clave] = s["id"]
    return mapa, insertados, duplicados


def _importar_deliveries(client, deliveries, mapa_socios):
    """Inserta todos los retiros cruzando memberName contra el mapa de
    socios. Devuelve (cantidad_insertada, lista_huerfanos)."""
    filas = []
    huerfanos = []

    for d in deliveries:
        nombre = d.get("memberName", "")
        clave = _normalizar_nombre(nombre)
        member_id = mapa_socios.get(clave)
        if not member_id:
            huerfanos.append({"memberName": nombre, "date": d.get("date")})
            continue
        fila = {
            "member_id": member_id,
            "date": d.get("date"),
            "species": d.get("species"),
            "grams": d.get("grams"),
        }
        filas.append(fila)

    if not filas:
        return 0, huerfanos

    res = client.table("deliveries").insert(filas).execute()
    return len(res.data or []), huerfanos


def _importar_plant_lots(client, lots):
    """Inserta los lotes. Devuelve (cantidad, mapa_id_original → nuevo_id)."""
    filas = []
    ids_originales = []

    for l in lots:
        fila = {
            "genetics": l.get("genetics", "").strip(),
            "plant_count": l.get("plantCount") or 0,
            "phase": l.get("phase") or "Vegetativo",
            "sow_date": l.get("sowDate"),
            "room_desc": l.get("roomDesc") or None,
            "manager": l.get("manager") or None,
            "est_yield_per_plant": l.get("estYieldPerPlant") or 0,
            "harvested": bool(l.get("harvested")),
            "harvested_grams": l.get("harvestedGrams") or 0,
            "substrate": l.get("substrate") or [],
        }
        if fila["genetics"] and fila["sow_date"]:
            filas.append(fila)
            ids_originales.append(l.get("id"))

    if not filas:
        return 0, {}

    res = client.table("plant_lots").insert(filas).execute()
    insertados = res.data or []

    mapa = {}
    for original, nuevo in zip(ids_originales, insertados):
        if original is not None:
            mapa[str(original)] = nuevo["id"]

    return len(insertados), mapa


def _importar_harvests(client, harvests, mapa_lotes):
    """Inserta las cosechas, mapeando lotId original al nuevo id del lote
    (o null si no matchea)."""
    filas = []
    for h in harvests:
        lot_id_original = h.get("lotId")
        lot_id_nuevo = None
        if lot_id_original is not None:
            lot_id_nuevo = mapa_lotes.get(str(lot_id_original))

        fila = {
            "lot_id": lot_id_nuevo,
            "genetics": h.get("genetics") or "Sin especificar",
            "date": h.get("date"),
            "grams": h.get("grams"),
            "notes": h.get("notes") or None,
        }
        if fila["date"] and fila["grams"] is not None:
            filas.append(fila)

    if not filas:
        return 0

    res = client.table("harvests").insert(filas).execute()
    return len(res.data or [])


def _importar_genetics(client, genetics):
    """Inserta las genéticas."""
    filas = []
    for g in genetics:
        fila = {
            "name": (g.get("name") or "").strip(),
            "dominance": g.get("dominance") or None,
            "flowering_days": g.get("floweringDays") or None,
            "notes": g.get("notes") or None,
            "url_cannaconnection": g.get("urlCannaConnection") or None,
            "url_seedfinder": g.get("urlSeedFinder") or None,
        }
        if fila["name"]:
            filas.append(fila)

    if not filas:
        return 0

    res = client.table("genetics").insert(filas).execute()
    return len(res.data or [])


# =====================================================================
# REGISTRO DE ENDPOINTS
# =====================================================================

def registrar_endpoints(app):
    """Registra todos los endpoints CRUD en la app de Flask."""

    # ================================================================
    # IMPORTACIÓN DE RESPALDO
    # ================================================================

    @app.route("/api/importar-respaldo", methods=["POST"])
    def importar_respaldo():
        """
        Importa un respaldo JSON completo a Supabase.

        IMPORTANTE:
          - Borra TODAS las tablas antes de insertar. Es idempotente:
            podés re-ejecutarlo sin miedo a duplicados.
          - Requiere header Authorization: Bearer <IMPORT_TOKEN>.
          - El token se lee de la variable de entorno IMPORT_TOKEN.
        """
        if not _validar_token_import():
            return _respuesta_error("Token inválido o ausente.", 401)

        data = request.json or {}
        members_in = data.get("members") or []
        deliveries_in = data.get("deliveries") or []
        plant_lots_in = data.get("plantLots") or []
        harvests_in = data.get("harvests") or []
        genetics_in = data.get("geneticsBook") or []

        if not any([members_in, deliveries_in, plant_lots_in, harvests_in, genetics_in]):
            return _respuesta_error(
                "El cuerpo no contiene datos reconocibles. "
                "Se esperaban las claves: members, deliveries, plantLots, harvests, geneticsBook.",
                400,
            )

        client = get_client()

        try:
            # 1. Vaciar todas las tablas. CASCADE borra también las que
            # dependen por FK (deliveries depende de members; harvests
            # depende de plant_lots).
            client.rpc("truncate_all_tables").execute()
        except Exception:
            # Si la función RPC no existe todavía, hacemos el borrado
            # manual en orden inverso a las dependencias.
            try:
                client.table("deliveries").delete().neq("id", 0).execute()
                client.table("harvests").delete().neq("id", 0).execute()
                client.table("plant_lots").delete().neq("id", 0).execute()
                client.table("genetics").delete().neq("id", 0).execute()
                client.table("members").delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()
            except Exception as e2:
                return _respuesta_error(f"No se pudieron vaciar las tablas: {e2}", 500)

        try:
            # 2. Socios (primero, porque deliveries depende de ellos)
            mapa_socios, socios_insertados, duplicados = _importar_socios(client, members_in)

            # 3. Retiros (cruzan por nombre normalizado)
            n_deliveries, huerfanos = _importar_deliveries(client, deliveries_in, mapa_socios)

            # 4. Lotes
            n_lots, mapa_lotes = _importar_plant_lots(client, plant_lots_in)

            # 5. Cosechas (cruzan lotId original → nuevo id)
            n_harvests = _importar_harvests(client, harvests_in, mapa_lotes)

            # 6. Genéticas
            n_genetics = _importar_genetics(client, genetics_in)

        except Exception as e:
            return _respuesta_error(f"Error durante la importación: {e}", 500)

        return jsonify({
            "ok": True,
            "importados": {
                "members": len(socios_insertados),
                "deliveries": n_deliveries,
                "plant_lots": n_lots,
                "harvests": n_harvests,
                "genetics": n_genetics,
            },
            "recibidos": {
                "members": len(members_in),
                "deliveries": len(deliveries_in),
                "plant_lots": len(plant_lots_in),
                "harvests": len(harvests_in),
                "genetics": len(genetics_in),
            },
            "socios_con_nombre_duplicado": duplicados,
            "retiros_sin_socio_asociado": huerfanos,
        })

    # ================================================================
    # MEMBERS
    # ================================================================

    @app.route("/api/members", methods=["GET"])
  @requerir_autenticacion
    def listar_members():
        try:
            res = get_client().table("members").select("*").order("name").execute()
            return jsonify([_fila_member_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_members")

    @app.route("/api/members", methods=["POST"])
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
    def listar_genetics():
        try:
            res = get_client().table("genetics").select("*").order("name").execute()
            return jsonify([_fila_genetics_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_genetics")

    @app.route("/api/genetics", methods=["POST"])
  @requerir_autenticacion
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
  @requerir_autenticacion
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
  @requerir_autenticacion
    def borrar_genetics(genetics_id):
        try:
            res = get_client().table("genetics").delete().eq("id", genetics_id).execute()
            if not res.data:
                return _respuesta_error("Genética no encontrada.", 404)
            return jsonify({"ok": True, "id": genetics_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_genetics")
