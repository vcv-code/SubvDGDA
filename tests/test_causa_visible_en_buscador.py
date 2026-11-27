"""
La causa de exclusión, visible en el buscador general, y las desistidas que la
tabla de exclusiones no enseña.

POR QUÉ
-------
Desde la convocatoria de 2026 hay una causa —no acreditar los requisitos tras
el requerimiento de subsanación— que le corresponde a DOS estados distintos:
once solicitudes inadmitidas y cuarenta y cinco desistidas. El buscador de
exclusiones solo muestra las excluidas, así que quien mirara esa tabla contaría
once de las cincuenta y seis que hubo, sin ninguna señal de que faltaba algo.

Y la causa de las desistidas no se veía en ninguna parte del sitio: la API la
enviaba en cada resultado del buscador general y el JavaScript no la pintaba.

Aquí se vigilan las dos cosas, y sobre todo que las cifras del aviso sigan
saliendo de la API y no se escriban a mano, porque cambian cada convocatoria.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BUSCADOR = (RAIZ / "frontend/buscador.html").read_text(encoding="utf-8")
SOLICITUDES_JS = (RAIZ / "frontend/js/solicitudes.js").read_text(encoding="utf-8")
EXCLUSIONES_JS = (RAIZ / "frontend/js/exclusiones.js").read_text(encoding="utf-8")
MODAL_JS = (RAIZ / "frontend/js/modal-entidad.js").read_text(encoding="utf-8")
CAUSAS_JS = (RAIZ / "frontend/js/causas.js").read_text(encoding="utf-8")
ENTIDAD_JS = (RAIZ / "frontend/js/entidad.js").read_text(encoding="utf-8")
ENTIDAD_HTML = (RAIZ / "frontend/entidad.html").read_text(encoding="utf-8")
BUSCADOR_HTML = (RAIZ / "frontend/buscador.html").read_text(encoding="utf-8")
CSS = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")


# ── La causa en la ficha de entidad ──────────────────────────────────────

def test_el_traductor_de_causas_vive_en_un_solo_sitio():
    """La ficha rápida y la ficha completa están en páginas distintas y solo
    una carga `solicitudes.js`. Duplicar la traducción en las dos acabaría con
    una de las dos versiones desactualizada, así que vive en `causas.js` y las
    dos páginas lo cargan.
    """
    assert "window.textoCausa" in CAUSAS_JS and "window.leyendaCausas" in CAUSAS_JS
    for html in (BUSCADOR, ENTIDAD_HTML):
        assert "js/causas.js" in html, "una de las dos páginas no carga causas.js"
    assert "function textoCausa" not in SOLICITUDES_JS, (
        "la traducción ha vuelto a duplicarse en solicitudes.js")


def test_causas_no_redeclara_api_url():
    """`solicitudes.js` ya declara `const API_URL` en el ámbito global. Volver
    a declararla en otro fichero de la misma página es un error de sintaxis y
    tumba toda la página, no solo esta función."""
    assert CAUSAS_JS.lstrip().startswith("/**")
    assert "(function () {" in CAUSAS_JS, (
        "causas.js ya no está encerrado en una IIFE y puede chocar con las "
        "constantes de los otros scripts de la página")


def test_la_ficha_completa_tambien_muestra_el_motivo():
    """La ficha completa es la vista canónica y el modal solo el adelanto:
    tener el dato en uno y no en la otra sería incoherente justo para quien
    entra a mirar el detalle.

    El modal no lo muestra, a propósito: es el vistazo previo y un motivo del
    catálogo le convierte una fila en seis líneas. Quien quiera el porqué tiene
    «Ver página completa» a un clic, y es ahí donde hay ancho para darle
    columna. Lo que no puede pasar es que la ficha completa tampoco lo muestre:
    entonces el dato no se vería en ninguna parte, que es de donde se venía.
    """
    assert "window.causaCelda(s)" in ENTIDAD_JS, (
        "la ficha completa ha dejado de pintar el motivo")
    i = ENTIDAD_JS.index("async function cargarHistorial")
    cuerpo = ENTIDAD_JS[i:ENTIDAD_JS.index("solicitudes.forEach", i)]
    assert "await leyendaLista" in cuerpo, (
        "se pinta antes de tener la leyenda y los motivos saldrían como "
        "«Causa 6»")


def test_el_motivo_vive_en_la_ficha_completa_y_en_ningún_sitio_estrecho():
    """El motivo llegaba en cada resultado y se tiraba; ahora se ve. Pero dónde
    se ve ha costado tres intentos, y los tres fallaron por lo mismo.

    Es texto del catálogo oficial, largo y en prosa —«Copia digitalizada de la
    tarjeta de identificación fiscal definitiva: Presentada, pero no
    definitiva»— y en una columna estrecha ocupa seis líneas y hace que una
    fila mida lo que las otras tres juntas:

    1. En la tabla de resultados del buscador: filas de alturas distintas.
    2. Colgado bajo el estado en la ficha rápida del modal: lo mismo, y encima
       el modal es el vistazo previo, no el detalle.
    3. En columna propia en la ficha completa, que tiene ancho de sobra. Esta
       se queda.

    El test ata los tres sitios donde NO debe volver y el único donde sí.
    """
    assert "function textoCausa" in CAUSAS_JS
    assert "window.causaCelda(s)" in ENTIDAD_JS, (
        "la ficha completa ha dejado de mostrar el motivo")
    assert "causaHtml" not in MODAL_JS, (
        "el motivo ha vuelto a la ficha rápida del modal, donde una fila pasa "
        "a ocupar seis líneas")
    assert "celda-estado__causa" not in SOLICITUDES_JS, (
        "la causa ha vuelto a la tabla de resultados")
    assert ".celda-motivo" in CSS, "la columna de motivo no tiene estilo definido"


def test_el_motivo_se_escapa_en_un_solo_sitio():
    """Las dos vistas construyen sus filas con innerHTML y cada una llegó a
    tener su propia función de escapar, con distinto nombre. Duplicar eso es
    la manera de que un día una de las dos se quede sin escapar y nadie lo
    note, así que el marcado y el escapado viven en causas.js."""
    assert "function causaCelda" in CAUSAS_JS
    assert "div.textContent = motivo" in CAUSAS_JS, (
        "el motivo ha dejado de escaparse")
    assert "window.causaCelda(s)" in ENTIDAD_JS, "entidad.js no usa el helper común"
    for fuente, nombre in ((MODAL_JS, "modal-entidad.js"), (ENTIDAD_JS, "entidad.js")):
        assert "function escapar" not in fuente, (
            f"{nombre} ha vuelto a tener su propia función de escapar")
        assert "innerHTML = motivo" not in fuente, (
            f"{nombre} parece manipular el motivo por su cuenta")


def test_la_ficha_espera_la_leyenda_antes_de_pintar():
    """Las dos peticiones salen a la vez para no retrasar la ficha, pero hay
    que esperar la leyenda: sin ella el motivo saldría como «Causa 6»."""
    i = MODAL_JS.index("async function cargarEntidad")
    cuerpo = MODAL_JS[i:MODAL_JS.index("} catch", i)]
    assert "await leyendaLista" in cuerpo
    assert cuerpo.index("await leyendaLista") < cuerpo.index("rellenarModal(")


def test_la_causa_se_traduce_a_palabras():
    """Un «6» a secas no significa nada para quien no conozca la convocatoria,
    y cada año numera sus causas a su manera: el código solo tiene sentido
    junto a su tipo y su año."""
    assert "${API_URL}/solicitudes/causas`" in CAUSAS_JS
    i = CAUSAS_JS.index("function textoCausa")
    cuerpo = CAUSAS_JS[i:CAUSAS_JS.index("\n    }", i)]
    assert "tipo_convoc" in cuerpo and "anio_convocatoria" in cuerpo, (
        "la leyenda se consulta sin tipo o sin año y los códigos no son "
        "comparables entre convocatorias")
    assert "split(';')" in cuerpo, (
        "una solicitud puede acumular varias causas, separadas por «;»")


def test_un_codigo_desconocido_se_muestra_en_vez_de_ocultarse():
    """Si la leyenda no trae un código, callarlo escondería que falta un dato."""
    i = CAUSAS_JS.index("function textoCausa")
    cuerpo = CAUSAS_JS[i:CAUSAS_JS.index("\n    }", i)]
    assert "`Causa ${c}`" in cuerpo


# ── El aviso de las desistidas ───────────────────────────────────────────

def test_el_aviso_existe_y_nace_oculto():
    """Oculto porque no toda convocatoria tiene desistidas; si no las hay, el
    aviso sobra y confundiría."""
    assert 'id="exc-aviso-desistidas"' in BUSCADOR
    i = BUSCADOR.index('id="exc-aviso-desistidas"')
    assert "hidden" in BUSCADOR[i:i + 120]
    assert ".aviso-desistidas" in CSS


def test_la_cifra_del_aviso_sale_de_la_api():
    """Cambia cada convocatoria. Escrita a mano se quedaría vieja justo cuando
    más importa, que es al cargar un año nuevo."""
    i = EXCLUSIONES_JS.index("async function actualizarAvisoDesistidas")
    cuerpo = EXCLUSIONES_JS[i:EXCLUSIONES_JS.index("\n    }", i)]
    assert "window.datosPorAnio" in cuerpo
    assert "desistidas" in cuerpo
    numeros = re.findall(r"\b\d{2,}\b", cuerpo)
    assert not numeros, f"cifras escritas a mano en el aviso: {numeros}"


def test_el_aviso_respeta_el_ano_filtrado():
    """Decir «hay 45 desistidas» mientras se mira 2024 sería falso."""
    i = EXCLUSIONES_JS.index("async function actualizarAvisoDesistidas")
    cuerpo = EXCLUSIONES_JS[i:EXCLUSIONES_JS.index("\n    }", i)]
    assert "filtroAnio.value" in cuerpo
    assert "String(f.anio) === anio" in cuerpo


def test_el_aviso_se_recalcula_al_buscar_y_no_al_cambiar_el_desplegable():
    """Esta tabla busca bajo demanda: entre elegir un año y pulsar «Buscar»
    pasa un rato. Atado al `change` del desplegable, el aviso hablaba de una
    convocatoria mientras la tabla seguía mostrando otra."""
    i = EXCLUSIONES_JS.index("async function buscarExclusiones")
    cuerpo = EXCLUSIONES_JS[i:EXCLUSIONES_JS.index("} catch", i)]
    assert "actualizarAvisoDesistidas()" in cuerpo
    assert "filtroAnio.addEventListener('change', actualizarAvisoDesistidas)" not in EXCLUSIONES_JS, (
        "el aviso vuelve a actualizarse al cambiar el desplegable y se "
        "desincronizará de la tabla")


def test_el_enlace_del_aviso_lleva_a_algun_sitio():
    """El ancla tiene que existir: un enlace a un id inexistente no da error,
    simplemente no lleva a ninguna parte."""
    assert "#buscador" in EXCLUSIONES_JS
    assert 'id="buscador"' in BUSCADOR
    i = EXCLUSIONES_JS.index("async function actualizarAvisoDesistidas")
    cuerpo = EXCLUSIONES_JS[i:EXCLUSIONES_JS.index("\n    }", i)]
    assert "estado: 'desistida'" in cuerpo, (
        "el enlace ya no filtra por desistidas y llevaría a una búsqueda "
        "cualquiera")


# ── Columnas que solo salen si tienen algo que contar ────────────────────
def test_las_dos_vistas_esconden_la_columna_de_importe_si_no_hay_ninguno():
    """A la mayoría de entidades no le han concedido nada nunca.

    La columna de importe salía entera de guiones: en el modal, un cuarto de
    un ancho que ya va justo; en la ficha, el hueco donde ahora cabe el
    motivo. Que no hubo dinero ya lo dice la etiqueta de estado de cada fila,
    así que la columna no aportaba el dato, aportaba su ausencia.
    """
    for fuente, nombre in ((MODAL_JS, "modal-entidad.js"), (ENTIDAD_JS, "entidad.js")):
        assert "hayImporte" in fuente, (
            f"{nombre} vuelve a pintar la columna de importe siempre")
        # La condición tiene que gobernar la cabecera Y las celdas, o la
        # tabla queda descuadrada: cinco encabezados sobre cuatro celdas.
        assert len(re.findall(r"hayImporte\s*\?", fuente)) >= 2, (
            f"{nombre} decide la columna de importe en un solo sitio; la "
            "cabecera y las filas tienen que ir a la vez")


def test_la_ficha_da_columna_propia_al_motivo_y_no_lo_duplica():
    """El motivo pasó de colgar bajo el estado a tener columna.

    Si se quedara en los dos sitios, la fila diría lo mismo dos veces y la
    columna nueva no habría servido de nada.
    """
    assert "hayCausa" in ENTIDAD_JS
    assert len(re.findall(r"hayCausa\s*\?", ENTIDAD_JS)) >= 2, (
        "la columna de motivo se decide en un solo sitio; la cabecera y las "
        "filas tienen que ir a la vez")
    assert "causaHtml" not in ENTIDAD_JS, (
        "la ficha completa pinta el motivo dos veces: en su columna y colgado "
        "debajo del estado")


def test_la_cabecera_de_las_dos_tablas_la_escribe_el_js():
    """Una cabecera fija en el HTML y unas celdas condicionales en el JS es
    justo la forma de acabar con cinco encabezados sobre cuatro columnas, que
    no da error en ninguna parte: solo descoloca los datos una casilla."""
    assert 'id="modal-tabla-head"' in BUSCADOR_HTML
    assert 'id="entidad-tabla-head"' in ENTIDAD_HTML

    # Solo las DOS tablas de historial. La tabla de resultados del buscador
    # lleva su columna de importe fija y debe seguir llevándola: ahí las filas
    # son de entidades distintas y la columna casi siempre tiene algo.
    def _thead(html, ancla):
        trozo = html[html.index(ancla):]
        return trozo[:trozo.index("</thead>")]

    for trozo, nombre in ((_thead(BUSCADOR_HTML, "modal-historico-tabla"), "el modal"),
                          (_thead(ENTIDAD_HTML, "entidad-tabla-wrapper"), "la ficha")):
        assert "Importe" not in trozo, (
            f"la tabla de historial de {nombre} ha recuperado una cabecera de "
            "importe fija, y entonces vuelve a salir aunque esté vacía")


def test_los_anchos_del_modal_viven_en_el_css():
    """Estaban en atributos `style` del HTML, y de ahí no servían: la cabecera
    la escribe ahora el JS, y copiarlos allí sería volver a meter estilos en
    línea, que es justo lo que el proyecto no quiere."""
    cabecera = BUSCADOR_HTML[BUSCADOR_HTML.index("modal-historico-tabla"):]
    cabecera = cabecera[:cabecera.index("</thead>")]
    assert "style=" not in cabecera, (
        "los anchos han vuelto a la cabecera del modal como estilos en l\u00ednea")
    for clase in (".modal-historico-tabla .col-anio",
                  ".modal-historico-tabla .col-importe",
                  ".modal-historico-tabla--sin-importe .col-exp",
                  ".celda-motivo"):
        assert clase in CSS, f"falta la clase {clase} en styles.css"
