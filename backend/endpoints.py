"""
Endpoints CRUD para las tablas de Supabase.

Este módulo expone una función `registrar_endpoints(app)` que recibe la
app de Flask y le agrega las rutas. Se llama desde app.py al arrancar.

Modelo de autorización:
  - GET (listados / descargas): @requerir_autenticacion (cualquier usuario
    con token válido). Se devuelve la información completa, incluida cédula,
    porque los socios la necesitan para verificación mutua del club.
  - POST / PATCH / DELETE / bulk / scraping / subida de PDFs:
    @requerir_rol("admin"). Requiere token válido + email verificado + rol
    'admin' resuelto desde Firestore.
  - POST /api/importar-respaldo: usa IMPORT_TOKEN (no Firebase Auth).
    Se compara con hmac.compare_digest y exige {"confirm": true}.

Traducción de errores de Supabase:
  400 → datos inválidos
  404 → recurso no encontrado
  409 → duplicado
  500 → error interno

Nota sobre supabase-py: no se puede encadenar .select() tras .insert()
ni .update(). Por eso se hace INSERT/UPDATE y luego SELECT.
"""

import hmac
import json as _json
import os
import sys as _sys
import uuid
import unicodedata
from datetime import datetime

from flask import jsonify, request, send_file
from werkzeug.utils import secure_filename
from io import BytesIO

from supabase_client import get_client
from auth_utils import requerir_autenticacion, requerir_rol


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
        return _respuesta_error(
            prefijo + "Referencia inválida (el recurso relacionado no existe).", 400
        )
    return _respuesta_error(prefijo + f"Error interno: {texto}", 500)


def _normalizar_nombre(nombre):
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
# IMPORTACIÓN DE RESPALDO
# =====================================================================

def _validar_token_import():
    """Compara el token recibido con IMPORT_TOKEN usando hmac.compare_digest
    (tiempo constante). Si IMPORT_TOKEN no está configurado, rechaza."""
    token_esperado = os.environ.get("IMPORT_TOKEN", "").strip()
    if not token_esperado:
        return False
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return False
    token_recibido = header[len("Bearer "):].strip()
    return hmac.compare_digest(token_recibido, token_esperado)


