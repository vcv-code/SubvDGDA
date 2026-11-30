"""
Las guías, documentos y trámites de herramientas.html.

Cada entrada es UN PÁRRAFO: título enlazado, dos puntos y la descripción
seguida. Ni tarjetas ni etiqueta de tipo: la sección ocupaba demasiado para lo
que aporta —son enlaces con contexto, no fichas— y la lista va a crecer.

Las trece entradas van repartidas en CUATRO grupos temáticos, cada uno en su
tarjeta de color. Antes eran una sola lista de trece párrafos seguidos, que es
mucho texto sin un solo descanso. Lo que se vigila aquí es que el reparto no
haya perdido ni duplicado ninguna por el camino.
"""
import re
from pathlib import Path

# La lista de guías y documentos salió de herramientas.html cuando esa página se
# partió en tres: el directorio de entidades se quedó allí, el estudio de
# ayuntamientos se fue a transparencia.html y esto a herramientas.html.
HTML = Path("frontend/herramientas.html").read_text(encoding="utf-8")
CSS = Path("frontend/css/styles.css").read_text(encoding="utf-8")


#: Los cuatro grupos en que se reparten las entradas, con su color. El azul y
#: el verde repiten a propósito los de Recursos: allí son «colonias felinas» y
#: «protección animal», y aquí significan lo mismo.
GRUPOS = ("colonias", "convivencia", "ayuntamiento", "asociaciones", "informacion")


def _bloque_lista():
    """Las CUATRO listas juntas, no la primera.

    Las trece entradas vivían en una sola lista y se repartieron en grupos
    temáticos. Un helper que coja solo la primera no da error: devuelve las
    cuatro primeras entradas y deja nueve sin comprobar, que es exactamente lo
    que pasó al hacer el reparto.
    """
    trozos = re.findall(r'<ul class="lista-documentos[^"]*">(.*?)</ul>', HTML, re.S)
    assert len(trozos) == len(GRUPOS), (
        f"se esperaban {len(GRUPOS)} listas y hay {len(trozos)}"
    )
    return "".join(trozos)


def _texto_plano():
    """El bloque sin etiquetas y con los espacios normalizados.

    Las comprobaciones de CONTENIDO van contra esto y no contra el HTML crudo:
    una frase puede quedar partida en dos líneas por el ajuste de ancho, o con
    un `<strong>` en medio, y seguir siendo la misma frase para quien la lee.
    """
    import re
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", _bloque_lista())).strip()


def test_los_documentos_van_en_listado():
    assert '<ul class="lista-documentos' in HTML
    assert "card-guia" not in HTML, "quedan restos de las tarjetas anteriores"


def test_cada_documento_tiene_titulo_enlazado_y_descripcion():
    bloque = _bloque_lista()
    # Con regex y no con `count` de la cadena exacta: las entradas que llevan
    # portada añaden una segunda clase, y contar `class="…__item"` literal se
    # dejaba fuera justo esas seis.
    items = len(re.findall(r'class="lista-documentos__item[ "]', bloque))
    assert items == 19, f"hay {items} entradas, no 19"
    assert bloque.count('class="lista-documentos__titulo"') == items
    # Los dos puntos unen título y descripción en una sola frase.
    assert bloque.count("</a>:") == items


def test_no_quedan_etiquetas_de_tipo():
    """Se retiraron: «Documento oficial · PDF» ocupaba una línea por entrada
    sin aportar nada que el propio título no diga."""
    assert "lista-documentos__tipo" not in HTML
    assert "lista-documentos__tipo" not in CSS


def test_la_plantilla_propia_se_sirve_desde_el_sitio():
    """No es un enlace a otra web: es un PDF alojado aquí, para descargar y
    completar."""
    assert "assets/docs/propuesta-contratacion-pienso-colonias-felinas.pdf" in HTML
    assert Path(
        "frontend/assets/docs/propuesta-contratacion-pienso-colonias-felinas.pdf"
    ).exists()


def test_los_enlaces_externos_no_exponen_la_pagina():
    """`target="_blank"` sin `rel="noopener"` deja que la pestaña abierta
    manipule la de origen."""
    for url, atributos in re.findall(
            r'<a href="(https?://[^"]+)"\s*([^>]*)>', _bloque_lista()):
        assert 'target="_blank"' in atributos, url
        assert "noopener" in atributos, url


def test_los_estilos_de_la_lista_existen():
    for clase in ("lista-documentos", "lista-documentos__item",
                  "lista-documentos__titulo"):
        assert f".{clase} " in CSS or f".{clase}:" in CSS or f".{clase}\n" in CSS, clase
    assert ".card-guia" not in CSS, "estilos huérfanos de las tarjetas"


