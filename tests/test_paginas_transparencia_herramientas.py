"""
El reparto en tres páginas: Transparencia, Recursos y Herramientas.

Por qué existe este fichero
---------------------------
`recursos.html` mezclaba tres cosas que no se parecen: un directorio de
organizaciones, un estudio sobre qué datos no publican los ayuntamientos y una
lista de documentos para hacer trámites. La portada, además, terminaba con un
bloque larguísimo sobre lo que la ley obliga a publicar, justo donde menos se
lee. Se repartió así:

| Página          | Qué lleva                                               |
|-----------------|---------------------------------------------------------|
| Inicio          | Termina en el umbral de puntuación                      |
| Transparencia   | Qué datos faltan + el estudio de los ayuntamientos      |
| Recursos        | Solo el directorio de organizaciones                    |
| Herramientas    | Guías, documentos y trámites (13 elementos)             |

La distinción fina, que no es evidente y conviene no deshacer: **qué datos
faltan** es una denuncia y vive en Transparencia; **cómo pedir información
pública** es ayudar a alguien con un trámite y vive en Herramientas. Las dos
hablan de la Ley 19/2013 y aun así son cosas distintas.

Lo que se vigila aquí es lo que una mudanza rompe sin dar error: un bloque que
se queda en los dos sitios, un enlace que apunta a donde ya no está, o un nav
que diverge en una sola página de veintiuna.
"""
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent
FRONT = RAIZ / "frontend"

#: Orden exacto del menú. Es una decisión, no una casualidad: Transparencia va
#: antes que Recursos porque es el argumento del sitio, y Herramientas al final
#: porque es a donde se va cuando ya sabes qué quieres hacer.
MENU = ["index", "buscador", "estadisticas-epas", "estadisticas-eell",
        "transparencia", "recursos", "herramientas"]


def _paginas_con_nav():
    for p in sorted(FRONT.glob("*.html")):
        s = p.read_text(encoding="utf-8")
        if "navbar__links" in s:
            yield p, s


def _sin_comentarios(html):
    return re.sub(r"<!--[\s\S]*?-->", "", html)


# ── El menú ──────────────────────────────────────────────────────────────
def test_todas_las_paginas_tienen_el_mismo_menu_y_en_el_mismo_orden():
    """Veintiuna páginas con el menú escrito a mano en cada una.

    No hay plantilla: el `<nav>` está copiado en cada fichero. Si una se queda
    atrás, no falla nada — simplemente esa página pierde una entrada, y es la
    clase de cosa que nadie mira porque el menú «ya estaba bien».
    """
    fallos = []
    for p, s in _paginas_con_nav():
        bloque = re.search(r'<ul class="navbar__links">(.*?)</ul>', s, re.S).group(1)
        enlaces = re.findall(r'<li[^>]*><a href="/?([a-z0-9-]+)\.html"', bloque)
        if enlaces[:len(MENU)] != MENU:
            fallos.append((p.name, enlaces[:len(MENU)]))
    assert not fallos, (
        "Estas páginas no tienen el menú esperado:\n"
        + "\n".join(f"  {n}: {e}" for n, e in fallos)
    )


def test_cada_pagina_se_marca_a_si_misma_como_activa():
    """Sin `aria-current`, quien navega con lector de pantalla no sabe dónde
    está. Y marcar la que no es, peor: dice que estás en otro sitio."""
    for nombre in ("transparencia.html", "recursos.html", "herramientas.html"):
        s = (FRONT / nombre).read_text(encoding="utf-8")
        activos = re.findall(r'href="/?([a-z-]+\.html)"[^>]*aria-current="page"', s)
        assert activos == [nombre], (
            f"{nombre} marca como activa {activos or 'ninguna'}"
        )


# ── Que nada se haya quedado en dos sitios ───────────────────────────────
@pytest.mark.parametrize("marca,donde", [
    ('id="estadistica-titulo"', "transparencia.html"),
    ('id="bdns-cifra"',         "transparencia.html"),
    ('id="bloque-estudio"',     "transparencia.html"),
    ('lista-documentos--panel', "herramientas.html"),
    ('id="bloque-proteccion"',  "recursos.html"),
])
def test_cada_bloque_vive_en_una_sola_pagina(marca, donde):
    """Una mudanza a medias deja el bloque en los dos sitios y nadie lo nota:
    las dos páginas se ven bien por separado."""
    encontrado = [p.name for p in FRONT.glob("*.html")
                  if marca in _sin_comentarios(p.read_text(encoding="utf-8"))]
    assert encontrado == [donde], (
        f"{marca} debería estar solo en {donde} y está en {encontrado}"
    )


