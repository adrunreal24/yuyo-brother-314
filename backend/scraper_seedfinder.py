"""
Scraper para SeedFinder.eu (versión ES).

Estructura de SeedFinder (distinta a CannaConnection):
Las fichas viven en URLs de la forma:
    https://es.seedfinder.eu/strain-info/<Nombre_Genetica>/<Criador>/

Ejemplos reales:
    https://es.seedfinder.eu/strain-info/Amnesia_Haze/Hy-Pro_Seeds/
    https://es.seedfinder.eu/strain-info/Gorilla_Glue/GG_Strains/

El problema: el nombre solo NO alcanza para identificar una genética.
Puede haber varias "Amnesia Haze" de distintos criadores, y cada una
tiene su propia URL. Por eso, a diferencia del scraper de CannaConnection,
acá la búsqueda por nombre devuelve:

    (resultado, opciones)

Donde:
  - resultado: dict con los datos SOLO si hay una única coincidencia clara
    (o si el usuario pidió una específica por URL). None si hay cero o
    varias coincidencias.
  - opciones: lista de candidatos [{nombre, criador, url}, ...] cuando hay
    varias coincidencias. Lista vacía si hay una sola o ninguna.

De esa forma, el frontend puede ofrecerle al usuario la lista para que
elija la que corresponde, y pegar el link exacto en el campo manual.

Extracción desde URL directa:
Cuando el usuario ya eligió una URL (por ejemplo, la pegó a mano), se usa
extraer_desde_url() para traer los datos de esa ficha concreta, sin
necesidad de desambiguar.
"""

import re
import unicodedata
from urllib.parse import urljoin, quote_plus

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://es.seedfinder.eu/"
URL_BUSQUEDA = "https://es.seedfinder.eu/search/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    # SeedFinder a veces exige Accept-Language para devolver el sitio en
    # español correctamente.
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.5",
}

TIMEOUT = 10


def _normalizar(texto):
    """Devuelve el texto en minúsculas, sin acentos, para comparar nombres
    de forma tolerante ('Amnesia Haze' == 'amnesia haze' == 'Amnesia Haze')."""
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return t.lower().strip()


def _normalizar_slug(texto):
    """Similar al anterior, pero convirtiendo espacios/símbolos a guiones,
    para comparar contra los slugs de SeedFinder (que usan '_' y '-')."""
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    t = t.lower().strip()
    t = re.sub(r"[^a-z0-9]+", "-", t)
    return re.sub(r"-+", "-", t).strip("-")


def _url_ficha_valida(url):
    """Comprueba que la URL apunta a una ficha real de genética y no a una
    página de categoría, buscador o banco."""
    if not url:
        return False
    # Patrón típico de una ficha: /strain-info/<Nombre>/<Criador>/
    return "/strain-info/" in url


