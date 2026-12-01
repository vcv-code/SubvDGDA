"""
Bloque «Admitidas, pero sin presupuesto» de la página de EELL.

POR QUÉ EXISTE ESTE BLOQUE. La página contaba quién recibió ayuda y quién fue
excluido, pero no quién hizo todo bien y se quedó sin dinero porque el crédito
se agotó —que es el grupo más numeroso con diferencia: entre la mitad y más de
cuatro quintos de las solicitudes, según el año—. No era un hueco de 2026: le
faltaba desde la primera convocatoria.

QUÉ SE VIGILA AQUÍ. Que las cifras sigan saliendo de la API y no se escriban a
mano, y que los nombres de campo que lee el JavaScript sigan existiendo en el
backend. Ese segundo punto es el que importa: si alguien renombra
`no_beneficiarias` en el esquema, el bloque no da error — pinta ceros, o un
«NaN %», y nadie se entera hasta verlo publicado.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "frontend/estadisticas-eell.html").read_text(encoding="utf-8")
JS = (RAIZ / "frontend/js/estadisticas-eell.js").read_text(encoding="utf-8")
CSS = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
SCHEMAS = (RAIZ / "backend/app/schemas.py").read_text(encoding="utf-8")


def _bloque():
    """El marcado del bloque, sin el comentario que lo precede.

    Se corta en el `<div>` y no en el rótulo del comentario a propósito: el
    comentario lleva números (el «5C» del nombre de la fila) y eso haría fallar
    al test que comprueba que no hay cifras escritas a mano.
    """
    marca = HTML.index("FILA 5C: ADMITIDAS PERO SIN PRESUPUESTO")
    ini = HTML.index('<div class="card-grafico', marca)
    return HTML[ini:HTML.index("<!-- /fila 5C sin presupuesto -->")]


def test_el_bloque_y_sus_anclas_existen():
    """Si el id cambia en uno de los dos ficheros, el bloque se queda mudo sin
    dar ningún error: `document.getElementById` devuelve null y la función
    sale por la puerta de atrás."""
    bloque = _bloque()
    for ident in ("sin-credito-lista", "sin-credito-cierre"):
        assert f'id="{ident}"' in bloque, f"falta el id {ident} en el HTML"
        assert f"'{ident}'" in JS, f"el JS ya no busca {ident}"


def test_los_campos_que_lee_el_js_existen_en_el_backend():
    """La comprobación que justifica este fichero.

    El JS lee `no_beneficiarias`, `concedidas`, `total` y `umbral` de la
    respuesta de GET /estadisticas/. Al venir de un JSON, un nombre que ya no
    exista no falla: vale `undefined`, y el bloque publica ceros o «NaN %».
    """
    for campo in ("no_beneficiarias", "concedidas", "total", "umbral", "hubo_corte"):
        assert campo in JS, f"el JS ya no usa {campo}: ¿se rehízo el bloque?"
        assert campo in SCHEMAS, (
            f"el JS lee «{campo}» pero ese campo no está en los esquemas del "
            "backend; el bloque se quedaría pintando valores vacíos")


def test_el_bloque_no_lleva_cifras_escritas_a_mano():
    """Regla del proyecto: lo que depende de la base viene de la API.

    Se permiten los números de los comentarios y el 100 del porcentaje; lo que
    no puede aparecer es un recuento o un año concreto en el texto visible,
    porque al año siguiente queda desfasado y nadie lo recuerda.
    """
    visible = re.sub(r"<!--.*?-->", "", _bloque(), flags=re.S)
    visible = re.sub(r"<[^>]+>", " ", visible)
    numeros = re.findall(r"\d[\d.,]*", visible)
    assert not numeros, f"cifras escritas a mano en el bloque: {numeros}"


def test_la_tendencia_solo_se_afirma_si_de_verdad_sube():
    """El texto de cierre dice «no deja de crecer». Eso hoy es cierto, pero es
    una afirmación sobre los datos, no una descripción: si una convocatoria
    rompe la tendencia, la frase tiene que cambiar sola en vez de seguir
    diciéndolo. De ahí la rama alternativa."""
    assert "sube" in JS
    assert "pctFin > pctIni" in JS, (
        "ya no se compara el primer año con el último: la frase sobre la "
        "tendencia podría quedarse afirmando algo falso")


def test_se_omite_la_nota_de_corte_cuando_no_hubo():
    """Un año sin corte no es un año sin dato. Poner un guion o un cero donde
    no hubo corte invita a leerlo como información que falta."""
    assert "hubo_corte" in JS
    assert "umbral != null" in JS


def test_usa_el_endpoint_general_y_no_el_de_eell():
    """Los totales por estado y los umbrales solo están en /estadisticas/. Es
    el motivo de que haya una segunda llamada, y conviene que se note."""
    assert "${API_URL}/estadisticas/`" in JS


def test_no_hay_estilos_en_linea():
    assert 'style="' not in _bloque()


def test_las_clases_tienen_estilo_definido():
    for clase in set(re.findall(r'class="([^"]+)"', _bloque())):
        for nombre in clase.split():
            assert f".{nombre}" in CSS, f"falta .{nombre} en styles.css"


def test_el_fallo_de_la_api_no_deja_el_cargando_puesto():
    """Si la segunda llamada falla, el bloque se vacía. Dejar «Cargando…» para
    siempre hace pensar que la página está rota en vez de que falta un dato.

    La función se llamaba `cargarSinCredito` y pasó a `cargarTotalesPorAnio`
    cuando la gráfica de las tres barras empezó a alimentarse de la misma
    petición: ahora un fallo deja dos huecos, no uno, y los dos tienen que
    decir algo.
    """
    i = JS.index("async function cargarTotalesPorAnio")
    cuerpo = JS[i:JS.index("\n}", JS.index("catch", i))]
    assert "lista.innerHTML = ''" in cuerpo
    assert "exclusionesAnioPendiente" in cuerpo, (
        "la gráfica de quién se queda fuera se alimenta de esta misma petición; "
        "si falla y nadie toca su placeholder, se queda en «Cargando…» para siempre"
    )