def test_los_enlaces_dentro_de_una_descripcion_se_ven_pulsables():
    """Los <a> globales van sin subrayado y con color heredado: dentro de un
    párrafo pasarían por texto corriente."""
    i = CSS.index(".lista-documentos__item a:not(.lista-documentos__titulo) {")
    bloque = CSS[i:CSS.index("}", i)]
    assert "text-decoration" in bloque and "underline" in bloque


def test_ninguna_url_esta_partida_en_dos_lineas():
    """Un `href` con un salto de línea dentro deja el enlace roto.

    El navegador elimina el salto pero NO los espacios de la sangría, que
    acaban dentro de la dirección. No da error en ninguna parte: simplemente
    lleva a una página que no existe. Pasó al ajustar el ancho del texto
    automáticamente, así que las URLs van siempre en una sola línea.
    """
    for href in re.findall(r'href\s*=\s*"([^"]*)"', _bloque_lista()):
        assert "\n" not in href, f"URL partida en dos líneas: {href[:60]}…"
        assert " " not in href, f"URL con espacios: {href[:60]}…"


def test_se_distingue_la_via_estatal_de_la_autonomica():
    """Cada comunidad tiene su portal y su órgano de garantía. Sin decirlo,
    alguien reclama donde no toca y pierde el plazo."""
    texto = _texto_plano()
    assert "Portal de Transparencia del Estado" in texto
    assert "comunidad autónoma o a un ayuntamiento" in texto
    assert "órganos de garantía" in texto


def test_se_distingue_reclamar_de_quejarse():
    """Una reclamación de transparencia y una queja al Defensor del Pueblo
    sirven para cosas distintas, y se confunden con facilidad."""
    texto = _texto_plano()
    assert "Consejo de Transparencia y Buen Gobierno" in texto
    assert "Defensor del Pueblo" in texto
    assert "no son lo mismo" in texto


# PDF que sirve esta web, en vez de enlazarlos fuera. La mayoría son propios;
# el de FDCats se aloja con permiso de uso divulgativo y con su origen citado en
# la propia entrada, porque un enlace a otra web se muere cuando la reorganizan
# —que es justo lo que pasó con la ficha de GEMFE en AVEPA—.
DOCUMENTOS_ALOJADOS = (
    "gestion-colonias-felinas-metodo-cer.pdf",
    "plan-accion-2026-2030-colonias-felinas-resumen.pdf",
    "triptico-colonias-felinas-tenencia-responsable.pdf",
    "convenio-colectivo-centros-veterinarios.pdf",
    "gestion-etica-colonias-felinas-proyectos-cer.pdf",
    "nota-compra-publica-pienso-colonias.pdf",
    "licitaciones-pienso-colonias-municipios.pdf",
    # Los cuatro de La Gata Pirata y los dos modelos, añadidos el 30-11-2026.
    "guia-para-adoptantes-gatos.pdf",
    "protecciones-gatos-ventanas-balcones.pdf",
    "esterilizar-gato-madrid-clinicas.pdf",
    "modelo-cesion-gato-entre-particulares.pdf",
    "modelo-contrato-acogida-adopcion-felina.pdf",
    "serie-redes-rd-986-2026.pdf",
)

#: Documentos que NO ha hecho esta web. Se alojan aquí, así que cada uno tiene
#: que decir de dónde sale: servir el trabajo de otra entidad sin citarla es
#: apropiárselo, aunque no se pretenda. Y además importa para la identidad del
#: sitio, que es independiente: la asociación aparece como fuente y como causa
#: a la que apoyar, nunca como autora de la web.
DOCUMENTOS_DE_OTROS = {
    "gestion-etica-colonias-felinas-proyectos-cer.pdf": "fdcats.com",
    "guia-para-adoptantes-gatos.pdf": "lagatapirata.org",
    "protecciones-gatos-ventanas-balcones.pdf": "lagatapirata.org",
    "esterilizar-gato-madrid-clinicas.pdf": "lagatapirata.org",
    "serie-redes-rd-986-2026.pdf": "lagatapirata.org",
}


def test_el_documento_ajeno_cita_su_origen():
    """Se aloja un PDF de FDCats en vez de enlazarlo. Servir el trabajo de otra
    entidad sin decir de dónde sale es apropiárselo, aunque no se pretenda."""
    bloque = _bloque_lista()
    assert "assets/docs/gestion-etica-colonias-felinas-proyectos-cer.pdf" in bloque
    assert "fdcats.com" in bloque, "falta el enlace a la web de origen"


