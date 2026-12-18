/**
 * =====================================================================
 * CONFIGURACIÓN DEL CLUB
 * =====================================================================
 *
 * Este archivo concentra TODOS los valores que cambian entre clubes.
 * Otro club que quiera usar este panel, solo necesita:
 *
 *   1. Hacer fork del repositorio.
 *   2. Editar este archivo con sus propios valores.
 *   3. Configurar sus propias credenciales (Supabase, Firebase) en
 *      las variables de entorno de Render y en `firebase` acá abajo.
 *   4. Deployar. Listo.
 *
 * NO hace falta tocar index.html ni el backend para personalizar.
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
    // URL del backend Flask (Render).
    apiBase: "https://yb314-genetica-api.onrender.com",
  },

  // -------------------------------------------------------------------
  // CREDENCIALES DE FIREBASE AUTH (SOLO LOGIN)
  // -------------------------------------------------------------------
  firebase: {
    apiKey: "AIzaSyCpb7A0mmgryehb1ln19-hN4BXAxUehgLY",
    authDomain: "yuyo-brother-314.firebaseapp.com",
    projectId: "yuyo-brother-314",
    storageBucket: "yuyo-brother-314.firebasestorage.app",
    messagingSenderId: "821095677035",
    appId: "1:821095677035:web:44201bd47f10e75024052e"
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
  // OPCIONES DE DOMINIO (valores que aparecen en los <select>)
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
