/**
 * =====================================================================
 * CONFIGURACIÓN DEL CLUB — Yuyo Brother 314
 * =====================================================================
 * Auth: Supabase Auth (email + contraseña). Sin Firebase.
 *
 * ⚠️ ANTES DE DEPLOYAR:
 *   1. Reemplazá `supabase.url` por la URL de tu proyecto.
 *   2. Reemplazá `supabase.anonKey` por la anon public key.
 *
 *   Ambos valores están en:
 *   Supabase Dashboard → Project Settings → API
 *
 *   - "Project URL"        → va en `supabase.url`
 *   - "anon public" key    → va en `supabase.anonKey`
 *     (formato antiguo: eyJhbGciOi...  |  formato nuevo: sb_publishable_...)
 *
 *   Si usás la nueva key `sb_publishable_...`, asegurate de que en
 *   `index.html` el import de supabase-js sea la versión 2 más reciente:
 *       import { createClient } from 'https://esm.sh/@supabase/supabase-js@2';
 * =====================================================================
 */

const CONFIG = {

  // -------------------------------------------------------------------
  // IDENTIDAD DEL CLUB
  // -------------------------------------------------------------------
  club: {
    nombre: "Yuyo Brother 314",
    subtitulo: "Control Interno de Entregas, Socios & Cultivo",
    icono: "leaf",
  },

  // -------------------------------------------------------------------
  // URLS DEL SISTEMA
  // -------------------------------------------------------------------
  urls: {
    // URL del backend Flask en Render (NO confundir con la URL de Supabase).
    apiBase: "https://yb314-genetica-api.onrender.com",
  },

  // -------------------------------------------------------------------
  // SUPABASE (público: url + anon key)
  // -------------------------------------------------------------------
  // La anon key es pública por diseño. La seguridad real la dan:
  //   - RLS en Postgres.
  //   - La service_role key que vive solo en el backend (Render env).
  // -------------------------------------------------------------------
  supabase: {
    // 👉 PEGÁ AQUÍ tu Project URL de Supabase.
    //    Formato: https://xxxxxxxxxxxx.supabase.co
    //    Es el MISMO valor que ya tenés en Render como SUPABASE_URL.
    url: "https://byzuzzjsowzwzkhgkozi.supabase.co/rest/v1/",

    // 👉 PEGÁ AQUÍ tu anon public key de Supabase.
    //    Formato antiguo: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
    //    Formato nuevo:   sb_publishable_...
    //    Si usás el formato nuevo, subí el import de supabase-js a @2 (ver arriba).
    anonKey: "sb_publishable_cvnwJahlF2vkec7DjksNWQ_tQVPZDr_",
  },

  // -------------------------------------------------------------------
  // LÍMITES LEGALES Y UMBRALES OPERATIVOS (IRCCA Decreto 120/014)
  // -------------------------------------------------------------------
  limites: {
    // Tope legal por socio: 480 g/año.
    cupoAnualGramos: 480,

    // Ritmo mensual de referencia operativa (no es tope legal).
    ritmoMensualReferencia: 40,

    // Umbral para alerta de "stock bajo".
    stockBajoUmbral: 200,

    // Tope por retiro individual (validación del formulario).
    gramosMaxPorRetiro: 40,
  },

  // -------------------------------------------------------------------
  // OPCIONES DE DOMINIO
  // -------------------------------------------------------------------
  estadosSocio: [
    "Miembro Activo",
    "Pendiente de Aprobación",
    "Inactivo",
  ],

  especies: [
    "Indica",
    "Sativa",
    "Híbrida",
  ],

  fasesCultivo: [
    "Germinación / Plantín",
    "Vegetativo",
    "Floración",
    "Secado / Curado",
  ],

  dominancias: [
    "Sativa Dominante",
    "Indica Dominante",
    "Híbrido 50/50",
  ],
};

export default CONFIG;
