"""
Descargar la ficha de entidad como imagen.

Por qué existe este fichero
---------------------------
La ficha completa de una entidad es lo que la gente quiere enseñar: en un
mensaje, en un escrito, en una reunión. El CSV del buscador sirve para trabajar
con los datos; una imagen sirve para mostrarlos.

Nada de lo que se comprueba aquí da error en el navegador si se rompe. Los tres
fallos que se vigilan producen una descarga que *funciona* y sale mal:

· Los botones dentro de la zona que se fotografía → el PNG sale con un
  «← Volver al buscador» dibujado dentro.
· El botón visible antes de que lleguen los datos → se descarga una ficha en
  blanco, y quien la descargue no tiene por qué saber que llegó pronto.
· El pie con la fuente y la fecha fuera de la captura → la imagen circula sin
  decir de dónde salen esos datos ni de cuándo son, que es justo lo que hace
  falta cuando se reenvía sin su página.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).parent.parent
FRONT = RAIZ / "frontend"

ENTIDAD_HTML = (FRONT / "entidad.html").read_text(encoding="utf-8")
PNG_JS = (FRONT / "js" / "ficha-png.js").read_text(encoding="utf-8")
ENTIDAD_JS = (FRONT / "js" / "entidad.js").read_text(encoding="utf-8")
CSS = (FRONT / "css" / "styles.css").read_text(encoding="utf-8")


def _zona_capturada():
    """El HTML que hay entre la apertura de #ficha-captura y su cierre."""
    i = ENTIDAD_HTML.index('<div id="ficha-captura">')
    j = ENTIDAD_HTML.index("/#ficha-captura")
    return ENTIDAD_HTML[i:j]


def test_la_pagina_carga_el_script_y_tiene_su_boton():
    assert 'src="js/ficha-png.js"' in ENTIDAD_HTML
    assert 'id="btn-descargar-png"' in ENTIDAD_HTML


def test_los_botones_quedan_fuera_de_la_foto():
    """Si el botón entra en la zona capturada, sale dibujado dentro del PNG.

    No hay error, no hay aviso: simplemente la imagen que alguien va a enseñar
    lleva un botón pintado, y encima uno que dice «Volver al buscador».
    """
    zona = _zona_capturada()
    assert "btn-descargar-png" not in zona, (
        "el botón de descarga está dentro de la zona que se fotografía"
    )
    assert "Volver al buscador" not in zona, (
        "el botón de volver está dentro de la zona que se fotografía"
    )


def test_la_foto_incluye_los_datos_la_tabla_y_la_agrupacion():
    """Lo contrario del anterior: recortar de más deja la imagen sin contenido.

    Los cuatro bloques son la ficha. El desglose de agrupación se olvida con
    facilidad porque solo aparece en algunas entidades locales.
    """
    zona = _zona_capturada()
    for ancla, que in (('id="entidad-info"', "la tarjeta de datos"),
                       ('id="leyenda-tramos"', "la leyenda de tramos"),
                       ('id="entidad-tabla-wrapper"', "la tabla del historial"),
                       ('id="agrupacion-detalle"', "el desglose de agrupación")):
        assert ancla in zona, f"la imagen se descargaría sin {que}"


def test_el_boton_empieza_oculto_y_lo_saca_el_evento_de_entidad_js():
    """Las dos mitades del aviso tienen que existir.

    Un `dispatchEvent` sin nadie escuchando no da error y el botón no aparece
    nunca; un listener sin nadie que dispare, tampoco. Y si el botón no empieza
    oculto, se puede pulsar mientras la ficha está vacía.
    """
    boton = re.search(r'<button[^>]*id="btn-descargar-png"[^>]*>', ENTIDAD_HTML)
    assert boton, "ha desaparecido el botón de descarga"
    assert "hidden" in boton.group(0), (
        "el botón de descarga es visible antes de que lleguen los datos"
    )
    assert "'ficha-lista'" in ENTIDAD_JS and "dispatchEvent" in ENTIDAD_JS, (
        "entidad.js ya no avisa de que la ficha está pintada; el botón no "
        "aparecerá nunca"
    )
    assert "'ficha-lista'" in PNG_JS, "ficha-png.js no escucha el aviso"


