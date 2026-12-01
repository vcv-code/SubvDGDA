"""
La página de EPAs: las tres barras por año y el bloque «Admitidas, pero sin
presupuesto».

POR QUÉ SE AÑADIÓ ESTO. La página de EPAs contaba quién recibía ayuda y quién
quedaba excluido, pero no el cambio más importante que ha tenido esta
convocatoria: **hasta 2023 no sobraba nadie**. Toda protectora que superaba los
requisitos cobraba. En 2024 aparecen 230 solicitudes admitidas sin dinero y en
2025 son 279, un tercio de las presentadas. Eso no estaba en ninguna parte.

LA DIFERENCIA CON EELL, QUE ES LA TRAMPA DE ESTE FICHERO. El corte de EPA va
**por línea de actuación**: animales abandonados y colonias felinas se puntúan
y se cortan por separado, con notas distintas (en 2025, 55 y 35). Por eso el
umbral llega en `por_linea` y el campo `umbral` viene SIEMPRE vacío. Quien
copie el bloque de EELL tal cual se quedará sin ninguna nota de corte en toda
la página, y sin dar error: simplemente no sale la frase.
"""
import re
from pathlib import Path

import pytest

from backend.app.models import Beneficiario, Concesion, Convocatoria, Solicitud

RAIZ = Path(__file__).resolve().parent.parent
HTML = (RAIZ / "frontend/estadisticas-epas.html").read_text(encoding="utf-8")
JS = (RAIZ / "frontend/js/estadisticas-epas.js").read_text(encoding="utf-8")
CSS = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")


def _bloque():
    """El marcado del bloque, sin el comentario que lo precede."""
    marca = HTML.index("FILA 5: ADMITIDAS PERO SIN PRESUPUESTO")
    ini = HTML.index('<div class="card-grafico', marca)
    return HTML[ini:HTML.index("<!-- /fila 5 sin presupuesto -->")]


def _funcion(nombre):
    """El cuerpo de la función, hasta su llave de cierre en la columna 0.

    Se corta ahí y no en la siguiente `function` porque entre una y otra hay
    comentarios de cabecera, y esos sí citan años a propósito («la barra ámbar
    no existe hasta 2024»). Meterlos en el corte haría fallar al test que
    prohíbe años escritos a mano DENTRO del código.
    """
    ini = JS.index(f"function {nombre}")
    return JS[ini:JS.index("\n}\n", ini) + 3]


# ── El bloque y sus anclas ───────────────────────────────────────────────

def test_el_bloque_y_sus_anclas_existen():
    """Si el id cambia en uno de los dos ficheros el bloque se queda mudo sin
    dar ningún error: `getElementById` devuelve null y se sale por la puerta
    de atrás."""
    bloque = _bloque()
    for ident in ("sin-credito-lista", "sin-credito-cierre"):
        assert f'id="{ident}"' in bloque, f"falta el id {ident} en el HTML"
        assert f"'{ident}'" in JS, f"el JS ya no busca {ident}"


def test_el_bloque_no_lleva_estilos_en_linea():
    assert 'style="' not in _bloque()


def test_las_clases_del_bloque_tienen_estilo():
    for clase in set(re.findall(r'class="([^"]+)"', _bloque())):
        for nombre in clase.split():
            assert f".{nombre}" in CSS, f"falta .{nombre} en styles.css"


def test_no_hay_cifras_escritas_a_mano_en_el_bloque():
    """Todo sale de la API. Un número aquí es un número que algún día dejará
    de cuadrar con la gráfica de al lado."""
    texto = re.sub(r"<[^>]+>", " ", _bloque())
    assert not re.search(r"\d", texto), (
        "hay cifras escritas a mano en el bloque de admitidas sin presupuesto"
    )


# ── Lo que diferencia a EPA de EELL ──────────────────────────────────────

def test_la_nota_de_corte_se_lee_por_linea_de_actuacion():
    """`umbral` está SIEMPRE vacío en EPA. Quien copie el bloque de EELL se
    queda sin ninguna nota de corte y sin enterarse."""
    cuerpo = _funcion("poblarSinCredito")
    assert "por_linea" in cuerpo, (
        "el bloque de EPA no lee `por_linea`: el corte de esta convocatoria va "
        "por línea de actuación (animales abandonados y colonias felinas tienen "
        "notas distintas) y `umbral` viene siempre vacío"
    )
    assert "NOMBRE_LINEA" in JS, (
        "los nombres de línea en bruto (`animales_abandonados`) se pintarían tal cual"
    )


def test_los_anios_sin_corte_lo_dicen_en_vez_de_dejar_un_hueco():
    """2021-2023 no tuvieron corte. Una celda vacía se lee como dato que falta,
    y aquí el dato ES que no hubo corte: es el hallazgo del bloque."""
    cuerpo = _funcion("poblarSinCredito")
    assert "hubo_corte" in cuerpo
    assert "No hubo corte" in cuerpo


def test_el_cierre_comprueba_los_datos_antes_de_afirmar_nada():
    """La frase dice «hasta X no sobraba nadie». Si algún año dejara de haber
    corte, o lo hubiera habido siempre, tiene que cambiar sola."""
    cuerpo = _funcion("poblarSinCredito")
    assert "sinCorte" in cuerpo, (
        "el cierre del bloque ya no comprueba qué años no tuvieron corte antes "
        "de afirmar que los hubo"
    )
    for anio in ("2021", "2022", "2023", "2024", "2025"):
        assert anio not in cuerpo, f"el año {anio} está escrito a mano en el cierre"


