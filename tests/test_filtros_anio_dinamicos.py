"""
Los desplegables de año del buscador.

POR QUÉ EXISTE ESTE FICHERO
---------------------------
Los años estaban escritos a mano en `buscador.html`, de 2021 a 2025. Al cargar
la convocatoria de entidades locales de 2026 el fallo **no dio la cara en
ningún sitio**: la base tenía las 1.142 solicitudes, la API las servía sin
problema y `GET /solicitudes/?anio=2026` respondía correctamente. Lo único que
pasaba es que en el desplegable no había ninguna opción que eligiera ese año,
así que desde la web era como si los datos no existieran. Ni un error, ni un
hueco, ni una tabla vacía: simplemente una opción que no estaba.

Es el mismo patrón que ya tiene el proyecto documentado para las CCAA: un
dato que depende de la base de datos no puede vivir escrito en el HTML. Lo que
se vigila aquí es eso, y una trampa de orden que es fácil de reintroducir.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BUSCADOR = (RAIZ / "frontend/buscador.html").read_text(encoding="utf-8")
SOLICITUDES_JS = (RAIZ / "frontend/js/solicitudes.js").read_text(encoding="utf-8")
EXCLUSIONES_JS = (RAIZ / "frontend/js/exclusiones.js").read_text(encoding="utf-8")


def test_ninguna_pagina_lleva_anios_escritos_a_mano():
    """El fallo original, tal cual, en cualquier página del sitio."""
    culpables = {}
    for fichero in sorted((RAIZ / "frontend").glob("*.html")):
        anios = re.findall(r'<option[^>]*value="(20\d\d)"', fichero.read_text(encoding="utf-8"))
        if anios:
            culpables[fichero.name] = sorted(set(anios))
    assert not culpables, (
        f"hay años escritos a mano en el HTML: {culpables}. Tienen que salir "
        "de la API, o el buscador dejará de ver la convocatoria siguiente sin "
        "dar ningún error")


def test_los_dos_selectores_nacen_solo_con_todos():
    """«Todos» es la única opción fija: no filtra, así que nunca se queda
    desfasada. El resto lo pone el JavaScript."""
    for ident in ("filtro-anio", "exc-filtro-anio"):
        i = BUSCADOR.index(f'id="{ident}"')
        bloque = BUSCADOR[i:BUSCADOR.index("</select>", i)]
        opciones = re.findall(r"<option[^>]*>([^<]*)</option>", bloque)
        assert opciones == ["Todos"], f"{ident} trae opciones fijas: {opciones}"


def test_los_anios_salen_de_la_api():
    assert "function rellenarSelectAnios" in SOLICITUDES_JS
    assert "window.rellenarSelectAnios" in SOLICITUDES_JS, (
        "la función ya no es accesible desde exclusiones.js")
    assert "${API_URL}/estadisticas/`" in SOLICITUDES_JS


def test_se_usan_los_anios_con_datos_y_no_las_convocatorias_publicadas():
    """`por_anio` solo trae años que tienen solicitudes.

    `GET /convocatorias/` incluiría también las publicadas y aún sin resolver
    —ahora mismo, protectoras 2026—, y ofrecer ese año en el filtro llevaría a
    una búsqueda vacía sin explicar por qué.
    """
    i = SOLICITUDES_JS.index("function aniosConDatos")
    cuerpo = SOLICITUDES_JS[i:i + 900]
    assert "por_anio" in cuerpo
    assert "/convocatorias/" not in cuerpo


def test_los_anios_se_rellenan_antes_de_leer_la_url():
    """La trampa de orden, y la más fácil de reintroducir.

    El buscador restaura los filtros desde la URL al arrancar. Si alguien llega
    con `?anio=2026` y la opción todavía no se ha añadido, asignar ese valor al
    select no hace nada —y no lanza— así que el filtro se pierde en silencio y
    la búsqueda sale con todos los años.
    """
    i = SOLICITUDES_JS.index("document.addEventListener('DOMContentLoaded'")
    cuerpo = SOLICITUDES_JS[i:SOLICITUDES_JS.index("});", i)]
    assert "await rellenarSelectAnios" in cuerpo, (
        "los años ya no se esperan antes de restaurar los filtros de la URL")
    assert cuerpo.index("await rellenarSelectAnios") < cuerpo.index("cargarFiltrosDesdeUrl"), (
        "se lee la URL antes de tener las opciones: un ?anio= de una "
        "convocatoria reciente se perdería sin avisar")


def test_la_tabla_de_exclusiones_pide_solo_sus_anios():
    """Esa tabla trata solo de entidades locales; ofrecer años en los que solo
    hubo convocatoria de protectoras daría una búsqueda vacía."""
    assert "window.rellenarSelectAnios(filtroAnio, TIPO)" in EXCLUSIONES_JS
    assert "const TIPO    = 'eell';" in EXCLUSIONES_JS


def test_no_quedan_listas_de_anios_en_el_javascript():
    """El segundo sitio donde estaban, y el que de verdad bloqueaba.

    Además del desplegable, `actualizarFiltrosCondicionales()` tenía sus
    propias listas para decidir qué años se ocultan según el tipo. Con 2026
    fuera de `aniosEell`, elegir «Entidades locales» ocultaba ese año y, si ya
    estaba elegido, lo borraba solo: la combinación EELL + 2026 era imposible
    aunque los datos estuvieran cargados.
    """
    codigo = re.sub(r"(?m)^\s*//.*$", "", SOLICITUDES_JS)
    codigo = re.sub(r"/\*.*?\*/", "", codigo, flags=re.S)
    literales = re.findall(r"\[\s*'20\d\d'\s*(?:,\s*'20\d\d'\s*)*\]", codigo)
    assert not literales, (
        f"vuelve a haber listas de años en solicitudes.js: {literales}")
    assert "aniosDeTipo('eell')" in SOLICITUDES_JS
    assert "aniosDeTipo('epa')" in SOLICITUDES_JS


def test_la_linea_de_epa_se_decide_por_umbral_y_no_por_lista():
    """La línea de subvención se desglosa desde 2024. Era una lista de años,
    que hay que acordarse de ampliar cada convocatoria; ahora es «de 2024 en
    adelante», que no se queda corta sola."""
    assert "Number(filtroAnio.value) >= 2024" in SOLICITUDES_JS


def test_sin_datos_no_se_oculta_ni_se_borra_ningun_anio():
    """Si la petición de años falla, lo seguro es no tocar nada: ocultar
    opciones o resetear el año elegido a partir de una lista vacía dejaría el
    filtro inservible justo cuando la API va mal."""
    i = SOLICITUDES_JS.index("function actualizarFiltrosCondicionales")
    cuerpo = SOLICITUDES_JS[i:SOLICITUDES_JS.index("\n}", i)]
    assert "hayDatos" in cuerpo
    assert "opt.hidden = hayDatos" in cuerpo


def test_el_selector_conserva_su_opcion_todos_al_rellenarse():
    """Si se vaciara entero, «Todos» desaparecería y no habría forma de quitar
    el filtro de año."""
    i = SOLICITUDES_JS.index("async function rellenarSelectAnios")
    cuerpo = SOLICITUDES_JS[i:SOLICITUDES_JS.index("\n}", i)]
    assert "select.options.length > 1" in cuerpo, (
        "se borran todas las opciones, incluida «Todos»")
