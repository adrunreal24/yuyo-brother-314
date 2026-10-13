# Yuyo Brother 314 — Panel de Control Interno

Sistema interno del Club Cannábico Yuyo Brother 314 para el control de socios, retiros, cultivo y biblioteca de genéticas.

**Alcance legal (IRCCA — Decreto 120/014):** máximo 45 socios, 480 g por socio por año. Ritmo de referencia: 40 g por socio por mes.

---

## URLs del sistema

| Componente | URL |
|---|---|
| Panel web (frontend) | https://registroyb314.pages.dev/ |
| API (backend) | https://yb314-genetica-api.onrender.com |
| Repositorio GitHub | https://github.com/adrunreal24/yuyo-brother-314 |
| Base de datos | Supabase (proyecto privado) |

---

## Arquitectura

GitHub (adrunreal24/yuyo-brother-314)
- public/index.html      → frontend estático
- backend/               → API Flask
- .github/workflows/     → keep-alive de Supabase
- wrangler.toml          → (obsoleto, se puede borrar)

Con cada push a la rama main:
- Cloudflare Pages despliega el frontend automáticamente en https://registroyb314.pages.dev/
- Render despliega el backend automáticamente en https://yb314-genetica-api.onrender.com

El frontend hace fetch HTTPS al backend. El backend usa la service_role key de Supabase. El login se hace con Firebase Auth. Los datos viven en Supabase (PostgreSQL con 5 tablas + RLS, plan Free).

### Componentes

- Frontend: HTML + JS en un solo archivo (public/index.html). Usa Tailwind (CDN), Chart.js (CDN) y Lucide (CDN). Sin build, sin npm.
- Backend: Flask (Python) con 20 endpoints CRUD + 1 endpoint de scraping (CannaConnection / SeedFinder).
- Base de datos: PostgreSQL en Supabase. RLS activo. Rol anon bloqueado por completo. El backend usa service_role key.
- Autenticación: Firebase Auth (solo login). Los roles viven en Firestore, colección roles/{uid}. Los datos viven solo en Supabase.

---

## Estructura del repositorio

yuyo-brother-314/
├── .github/
│   └── workflows/
│       └── keep-supabase-alive.yml   # ping cada 3 días a Supabase
├── backend/
│   ├── app.py                        # Flask app + endpoint scraping
│   ├── endpoints.py                  # 20 endpoints CRUD Supabase
│   ├── supabase_client.py            # conexión a Supabase
│   ├── scraper_cannaconnection.py    # scraper CannaConnection
│   ├── scraper_seedfinder.py         # scraper SeedFinder
│   └── requirements.txt
├── public/
│   └── index.html                    # panel completo (HTML+JS inline)
├── .gitignore
├── README.md
├── firebase.json                     # (obsoleto, se puede borrar)
└── wrangler.toml                     # (obsoleto, se puede borrar)

---

## Deploy

Todo es automático. Con hacer git push a main:

1. Cloudflare Pages detecta el cambio en public/ y redeploya en ~20 segundos.
2. Render detecta el cambio en backend/ y redeploya en ~2 minutos.

No hay que tocar ningún dashboard. Solo commitear a GitHub.

---

## Variables de entorno (Render)

Estas variables están configuradas en el dashboard de Render del servicio yb314-genetica-api, en Settings → Environment:

| Variable | Para qué sirve |
|---|---|
| SUPABASE_URL | URL del proyecto Supabase |
| SUPABASE_SERVICE_ROLE_KEY | Clave de servicio (bypassa RLS) |
| IMPORT_TOKEN | Token del endpoint /api/importar-respaldo |

Nunca subir estas variables al repositorio.

---

## Endpoints de la API

### CRUD (5 tablas × 4 verbos)

| Tabla | Endpoints |
|---|---|
| members | GET/POST /api/members, PATCH/DELETE /api/members/<uuid> |
| deliveries | GET/POST /api/deliveries, PATCH/DELETE /api/deliveries/<id> |
| plant_lots | GET/POST /api/plant_lots, PATCH/DELETE /api/plant_lots/<id> |
| harvests | GET/POST /api/harvests, PATCH/DELETE /api/harvests/<id> |
| genetics | GET/POST /api/genetics, PATCH/DELETE /api/genetics/<id> |

### Especiales

| Endpoint | Método | Para qué sirve |
|---|---|---|
| /api/extraer-genetica | POST | Busca una genética en CannaConnection + SeedFinder |
| /api/importar-respaldo | POST | Importa un respaldo JSON completo (borra todo antes) |
| /api/salud | GET | Health check (usado por UptimeRobot) |

---

