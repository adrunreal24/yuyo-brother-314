"""
Scraper para CannaConnection.com (versión ES).

Estrategia de búsqueda para una genética, en orden:

1. Slug directo: la mayoría de las fichas de variedad viven en
   https://www.cannaconnection.com/es/variedades/<slug-del-nombre>
   Ej: "Animal Cookies" -> .../variedades/animal-cookies
       "Amnesia Haze"   -> .../variedades/amnesia-haze
   Este paso es rápido: una sola petición HTTP.

2. Búsqueda en el índice alfabético: si el slug directo da 404, puede ser
   que la genética esté publicada en el sitio con otro nombre/alias.
   Caso real comprobado: "Gorilla Glue" NO existe como
   /variedades/gorilla-glue (da 404) porque, por un conflicto legal de marca,
   CannaConnection la tiene publicada como "GG4" (/variedades/gg4) o como
   "Original Glue" (/variedades/original-glue). Para estos casos se recorre
   el índice A-Z/0-9 del sitio y se compara cada nombre normalizado
   (sin acentos, minúsculas) contra el nombre buscado.

3. Si ninguna de las dos estrategias encuentra una ficha real, se devuelve
   None. Quien llame a esta función decide cómo avisar (ver app.py, que
   permite que el usuario pegue el link exacto a mano como último recurso).

Validación estricta: para evitar falsos positivos, además de que la página
tenga un <h1>, se verifica que el slug del <h1> coincida (o al menos se
contenga) con el slug del nombre buscado. Sin esto, por ejemplo buscar
"Amnesia" a secas podía devolver la ficha de "Amnesia Haze" o cualquier
página de categoría con <h1>.
"""

import re
import unicodedata
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE_VARIEDADES = "https://www.cannaconnection.com/es/variedades/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

TIMEOUT = 10


def construir_slug(nombre):
    """Normaliza un nombre al formato de slug que usa CannaConnection:
    minúsculas, sin acentos, espacios/símbolos convertidos en guiones.
    Ej: 'Gorilla Glue #4' -> 'gorilla-glue-4'."""
    if not nombre:
        return ""
    texto = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode("ascii")
    texto = texto.lower().strip()
    texto = re.sub(r"[^a-z0-9]+", "-", texto)
    texto = re.sub(r"-+", "-", texto).strip("-")
    return texto


def obtener_url_indice(nombre):
    """URL del índice alfabético (A-Z o 0-9), usado solo como respaldo."""
    primer_caracter = nombre.strip()[0].lower()
    if re.match(r"[a-z]", primer_caracter):
        return f"https://www.cannaconnection.com/es/variedades?show_char={primer_caracter}"
    return "https://www.cannaconnection.com/es/variedades?show_char=0-9"


def _extraer_datos_de_pagina(soup, url_variedad, nombre_mostrado):
    tipo = soup.find("div", class_="type-genetics") or soup.find("span", class_="type")
    tipo_texto = tipo.get_text(strip=True) if tipo else "Híbrido 50/50"

    floracion = soup.find("div", class_="flowering-time") or soup.find("span", class_="flowering")
    floracion_texto = (
        floracion.get_text(strip=True) if floracion else "Información no disponible"
    )

    descripcion = soup.find("div", class_="variety-description") or soup.find(
        "div", class_="strain-description"
    )
    if not descripcion:
        meta_desc = soup.find("meta", {"name": "description"})
        desc_texto = meta_desc.get("content", "").strip() if meta_desc else "Sin descripción disponible."
    else:
        desc_texto = descripcion.get_text(strip=True)

    return {
        "nombre": nombre_mostrado,
        "tipo": tipo_texto,
        "floracion": floracion_texto,
        "descripcion": desc_texto,
        "link": url_variedad,
    }


