# Guía de Instalación — Panel de Club Cannábico

Esta guía explica cómo instalar el panel desde cero, para uso de otro
club que quiera su propia copia independiente. Todo el sistema es
gratuito.

Tiempo estimado: **1-2 horas** la primera vez.

---

## Índice

1. [Requisitos previos](#1-requisitos-previos)
2. [Fork del repositorio](#2-fork-del-repositorio)
3. [Configurar Supabase](#3-configurar-supabase)
4. [Configurar Firebase Auth](#4-configurar-firebase-auth)
5. [Configurar Render (backend)](#5-configurar-render-backend)
6. [Configurar Cloudflare Pages (frontend)](#6-configurar-cloudflare-pages-frontend)
7. [Configurar keep-alive](#7-configurar-keep-alive)
8. [Primer login y carga inicial](#8-primer-login-y-carga-inicial)
9. [Mantenimiento](#9-mantenimiento)

---

## 1. Requisitos previos

Crear cuentas gratuitas (todas sin costo) en:

| Servicio | Para qué | URL |
|---|---|---|
| GitHub | Alojar el código | https://github.com/signup |
| Supabase | Base de datos | https://supabase.com |
| Firebase | Login de usuarios | https://firebase.google.com |
| Render | Backend (API) | https://render.com |
| Cloudflare | Frontend (panel) | https://dash.cloudflare.com/sign-up |
| UptimeRobot | Mantener servicios despiertos | https://uptimerobot.com |

**No hace falta tarjeta de crédito en ninguno.** Todo funciona en
los planes gratuitos.

---

## 2. Fork del repositorio

1. Andá a `https://github.com/adrunreal24/yuyo-brother-314`
2. Arriba a la derecha, clic en **Fork** → **Create fork**.
3. Ahora tenés tu propia copia en `https://github.com/TU_USUARIO/yuyo-brother-314`.
4. Cloná el fork a tu computadora o editalo directo desde GitHub.
5. **Importante:** hacé que tu fork sea **privado** (Settings → General → Danger Zone → Change visibility).

---

## 3. Configurar Supabase

### 3.1 Crear el proyecto

1. Andá a [supabase.com](https://supabase.com) → **Start your project**.
2. Registrate con GitHub.
3. **New project**:
   - Name: `<nombre-de-tu-club>`
   - Database Password: generar una segura y **guardarla**.
   - Region: **South America (São Paulo)** si estás en Uruguay.
   - Pricing Plan: **Free**.
4. Esperar 1-2 minutos.

### 3.2 Crear las tablas

1. Menú lateral → **SQL Editor** → **New query**.
2. Copiar TODO el contenido de `database/schema.sql` del repositorio.
3. Pegar y clic en **Run**.
4. Verificar: `Success. No rows returned`.

### 3.3 (Opcional) Cargar datos de ejemplo

1. **SQL Editor** → **New query**.
2. Copiar `database/seed.sql`.
3. Pegar y **Run**.
4. Verificar: 3 socios, 1 retiro, 1 lote, 1 genética.

### 3.4 Guardar credenciales

1. Menú lateral → **Settings** (⚙️) → **API**.
2. Copiar y guardar en un lugar seguro:
   - **Project URL** → `https://xxxx.supabase.co`
   - **anon public key** → `eyJ...`
   - **service_role key** → `eyJ...` (¡Esta es la importante!)

---

## 4. Configurar Firebase Auth

### 4.1 Crear el proyecto

1. Andá a [console.firebase.google.com](https://console.firebase.google.com).
2. **Agregar proyecto** → nombre → deshabilitar Google Analytics → **Crear proyecto**.

### 4.2 Habilitar autenticación por email

1. Menú lateral → **Authentication** → **Comenzar**.
2. Pestaña **Sign-in method** → habilitar **Correo electrónico/contraseña**.
3. Pestaña **Users** → **Add user** → crear el primer usuario admin (tu email + contraseña).

### 4.3 Registrar la app web

1. Menú lateral → **Project settings** (⚙️) → **General**.
2. Sección **Tus apps** → clic en el ícono `</>` (web).
3. Registrarla con un nombre cualquiera.
4. Copiar la configuración de Firebase (`apiKey`, `authDomain`, etc.).

### 4.4 Dar rol de admin al primer usuario

1. En **Authentication → Users**, copiar el **UID** del usuario que creaste.
2. Menú lateral → **Firestore Database** → **Crear base de datos** (modo producción).
3. **Iniciar colección** → Collection ID: `roles`.
4. **Document ID**: pegar el UID del usuario.
5. Agregar un campo: `role` (string) = `admin`.
6. **Guardar**.

---

## 5. Configurar Render (backend)

### 5.1 Crear el servicio

1. Andá a [dashboard.render.com](https://dashboard.render.com) → **New +** → **Web Service**.
2. Conectar GitHub y elegir tu fork del repositorio.
3. Configurar:
   - **Name:** `<tu-club>-api`
   - **Region:** Ohio (o la más cercana)
   - **Branch:** `main`
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
   - **Instance Type:** Free

### 5.2 Configurar variables de entorno

En **Environment** → **Add Environment Variable`, agregar:

| Key | Value |
|---|---|
| `SUPABASE_URL` | (la de tu proyecto Supabase) |
| `SUPABASE_SERVICE_ROLE_KEY` | (la clave secreta de Supabase) |
| `FIREBASE_API_KEY` | (la Firebase API Key) |
| `IMPORT_TOKEN` | (opcional: generar uno con `python -c "import secrets; print(secrets.token_urlsafe(32))"`) |

Ver `.env.example` para referencia.

### 5.3 Deployar

Clic en **Create Web Service**. Esperar 2-3 minutos a que termine.

Verificar: `https://tu-servicio.onrender.com/api/salud` → `{"status":"ok"}`.

### 5.4 Restringir CORS

En `backend/app.py`, buscar la línea `CORS(app, origins=[...])` y agregar la URL de tu futuro frontend (la de Cloudflare Pages, que vas a configurar en el paso 6).

Commit y esperar el redeploy.

---

## 6. Configurar Cloudflare Pages (frontend)

### 6.1 Editar `config.js`

En tu fork, editar `public/config.js`:

- `club.nombre`: el nombre de tu club
- `club.subtitulo`: tu subtítulo
- `urls.apiBase`: la URL del backend de Render (paso 5.3)
- `firebase`: la config de Firebase (paso 4.3)
- `limites`: los límites legales de tu país
- `estadosSocio`, `especies`, `fasesCultivo`, `dominancias`: tus opciones

Commit: `Personalizar config para mi club`.

### 6.2 Crear el proyecto Pages

1. Cloudflare Dashboard → **Workers & Pages** → **Create application**.
2. Pestaña **Pages** → **Connect to Git**.
3. Autorizar GitHub → elegir tu fork.
4. Configurar:
   - **Project name:** `<tu-club>`
   - **Production branch:** `main`
   - **Build command:** (vacío)
   - **Build output directory:** `public`

### 6.3 Deployar

Clic en **Save and Deploy**. Esperar ~30 segundos.

Cloudflare te da una URL tipo `https://<tu-club>.pages.dev`. **Esa es tu panel.**

### 6.4 Actualizar CORS en el backend

Volver a Render → `backend/app.py` → agregar esa URL a la lista de CORS permitidos. Commit y esperar redeploy.

---

## 7. Configurar keep-alive

### 7.1 UptimeRobot para Render

1. Andá a [uptimerobot.com](https://uptimerobot.com) → registrarse.
2. **+ Add New Monitor**:
   - Monitor Type: **HTTP(s)**
   - Friendly Name: `<tu-club> - Render API`
   - URL: `https://tu-servicio.onrender.com/api/salud`
   - Monitoring Interval: **14 minutes**
   - Alert Contacts: tu email
3. **Create Monitor**.

### 7.2 GitHub Actions para Supabase

1. En tu repo de GitHub → **Settings** → **Secrets and variables** → **Actions**.
2. **New repository secret**:
   - Name: `SUPABASE_URL`
   - Secret: tu URL de Supabase
3. Otro secret:
   - Name: `SUPABASE_SERVICE_ROLE_KEY`
   - Secret: tu clave service_role
4. El archivo `.github/workflows/keep-supabase-alive.yml` ya está en el repo. Se va a ejecutar solo cada 3 días.
5. Para probarlo: pestaña **Actions** → **Keep Supabase Alive** → **Run workflow**.

---

## 8. Primer login y carga inicial

1. Andá a tu panel: `https://<tu-club>.pages.dev`.
2. Logueate con el email/contraseña que creaste en Firebase.
3. Verificás que el panel carga.
4. Cargá tus socios, retiros, lotes, etc. desde el panel.

**Recomendación:** antes de cargar datos reales, borrar los datos de ejemplo (si ejecutaste el `seed.sql`).

---

## 9. Mantenimiento

### 9.1 Respaldo mensual

1. Panel → botón **Respaldar** → se descarga un `.json`.
2. Guardarlo en Google Drive o similar.
3. **Frecuencia:** una vez al mes, o antes de cambios grandes.

### 9.2 Restaurar un respaldo

Solo si algo se rompió. Usar el endpoint `/api/importar-respaldo` (ver `README.md`).

### 9.3 Rotar el IMPORT_TOKEN

Si alguna vez se filtra:

1. Generar uno nuevo: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
2. Actualizarlo en Render → Environment.
3. Redeploy.

### 9.4 Actualizar el código

Si el proyecto original recibe mejoras:

1. En GitHub, hacer `git pull` del repo original.
2. O manualmente: copiar los archivos que cambiaron.

---

## Problemas comunes

### "Failed to fetch" en el panel

- Verificar que el backend en Render esté Live.
- Verificar que la URL del backend en `config.js` sea correcta.
- Verificar que el dominio del panel esté en la lista de CORS del backend.

### "Falta autenticación" al hacer fetch

- El login con Firebase no se completó bien. Cerrar sesión y volver a entrar.

### El panel carga pero los datos no aparecen

- Verificar que las variables `SUPABASE_URL` y `SUPABASE_SERVICE_ROLE_KEY` estén bien configuradas en Render.
- Verificar en el dashboard de Supabase que las tablas tengan datos.

### El backend se duerme

- UptimeRobot debería mantenerlo despierto con el ping cada 14 minutos.
- Verificar en UptimeRobot que el monitor esté en verde.

---

## Soporte

Este proyecto fue creado para el Club Cannábico Yuyo Brother 314.
Si lo replicás para tu club, ¡bienvenido al movimiento!
