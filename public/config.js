/**
 * =====================================================================
 * CONFIGURACIÓN DEL CLUB
 * =====================================================================
 * Auth: Supabase Auth (email + contraseña). Sin Firebase.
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
    url: "https://xxxxxxxxxxxx.supabase.co",
    anonKey: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9....PEGA_TU_ANON_KEY",
  },

  // -------------------------------------------------------------------
  // LÍMITES LEGALES Y UMBRALES OPERATIVOS
  // -------------------------------------------------------------------
  limites: {
    cupoAnualGramos: 480,
    ritmoMensualReferencia: 40,
    stockBajoUmbral: 200,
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