def test_los_documentos_alojados_estan_enlazados_y_existen():
    """Si el fichero no sube al repo, el enlace da un 404 y nadie se entera
    hasta que alguien lo pulsa: no hay error en consola ni en el servidor."""
    bloque = _bloque_lista()
    for nombre in DOCUMENTOS_ALOJADOS:
        assert f"assets/docs/{nombre}" in bloque, f"{nombre} no está enlazado"
        ruta = Path("frontend/assets/docs") / nombre
        assert ruta.exists(), f"falta el fichero {ruta}"
        assert ruta.stat().st_size > 50_000, f"{nombre} pesa sospechosamente poco"
        assert ruta.read_bytes()[:5] == b"%PDF-", f"{nombre} no es un PDF"


# ── El reparto en cuatro grupos ──────────────────────────────────────────
def test_las_trece_entradas_siguen_estando_y_ninguna_repetida():
    """El reparto se hizo moviendo bloques de HTML de una lista a cuatro.

    Un copiar y pegar deja una entrada duplicada en dos grupos o la pierde
    entera, y ninguna de las dos cosas da error: la página se ve bien igual y
    nadie echa de menos lo que no está.
    """
    bloque = _bloque_lista()
    titulos = re.findall(r'lista-documentos__titulo[^>]*>(.*?)</a>', bloque, re.S)
    limpios = [" ".join(re.sub(r"<[^>]+>", "", t).split()) for t in titulos]
    assert len(limpios) == 19, f"hay {len(limpios)} entradas, no 19"
    repetidas = [t for t in limpios if limpios.count(t) > 1]
    assert not repetidas, f"entradas duplicadas: {set(repetidas)}"


def test_cada_grupo_tiene_su_tarjeta_con_rotulo_y_color():
    """Sin la clase de color el bloque sale blanco sobre el crema de la página
    y el grupo deja de distinguirse, sin que nada falle."""
    for slug in GRUPOS:
        assert f'recursos-bloque--{slug}"' in HTML, f"falta la tarjeta {slug}"
        assert f'id="bloque-{slug}"' in HTML, f"el grupo {slug} no tiene rótulo"
        assert re.search(rf"\.recursos-bloque--{slug}\s*{{[^}}]*background", CSS), (
            f"el grupo {slug} no tiene color definido en el CSS"
        )


def test_los_enlaces_en_linea_contrastan_sobre_el_fondo_pastel():
    """Mide el PEOR caso, no el de hoy.

    Hoy la lista va sobre el panel blanco y el verde normal del sitio bastaría.
    Pero el verde normal (#2E7D32) da entre 4,07:1 y 4,35:1 sobre los pastel de
    los grupos, por debajo del 4,5:1 de la WCAG, y esta lista es la que más
    enlaces en línea tiene de todo el sitio. Usa uno propio más oscuro que
    aguanta las dos superficies, así que quitar el panel o añadir un grupo con
    otro color no tumba el contraste en silencio.

    No es un detalle estético: un enlace que no contrasta se sigue viendo —de
    ahí que el fallo pase desapercibido—, solo que no para todo el mundo.
    """
    def luminancia(hexa):
        h = hexa.lstrip("#")
        canales = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        canales = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
                   for c in canales]
        return 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2]

    def contraste(a, b):
        la, lb = luminancia(a), luminancia(b)
        return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)

    variable = re.search(r"--color-verde-enlace-pastel:\s*(#[0-9A-Fa-f]{6})", CSS)
    assert variable, "no está definido --color-verde-enlace-pastel"
    enlace = variable.group(1)

    for slug in GRUPOS:
        fondo = re.search(
            rf"\.recursos-bloque--{slug}\s*{{[^}}]*background:\s*(#[0-9A-Fa-f]{{6}})",
            CSS).group(1)
        ratio = contraste(enlace, fondo)
        assert ratio >= 4.5, (
            f"{enlace} sobre {fondo} (grupo {slug}) da {ratio:.2f}:1, "
            f"por debajo de 4,5:1"
        )


# ── Portadas de los documentos propios ───────────────────────────────────
def _entradas():
    """Cada `<li>` por separado, con su clase, para mirarlas una a una."""
    bloque = _bloque_lista()
    trozos = re.split(r'<li class="(lista-documentos__item[^"]*)">', bloque)
    return list(zip(trozos[1::2], trozos[2::2]))