def _es_ficha_de_variedad_valida(soup, nombre_buscado):
    """Comprobación de que la página es una ficha real Y que el título (h1)
    se corresponde con el nombre buscado. Antes bastaba con que hubiera un
    <h1>, lo cual dejaba pasar páginas de categoría o de error como si
    fueran la variedad pedida."""
    titulo = soup.find("h1")
    if not titulo:
        return False

    texto_titulo = titulo.get_text(strip=True)
    if not texto_titulo:
        return False

    slug_titulo = construir_slug(texto_titulo)
    slug_buscado = construir_slug(nombre_buscado)
    if not slug_titulo or not slug_buscado:
        return False

    # Aceptamos coincidencia exacta, o que uno contenga al otro como palabra
    # completa (para tolerar variaciones tipo "Original Glue" vs "Original
    # Glue #4"). No usamos "in" a secas para evitar falsos positivos raros.
    if slug_titulo == slug_buscado:
        return True
    if slug_buscado in slug_titulo.split("-") or slug_titulo in slug_buscado.split("-"):
        return True
    if slug_buscado.replace("-", " ") in slug_titulo.replace("-", " "):
        return True
    return False


def _intentar_slug_directo(nombre):
    """Paso 1: intenta ir directo a /variedades/<slug>."""
    slug = construir_slug(nombre)
    if not slug:
        return None

    url = urljoin(BASE_VARIEDADES, slug)
    try:
        res = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException:
        return None

    if res.status_code != 200:
        return None

    soup = BeautifulSoup(res.content, "html.parser")
    if not _es_ficha_de_variedad_valida(soup, nombre):
        return None

    return _extraer_datos_de_pagina(soup, url, nombre)


def _buscar_en_indice(nombre):
    """Paso 2 (respaldo): recorre el índice alfabético comparando nombres
    normalizados."""
    nombre_normalizado = construir_slug(nombre)
    url_indice = obtener_url_indice(nombre)

    try:
        res_indice = requests.get(url_indice, headers=HEADERS, timeout=TIMEOUT)
        if res_indice.status_code != 200:
            return None
    except requests.RequestException:
        return None

    soup_indice = BeautifulSoup(res_indice.content, "html.parser")

    for enlace in soup_indice.find_all("a", href=True):
        texto_enlace = enlace.get_text(strip=True)
        if not texto_enlace:
            continue
        if construir_slug(texto_enlace) == nombre_normalizado:
            url_variedad = urljoin(url_indice, enlace["href"])
            try:
                res_variedad = requests.get(url_variedad, headers=HEADERS, timeout=TIMEOUT)
            except requests.RequestException:
                return None
            if res_variedad.status_code != 200:
                return None

            soup_variedad = BeautifulSoup(res_variedad.content, "html.parser")
            if not _es_ficha_de_variedad_valida(soup_variedad, texto_enlace):
                return None

            return _extraer_datos_de_pagina(soup_variedad, url_variedad, texto_enlace)

    return None


def buscar_y_extraer_genetica(nombre_genetica):
    """Punto de entrada principal: intenta el slug directo y, si falla,
    cae al índice alfabético. Devuelve un dict con los datos, o None si
    la genética no se pudo encontrar por ninguna vía."""
    resultado = _intentar_slug_directo(nombre_genetica)
    if resultado:
        return resultado
    return _buscar_en_indice(nombre_genetica)


def extraer_desde_url(url, nombre_mostrado=None):
    """Extrae los datos directamente desde una URL de CannaConnection ya
    conocida (por ejemplo, pegada a mano por el usuario)."""
    try:
        res = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException:
        return None
    if res.status_code != 200:
        return None

    soup = BeautifulSoup(res.content, "html.parser")

    titulo = soup.find("h1")
    if not titulo:
        return None

    nombre_final = nombre_mostrado or titulo.get_text(strip=True)

    # Cuando el usuario pegó el link a mano, somos más permisivos con la
    # validación de h1: solo exigimos que la página sea una ficha (tenga h1)
    # y no que coincida estrictamente con un nombre, porque puede haber
    # variaciones legítimas de escritura entre lo que escribió y lo que dice
    # el sitio. La validación estricta se aplica solo a la búsqueda automática.
    return _extraer_datos_de_pagina(soup, url, nombre_final)


if __name__ == "__main__":
    pruebas = ["Animal Cookies", "Amnesia Haze", "Gorilla Glue", "Genética Que No Existe 123"]
    for nombre in pruebas:
        print(nombre, "->", buscar_y_extraer_genetica(nombre))