def _importar_socios(client, members):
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
        return {}, [], []

    res = client.table("members").insert(filas).execute()
    insertados = res.data or []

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
    # IMPORTACIÓN DE RESPALDO (usa IMPORT_TOKEN, NO Firebase Auth)
    # ================================================================

    @app.route("/api/importar-respaldo", methods=["POST"])
    def importar_respaldo():
        if not _validar_token_import():
            return _respuesta_error("Token inválido o ausente.", 401)

        data = request.json or {}

        # Confirmación explícita obligatoria: la operación vacía todas
        # las tablas antes de importar. Sin confirm=true, se rechaza.
        if data.get("confirm") is not True:
            return _respuesta_error(
                "Falta el campo 'confirm'. Enviá {\"confirm\": true} para "
                "confirmar que se van a vaciar las tablas antes de importar.",
                400,
            )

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

        # Vaciado explícito en orden inverso de dependencias.
        # deliveries y harvests primero, luego plant_lots, genetics y members.
        try:
            client.table("deliveries").delete().neq("id", 0).execute()
            client.table("harvests").delete().neq("id", 0).execute()
            client.table("plant_lots").delete().neq("id", 0).execute()
            client.table("genetics").delete().neq("id", 0).execute()
            client.table("members").delete().neq(
                "id", "00000000-0000-0000-0000-000000000000"
            ).execute()
        except Exception as e2:
            return _respuesta_error(f"No se pudieron vaciar las tablas: {e2}", 500)

        try:
            mapa_socios, socios_insertados, duplicados = _importar_socios(client, members_in)
            n_deliveries, huerfanos = _importar_deliveries(client, deliveries_in, mapa_socios)
            n_lots, mapa_lotes = _importar_plant_lots(client, plant_lots_in)
            n_harvests = _importar_harvests(client, harvests_in, mapa_lotes)
            n_genetics = _importar_genetics(client, genetics_in)
        except Exception as e:
            return _respuesta_error(f"Error durante la importación: {e}", 500)

        # Log estructurado a stderr (sin PII ni tokens).
        log_payload = {
            "event": "importar_respaldo",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "recibidos": {
                "members": len(members_in),
                "deliveries": len(deliveries_in),
                "plant_lots": len(plant_lots_in),
                "harvests": len(harvests_in),
                "genetics": len(genetics_in),
            },
            "importados": {
                "members": len(socios_insertados),
                "deliveries": n_deliveries,
                "plant_lots": n_lots,
                "harvests": n_harvests,
                "genetics": n_genetics,
            },
            "socios_con_nombre_duplicado_count": len(duplicados),
            "retiros_sin_socio_asociado_count": len(huerfanos),
        }
        try:
            _sys.stderr.write(_json.dumps(log_payload) + "\n")
            _sys.stderr.flush()
        except Exception:
            pass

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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
    def borrar_delivery(delivery_id):
        try:
            res = get_client().table("deliveries").delete().eq("id", delivery_id).execute()
            if not res.data:
                return _respuesta_error("Retiro no encontrado.", 404)
            return jsonify({"ok": True, "id": delivery_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_delivery")

    @app.route("/api/deliveries/bulk", methods=["POST"])
    @requerir_rol("admin")
    def crear_deliveries_bulk():
        """
        Crea múltiples retiros de una sola vez.

        Body esperado:
          {
            "date": "YYYY-MM-DD",
            "deliveries": [
              { "memberId": "uuid", "species": "Indica", "grams": 20 },
              ...
            ]
          }

        Validaciones por fila:
          - memberId debe ser un UUID de socio existente.
          - grams debe ser un número > 0.
          - species debe ser texto no vacío.

        Comportamiento:
          - Las filas válidas se insertan.
          - Las filas inválidas se reportan con su índice original.
          - Máximo 50 filas por request.
        """
        datos = request.json or {}
        fecha = (datos.get("date") or "").strip()
        filas = datos.get("deliveries") or []

        if not fecha:
            return _respuesta_error("El campo 'date' es obligatorio.", 400)
        if not isinstance(filas, list) or len(filas) == 0:
            return _respuesta_error(
                "El campo 'deliveries' debe ser un array con al menos 1 fila.", 400
            )
        if len(filas) > 50:
            return _respuesta_error("Máximo 50 retiros por request.", 400)

        client = get_client()

        # 1. Validar la fecha
        try:
            import datetime as _dt
            _dt.date.fromisoformat(fecha)
        except ValueError:
            return _respuesta_error(
                f"Fecha inválida: '{fecha}'. Formato esperado: YYYY-MM-DD.", 400
            )

        # 2. Recolectar los memberId únicos y verificar que existan
        member_ids = set()
        for fila in filas:
            mid = (fila.get("memberId") or "").strip()
            if mid:
                member_ids.add(mid)

        socios_existentes = set()
        if member_ids:
            try:
                res = (
                    client.table("members")
                    .select("id")
                    .in_("id", list(member_ids))
                    .execute()
                )
                socios_existentes = {s["id"] for s in (res.data or [])}
            except Exception as e:
                return _manejar_excepcion(e, "crear_deliveries_bulk.validar_socios")

        # 3. Validar cada fila y separar válidas de fallidas
        filas_validas = []
        fallidos = []

        for idx, fila in enumerate(filas):
            mid = (fila.get("memberId") or "").strip()
            species = (fila.get("species") or "").strip()
            grams = fila.get("grams")

            if not mid:
                fallidos.append({"index": idx, "memberId": mid, "error": "Falta el memberId."})
                continue
            if mid not in socios_existentes:
                fallidos.append({"index": idx, "memberId": mid, "error": "El socio no existe."})
                continue
            if not species:
                fallidos.append({"index": idx, "memberId": mid, "error": "Falta la especie."})
                continue
            try:
                grams_num = float(grams)
                if grams_num <= 0:
                    raise ValueError()
            except (TypeError, ValueError):
                fallidos.append({
                    "index": idx,
                    "memberId": mid,
                    "error": "Los gramos deben ser un número positivo.",
                })
                continue

            filas_validas.append({
                "member_id": mid,
                "date": fecha,
                "species": species,
                "grams": grams_num,
                "_original_index": idx,
            })

        # 4. Insertar las filas válidas
        guardados = []
        if filas_validas:
            try:
                filas_para_insertar = [
                    {k: v for k, v in f.items() if k != "_original_index"}
                    for f in filas_validas
                ]
                res = client.table("deliveries").insert(filas_para_insertar).execute()
                insertados = res.data or []

                # Cruzar con los índices originales para armar la respuesta
                for idx_original, insertado in zip(
                    [f["_original_index"] for f in filas_validas], insertados
                ):
                    guardados.append({
                        "index": idx_original,
                        "id": insertado.get("id"),
                        "memberId": insertado.get("member_id"),
                        "date": insertado.get("date"),
                        "species": insertado.get("species"),
                        "grams": float(insertado.get("grams") or 0),
                    })
            except Exception as e:
                return _manejar_excepcion(e, "crear_deliveries_bulk.insertar")

        # 5. Enriquecer los guardados con el nombre del socio
        if guardados:
            try:
                ids_socios = {g["memberId"] for g in guardados}
                res = (
                    client.table("members")
                    .select("id, name")
                    .in_("id", list(ids_socios))
                    .execute()
                )
                mapa_nombres = {s["id"]: s["name"] for s in (res.data or [])}
                for g in guardados:
                    g["memberName"] = mapa_nombres.get(g["memberId"])
            except Exception:
                for g in guardados:
                    g["memberName"] = None

        return jsonify({
            "ok": True,
            "guardados": len(guardados),
            "fallidos": fallidos,
            "deliveries": guardados,
        }), 201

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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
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
    @requerir_rol("admin")
    def borrar_genetics(genetics_id):
        try:
            res = get_client().table("genetics").delete().eq("id", genetics_id).execute()
            if not res.data:
                return _respuesta_error("Genética no encontrada.", 404)
            return jsonify({"ok": True, "id": genetics_id})
        except Exception as e:
            return _manejar_excepcion(e, "borrar_genetics")

    # ================================================================
    # LIBRARY (Biblioteca de documentos PDF)
    # ================================================================

    CATEGORIAS_VALIDAS = {
        "Reglamento Interno",
        "Guía de Cultivo",
        "Ficha de Genética",
        "Acta de Asamblea",
        "Otro",
    }
    MAX_PDF_BYTES = 20 * 1024 * 1024  # 20 MB
    BUCKET_NAME = "library-documents"

    def _fila_library_a_dict(fila):
        return {
            "id": fila.get("id"),
            "title": fila.get("title"),
            "description": fila.get("description"),
            "category": fila.get("category"),
            "filePath": fila.get("file_path"),
            "fileSize": fila.get("file_size"),
            "mimeType": fila.get("mime_type"),
            "uploadedBy": fila.get("uploaded_by"),
            "uploadedByEmail": fila.get("uploaded_by_email"),
            "uploadedAt": fila.get("uploaded_at"),
            "downloadCount": fila.get("download_count") or 0,
        }

    @app.route("/api/library", methods=["GET"])
    @requerir_autenticacion
    def listar_library():
        try:
            res = (
                get_client()
                .table("library_documents")
                .select("*")
                .order("uploaded_at", desc=True)
                .execute()
            )
            return jsonify([_fila_library_a_dict(f) for f in res.data])
        except Exception as e:
            return _manejar_excepcion(e, "listar_library")

    @app.route("/api/library", methods=["POST"])
    @requerir_rol("admin")
    def subir_library():
        # Validar que sea multipart/form-data
        if "file" not in request.files:
            return _respuesta_error("Falta el archivo PDF (campo 'file').", 400)

        archivo = request.files["file"]
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip() or None
        category = (request.form.get("category") or "").strip()

        if not title:
            return _respuesta_error("El campo 'title' es obligatorio.", 400)
        if not category:
            return _respuesta_error("El campo 'category' es obligatorio.", 400)
        if category not in CATEGORIAS_VALIDAS:
            return _respuesta_error(
                f"Categoría inválida. Debe ser una de: {', '.join(sorted(CATEGORIAS_VALIDAS))}.",
                400,
            )

        # Validar el archivo
        if not archivo or not archivo.filename:
            return _respuesta_error("No se recibió ningún archivo.", 400)

        # Verificar tipo MIME
        if archivo.mimetype != "application/pdf":
            return _respuesta_error(
                f"El archivo debe ser PDF. Recibido: {archivo.mimetype}.", 400
            )

        # Leer el contenido y verificar tamaño
        contenido = archivo.read()
        if len(contenido) == 0:
            return _respuesta_error("El archivo está vacío.", 400)
        if len(contenido) > MAX_PDF_BYTES:
            return _respuesta_error(
                f"El archivo supera el límite de {MAX_PDF_BYTES // 1024 // 1024} MB.", 400
            )

        # Verificar cabecera mágica PDF: %PDF-
        # Esto evita que un atacante suba un archivo con content-type
        # falsificado (application/pdf) pero contenido arbitrario.
        if not contenido.startswith(b"%PDF-"):
            return _respuesta_error(
                "El archivo no es un PDF válido (falta la cabecera %PDF-).", 400
            )

        # Generar nombre único para el archivo en el bucket
        extension = ".pdf"
        nombre_seguro = secure_filename(archivo.filename.rsplit(".", 1)[0]) or "documento"
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        sufijo = uuid.uuid4().hex[:8]
        file_path = f"{timestamp}_{sufijo}_{nombre_seguro}{extension}"

        client = get_client()

        # Subir el archivo al bucket
        try:
            client.storage.from_(BUCKET_NAME).upload(
                path=file_path,
                file=contenido,
                file_options={"content-type": "application/pdf"},
            )
        except Exception as e:
            return _respuesta_error(f"Error al subir el archivo a Supabase Storage: {e}", 500)

        # Fuente de verdad del email: el token de Firebase validado.
        # NO confiamos en X-User-Email (header que el cliente podría falsificar).
        usuario = getattr(request, "usuario_autenticado", {}) or {}
        uid_admin = usuario.get("uid")
        email_admin = usuario.get("email")

        # Insertar la fila en la tabla
        try:
            fila = {
                "title": title,
                "description": description,
                "category": category,
                "file_path": file_path,
                "file_size": len(contenido),
                "mime_type": "application/pdf",
                "uploaded_by": uid_admin,
                "uploaded_by_email": email_admin,
            }
            res = client.table("library_documents").insert(fila).execute()
            if not res.data:
                # Si falla el insert, borramos el archivo subido para no dejar huérfanos
                try:
                    client.storage.from_(BUCKET_NAME).remove([file_path])
                except Exception:
                    pass
                return _respuesta_error("No se pudo registrar el documento.", 500)
            return jsonify(_fila_library_a_dict(res.data[0])), 201
        except Exception as e:
            # Mismo cleanup si falla el insert
            try:
                client.storage.from_(BUCKET_NAME).remove([file_path])
            except Exception:
                pass
            return _manejar_excepcion(e, "subir_library")

    @app.route("/api/library/<int:doc_id>", methods=["GET"])
    @requerir_autenticacion
    def descargar_library(doc_id):
        client = get_client()

        # Obtener los metadatos
        try:
            res = (
                client.table("library_documents")
                .select("*")
                .eq("id", doc_id)
                .execute()
            )
        except Exception as e:
            return _manejar_excepcion(e, "descargar_library.select")

        if not res.data:
            return _respuesta_error("Documento no encontrado.", 404)

        doc = res.data[0]

        # Descargar el archivo del bucket
        try:
            contenido = client.storage.from_(BUCKET_NAME).download(doc["file_path"])
        except Exception as e:
            return _respuesta_error(f"Error al descargar el archivo: {e}", 500)

        # Incrementar el contador de descargas de forma atómica vía RPC.
        # Si la RPC falla (por ejemplo, la migración SQL no fue aplicada),
        # cae a un UPDATE clásico no bloqueante.
        rpc_ok = False
        try:
            client.rpc(
                "increment_library_download_count",
                {"doc_id": doc_id},
            ).execute()
            rpc_ok = True
        except Exception:
            rpc_ok = False

        if not rpc_ok:
            try:
                nuevo_count = (doc.get("download_count") or 0) + 1
                client.table("library_documents").update(
                    {"download_count": nuevo_count}
                ).eq("id", doc_id).execute()
            except Exception:
                pass  # Si falla el fallback, no bloqueamos la descarga

        # Servir el archivo
        nombre_descarga = f"{doc['title']}.pdf"
        return send_file(
            BytesIO(contenido),
            mimetype="application/pdf",
            as_attachment=False,  # para que se abra en el navegador
            download_name=nombre_descarga,
        )

    @app.route("/api/library/<int:doc_id>", methods=["DELETE"])
    @requerir_rol("admin")
    def borrar_library(doc_id):
        client = get_client()

        # Obtener el file_path antes de borrar la fila
        try:
            res = (
                client.table("library_documents")
                .select("file_path")
                .eq("id", doc_id)
                .execute()
            )
        except Exception as e:
            return _manejar_excepcion(e, "borrar_library.select")

        if not res.data:
            return _respuesta_error("Documento no encontrado.", 404)

        file_path = res.data[0]["file_path"]

        # Borrar el archivo del bucket
        try:
            client.storage.from_(BUCKET_NAME).remove([file_path])
        except Exception:
            # Si el archivo no existe en el bucket, seguimos
            pass

        # Borrar la fila de la tabla
        try:
            client.table("library_documents").delete().eq("id", doc_id).execute()
        except Exception as e:
            return _manejar_excepcion(e, "borrar_library.delete")

        return jsonify({"ok": True, "id": doc_id})

    @app.route("/api/library/<int:doc_id>", methods=["PATCH"])
    @requerir_rol("admin")
    def actualizar_library(doc_id):
        datos = request.json or {}
        if not datos:
            return _respuesta_error("No se enviaron campos para actualizar.", 400)

        # Construir el update solo con los campos válidos
        campos_actualizar = {}

        if "title" in datos:
            title = (datos["title"] or "").strip()
            if not title:
                return _respuesta_error("El título no puede quedar vacío.", 400)
            campos_actualizar["title"] = title

        if "description" in datos:
            desc = datos["description"]
            campos_actualizar["description"] = (desc or "").strip() or None

        if "category" in datos:
            category = (datos["category"] or "").strip()
            if not category:
                return _respuesta_error("La categoría no puede quedar vacía.", 400)
            if category not in CATEGORIAS_VALIDAS:
                return _respuesta_error(
                    f"Categoría inválida. Debe ser una de: {', '.join(sorted(CATEGORIAS_VALIDAS))}.",
                    400,
                )
            campos_actualizar["category"] = category

        if not campos_actualizar:
            return _respuesta_error(
                "No se enviaron campos válidos para actualizar.", 400
            )

        client = get_client()

        try:
            res = (
                client.table("library_documents")
                .update(campos_actualizar)
                .eq("id", doc_id)
                .execute()
            )
        except Exception as e:
            return _manejar_excepcion(e, "actualizar_library.update")

        if not res.data:
            return _respuesta_error("Documento no encontrado.", 404)

        return jsonify(_fila_library_a_dict(res.data[0]))