def test_la_portada_termina_en_el_umbral_de_puntuacion():
    """El bloque de transparencia era el último y el más largo de la portada.

    Si vuelve, la portada recupera los mismos dos problemas: termina con un
    texto legal largo que casi nadie alcanza, y lo mismo queda publicado en
    dos páginas a la vez.
    """
    html = _sin_comentarios((FRONT / "index.html").read_text(encoding="utf-8"))
    assert "Lo que la ley obliga a publicar" not in html
    secciones = re.findall(r'<h[23][^>]*>\s*([^<]{4,60})', html)
    ultimo = " ".join(secciones[-1].split())
    assert ultimo == "Umbral de puntuación", (
        f"la portada ya no termina en el umbral, sino en «{ultimo}»"
    )


# ── Enlaces que apuntan a donde ya no está ───────────────────────────────
def test_ningun_texto_manda_a_recursos_a_por_lo_que_se_ha_mudado():
    """Un enlace a la página equivocada no da error: lleva a un sitio que
    existe y donde no está lo que prometía."""
    mudados = ("modelo de propuesta", "Plan de Acción 2026-2030",
               "explicamos cómo se hace", "Consulta de bienestar animal")
    fallos = []
    for p in sorted(FRONT.glob("*.html")):
        s = re.sub(r'<ul class="navbar__links">.*?</ul>', "",
                   p.read_text(encoding="utf-8"), flags=re.S)
        for m in re.finditer(r'href="/?recursos\.html[^"]*"[^>]*>([^<]*)<', s):
            texto = " ".join(m.group(1).split())
            if any(t.lower() in texto.lower() for t in mudados):
                fallos.append(f"{p.name}: «{texto}»")
    assert not fallos, (
        "Enlaces a Recursos que apuntan a contenido mudado:\n  " + "\n  ".join(fallos)
    )


def test_la_tabla_de_licitaciones_se_lee_de_donde_esta():
    """`scripts/recordatorio_licitaciones.py` saca de la web la fecha de los
    datos para no duplicarla. Al mudarse la tabla, el script leía un fichero
    donde esa nota ya no estaba y el aviso salía sin fecha."""
    script = (RAIZ / "scripts" / "recordatorio_licitaciones.py").read_text(encoding="utf-8")
    assert "herramientas.html" in script
    assert 'RAIZ / "frontend" / "recursos.html"' not in script
    html = (FRONT / "herramientas.html").read_text(encoding="utf-8")
    assert re.search(r"Datos a \w+ de 20\d\d", html), (
        "la nota con la fecha de los datos ya no está en herramientas.html"
    )


# ── La cifra de la BDNS, que viajó con su bloque ─────────────────────────
def test_la_cifra_de_la_bdns_se_calcula_en_la_pagina_que_la_enseña():
    """Vivía en home.js porque el bloque estaba en la portada. Si el JS se
    queda atrás, el párrafo nace con `hidden` y no aparece: ni hueco ni error,
    simplemente la web deja de decir lo de los catorce millones."""
    html = (FRONT / "transparencia.html").read_text(encoding="utf-8")
    assert 'src="js/transparencia.js"' in html, (
        "transparencia.html no carga el JS que rellena su única cifra"
    )
    js = (FRONT / "js" / "transparencia.js").read_text(encoding="utf-8")
    for pieza in ("bdns-cifra", "CONVOCATORIAS_EN_BDNS", "resumen-convocatorias"):
        assert pieza in js, f"transparencia.js ha perdido {pieza}"

    home = (FRONT / "js" / "home.js").read_text(encoding="utf-8")
    assert "function pintarCifraBdns" not in home, (
        "home.js vuelve a calcular la cifra; si el bloque no está en la "
        "portada, ese cálculo no pinta nada y sobra"
    )


# ── Un solo rótulo por página ────────────────────────────────────────────
def test_cada_pagina_tiene_un_unico_h1():
    """Las tres se quedaron con un solo rótulo, y por motivos distintos.

    Herramientas tenía el `<h1>` «Herramientas» y debajo, dentro de la
    tarjeta, un `<h2>` «Guías, documentos y herramientas» que decía lo mismo.
    Transparencia tenía una cabecera «Transparencia» —que ya está en el menú—
    encima del título que de verdad explica la página, y entre las dos
    empujaban el contenido media pantalla hacia abajo; ahora el título del
    bloque *es* el `<h1>`.

    Dos `<h1>` en una página no dan error en ningún sitio: simplemente dejan
    sin saber cuál es el título, y quien navega por encabezados los oye los
    dos.
    """
    for nombre in ("transparencia.html", "recursos.html", "herramientas.html"):
        html = _sin_comentarios((FRONT / nombre).read_text(encoding="utf-8"))
        assert len(re.findall(r"<h1\b", html)) == 1, (
            f"{nombre} no tiene exactamente un <h1>"
        )