## Cómo hacer un respaldo

1. Abrir el panel: https://registroyb314.pages.dev/
2. Loguearse como admin.
3. Clic en el botón Respaldar (arriba a la derecha).
4. Se descarga un archivo Respaldo_YuyoBrother314_<fecha>.json.

Guardarlo en un lugar seguro (Google Drive, pendrive, etc.). Ese archivo es la única copia de seguridad completa de los datos.

Recomendación: hacer un respaldo una vez al mes.

---

## Cómo restaurar un respaldo

Solo si algo se rompió o querés reimportar todo. Cuidado: borra todos los datos actuales de Supabase antes de importar.

Abrir la consola del navegador (F12) en cualquier página y ejecutar:

const IMPORT_TOKEN = "TU_TOKEN_AQUI"; // el de Render (env IMPORT_TOKEN)
const respaldo = { /* pegar acá el contenido del JSON */ };

fetch("https://yb314-genetica-api.onrender.com/api/importar-respaldo", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer " + IMPORT_TOKEN
  },
  body: JSON.stringify(respaldo)
})
  .then(r => r.json())
  .then(d => console.log("Resultado:", d));

No ejecutar esto sin motivo. Solo si es necesario restaurar.

---

## Keep-alive (evitar pausas de servicios gratuitos)

| Servicio | Herramienta | Frecuencia | Qué evita |
|---|---|---|---|
| Supabase Free | GitHub Actions | Cada 3 días | Que el proyecto se pause por inactividad |
| Render Free | UptimeRobot | Cada 14 minutos | Que el servicio duerma (cold start) |

Ambos ya están configurados y corriendo. No hay que tocar nada.

---

## Seguridad

- El repo es privado. Los datos del club viven en Supabase, no en GitHub.
- La service_role key de Supabase solo se usa en el backend (Render). Nunca en el frontend. Está en variable de entorno.
- RLS activo en Supabase. El rol anon no puede leer ni escribir nada.
- Firebase Auth se usa solo para login. Los datos no van a Firebase.
- Firestore ya no se usa. Es un archivo histórico sin acceso.

---

## Cosas que NO hay que hacer

1. No subir las variables de entorno al repo. Ni SUPABASE_URL, ni SUPABASE_SERVICE_ROLE_KEY, ni IMPORT_TOKEN.
2. No correr /api/importar-respaldo sin respaldo fresco. Ese endpoint borra todo lo que hay en Supabase antes de importar.
3. No editar public/index.html sin probar en local primero. Es un archivo grande (más de 2000 líneas) y un error de sintaxis rompe todo.
4. No compartir el token del endpoint de importación. Es la llave de la base de datos.

---

## Historial de la migración (referencia)

El proyecto pasó por las siguientes fases. Sirve como documentación histórica por si algo raro aparece.

- Fase 1: corrección de bugs del panel original (socios por id, cupo anual sin timezone, try/except, normalización de dominancia, validación estricta del scraper).
- Fase 2: creación de Supabase con 5 tablas y RLS activo.
- Fase 3: construcción de 20 endpoints CRUD en el backend Flask.
- Fase 4: keep-alive de Supabase (GitHub Actions) y Render (UptimeRobot).
- Fase 5.0: importación inicial de datos de Firestore a Supabase.
- Fase 5.1: migración de lecturas del frontend a Supabase.
- Fase 5.2: migración de escrituras de socios.
- Fase 5.3: migración de todas las escrituras + Cloudflare Pages.
- Fase 5.4: verificación de integridad y cierre.

Firestore quedó inactivo sin acceso como archivo histórico.
Supabase es la única fuente de verdad desde octubre 2026.

---

## Funcionalidades destacadas

### Registro de retiros múltiples

El panel permite registrar **varios retiros del mismo día en una sola operación**:

1. Ir a **Historial Retiros** → **Registrar Retiros del Día**.
2. Completar la tabla con un socio por fila (socio, especie, gramos).
3. El sistema valida en tiempo real:
   - **Verde:** fila correcta.
   - **Amarillo:** advertencia (socio duplicado o ya tiene retiro ese día).
   - **Rojo:** error (falta socio, gramos inválidos, supera el cupo anual).
4. Guardar. Todos los retiros válidos se guardan de una sola vez.

**Detalles técnicos:**
- Máximo 50 filas por carga.
- Endpoint: `POST /api/deliveries/bulk`.
- Si una fila falla, las demás se guardan igual. El backend devuelve un
  reporte con las filas que fallaron y por qué.
- Los gramos por retiro están limitados a `CONFIG.limites.gramosMaxPorRetiro`
  (por defecto: 40 g).
