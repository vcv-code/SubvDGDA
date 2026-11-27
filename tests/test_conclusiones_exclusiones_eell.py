"""
Los textos de los modales de exclusiones de la página de EELL, contra los datos.

POR QUÉ EXISTE ESTE TEST
------------------------
Las dos gráficas de exclusiones de `estadisticas-eell.html` crecen solas: la de
exclusiones por año pinta un año más en cuanto hay datos, y la de causas
frecuentes **cambia de año sola** porque la API devuelve siempre la última
convocatoria con exclusiones (`causas_anio`). El texto que explica cada una, en
cambio, está escrito a mano dentro de `configurarModal`.

Al cargar EELL 2026 las dos se quedaron atrás a la vez, y de la peor manera
posible: sin dar ningún error.

* La de exclusiones por año enumeraba «39 en 2023, 84 en 2024 y 303 en 2025» y
  afirmaba que «se han disparado», con la barra de 2026 ya bajando a 112 a la
  vista. El relato contradecía al dibujo.
* La de causas frecuentes describía entera la convocatoria de 2025 —el programa
  municipal de colonias felinas, 88 y 79 solicitudes— mientras las barras y el
  subtítulo decían 2026, donde el motivo dominante es otro: pedir menos del
  mínimo de 10.000 €.

Un texto que explica unas cifras distintas de las dibujadas es peor que no
tener texto. Por eso esto se comprueba contra el dataset y no contra el
calendario: el día que entre otra convocatoria, el test salta.
"""
import json
import re
from collections import Counter
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
JS = (RAIZ / "frontend/js/estadisticas-eell.js").read_text(encoding="utf-8")
DATASET = RAIZ / "data" / "final" / "dataset_unificado.json"

# La gráfica pasó de una barra roja por año a tres —inadmitidas, desistidas y
# admitidas sin presupuesto—, así que el modal cambió de título con ella.
MODAL_FUERA = "Quién se queda sin ayuda (EELL)"


def _por_estado(estado):
    """{año: nº de solicitudes EELL en ese estado}, como las cuenta el backend."""
    if not DATASET.exists():
        pytest.skip("no hay dataset generado en este entorno")
    registros = json.loads(DATASET.read_text(encoding="utf-8"))
    return Counter(
        r["anio"] for r in registros
        if r.get("tipo") == "eell" and r.get("estado") == estado
    )


def _excluidas_por_anio():
    return _por_estado("excluida")


def _modal(titulo):
    """El HTML que `configurarModal` recibe para ese título.

    Se corta por la plantilla literal (de la comilla invertida a la siguiente),
    y no por líneas, porque el texto son varios párrafos largos.
    """
    marca = f"configurarModal(instancia, '{titulo}', `"
    ini = JS.index(marca) + len(marca)
    return JS[ini:JS.index("`", ini)]


def _numeros(texto):
    """Los números del texto, sin los de las citas legales ni los importes.

    Se quitan los puntos de millar para que «10.000» cuente como 10000, y se
    descartan los años, que se comprueban aparte.
    """
    plano = texto.replace("&nbsp;", " ").replace(".", "")
    return {int(n) for n in re.findall(r"\b\d+\b", plano)}


# ── Exclusiones por año ──────────────────────────────────────────────────

def test_el_texto_enumera_todos_los_anios_con_exclusiones():
    """Si entra una convocatoria nueva y nadie toca el texto, la enumeración se
    queda corta: el modal cuenta tres años y la gráfica dibuja cuatro barras."""
    texto = _modal(MODAL_FUERA)
    faltan = [a for a in sorted(_excluidas_por_anio()) if str(a) not in texto]
    assert not faltan, (
        "El modal de exclusiones por año no menciona "
        + ", ".join(map(str, faltan))
        + ", y la gráfica sí pinta esos años. Hay que añadirlos al texto."
    )