def _parsear_ficha(soup, url, nombre_mostrado=None):
    """Extrae los datos de una ficha de SeedFinder.

    Selectores:
    SeedFinder cambió su HTML varias veces a lo largo de los años, así que
    probamos varios selectores por cada campo, del más específico al más
    genérico, y usamos el primero que dé resultado.
    """
    # ---- Nombre ----
    nombre_final = nombre_mostrado
    if not nombre_final:
        h1 = soup.find("h1")
        if h1:
            nombre_final = h1.get_text(strip=True)
        else:
            title = soup.find("title")
            if title:
                # Los títulos son del estilo "Amnesia Haze (Hy-Pro Seeds) :: SeedFinder"
                nombre_final = title.get_text(strip=True).split("::")[0].strip()
            else:
                nombre_final = "Sin nombre"

    # ---- Tipo (Sativa / Indica / Híbrido) ----
    tipo_texto = "Híbrido 50/50"
    # Buscamos el bloque donde SeedFinder describe el tipo. Suele estar en
    # una fila de tabla con etiqueta "Tipo" o en un div con clase
    # relacionada a "genetics" o "type".
    for selector in [
        {"class_": re.compile(r"strain.*?type", re.I)},
        {"class_": re.compile(r"genetics", re.I)},
        {"class_": "straininfo"},
    ]:
        bloque = soup.find("div", attrs=selector) or soup.find("span", attrs=selector)
        if bloque:
            texto = bloque.get_text(" ", strip=True)
            # Heurística: si menciona "sativa" o "indica", clasificamos.
            bajo = texto.lower()
            tiene_sativa = "sativa" in bajo
            tiene_indica = "indica" in bajo
            if tiene_sativa and tiene_indica:
                tipo_texto = "Híbrido 50/50"
            elif tiene_sativa:
                tipo_texto = "Sativa Dominante"
            elif tiene_indica:
                tipo_texto = "Indica Dominante"
            break

    # Fallback: buscar en toda la página la palabra "Sativa"/"Indica" cerca
    # de un rótulo "tipo" o "type".
    if tipo_texto == "Híbrido 50/50":
        # Buscamos cualquier fila que contenga "Sativa" o "Indica" en las
        # primeras líneas de la ficha.
        for fila in soup.find_all(["tr", "li", "div"], limit=200):
            texto_fila = fila.get_text(" ", strip=True).lower()
            if ("tipo" in texto_fila or "type" in texto_fila) and ("sativa" in texto_fila or "indica" in texto_fila):
                if "sativa" in texto_fila and "indica" in texto_fila:
                    tipo_texto = "Híbrido 50/50"
                elif "sativa" in texto_fila:
                    tipo_texto = "Sativa Dominante"
                elif "indica" in texto_fila:
                    tipo_texto = "Indica Dominante"
                break

    # ---- Floración ----
    floracion_texto = "Información no disponible"
    for fila in soup.find_all(["tr", "li", "div"], limit=300):
        texto_fila = fila.get_text(" ", strip=True)
        bajo = texto_fila.lower()
        if "floraci" in bajo or "flowering" in bajo:
            # Extraemos números y "días/semanas" de esa fila
            match = re.search(r"(\d+\s*[-–a]?\s*\d*)\s*(d[ií]as?|semanas?)", texto_fila, re.I)
            if match:
                floracion_texto = match.group(0).strip()
                break

    # ---- Descripción ----
    desc_texto = "Sin descripción disponible."
    # Buscamos un bloque grande de texto descriptivo. SeedFinder suele usar
    # divs con clase "strain-description", "description", o <p> dentro de
    # la sección principal.
    for selector in [
        {"class_": re.compile(r"strain.*?descrip", re.I)},
        {"class_": re.compile(r"descrip", re.I)},
        {"id": re.compile(r"descrip", re.I)},
    ]:
        bloque = soup.find("div", attrs=selector) or soup.find("section", attrs=selector)
        if bloque:
            texto = bloque.get_text(" ", strip=True)
            if len(texto) > 100:
                desc_texto = texto[:2000]
                break

    # Fallback: meta description
    if desc_texto == "Sin descripción disponible.":
        meta = soup.find("meta", {"name": "description"})
        if meta and meta.get("content"):
            contenido = meta["content"].strip()
            if len(contenido) > 50:
                desc_texto = contenido

    return {
        "nombre": nombre_final,
        "tipo": tipo_texto,
        "floracion": floracion_texto,
        "descripcion": desc_texto,
        "link": url,
    }


def _parsear_resultado_busqueda(soup):
    """Extrae la lista de candidatos de la página de resultados de búsqueda
    de SeedFinder. Devuelve una lista de dicts {nombre, criador, url}."""
    candidatos = []
    vistos = set()

    # SeedFinder devuelve los resultados como enlaces a /strain-info/...
    # con el nombre visible de la genética y a veces el criador al lado.
    for enlace in soup.find_all("a", href=True):
        href = enlace["href"]
        if "/strain-info/" not in href:
            continue
        url = urljoin(BASE_URL, href)

        # El nombre visible suele ser el texto del enlace o de un hijo
        texto = enlace.get_text(" ", strip=True)
        if not texto:
            continue

        # El criador a veces está en el mismo enlace (separado por guión o
        # paréntesis), a veces en un elemento hermano. Probamos varias
        # heurísticas.
        criador = ""
        # Formato "Amnesia Haze - Hy-Pro Seeds"
        if " - " in texto:
            partes = texto.split(" - ", 1)
            nombre_mostrado = partes[0].strip()
            criador = partes[1].strip()
        elif "(" in texto and ")" in texto:
            nombre_mostrado = texto.split("(", 1)[0].strip()
            criador = texto[texto.find("(") + 1 : texto.find(")")].strip()
        else:
            nombre_mostrado = texto

        # Si no encontramos criador en el texto, lo sacamos de la URL:
        # /strain-info/<Nombre>/<Criador>/
        if not criador:
            partes_url = url.rstrip("/").split("/strain-info/")
            if len(partes_url) == 2:
                resto = partes_url[1].split("/")
                if len(resto) >= 2:
                    criador = resto[1].replace("_", " ").strip()

        clave = url
        if clave in vistos:
            continue
        vistos.add(clave)

        candidatos.append({
            "nombre": nombre_mostrado,
            "criador": criador,
            "url": url,
        })

    return candidatos