def test_las_portadas_apuntan_al_mismo_pdf_que_su_titulo():
    """La portada es un segundo enlace al mismo documento. Si apunta a otro,
    la miniatura enseña una cosa y el título lleva a otra, y nadie lo nota
    porque las dos funcionan."""
    for clases, item in _entradas():
        if "--con-portada" not in clases:
            continue
        portada = re.search(r'lista-documentos__portada"\s*href="assets/docs/([^"]+)"', item)
        titulo = re.search(r'lista-documentos__titulo" href="assets/docs/([^"]+)"', item)
        assert portada and titulo, "entrada con portada sin los dos enlaces"
        assert portada.group(1) == titulo.group(1), (
            f"la portada lleva a {portada.group(1)} y el título a {titulo.group(1)}"
        )


def test_las_portadas_no_se_dicen_dos_veces_a_quien_no_las_ve():
    """Portada y título llevan al mismo sitio: para un lector de pantalla eso
    es el mismo enlace repetido. La portada va oculta y fuera del tabulador,
    así que quien no la ve no pierde nada —el título ya lleva al documento—."""
    for clases, item in _entradas():
        if "--con-portada" not in clases:
            continue
        enlace = re.search(r'<a class="lista-documentos__portada".*?</a>', item, re.S).group(0)
        assert 'aria-hidden="true"' in enlace, enlace[:120]
        assert 'tabindex="-1"' in enlace, enlace[:120]
        assert 'alt=""' in enlace, "la portada debe llevar alt vacío, no descripción"


def test_las_portadas_existen_y_declaran_su_tamaño():
    """Sin `width`/`height` el navegador no reserva sitio y la lista da un
    salto cuando cargan las seis imágenes."""
    for clases, item in _entradas():
        if "--con-portada" not in clases:
            continue
        img = re.search(r'<img src="(assets/img/portadas/[^"?]+)\?v=[0-9a-f]+"[^>]*'
                        r'width="(\d+)" height="(\d+)"', item, re.S)
        assert img, "portada sin ruta, sin `?v=` o sin dimensiones declaradas"
        ruta = Path("frontend") / img.group(1)
        assert ruta.exists(), f"falta {ruta}"
        from PIL import Image
        ancho, alto = Image.open(ruta).size
        assert (ancho, alto) == (int(img.group(2)), int(img.group(3))), (
            f"{ruta.name} mide {ancho}x{alto} y el HTML declara "
            f"{img.group(2)}x{img.group(3)}"
        )


def test_cada_portada_tiene_la_forma_de_su_documento():
    """Comprueba que la miniatura salga del PDF que dice, y no de otro.

    Es una comprobación parcial y conviene saberlo: distingue un apaisado de
    un A4, así que caza que el tríptico lleve la portada de un informe, pero
    no que dos A4 estén intercambiados. Se genera todo con
    `scripts/generar_portadas.py`, que es lo que de verdad evita ese lío.
    """
    import pdfplumber
    from PIL import Image

    for clases, item in _entradas():
        if "--con-portada" not in clases:
            continue
        pdf = re.search(r'lista-documentos__titulo" href="assets/docs/([^"]+)"',
                        item).group(1)
        webp = Path("frontend/assets/img/portadas") / (pdf[:-4] + ".webp")
        ancho, alto = Image.open(webp).size
        with pdfplumber.open(Path("frontend/assets/docs") / pdf) as doc:
            pagina = doc.pages[0]
            esperado = pagina.width / pagina.height
        obtenido = ancho / alto
        assert abs(obtenido - esperado) / esperado < 0.02, (
            f"{webp.name} tiene proporción {obtenido:.3f} y la primera página "
            f"de {pdf} es {esperado:.3f}"
        )


def test_el_generador_de_portadas_sigue_ahi():
    """Las miniaturas se suben hechas al repo. Sin el script no hay forma de
    rehacerlas cuando un PDF se actualiza —y el de licitaciones se actualiza
    cada pocos meses—, y la web acabaría enseñando una versión que ya no es la
    que se descarga."""
    script = Path("scripts/generar_portadas.py")
    assert script.exists(), "falta scripts/generar_portadas.py"
    fuente = script.read_text(encoding="utf-8")
    assert "assets/img/portadas" in fuente.replace('"', "").replace("'", "") \
        or "portadas" in fuente