def test_el_texto_da_las_cifras_reales_de_cada_anio():
    """Enumerar el año sin su cifra, o con la cifra de otra versión del
    dataset, deja el modal diciendo algo que la barra desmiente."""
    texto = _modal(MODAL_FUERA)
    presentes = _numeros(texto)
    faltan = {a: n for a, n in sorted(_excluidas_por_anio().items()) if n not in presentes}
    assert not faltan, (
        "El modal de exclusiones por año no contiene estas cifras: "
        + ", ".join(f"{a} → {n} excluidas" for a, n in faltan.items())
    )


def test_el_texto_no_afirma_que_las_exclusiones_solo_suben():
    """La frase original («se han disparado», en presente y sin matices) valía
    mientras cada año superaba al anterior. En 2026 dejó de valer.

    No se comprueba la redacción exacta, sino que no haya una afirmación de
    crecimiento sostenido mientras el último año baje respecto al anterior.
    """
    por_anio = _excluidas_por_anio()
    anios = sorted(por_anio)
    if len(anios) < 2 or por_anio[anios[-1]] >= por_anio[anios[-2]]:
        pytest.skip("el último año no baja: la afirmación de crecimiento es legítima")

    texto = _modal(MODAL_FUERA).lower()
    assert "se han disparado" not in texto, (
        f"Las exclusiones bajaron en {anios[-1]} ({por_anio[anios[-2]]} → "
        f"{por_anio[anios[-1]]}) y el modal sigue diciendo que «se han disparado». "
        "El texto tiene que explicar la bajada, no contradecir a la gráfica."
    )


# ── Causas más frecuentes ────────────────────────────────────────────────

def test_el_texto_de_causas_cubre_todas_las_convocatorias():
    """La gráfica agrupa los códigos por familia y suma TODOS los años, así que
    el texto tiene que nombrarlos todos.

    Antes mostraba un solo año, elegido por la API, y el texto se quedó
    describiendo el anterior sin que nada lo delatara. Al pasar a familias el
    riesgo cambia de forma pero no desaparece: entra una convocatoria nueva, la
    gráfica la incorpora sola y el texto sigue hablando de las de antes.
    """
    anios = sorted(_excluidas_por_anio())
    texto = _modal("Causas de exclusión más frecuentes (EELL)")
    faltan = [a for a in (anios[0], anios[-1]) if str(a) not in texto]
    assert not faltan, (
        "La gráfica de causas suma las convocatorias de "
        f"{anios[0]} a {anios[-1]} y su modal no menciona "
        + ", ".join(map(str, faltan))
        + ". El rango del texto se ha quedado atrás respecto al de la gráfica."
    )


def test_el_texto_de_causas_nombra_su_rango_en_la_primera_frase():
    """Para que un texto atrasado se vea, en vez de colar.

    Mientras el rango aparezca de entrada, cualquiera que abra el modal nota
    que no corresponde. Enterrado en el tercer párrafo, no.
    """
    anios = sorted(_excluidas_por_anio())
    primer_parrafo = _modal("Causas de exclusión más frecuentes (EELL)").strip().split("</p>")[0]
    for a in (anios[0], anios[-1]):
        assert str(a) in primer_parrafo, (
            f"El modal de causas no nombra {a} en el primer párrafo. El rango "
            "va al principio para que un texto desactualizado salte a la vista."
        )


def test_los_dos_modales_avisan_de_que_hay_que_actualizarlos():
    """Un texto a mano sobre una gráfica que crece sola necesita el aviso al
    lado, como ya lo lleva la nota de entidades recurrentes."""
    for titulo in (MODAL_FUERA, "Causas de exclusión más frecuentes (EELL)"):
        ini = JS.index(f"configurarModal(instancia, '{titulo}'")
        contexto = JS[max(0, ini - 900):ini]
        assert "Última actualización" in contexto, (
            f"Al modal «{titulo}» le falta el comentario de mantenimiento que "
            "recuerda que su texto va a mano y hay que reescribirlo con cada "
            "resolución nueva."
        )