def test_el_aviso_se_lanza_cuando_la_tabla_ya_tiene_filas():
    """Avisar antes de pintar deja descargar una ficha en blanco."""
    i = ENTIDAD_JS.index("async function cargarHistorial")
    cuerpo = ENTIDAD_JS[i:]
    assert cuerpo.index("solicitudes.forEach") < cuerpo.index("'ficha-lista'"), (
        "se avisa de que la ficha está lista antes de pintar sus filas"
    )


def test_la_imagen_lleva_la_fuente_y_la_fecha():
    """Una imagen se reenvía sin su página. Sin esto no dice de dónde sale."""
    assert "onclone" in PNG_JS, (
        "ya no se añade nada a la copia que se fotografía"
    )
    assert "ficha-captura__pie" in PNG_JS
    assert ".ficha-captura__pie" in CSS, "el pie de la imagen no tiene estilo"
    assert "BDNS" in PNG_JS, "el pie ya no dice de dónde salen los datos"
    assert "location.host" in PNG_JS, (
        "el dominio está escrito a mano en vez de salir del navegador"
    )
    assert re.search(r"toLocaleDateString\('es-ES'", PNG_JS), (
        "el pie ya no fecha la consulta, y estos datos cambian con cada "
        "resolución"
    )


def test_la_libreria_se_sirve_desde_aqui_y_no_desde_un_cdn():
    """Al revés que Chart.js y Leaflet, y a propósito.

    Esta petición la dispara una persona al pulsar el botón: mandarla a un
    tercero en ese momento es contarle a ese tercero que alguien está mirando
    esta ficha concreta. El fichero ya estaba en assets/vendor como copia de
    respaldo de todas formas.
    """
    assert (FRONT / "assets" / "vendor" / "html2canvas.min.js").exists(), (
        "falta la copia local de html2canvas"
    )
    # El cargador vive ahora en captura-png.js, compartido con los botones de
    # las gráficas. Hubo un momento con dos copias idénticas y una de las dos
    # se habría quedado atrás.
    captura = (FRONT / "js" / "captura-png.js").read_text(encoding="utf-8")
    assert "assets/vendor/html2canvas.min.js" in captura
    assert "http://" not in captura and "https://" not in captura, (
        "captura-png.js ha vuelto a pedir la librería a un servidor de fuera"
    )
    assert "window.cargarHtml2canvas" in PNG_JS, (
        "ficha-png.js ha vuelto a tener su propio cargador"
    )
    assert "html2canvas" not in ENTIDAD_HTML, (
        "la librería se carga con la página; son 200 KB para una función que "
        "casi nadie usa, y debe pedirse al pulsar el botón"
    )


def test_el_fondo_de_la_imagen_no_es_transparente():
    """Un PNG transparente con texto oscuro es ilegible en un chat con tema
    oscuro, que es justo donde se va a reenviar."""
    assert re.search(r"backgroundColor:\s*'#", PNG_JS), (
        "la imagen saldría con fondo transparente"
    )


def test_el_script_se_carga_antes_que_el_que_dispara_el_evento():
    """Una carrera que, si se pierde, no deja ni rastro.

    ficha-png.js se queda escuchando `ficha-lista`; entidad.js lo dispara al
    acabar de pintar. Si el oyente se registrara después del aviso, el botón
    de descarga no aparecería nunca y no habría error, ni consola, ni nada:
    solo una página sin un botón que nadie echa de menos porque no sabe que
    debería estar.
    """
    orden = re.findall(r'<script src="js/([a-z-]+)\.js"', ENTIDAD_HTML)
    assert "ficha-png" in orden and "entidad" in orden
    assert orden.index("ficha-png") < orden.index("entidad"), (
        "ficha-png.js se carga después de entidad.js: si el evento llega "
        "primero, el botón de descarga no aparece nunca"
    )


