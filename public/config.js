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
    // Ícono de Lucide que se usa en el header y el login. Podés cambiarlo
    // por cualquiera de https://lucide.dev/icons/ (por ejemplo: "leaf",
    // "sprout", "flower-2", "trees", "cannabis").
    icono: "leaf",
  },

  // -------------------------------------------------------------------
  // URLS DEL SISTEMA
  // -------------------------------------------------------------------
  urls: {
    // URL del backend Flask (Render). Si desplegás tu propio backend,
    // cambiá este valor por tu URL.
    apiBase: "https://yb314-genetica-api.onrender.com",
  },

  // -------------------------------------------------------------------
  // CREDENCIALES DE FIREBASE AUTH (SOLO LOGIN)
  // -------------------------------------------------------------------
  // Estas credenciales son PÚBLICAS (así funciona Firebase). No hay
  // problema en que estén acá. La seguridad real la dan:
  //   - Las reglas de Firestore (para los roles de usuario).
  //   - La service_role key de Supabase (que sí es privada y vive en
  //     el backend).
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
    // Uruguay (IRCCA - Decreto 120/014): 480 g por socio por año.
    // Para otros países, ajustar según normativa local.
    cupoAnualGramos: 480,

    // Ritmo mensual de referencia (no es un tope legal, es una guía
    // operativa para que el cupo anual no se agote antes de tiempo).
    ritmoMensualReferencia: 40,

    // Umbral a partir del cual se muestra la alerta de "stock bajo".
    stockBajoUmbral: 200,

    // Gramos máximos por retiro individual (validación del formulario).
    gramosMaxPorRetiro: 40,
  },

  // -------------------------------------------------------------------
  // OPCIONES DE DOMINIO (valores que aparecen en los <select>)
  // -------------------------------------------------------------------

  // Estados posibles de un socio.
  estadosSocio: [
    "Miembro Activo",
    "Pendiente de Aprobación",
    "Inactivo",
  ],

  // Especies que se pueden asociar a un retiro.
  especies: [
    "Indica",
    "Sativa",
    "Híbrida",
  ],

  // Fases de un lote de cultivo.
  fasesCultivo: [
    "Germinación / Plantín",
    "Vegetativo",
    "Floración",
    "Secado / Curado",
  ],

  // Dominancia que se asigna a las genéticas.
  dominancias: [
    "Sativa Dominante",
    "Indica Dominante",
    "Híbrido 50/50",
  ],
};

export default CONFIG;