# ── La gráfica de tres barras ────────────────────────────────────────────

def test_la_grafica_no_se_pinta_desde_el_endpoint_de_epas():
    """`/estadisticas/epas` solo trae las excluidas. Pintarla desde ahí dejaría
    dos barras vacías sin ningún error."""
    assert "poblarGraficoFueraAnio(anios)" in JS
    assert "poblarGraficoExclusionesAnio" not in JS, (
        "ha vuelto la versión de una sola serie, que solo sabe de excluidas"
    )


@pytest.mark.parametrize("campo,variable", [
    ("excluidas",        "--estado-excluida"),
    ("desistidas",       "--estado-desistida"),
    ("no_beneficiarias", "--estado-no-beneficiaria"),
])
def test_las_tres_series_leen_campos_y_colores_correctos(campo, variable):
    """Mismos colores que los badges del buscador y que la gráfica gemela de
    EELL: son las mismas tres situaciones y tienen que leerse igual."""
    cuerpo = _funcion("poblarGraficoFueraAnio")
    assert campo in cuerpo, f"la gráfica ya no lee {campo}"
    assert f"colorEstado('{variable.replace('--estado-', '')}'" in JS, (
        f"el color de {campo} ya no sale de {variable}"
    )


def test_la_lista_de_anios_escrita_a_mano_no_ha_vuelto():
    """Había un `const ANIOS = [2021…2025]` sin usar. Sin usar hoy, pero es la
    mina que ya explotó en la portada: en cuanto alguien lo usa, la página se
    queda clavada en el último año que alguien escribió."""
    assert not re.search(r"ANIOS\s*=\s*\[", JS), (
        "ha vuelto una lista de años escrita a mano a estadisticas-epas.js"
    )


# ── El texto del modal, contra los datos ─────────────────────────────────

@pytest.fixture
def db_epa_sin_corte(db):
    """Un año sin corte y otro con él, para comprobar que el bloque distingue."""
    c21 = Convocatoria(titulo_convoc="EPA 2021", tipo_convoc="epa",
                       anio_convocatoria=2021, periodo_meses=12)
    c25 = Convocatoria(titulo_convoc="EPA 2025", tipo_convoc="epa",
                       anio_convocatoria=2025, periodo_meses=12)
    db.add_all([c21, c25])
    db.flush()
    b = Beneficiario(cif="G90000001", nombre="Protectora X", tipo_benef="asociacion")
    db.add(b)
    db.flush()
    s1 = Solicitud(id_convoc=c21.id_convoc, id_benef=b.id_benef,
                   num_expediente="P1", estado="concedida", puntuacion=50)
    s2 = Solicitud(id_convoc=c25.id_convoc, id_benef=b.id_benef,
                   num_expediente="P2", estado="concedida", puntuacion=60)
    s3 = Solicitud(id_convoc=c25.id_convoc, id_benef=b.id_benef,
                   num_expediente="P3", estado="no_beneficiaria", puntuacion=40)
    db.add_all([s1, s2, s3])
    db.flush()
    db.add_all([
        Concesion(id_solic=s1.id_solic, importe=3000.00, linea="animales_abandonados"),
        Concesion(id_solic=s2.id_solic, importe=4000.00, linea="animales_abandonados"),
    ])
    db.commit()


def test_el_endpoint_distingue_el_anio_sin_corte_del_que_lo_tiene(client, db_epa_sin_corte):
    """Es la base de todo el bloque: sin `hubo_corte` no se puede decir que en
    2021 cobró todo el mundo."""
    umbrales = {u["anio"]: u for u in client.get("/estadisticas/").json()["umbrales"]
                if u["tipo"] == "epa"}
    assert umbrales[2021]["hubo_corte"] is False
    assert umbrales[2025]["hubo_corte"] is True


def test_el_modal_da_las_cifras_reales_de_excluidas():
    """Las dos que tenía mal (decía 59 en 2022 y 13 en 2023, y son 58 y 12) no
    las cazó ninguna prueba: las encontró una lectura a mano. Esto es para que
    la próxima vez no haga falta."""
    dataset = RAIZ / "data/final/dataset_unificado.json"
    if not dataset.exists():
        pytest.skip("no hay dataset generado en este entorno")
    import json
    from collections import Counter
    registros = json.loads(dataset.read_text(encoding="utf-8"))
    por_anio = Counter(r["anio"] for r in registros
                       if r.get("tipo") == "epa" and r.get("estado") == "excluida")

    marca = "configurarModal(instancia, 'Quién se queda sin ayuda (EPA)', `"
    ini = JS.index(marca) + len(marca)
    texto = JS[ini:JS.index("`", ini)].replace("&nbsp;", " ").replace(".", "")
    numeros = {int(n) for n in re.findall(r"\b\d+\b", texto)}

    faltan = {a: n for a, n in sorted(por_anio.items()) if n not in numeros}
    assert not faltan, (
        "El modal de EPA no contiene estas cifras de excluidas: "
        + ", ".join(f"{a} → {n}" for a, n in faltan.items())
    )