def test_la_imagen_no_recorta_las_tablas_que_hacen_scroll():
    """El fallo silencioso más fino de esta función.

    `.tabla-wrapper` y `.tabla-scroll` llevan `overflow-x: auto`. html2canvas
    fotografía lo que se ve, así que en una ventana estrecha el PNG sale con
    la última columna cortada — y sale perfecto: buen fondo, buena resolución,
    pie con la fuente. Solo que a la ficha le falta el expediente, y quien la
    descargue no tiene forma de saberlo.
    """
    assert "scrollWidth" in PNG_JS, (
        "ya no se mide lo que ocupan de verdad las tablas"
    )
    assert "ficha-captura--en-foto" in PNG_JS
    assert ".ficha-captura--en-foto" in CSS, (
        "la clase que quita el scroll en la copia no tiene regla"
    )
    assert "windowWidth" in PNG_JS, (
        "sin windowWidth, html2canvas sigue componiendo a lo ancho de la "
        "ventana y la medida no sirve de nada"
    )


def test_el_pie_se_pone_antes_de_medir():
    """El fallo que hizo que la primera versión saliera cortada.

    html2canvas fija el alto del lienzo con las OPCIONES, antes de tocar el
    clon. El pie se añadía en `onclone`, es decir después, así que se dibujaba
    fuera del papel y la imagen salía con la última línea partida por la
    mitad — perfecta en todo lo demás, que es lo que la hacía peligrosa.
    """
    cuerpo = PNG_JS[PNG_JS.index("async function descargar"):]
    assert "ponerPie(zona)" in cuerpo, "ya no se añade el pie"
    assert "scrollHeight" in cuerpo, (
        "no se mide el alto: el lienzo vuelve a quedarse con el de la ficha "
        "sin pie y la última línea sale cortada"
    )
    assert cuerpo.index("ponerPie(zona)") < cuerpo.index("scrollHeight"), (
        "se mide el alto antes de poner el pie, así que el pie no cabe"
    )
    assert cuerpo.index("scrollHeight") < cuerpo.index("html2canvas(zona"), (
        "se mide después de lanzar la captura"
    )
    assert "ponerPie" not in cuerpo[cuerpo.index("onclone"):cuerpo.index("const blob")], (
        "el pie ha vuelto a añadirse dentro de onclone, que es demasiado tarde"
    )


def test_la_pagina_queda_como_estaba_aunque_la_captura_falle():
    """El modo foto toca la página de verdad, no una copia.

    Quita el scroll de las tablas y le cuelga un pie. Si eso sobreviviera a un
    error, la ficha se quedaría con un pie de imagen puesto y las tablas
    desbordando en móvil, y nadie lo relacionaría con un botón que falló.
    """
    cuerpo = PNG_JS[PNG_JS.index("async function descargar"):]
    final = cuerpo[cuerpo.index("} finally {"):]
    assert "pie.remove()" in final, "el pie puede quedarse puesto si algo falla"
    assert "classList.remove('ficha-captura--en-foto')" in final, (
        "la clase de modo foto puede quedarse puesta si algo falla"
    )
    assert "let pie = null;" in cuerpo, (
        "`pie` tiene que existir antes del try, o el finally no puede quitarlo"
    )


def test_el_modo_foto_corrige_lo_que_html2canvas_dibuja_distinto():
    """Tres diferencias conocidas entre el navegador y html2canvas, cada una
    con su regla. Todas producen una imagen que sale bien de todo lo demás."""
    for clase, que in (
        (".ficha-captura--en-foto .tabla-wrapper", "el scroll de las tablas"),
        (".ficha-captura--en-foto .badge", "los badges con el texto fuera de la pastilla"),
        (".ficha-captura--en-foto .agrupacion-detalle p", "el párrafo que la tabla tapa"),
    ):
        # El selector tiene que acabar ahí: buscar la cadena suelta deja que
        # `.badge` case dentro de `.badge-tramo`, y entonces el test da verde
        # con la regla borrada. Pasó al comprobarlo.
        assert re.search(re.escape(clase) + r"\s*[,{]", CSS), (
            f"falta la regla de modo foto para {que}"
        )