def test_las_tres_paginas_tienen_la_misma_cabecera():
    """Las tres se leen como hermanas: `<h1>` con el nombre de la página,
    subtítulo de una línea debajo, y luego las tarjetas, cada una con su rótulo
    en `<h2>`.

    Transparencia llegó a no tener cabecera —su `<h1>` era el título del primer
    bloque— y se notaba de más: dentro del menú era la única página que no se
    presentaba igual que las demás.

    La cabecera va en el MISMO `<section>` que las tarjetas. En una propia se
    suman los dos `padding` de `.seccion` y la primera tarjeta arranca media
    pantalla por debajo del menú, que es el hueco que tenían Transparencia y
    Herramientas.
    """
    for nombre, titulo in (("transparencia.html", "Transparencia"),
                           ("recursos.html", "Recursos"),
                           ("herramientas.html", "Herramientas")):
        html = _sin_comentarios((FRONT / nombre).read_text(encoding="utf-8"))
        cabecera = re.search(
            r'<div class="seccion__cabecera">(.*?)</div>', html, re.S)
        assert cabecera, f"{nombre} no tiene cabecera de sección"
        assert f'<h1 class="seccion__titulo"' in cabecera.group(1), nombre
        assert titulo in cabecera.group(1), nombre
        assert 'class="seccion__subtitulo"' in cabecera.group(1), (
            f"{nombre} no tiene subtítulo bajo el título"
        )

        # Una sola sección: la cabecera y la primera tarjeta, dentro del mismo
        # <section>. Si hay un </section> entre medias, han vuelto a separarse.
        entre = html[html.index("seccion__cabecera"):html.index("recursos-bloque ")]
        assert "</section>" not in entre, (
            f"{nombre} separa la cabecera en su propia sección: se suman los "
            f"dos padding y la tarjeta baja media pantalla"
        )


def test_el_ancla_del_titulo_no_queda_bajo_la_barra_fija():
    """La barra de navegación es fija: sin `scroll-margin-top`, saltar a un
    ancla deja el título tapado debajo.

    La regla cubría `h2[id]`, `h3[id]` y `section[id]`. Al probar a titular
    Transparencia con el propio `id="estadistica-titulo"` —destino del enlace
    desde `metodo-cer.html`—, ese título pasó a `<h1>` y se salió de la regla
    sin que nada lo avisara. El título volvió a `<h2>`, pero `h1[id]` se queda
    en la regla: cualquier encabezado con `id` puede ser el destino de un
    enlace, y qué nivel tiene hoy no debería decidir si el salto funciona.
    """
    css = (FRONT / "css" / "styles.css").read_text(encoding="utf-8")
    regla = re.search(
        r"((?:h\d\[id\],\s*|section\[id\]\s*)+)\{[^}]*scroll-margin-top", css)
    assert regla, "no hay regla de scroll-margin-top para encabezados con id"
    for nivel in ("h1[id]", "h2[id]", "h3[id]"):
        assert nivel in regla.group(1), (
            f"la regla de scroll-margin-top no cubre {nivel}"
        )


def test_el_menu_de_movil_se_puede_recorrer_entero():
    """El panel del menú en móvil es `position: fixed`.

    Lo que no cabe en la pantalla no se alcanza de ninguna manera: la página
    de detrás no lo arrastra. Con sesión abierta son DIEZ entradas —las siete
    del menú más «Mi perfil», «Exclusivo» y «Cerrar sesión», que añade
    `navbar.js`— y el panel pasa de 570 px, así que en un móvil en horizontal
    se queda fuera la mitad.

    No da ningún error: el menú se abre, se ve bien, y simplemente las últimas
    opciones no existen para quien tenga la pantalla corta.
    """
    css = (FRONT / "css" / "styles.css").read_text(encoding="utf-8")
    # Hay cinco `@media (max-width: 900px)` repartidos por la hoja; interesa el
    # que declara el panel, no el primero que aparezca.
    bloques = [m.group(1) for m in re.finditer(
        r"@media \(max-width: 900px\) \{(.*?)\n\}\n", css, re.S)]
    reglas = [re.search(r"\.navbar__links \{([^}]*)\}", b) for b in bloques]
    reglas = [r.group(1) for r in reglas if r]
    assert len(reglas) == 1, (
        f"se esperaba una sola regla del panel en móvil y hay {len(reglas)}"
    )
    cuerpo = reglas[0]
    assert "max-height" in cuerpo, (
        "el panel del menú no limita su alto: lo que no cabe no se alcanza"
    )
    assert "overflow-y: auto" in cuerpo, (
        "el panel limita el alto pero no deja desplazarse dentro: peor aún, "
        "porque recorta sin avisar"
    )