# ── Las dos entradas largas, plegadas ────────────────────────────────────
def test_las_entradas_largas_se_pliegan_sin_esconder_de_que_van():
    """Dos entradas llevaban cuatro y cinco párrafos, más que las once
    restantes juntas. Se pliega el detalle, nunca la descripción.

    El `summary` tiene que decir QUÉ hay dentro: el buscador del navegador no
    entra en un `<details>` cerrado, así que si el rótulo no lo cuenta, ese
    texto deja de poder encontrarse en la página.
    """
    bloque = _bloque_lista()
    resumenes = re.findall(
        r'<summary class="lista-documentos__mas-summary">(.*?)</summary>',
        bloque, re.S)
    assert len(resumenes) == 2, f"hay {len(resumenes)} plegados, se esperaban 2"
    for texto in resumenes:
        limpio = " ".join(re.sub(r"<[^>]+>", "", texto).split())
        assert len(limpio) > 25, f"rótulo demasiado escueto: «{limpio}»"
        assert limpio.lower() not in ("leer más", "ver más", "más información")

    for clases, item in _entradas():
        if "<details" not in item:
            continue
        antes = item[:item.index("<details")]
        assert "lista-documentos__titulo" in antes, (
            "el título de la entrada ha quedado dentro del plegado"
        )
        texto = " ".join(re.sub(r"<[^>]+>", " ", antes).split())
        assert len(texto) > 120, (
            f"la descripción visible se queda en {len(texto)} caracteres: "
            f"se ha plegado de más"
        )


def test_la_lista_va_sobre_blanco_dentro_del_bloque_de_color():
    """Lo que iguala Herramientas con Recursos.

    Los cuatro pastel son los MISMOS valores en las dos páginas, pero en
    Recursos solo asoman alrededor de unas tarjetas blancas, así que de la
    página se ve sobre todo blanco; aquí cubrían el bloque entero, texto
    incluido, y la misma tinta parecía más oscura. El panel blanco deja el
    pastel de marco, como allí.

    Y tiene un efecto que no es estético: con la lista sobre blanco, los
    enlaces en línea vuelven a tener el contraste del resto del sitio.
    """
    for lista in re.findall(r'<ul class="(lista-documentos[^"]*)">', HTML):
        assert "lista-documentos--panel" in lista, (
            f"una lista va directa sobre el pastel: {lista}"
        )
    regla = re.search(r"\.lista-documentos--panel\s*\{([^}]*)\}", CSS)
    assert regla and "background" in regla.group(1), (
        "no existe el panel blanco en el CSS"
    )

    # Las viñetas viven en el padding-left de `.lista-documentos`; si el panel
    # no lo suma al suyo, se salen del blanco y caen sobre el pastel.
    assert "1.15rem" in regla.group(1), (
        "el panel no reserva el hueco de las viñetas"
    )


def test_el_sello_de_cada_portada_es_el_de_su_fichero():
    """Nginx sirve los `.webp` con `expires 1y` (`docker/nginx/default.conf`).

    Sin el `?v=`, quien ya ha visto una portada se queda con la vieja hasta un
    año después de actualizarla —y nunca se entera, porque la página carga
    perfectamente—. El valor sale del contenido del fichero, así que este test
    sabe cuál debería ser y lo dice en el fallo: al regenerar una portada, se
    copia de aquí o de la salida de `scripts/generar_portadas.py`.
    """
    import hashlib

    sellos = re.findall(r'src="(assets/img/portadas/[^"?]+)\?v=([0-9a-f]+)"',
                        _bloque_lista())
    assert len(sellos) == 12, f"hay {len(sellos)} portadas selladas, se esperaban 12"
    for ruta, sello in sellos:
        fichero = Path("frontend") / ruta
        real = hashlib.sha256(fichero.read_bytes()).hexdigest()[:8]
        assert sello == real, (
            f"{fichero.name} lleva ?v={sello} y su contenido da ?v={real}. "
            f"Se regeneró la imagen sin actualizar el sello: quien ya la tenga "
            f"en caché seguiría viendo la anterior."
        )


def test_cada_documento_ajeno_cita_su_origen_en_su_entrada():
    """No basta con que el origen esté dentro del PDF: tiene que verse en la
    web, porque mucha gente lee la lista y no abre el documento.

    Vale tanto para no apropiarse del trabajo de otra entidad como para el
    sitio en sí, que es independiente: la asociación va como fuente, no como
    autora de la web.
    """
    for clases, item in _entradas():
        enlace = re.search(r'lista-documentos__titulo" href="assets/docs/([^"]+)"', item)
        if not enlace or enlace.group(1) not in DOCUMENTOS_DE_OTROS:
            continue
        origen = DOCUMENTOS_DE_OTROS[enlace.group(1)]
        assert origen in item, (
            f"la entrada de {enlace.group(1)} no cita su origen ({origen})"
        )