def test_los_porcentajes_de_la_portada_no_se_parten_en_dos_lineas():
    """Vive aquí por cercanía con el resto de ajustes visuales de hoy.

    Los dos porcentajes de cada tarjeta heredaban los 3.5rem de cuando
    ocupaban una tarjeta entera. En media columna «53 %» no cabe y se parte:
    el número en una línea y el símbolo debajo, con la tarjeta estirada a lo
    alto. No da error, solo queda mal — y volvería a pasar en cuanto alguien
    tocase el ancho, por eso el `nowrap` importa tanto como el tamaño.
    """
    regla = re.search(
        r"\.rosco-tasa__cifras \.card-grafico__numero \{([^}]*)\}", CSS)
    assert regla, "los porcentajes han vuelto al tamaño de tarjeta entera"
    cuerpo = regla.group(1)
    assert "white-space: nowrap" in cuerpo, (
        "sin nowrap, «53 %» se parte en dos líneas en cuanto se estrecha"
    )
    tam = re.search(r"font-size:\s*([\d.]+)rem", cuerpo)
    assert tam and float(tam.group(1)) < 3.0, (
        f"los porcentajes están a {tam.group(1) if tam else '?'}rem; a ese "
        "tamaño no caben al lado del rosco"
    )


def test_la_foto_de_una_tarjeta_no_agranda_los_graficos():
    """El rosco salía al doble y se metía encima del rótulo de su línea.

    Chart.js dibuja en un lienzo cuyo bitmap es el doble de grande que su caja
    CSS en pantallas de alta densidad —así se ve nítido— y html2canvas lo
    copia por el tamaño del bitmap, no por el de la caja. Durante la foto cada
    `<canvas>` se cambia por una `<img>` con ancho y alto explícitos, que ya
    no es un caso especial.
    """
    captura = (FRONT / "js" / "captura-png.js").read_text(encoding="utf-8")
    assert "sustituirLienzos" in captura, (
        "los gráficos vuelven a fotografiarse como lienzos y saldrán al doble"
    )
    cuerpo = re.search(r"function sustituirLienzos\(.*?\n    \}", captura, re.S).group(0)
    assert "getBoundingClientRect" in cuerpo, (
        "la imagen no toma el tamaño que el gráfico ocupa en pantalla"
    )
    assert "original.toDataURL" in cuerpo, (
        "la imagen se saca del lienzo clonado y no del original: un canvas "
        "clonado viene en blanco, porque se copia la etiqueta y no lo pintado"
    )
    assert "removeAttribute('data-captura-png')" in captura, (
        "las marcas se quedan puestas en la página después de la foto"
    )


def test_los_graficos_se_redibujan_a_la_resolucion_de_la_foto():
    """Las gráficas salían borrosas y el texto nítido, en la misma imagen.

    La foto se compone a x2 para que el texto aguante una ampliación. Pero el
    lienzo de un gráfico no es texto: es un bitmap, y Chart.js lo dibuja a la
    resolución de la pantalla de quien mira. En un monitor normal eso es x1, y
    al componerlo a x2 se estiraba.

    La escala tiene que ser la MISMA en los dos sitios, o vuelve a pasar:
    por eso es una constante y no dos números sueltos.
    """
    captura = (FRONT / "js" / "captura-png.js").read_text(encoding="utf-8")
    assert "const ESCALA" in captura, (
        "la escala ha vuelto a estar escrita en dos sitios; si se cambia uno "
        "y no el otro, las gráficas salen borrosas otra vez"
    )
    assert "scale: ESCALA" in captura
    assert "devicePixelRatio = ESCALA" in captura, (
        "los gráficos ya no se redibujan a la resolución de la foto"
    )
    assert "dprOriginal" in captura, (
        "no se devuelve a los gráficos su resolución: quedarse al doble gasta "
        "memoria y no se ve mejor"
    )
    # Y la restauración tiene que estar en el `finally`.
    final = captura[captura.index("} finally {"):]
    assert "devicePixelRatio = dprOriginal" in final
