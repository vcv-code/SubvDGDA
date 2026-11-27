"""
Que la portada no se quede en un año viejo sin avisar.

ESTE FICHERO EXISTE POR UN FALLO REAL. `home.js` tenía
`const ANIOS = [2021, 2022, 2023, 2024, 2025]`, y al cargar EELL 2026 los KPIs,
la tasa de éxito y la tabla de convocatorias lo incluyeron enseguida —salen de
la API— mientras las dos gráficas que usaban esa lista siguieron dibujando
hasta 2025. No hubo error, ni hueco, ni nada raro: una gráfica a la que le falta
el último año parece una gráfica normal. Lo vio la usuaria mirando la página,
que es exactamente lo que un test debería haber evitado.

Lo de abajo no comprueba el aspecto de las gráficas, sino la causa: que los años
se deduzcan de los datos y que las comparaciones entre años no mezclen
convocatorias que no son comparables.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOME_JS = (RAIZ / "frontend/js/home.js").read_text(encoding="utf-8")


def _sin_comentarios(js):
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", js)


def test_no_hay_listas_de_anios_escritas_a_mano():
    """El fallo original, tal cual: una lista literal de años en el código.

    Se busca en el código efectivo, no en los comentarios, porque el comentario
    que explica el fallo cita precisamente la lista que lo causaba.
    """
    codigo = _sin_comentarios(HOME_JS)
    literales = re.findall(r"\[\s*20\d\d\s*(?:,\s*20\d\d\s*)+\]", codigo)
    assert not literales, (
        f"hay una lista de años escrita a mano en home.js: {literales}. "
        "Los años tienen que salir de los datos (aniosDe), o las gráficas se "
        "quedarán en el año viejo sin que nada falle")


def test_los_graficos_deducen_los_anios_de_los_datos():
    """Las dos gráficas que se quedaron atrás son estas."""
    assert "function aniosDe(" in HOME_JS
    for grafico in ("crearGraficoLinea", "crearGraficoBarras"):
        i = HOME_JS.index(f"function {grafico}(")
        cuerpo = HOME_JS[i:i + 900]
        assert "aniosDe(" in cuerpo, (
            f"{grafico} ya no deduce los años de los datos que recibe")


def test_la_comparacion_entre_anios_no_mezcla_lineas_distintas():
    """El otro fallo del mismo día, y más dañino porque sí se veía: el badge
    de los KPIs comparaba el último año contra el anterior sumando todas las
    líneas. Como EPA y EELL no se resuelven a la vez, al cargar EELL 2026
    —con la convocatoria de protectoras aún sin resolver— la portada anunciaba
    «↓ 47 % vs 2025», que cualquiera lee como un recorte de las ayudas.

    Ahora solo se comparan los tipos presentes en los dos años, y si eso deja
    alguno fuera el propio badge lo dice.
    """
    i = HOME_JS.index("function mostrarTendencias(")
    cuerpo = HOME_JS[i:HOME_JS.index("\n}", i)]
    assert "comunes" in cuerpo, (
        "mostrarTendencias ya no restringe la comparación a los tipos de "
        "convocatoria presentes en ambos años")
    assert "solo ${" in cuerpo or "solo " in cuerpo, (
        "la comparación parcial ya no se advierte en el badge")


def test_hay_un_rosco_por_cada_linea():
    """Uno solo mezclaba dos repartos casi opuestos.

    Las protectoras aportan más solicitudes y conceden en torno al 74 %, así que
    teñían de verde el conjunto y tapaban que en los ayuntamientos el trozo
    dominante es el naranja de quien cumple y se queda sin presupuesto. El
    promedio de los dos no describe a ninguno.
    """
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    for ident in ("home-grafico-donut", "home-grafico-donut-eell"):
        assert f'id="{ident}"' in index, f"falta el canvas {ident}"
        assert f"'{ident}'" in HOME_JS, f"el JS no pinta {ident}"
    assert "pintar('home-grafico-donut'" in HOME_JS and "'epa'" in HOME_JS, (
        "los roscos ya no se pintan uno por tipo de convocatoria")


def test_los_roscos_y_las_tasas_miran_la_ultima_convocatoria():
    """No el acumulado de todos los años, y la diferencia no es cosmética.

    En protectoras, hasta 2023 no existía el corte por presupuesto: cobraban
    todas las que cumplían. Sumando los cinco años sale un 74 % de concesión
    que mezcla ese régimen con el actual; mirando solo la última convocatoria
    resuelta sale el 53 %, que es lo que le pasa hoy a quien solicita. Los tres
    primeros años compensaban a los dos últimos.
    """
    assert HOME_JS.count("const ultimaDe = (tipo) => porAnio") == 2, (
        "la tasa o los roscos han vuelto a acumular todos los años")
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    for ident in ("donut-epa-anio", "donut-eell-anio",
                  "tasa-epa-anio", "tasa-eell-anio"):
        assert f'id="{ident}"' in index, (
            f"falta {ident}: sin el año a la vista, la cifra parece el total "
            "histórico y no lo es")


def test_la_tasa_de_concesion_va_separada_por_linea():
    """Mismo motivo que los roscos, y aquí era más llamativo: la cifra conjunta
    daba 35 %, cuando una línea anda por el 74 % y la otra por el 4,6 %."""
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    for ident in ("tasa-epa-exito", "tasa-epa-fracaso",
                  "tasa-eell-exito", "tasa-eell-fracaso"):
        assert f'id="{ident}"' in index, f"falta la cifra {ident}"
    assert "home-tasa-exito" not in index, (
        "sigue el id de la tasa global; esa cifra mezclaba las dos líneas")


def test_los_porcentajes_pequenos_no_se_redondean_a_entero():
    """El 4,6 % de concesión de las entidades locales redondea a «5 %», y ahí se
    pierde justo lo que hay que ver. Por debajo del 10 % se da un decimal."""
    assert "< 10" in HOME_JS and "toFixed(1)" in HOME_JS


def test_el_eje_de_recuentos_no_abrevia_los_miles():
    """El eje llegó a marcar «2 K» en 1.500 y otra vez en 2.000, porque la
    abreviatura redondeaba a entero. Una escala con dos marcas iguales no se
    puede leer, así que los recuentos van sin abreviar."""
    codigo = _sin_comentarios(HOME_JS)
    assert "formatearEjeY" not in codigo, (
        "ha vuelto el formateador que abreviaba los ejes; si hace falta "
        "abreviar, que no redondee a entero o repetirá etiquetas")
    assert "callback: (v) => formatearNumero(v)" in codigo, (
        "el eje de recuentos ya no usa formatearNumero")


def test_los_anios_incompletos_se_marcan_y_se_explican():
    """Marcar la barra en claro no basta: hay que decir QUÉ falta, o el lector
    supone lo que quiera."""
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    assert "function aniosIncompletos" in HOME_JS
    assert "function avisoIncompletos" in HOME_JS
    assert 'id="nota-grafico-linea"' in index
    assert "todavía no está resuelta" in HOME_JS


def test_el_cero_no_se_pinta_como_subida():
    """Un 0,0 % con flecha verde dice que algo ha subido cuando no ha pasado
    nada. Y es el caso real: el crédito de las entidades locales fue el mismo
    en 2025 que en 2026, 1.950.000 € clavados."""
    assert "tendencia-badge--igual" in HOME_JS
    assert "sin variación" in HOME_JS
    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    assert ".tendencia-badge--igual" in css, "la clase no tiene estilo definido"


def test_el_badge_admite_la_coletilla():
    """Si `mostrarTendencia` pierde el parámetro, la advertencia se calcula y
    no se pinta: el porcentaje engañoso vuelve, y en silencio."""
    assert re.search(r"function mostrarTendencia\([^)]*nota", HOME_JS), (
        "mostrarTendencia ya no recibe la coletilla de comparación parcial")
