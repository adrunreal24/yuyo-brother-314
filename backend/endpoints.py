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
    """Convierte excepciones de Supabase en respuestas HTTP legibles.
    Se usa en cada endpoint para no tener que repetir try/except."""
    texto = str(e)
    prefijo = f"[{contexto}] " if contexto else ""
    # Errores comunes de PostgREST
    if "PGRST116" in texto or "0 rows" in texto.lower():
        return _respuesta_error(prefijo + "Recurso no encontrado.", 404)
    if "duplicate" in texto.lower() or "23505" in texto:
        return _respuesta_error(prefijo + "Ya existe un registro con esos datos.", 409)
    if "violates foreign key" in texto.lower() or "23503" in texto:
        return _respuesta_error(prefijo + "Referencia inválida (el recurso relacionado no existe).", 400)
    return _respuesta_error(prefijo + f"Error interno: {texto}", 500)


# ---------------------------------------------------------------------
# MEMBERS
# ---------------------------------------------------------------------

def _fila_member_a_dict(fila):
    """Convierte la fila de Supabase (snake_case) al formato que espera
    el frontend (camelCase)."""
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
    """Convierte el formato del frontend (camelCase) al de Supabase
    (snake_case). Solo pasa los campos que existen."""
    fila = {}
    if "name" in datos: fila["name"] = datos["name"]
    if "cedula" in datos: fila["cedula"] = datos["cedula"]
    if "status" in datos: fila["status"] = datos["status"]
    if "date" in datos: fila["date"] = datos["date"]
    if "founder" in datos: fila["founder"] = datos["founder"]
    if "role" in datos: fila["role"] = datos["role"]
    return fila


# ---------------------------------------------------------------------
# DELIVERIES
# ---------------------------------------------------------------------

def _fila_delivery_a_dict(fila):
    """Convierte una fila de deliveries al formato del frontend.
    Extrae el nombre del socio del join embebido si está disponible."""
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
    """Convierte el formato del frontend al de Supabase."""
    fila = {}
    if "memberId" in datos: fila["member_id"] = datos["memberId"]
    if "date" in datos: fila["date"] = datos["date"]
    if "species" in datos: fila["species"] = datos["species"]
    if "grams" in datos: fila["grams"] = datos["grams"]
    return fila


def _leer_delivery_con_join(delivery_id):
    """Lee un retiro puntual trayendo el nombre del socio. Se usa después
    de INSERT o UPDATE para devolver la respuesta completa al frontend."""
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


# ---------------------------------------------------------------------
# Registro de endpoints
# ---------------------------------------------------------------------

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
    # DELIVERIES (retiros)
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
            # supabase-py no permite encadenar .select() al .insert().
            # Hacemos el insert y después un select por id para traer el
            # nombre del socio junto con el retiro.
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