def _es_candidato_valido(candidato, nombre_buscado):
    """Comprueba que un candidato de la lista realmente se parece al nombre
    buscado. Evita que la búsqueda devuelva cualquier cosa que contenga la
    palabra."""
    nombre_candidato = _normalizar(candidato.get("nombre", ""))
    nombre_buscado_norm = _normalizar(nombre_buscado)
    if not nombre_candidato or not nombre_buscado_norm:
        return False
    if nombre_candidato == nombre_buscado_norm:
        return True
    # Coincidencia más laxa: el buscado contenido en el candidato o viceversa,
    # pero como palabra completa (para evitar "haze" matcheando "amazing")
    palabras_buscadas = set(nombre_buscado_norm.split())
    palabras_candidato = set(nombre_candidato.split())
    if palabras_buscadas.issubset(palabras_candidato) or palabras_candidato.issubset(palabras_buscadas):
        return True
    return False


def buscar_en_seedfinder(nombre_genetica):
    """Busca una genética por nombre en SeedFinder.

    Devuelve una tupla (resultado, opciones):
      - Si hay exactamente UNA coincidencia válida: (datos_dict, [])
      - Si hay VARIAS coincidencias: (None, [lista_de_candidatos])
      - Si no hay ninguna: (None, [])
      - Si la búsqueda falla por red: (None, [])
    """
    nombre = (nombre_genetica or "").strip()
    if not nombre:
        return None, []

    # SeedFinder acepta búsqueda por query string. Probamos con el nombre
    # tal cual lo escribió el usuario.
    url_busqueda = f"{URL_BUSQUEDA}?search={quote_plus(nombre)}"

    try:
        res = requests.get(url_busqueda, headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException:
        return None, []

    if res.status_code != 200:
        return None, []

    soup = BeautifulSoup(res.content, "html.parser")
    candidatos = _parsear_resultado_busqueda(soup)

    # Filtramos por parecido al nombre buscado
    candidatos = [c for c in candidatos if _es_candidato_valido(c, nombre)]

    if not candidatos:
        return None, []

    if len(candidatos) == 1:
        # Una sola coincidencia: traemos los datos completos de esa ficha.
        candidato = candidatos[0]
        try:
            res_ficha = requests.get(candidato["url"], headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException:
            return None, []
        if res_ficha.status_code != 200:
            return None, []
        soup_ficha = BeautifulSoup(res_ficha.content, "html.parser")
        datos = _parsear_ficha(soup_ficha, candidato["url"], candidato["nombre"])
        return datos, []

    # Varias coincidencias: devolvemos la lista para que el usuario elija.
    # El resultado queda en None hasta que elija una.
    return None, candidatos


def extraer_desde_url(url, nombre_mostrado=None):
    """Extrae los datos de una ficha concreta de SeedFinder a partir de su
    URL. Se usa cuando el usuario ya pegó el link exacto (por ejemplo,
    después de elegir entre varias opciones de la búsqueda)."""
    if not url or not _url_ficha_valida(url):
        return None

    try:
        res = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException:
        return None

    if res.status_code != 200:
        return None

    soup = BeautifulSoup(res.content, "html.parser")

    # Nos aseguramos de que la página sea una ficha real
    h1 = soup.find("h1")
    if not h1:
        return None

    return _parsear_ficha(soup, url, nombre_mostrado)


if __name__ == "__main__":
    # Pruebas manuales
    pruebas = ["Amnesia Haze", "Gorilla Glue", "Northern Lights", "Genética Que No Existe 123"]
    for nombre in pruebas:
        resultado, opciones = buscar_en_seedfinder(nombre)
        print(f"\n=== {nombre} ===")
        if resultado:
            print("  Única coincidencia:", resultado["nombre"])
            print("  Link:", resultado["link"])
        elif opciones:
            print(f"  {len(opciones)} coincidencias:")
            for op in opciones[:5]:
                print(f"    - {op['nombre']} ({op['criador']}) -> {op['url']}")
        else:
            print("  Sin resultados")