# ── Las tres series de la gráfica ────────────────────────────────────────
# La gráfica pasó de una barra roja por año a tres, con los colores de los
# estados del buscador. Eso le dio dos puntos frágiles nuevos: los nombres de
# campo que lee del endpoint general, y los colores, que antes estaban escritos
# a mano en el JS. Ninguno de los dos da error si se rompe — la gráfica pinta
# ceros, o barras transparentes.

SCHEMAS = (RAIZ / "backend/app/schemas.py").read_text(encoding="utf-8")
CSS = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")

ESTADOS = {
    "excluidas":        ("excluida",        "--estado-excluida"),
    "desistidas":       ("desistida",       "--estado-desistida"),
    "no_beneficiarias": ("no_beneficiaria", "--estado-no-beneficiaria"),
}


def _bloque_grafica():
    ini = JS.index("function poblarGraficoFueraAnio")
    return JS[ini:JS.index("\nfunction ", ini + 10)]


@pytest.mark.parametrize("campo", sorted(ESTADOS))
def test_la_grafica_lee_campos_que_el_backend_sirve(campo):
    """Si alguien renombra un campo del esquema, esa barra se queda a cero sin
    avisar: `f[clave] || 0` no distingue «cero» de «no existe»."""
    assert campo in _bloque_grafica(), f"la gráfica ya no lee {campo}"
    assert f"{campo}:" in SCHEMAS, (
        f"la gráfica lee `{campo}` y el esquema del backend ya no lo sirve con "
        "ese nombre: la barra se pintaría a cero."
    )


@pytest.mark.parametrize("campo", sorted(ESTADOS))
def test_los_colores_salen_del_css_y_no_del_javascript(campo):
    """Mismo color = mismo significado en toda la web. Los badges del buscador
    los definen en `--estado-*`; la gráfica los lee de ahí en vez de copiar el
    hexadecimal, que es como se desincronizan."""
    _, variable = ESTADOS[campo]
    assert f"{variable}:" in CSS, f"{variable} ya no existe en styles.css"
    estado = variable.replace("--estado-", "")
    assert f"colorEstado('{estado}'" in JS, (
        f"el color de «{estado}» ya no sale de {variable}. Si se vuelve a "
        "escribir el hexadecimal a mano, la gráfica y los badges del buscador "
        "pueden acabar diciendo lo mismo con colores distintos."
    )


def test_la_grafica_no_se_pinta_desde_el_endpoint_de_eell():
    """`/estadisticas/eell` solo trae las excluidas (`exclusiones.por_anio`).
    Las tres series necesitan el endpoint general, y pintarla desde el otro
    dejaría dos barras vacías sin error ninguno."""
    assert "poblarGraficoFueraAnio(anios)" in JS, (
        "la gráfica ya no se pinta desde las filas por año del endpoint general"
    )
    assert "poblarGraficoExclusionesAnio" not in JS, (
        "ha vuelto la versión de una sola serie, que se alimentaba de "
        "`exclusiones.por_anio` y solo sabe de excluidas"
    )


def test_el_texto_da_las_cifras_de_las_admitidas_sin_presupuesto():
    """Es la barra más alta de la gráfica todos los años y el hallazgo del
    bloque: si el texto no las nombra, la ámbar queda sin explicar."""
    texto = _modal(MODAL_FUERA)
    presentes = _numeros(texto)
    faltan = {a: n for a, n in sorted(_por_estado("no_beneficiaria").items())
              if n not in presentes}
    assert not faltan, (
        "El modal no contiene las cifras de admitidas sin presupuesto: "
        + ", ".join(f"{a} → {n}" for a, n in faltan.items())
    )


def test_el_texto_nombra_las_tres_series():
    """Tres colores sin explicación no son un dato, son un adorno."""
    texto = _modal(MODAL_FUERA).lower()
    for palabra in ("inadmitidas", "desistida", "sin presupuesto"):
        assert palabra in texto, f"el modal no explica la serie «{palabra}»"
    for color in ("rojo", "gris", "ámbar"):
        assert color in texto, (
            f"el modal no dice qué significa el color {color}; la leyenda da el "
            "nombre, pero el texto es el que cuenta la diferencia entre ellos"
        )
