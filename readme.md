# Yuyo Brother 314 — Sistema de Control Interno

Panel interno del club cannabico **Yuyo Brother 314** (alcance IRCCA,
Decreto 120/014: máx. 45 socios, 480 g/socio/año, ritmo de referencia
40 g/socio/mes, máx. 40 g por retiro).

## Stack

- **Backend**: Flask 3 + Gunicorn en Render. Acceso a Supabase con
  `supabase-py` (service_role key).
- **Frontend**: HTML + JS inline, sin build, en Cloudflare Pages
  (`https://registroyb314.pages.dev/`).
- **Auth**: Firebase Auth (login con email/contraseña). Los roles
  (`admin`, `socio`) viven en Firestore, colección `roles/{uid}`.
- **DB**: Supabase PostgreSQL (6 tablas) + Supabase Storage (bucket
  `library-documents`).

## Tablas (6)

| Tabla | Descripción |
|---|---|
| `members` | Socios del club (nombre, cédula, estado, fundador, rol, fecha). |
| `deliveries` | Retiros de producto (member_id, fecha, especie, gramos). |
| `plant_lots` | Lotes de cultivo (genética, cantidad, fase, fecha siembra...). |
| `harvests` | Cosechas registradas (lot_id opcional, genética, fecha, gramos, notas). |
| `genetics` | Biblioteca de genéticas (nombre, dominancia, floración, links). |
| `library_documents` | Documentos PDF (título, categoría, path en Storage, contador descargas). |

Bucket de Storage: `library-documents`.

## Variables de entorno del backend (Render → Environment)

| Variable | Obligatoria | Uso |
|---|---|---|
| `SUPABASE_URL` | Sí | URL del proyecto Supabase. |
| `SUPABASE_SERVICE_ROLE_KEY` | Sí | Key `service_role` (bypassa RLS). **Nunca** exponer al frontend. |
| `FIREBASE_API_KEY` | Sí | API key pública de Firebase, para validar ID tokens. |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | Sí para rol | JSON completo de la service account (mismo contenido que el archivo `serviceAccountKey.json`). Se usa para leer `roles/{uid}` desde Firestore vía REST. Alternativas: `GOOGLE_APPLICATION_CREDENTIALS_JSON` (JSON inline) o `GOOGLE_APPLICATION_CREDENTIALS` (ruta al archivo). |
| `FIREBASE_PROJECT_ID` | Opcional | Si no está, se infiere del campo `project_id` de la service account. |
| `IMPORT_TOKEN` | Sí para restore | Token estático para `POST /api/importar-respaldo`. |

Si `FIREBASE_SERVICE_ACCOUNT_JSON` no está configurada, los endpoints que
requieren rol (todas las mutaciones) responderán **403** con un mensaje
explícito. Nunca se otorga `admin` por defecto.

## Autenticación y roles (RBAC)

- **Login**: el frontend usa Firebase Auth y obtiene un ID Token.
- **Cada request protegido**: el frontend envía
  `Authorization: Bearer <idToken>`.
- **Validación**: el backend llama a `identitytoolkit.accounts:lookup`
  con `FIREBASE_API_KEY` y obtiene `{uid, email, email_verified}`.
- **Roles**: se leen de Firestore `roles/{uid}` (campo `role` o `rol`)
  vía Service Account JWT + REST API de Firestore. Caché de 60 s por uid.

### Decoradores

- `@requerir_autenticacion`: exige token válido. Adjunta
  `request.usuario_autenticado = {uid, email, email_verified}` y
  `request.uid_autenticado` (retrocompatibilidad).
- `@requerir_rol("admin")`: exige token válido + `email_verified=true` +
  rol en el set indicado. Nunca otorga admin por defecto. Responde:
  - `401` sin token o token inválido.
  - `403` email no verificado, rol no resuelto, o rol insuficiente.

### Política de autorización por endpoint

| Método / endpoint | Requiere |
|---|---|
| `GET /api/salud` | **Público** (sin auth) |
| `GET /api/members`, `GET /api/deliveries`, `GET /api/plant_lots`, `GET /api/harvests`, `GET /api/genetics`, `GET /api/library` | `@requerir_autenticacion` |
| `GET /api/library/<id>` (descarga PDF) | `@requerir_autenticacion` |
| `POST /api/extraer-genetica` (scraping) | `@requerir_rol("admin")` |
| `POST /api/members`, `PATCH /api/members/<id>`, `DELETE /api/members/<id>` | `@requerir_rol("admin")` |
| `POST /api/deliveries`, `PATCH /api/deliveries/<id>`, `DELETE /api/deliveries/<id>` | `@requerir_rol("admin")` |
| `POST /api/deliveries/bulk` | `@requerir_rol("admin")` |
| `POST /api/plant_lots`, `PATCH /api/plant_lots/<id>`, `DELETE /api/plant_lots/<id>` | `@requerir_rol("admin")` |
| `POST /api/harvests`, `PATCH /api/harvests/<id>`, `DELETE /api/harvests/<id>` | `@requerir_rol("admin")` |
| `POST /api/genetics`, `PATCH /api/genetics/<id>`, `DELETE /api/genetics/<id>` | `@requerir_rol("admin")` |
| `POST /api/library`, `PATCH /api/library/<id>`, `DELETE /api/library/<id>` | `@requerir_rol("admin")` |
| `POST /api/importar-respaldo` | `IMPORT_TOKEN` (header Bearer, comparado con `hmac.compare_digest`). **No** usa Firebase Auth. |

### Nota sobre `cedula` en `GET /api/members`

`cedula` se devuelve a **todos los usuarios autenticados** (no solo a
admin). Motivo: los socios necesitan verificar mutuamente la cédula de
otros socios para control interno del club (máx. 45 personas).

Si se requiere restringir: agregar campo `role` en la respuesta de
`/api/members` y ocultar en el frontend la columna y el botón
"Mostrar cédulas" cuando `role !== 'admin'`. El backend puede añadir un
helper que devuelva `cedula: "***"` a no-admin sin cambiar la respuesta
para admin.

## Endpoints especiales

### `POST /api/deliveries/bulk`

Crea múltiples retiros en una sola request. Requiere `@requerir_rol("admin")`.

**Body**:
```json
{
  "date": "2025-01-15",
  "deliveries": [
    { "memberId": "uuid", "species": "Indica", "grams": 20 },
    { "memberId": "uuid-2", "species": "Sativa", "grams": 15 }
  ]
}
