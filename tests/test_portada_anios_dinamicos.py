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

    # Un rótulo de año por línea: está encima del rosco Y de los dos
    # porcentajes, que son el mismo dato. Lo que no puede faltar es que el año
    # se vea, o la cifra se lee como el total histórico.
    for mitad, tipo in zip(_mitades(index), ("epa", "eell")):
        assert f'id="donut-{tipo}-anio"' in mitad, (
            f"falta el rótulo del año de {tipo.upper()}: sin él la cifra parece "
            "el total histórico y no lo es")
        assert f'id="tasa-{tipo}-exito"' in mitad, (
            f"el rótulo del año de {tipo.upper()} ha quedado separado de los "
            "porcentajes que fecha")
    assert "Convocatoria de" in HOME_JS, (
        "el rótulo ha vuelto a ser el año pelado; suelto encima del rosco no "
        "dice de qué es")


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




def test_el_abreviador_de_ejes_no_redondea_con_toFixed():
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    for nombre in ("estadisticas-eell", "estadisticas-epas"):
        js = (raiz / f"frontend/js/{nombre}.js").read_text(encoding="utf-8")
        if "function formatearEjeY" not in js:
            continue
        ini = js.index("function formatearEjeY")
        cuerpo = js[ini:js.index("\n}\n", ini)]
        assert "toFixed" not in cuerpo, (
            f"{nombre}.js abrevia el eje con toFixed: con un paso de 500 marca "
            "«2 K» en 1.500 y otra vez en 2.000, y además escribe «1.2 M» con "
            "punto decimal inglés. Usar toLocaleString('es-ES')."
        )
        assert "toLocaleString('es-ES'" in cuerpo


def test_la_portada_no_lleva_badge_de_tendencia():
    """Aquí hubo tres tests que vigilaban un badge que ya no existe, y vale la
    pena dejar dicho por qué se fue: el cálculo estaba bien y el dato no servía.

    «↓ 13,2 % vs 2025 (solo EELL)» comparaba un año con otro, pero el importe
    de cada año lo marca el crédito de la convocatoria —no la demanda— y los
    registros dependen de cuándo se resuelve cada línea. La coletilla «(solo
    EELL)» era la propia pastilla admitiendo que no comparaba lo mismo. Encima
    era lo único rojo de la portada: lo primero que transmitía la página era
    una alarma por algo que no es un hallazgo.

    Si alguna vez vuelve, que sea una decisión y no un descuido.
    """
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    hero = index[index.index('id="metricas-grid"'):index.index('id="seccion-convocatorias"')]
    assert "tendencia-badge" not in hero, (
        "ha vuelto un badge de tendencia a la portada"
    )
    assert "mostrarTendencia" not in HOME_JS, (
        "home.js vuelve a calcular tendencias; si el badge no está, el cálculo "
        "sobra, y si está, hay que releer por qué se quitó"
    )
    # La tasa de concesión de EPA sí es comparable entre años y conserva el
    # suyo: lo que se retira es la comparación de importes y de volumen.
    epas = (RAIZ / "frontend/estadisticas-epas.html").read_text(encoding="utf-8")
    assert "tendencia-badge" in epas, (
        "se ha arrastrado por delante el badge de la tasa de concesión de EPA, "
        "que sí compara algo comparable"
    )


def test_las_tarjetas_de_la_portada_dicen_lo_que_cuentan(client, db):
    """Dos etiquetas decían otra cosa que el número que tenían debajo.

    · «Registros totales — Convocatorias y concesiones (EPA + EELL)» sobre
      7.538, cuando hay 10 convocatorias y 2.659 concesiones. El número son
      las solicitudes.
    · «Entidades únicas» sobre 3.361, sin decir si son las que piden o las que
      cobran. Son las que piden: han recibido ayuda alguna vez 1.263.

    Ninguna de las dos daba error, y las dos llevaban meses puestas. El test
    ata la etiqueta al dato montando solicitudes de los dos tipos y de los dos
    estados, de forma que si el backend cambiara lo que cuenta, la frase de la
    portada dejaría de ser cierta y esto lo vería.
    """
    from backend.app.models import Beneficiario, Convocatoria, Solicitud, Concesion

    conv = Convocatoria(num_convoc="1", titulo_convoc="C", tipo_convoc="epa",
                        anio_convocatoria=2025)
    db.add(conv); db.flush()
    a = Beneficiario(nombre="A", cif="G1", tipo_benef="asociacion")
    b = Beneficiario(nombre="B", cif="G2", tipo_benef="asociacion")
    db.add_all([a, b]); db.flush()

    # Tres solicitudes de dos entidades, y solo UNA concedida.
    s1 = Solicitud(id_convoc=conv.id_convoc, id_benef=a.id_benef, estado="concedida")
    s2 = Solicitud(id_convoc=conv.id_convoc, id_benef=a.id_benef, estado="excluida")
    s3 = Solicitud(id_convoc=conv.id_convoc, id_benef=b.id_benef, estado="no_beneficiaria")
    db.add_all([s1, s2, s3]); db.flush()
    db.add(Concesion(id_solic=s1.id_solic, importe=100.0))
    db.commit()

    d = client.get("/estadisticas/").json()
    assert d["total_registros"] == 3, (
        "el número grande de la primera tarjeta no son las solicitudes; la "
        "etiqueta «Solicitudes presentadas» ha dejado de ser cierta"
    )
    assert d["entidades_unicas"] == 2, (
        "«Entidades solicitantes» no cuenta las que solicitan"
    )
    assert d["total_concedidas"] == 1, "cambia lo que significa «concedidas»"


def test_la_portada_no_llama_concesiones_a_las_solicitudes():
    """La frase que estuvo mal, atada por su lado del HTML."""
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    tarjeta = index[index.index('id="card-total"'):index.index('id="card-importe"')]
    texto = re.sub(r"<!--.*?-->", "", tarjeta, flags=re.S).lower()
    for palabra in ("concesion", "concedid", "convocatoria"):
        assert palabra not in texto, (
            f"la tarjeta de solicitudes vuelve a decir «{palabra}»: el número "
            "que tiene debajo son solicitudes, no eso"
        )

    # Tiene que estar en el RÓTULO, no en cualquier parte de la tarjeta: el
    # texto de respaldo del subtítulo también decía «solicitantes», y mientras
    # casara con él el test daba verde con el rótulo ya revertido. Pasó.
    tarjeta3 = index[index.index('id="card-entidades"'):]
    tarjeta3 = tarjeta3[:tarjeta3.index("</div>")]
    rotulo = re.search(r'class="card-metrica-verde__label">([^<]*)<', tarjeta3)
    assert rotulo, "la tarjeta de entidades ha perdido su rótulo"
    assert "solicitant" in rotulo.group(1).lower(), (
        f"el rótulo dice «{rotulo.group(1)}» y no que sean las que solicitan: "
        "así se lee como las que han cobrado, 3.361 en vez de 1.263"
    )


def test_la_portada_dice_cuantas_entidades_llegan_a_cobrar(client, db):
    """«Entidades solicitantes» se lee sin esfuerzo como «entidades que
    reciben», y son menos de la mitad: piden 3.361 y cobran 1.263.

    El dato no se puede deducir de los otros dos campos —una entidad puede
    haber pedido cinco veces y cobrado una— así que viene del backend. La
    fixture monta el caso que lo demuestra: dos entidades, tres solicitudes y
    una sola concedida.
    """
    from backend.app.models import Beneficiario, Convocatoria, Solicitud, Concesion

    conv = Convocatoria(num_convoc="9", titulo_convoc="C", tipo_convoc="epa",
                        anio_convocatoria=2025)
    db.add(conv); db.flush()
    a = Beneficiario(nombre="A", cif="G9", tipo_benef="asociacion")
    b = Beneficiario(nombre="B", cif="G8", tipo_benef="asociacion")
    db.add_all([a, b]); db.flush()
    s1 = Solicitud(id_convoc=conv.id_convoc, id_benef=a.id_benef, estado="concedida")
    s2 = Solicitud(id_convoc=conv.id_convoc, id_benef=a.id_benef, estado="excluida")
    s3 = Solicitud(id_convoc=conv.id_convoc, id_benef=b.id_benef, estado="no_beneficiaria")
    db.add_all([s1, s2, s3]); db.flush()
    db.add(Concesion(id_solic=s1.id_solic, importe=100.0))
    db.commit()

    d = client.get("/estadisticas/").json()
    assert d["entidades_con_ayuda"] == 1, (
        "la que pidió dos veces y cobró una tiene que contar UNA; si cuenta "
        "dos, la portada dirá que cobran más entidades de las que cobran"
    )
    assert d["entidades_con_ayuda"] < d["entidades_unicas"]

    js = (RAIZ / "frontend/js/home.js").read_text(encoding="utf-8")
    assert "entidades_con_ayuda" in js, "la portada no pinta el dato"
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    assert 'id="entidades-referencia"' in index, "falta el hueco donde va"


def test_el_importe_es_la_ultima_tarjeta():
    """El orden cuenta una historia: cuántas veces se pide, cuántas entidades
    hay detrás y cuánto se reparte. El importe va al final porque es el único
    que lleva referencia de escala —«unos 6 céntimos por habitante al año»— y
    esa es la idea con la que conviene que se quede quien lo lee.

    Si alguna vez se reordena, que sea una decisión."""
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    orden = re.findall(r'id="(card-total|card-entidades|card-importe)"', index)
    assert orden == ["card-total", "card-entidades", "card-importe"], (
        f"las tarjetas de la portada están en otro orden: {orden}"
    )


def test_el_desglose_de_solicitudes_suma_el_numero_grande():
    """Las dos líneas de la primera tarjeta tienen que sumar su total.

    Aquí sí vale sumar `por_anio`, al revés que en la tarjeta de entidades: se
    cuentan solicitudes, no entidades, y que una entidad repita año no estorba
    porque son solicitudes distintas. Confundir las dos reglas es el error que
    este test vigila — sumar `por_anio` para contar entidades da de más, y
    pedirle al backend un recuento sin duplicar para contar solicitudes da de
    menos.
    """
    js = HOME_JS[HOME_JS.index("solicitudes-desglose") - 1200:]
    assert "d.tipo === tipo" in js or "tipo === 'epa'" in js, (
        "el desglose de solicitudes ya no se saca de por_anio por tipo"
    )
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    tarjeta = index[index.index('id="card-total"'):index.index('id="card-entidades"')]
    respaldo = re.search(r'id="solicitudes-desglose">([^<]*)<', tarjeta)
    assert respaldo, "falta el hueco del desglose de solicitudes"
    assert not re.search(r"\d", respaldo.group(1)), (
        "el texto de respaldo lleva cifras: si la API falla, la portada "
        "afirmaría un reparto que nadie ha calculado"
    )
    assert "EPA" in respaldo.group(1) and "EELL" in respaldo.group(1), (
        "el respaldo ha perdido las siglas, que son lo único que explica qué "
        "son las dos líneas cuando no hay datos"
    )


def test_las_tres_tarjetas_cierran_con_su_dato_de_contraste(client, db):
    """Cada tarjeta acaba diciendo cuánto de ese número llega a algo.

    · Solicitudes → cuántas acabaron en concesión.
    · Entidades   → cuántas han recibido ayuda alguna vez.
    · Importe     → cuánto es por habitante.

    Sin esa tercera línea, los tres números grandes se leen hacia arriba: más
    solicitudes parece más ayuda, y no lo es.
    """
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    for hueco in ("solicitudes-referencia", "entidades-referencia",
                  "importe-por-habitante"):
        assert f'id="{hueco}"' in index, f"la portada ha perdido {hueco}"
        assert hueco in HOME_JS, f"nadie rellena {hueco}"

    # Y el dato de contraste de la primera sale del backend, no de una resta.
    d = client.get("/estadisticas/").json()
    assert "total_concedidas" in d


# El cierre de cada mitad: su `</div>` va a 24 espacios, los de dentro a más.
_FIN_MITAD = "\n                        </div>"


def _mitades(index):
    """Las dos columnas de la tarjeta de roscos, en orden EPA y EELL.

    Hay que acotar cada trozo por su cierre: partir solo por la apertura deja
    que la segunda mitad se lleve todo lo que viene detrás —la leyenda, el
    resto de la página— y entonces una comprobación de que algo NO está
    dentro de la mitad falla aunque esté bien. Pasó.
    """
    cuerpo = index[index.index('class="roscos-dos"'):]
    partes = cuerpo.split('<div class="roscos-dos__linea">')[1:3]
    assert len(partes) == 2, "la tarjeta de roscos ya no tiene dos mitades"
    return [trozo[:trozo.index(_FIN_MITAD)] for trozo in partes]


def test_cada_mitad_se_lee_entera_y_lo_común_va_una_sola_vez():
    """La fila de abajo ha pasado por tres formas y esta es la que se queda.

    Primero, dos tarjetas por MÉTRICA —los dos roscos en una, las cuatro cifras
    en otra—: para entender a las protectoras había que cruzar de una a otra.
    Luego, dos tarjetas por LÍNEA: se leían bien pero repetían entera la
    leyenda de los cuatro estados, que es idéntica.

    Ahora, una tarjeta partida: cada mitad lleva lo suyo y lo común va una vez.
    """
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")

    for mitad, (tipo, pagina) in zip(_mitades(index),
                                     (("epa", "estadisticas-epas.html"),
                                      ("eell", "estadisticas-eell.html"))):
        for pieza, que in ((f'id="tasa-{tipo}-exito"', "el porcentaje de concedidas"),
                           (f'id="tasa-{tipo}-fracaso"', "el de no concedidas"),
                           (f'id="tasa-{tipo}-pie"', "la nota con las cifras absolutas"),
                           (pagina, "el enlace a su página de estadísticas")):
            assert pieza in mitad, (
                f"a la mitad de {tipo.upper()} le falta {que}"
            )
        assert "leyenda-estados" not in mitad, (
            f"la leyenda ha vuelto a meterse dentro de la mitad de "
            f"{tipo.upper()}: es idéntica en las dos y va una sola vez"
        )

    # Cuatro bolitas, una por estado, y la leyenda entera una sola vez. Se
    # cuentan los modificadores y no la clase base porque cada bolita lleva
    # las dos ("leyenda-item__color leyenda-item__color--excluida"), así que
    # contar la base daría ocho sin que nada esté repetido.
    for estado in ("concedida", "no-beneficiaria", "excluida", "desistida"):
        assert index.count(f"leyenda-item__color--{estado}") == 1, (
            f"la bolita de «{estado}» no aparece exactamente una vez: la "
            f"leyenda es idéntica en las dos mitades y va una sola vez"
        )
    assert 'id="tasa-kpi-pie"' not in index, (
        "ha vuelto la nota compartida; cada mitad lleva la suya"
    )


def test_la_tarjeta_de_roscos_tiene_una_descarga_y_unas_conclusiones():
    """Un botón de cada cosa, y los dos por una razón distinta.

    La descarga fotografía la TARJETA entera —antes exportaba solo el lienzo
    del gráfico con `toBase64Image()` y salía un rosco de colores sin título,
    sin leyenda y sin la nota de la convocatoria: ilegible fuera de la
    página—, así que dos botones bajarían exactamente la misma imagen.

    Y `configurarModal` cuelga su botón de la tarjeta, de modo que llamarlo
    dos veces pondría dos preguntas idénticas una debajo de otra.
    """
    ini = HOME_JS.index("pintar('home-grafico-donut-eell'")
    bloque = HOME_JS[ini:HOME_JS.index("\n}", ini)]
    assert bloque.count("configurarDescarga(") == 1, (
        "hay más de un botón de descarga para la misma tarjeta"
    )
    assert bloque.count("configurarModal(") == 1, (
        "hay más de un botón de conclusiones en la misma tarjeta"
    )
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    assert 'id="btn-dl-roscos"' in index
    for viejo in ('id="btn-dl-donut-epa"', 'id="btn-dl-donut-eell"'):
        assert viejo not in index, (
            f"vuelve a haber un botón por mitad ({viejo}); los dos bajarían "
            "la misma imagen"
        )


def test_las_descargas_de_graficas_fotografian_la_tarjeta_entera():
    """`toBase64Image()` exporta el lienzo y nada más.

    El PNG salía perfecto —nitidez, colores— y era un rosco de colores sin
    título, sin leyenda y sin la nota que dice de qué convocatoria es. Y una
    imagen se reenvía justo fuera de la página que la explicaba.
    """
    for nombre in ("home.js", "estadisticas-epas.js", "estadisticas-eell.js"):
        js = (RAIZ / "frontend" / "js" / nombre).read_text(encoding="utf-8")
        cuerpo = re.search(
            r"function configurarDescarga\(.*?\n\}", js, re.S).group(0)
        assert "descargarTarjetaPng" in cuerpo, (
            f"{nombre} vuelve a exportar solo el lienzo del gráfico"
        )
        assert "closest('.card-grafico')" in cuerpo, (
            f"{nombre} no fotografía la tarjeta que contiene el gráfico"
        )

    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    assert ".captura-png--en-foto .btn-descargar-png" in css, (
        "los botones saldrían dibujados dentro de la imagen"
    )

def test_la_leyenda_va_a_dos_columnas_solo_en_pantalla_ancha():
    """Cuatro estados en una columna dejaban media tarjeta vacía a la derecha.

    La regla va con `min-width` y no con `max-width` a propósito: en móvil cada
    texto necesita la línea entera («No beneficiaria: puntuación válida, pero
    sin presupuesto suficiente» no cabe en media pantalla), así que la columna
    única es el caso por defecto y las dos columnas son la excepción.
    """
    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")

    assert "leyenda-estados--dos-columnas" in index, (
        "la leyenda de los roscos ha perdido el reparto en dos columnas"
    )
    bloque = re.search(
        r"@media \(min-width: 600px\) \{\s*\.leyenda-estados--dos-columnas \{([^}]*)\}",
        css)
    assert bloque, (
        "la regla de dos columnas ya no está dentro de un `min-width`: si "
        "fuera `max-width`, el móvil partiría los textos y el escritorio "
        "volvería a la columna única"
    )
    assert "grid-template-columns" in bloque.group(1)


def test_el_boton_de_conclusiones_no_ocupa_todo_el_ancho():
    """`inline-flex` no basta cuando el padre es un flex en columna: sin
    `align-self`, el botón se estira de lado a lado y la pregunta queda
    perdida en medio de una pastilla casi vacía."""
    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    regla = re.search(r"\.card-grafico__trigger \{([^}]*)\}", css)
    assert regla, "ha desaparecido el estilo del botón de conclusiones"
    assert "align-self: center" in regla.group(1), (
        "el botón vuelve a estirarse a todo el ancho de la tarjeta"
    )


def test_nadie_mas_fija_el_tamano_de_los_porcentajes():
    """El fallo que no da error y encima no se ve: una regla huérfana ganando.

    Al rehacer la fila de roscos, `.tasa-kpi-item .card-grafico__numero
    { font-size: 5.5rem }` se quedó sin marcado pero siguió en el fichero
    —más abajo que la regla nueva y con la misma especificidad—, así que
    ganaba. Bajar el tamaño en la regla nueva no hacía absolutamente nada: el
    síntoma no fue un error, fue «no se nota».

    La regla general que ata este test: el tamaño del número grande se decide
    en DOS sitios y solo dos, el valor por defecto y el de los roscos.
    """
    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    sin_comentarios = re.sub(r"/\*[\s\S]*?\*/", "", css)

    reglas = [
        (m.group(1).strip(), re.search(r"font-size:\s*([^;]+)", m.group(2)).group(1).strip())
        for m in re.finditer(r"([^{}]*card-grafico__numero[^{}]*)\{([^}]*)\}", sin_comentarios)
        if "font-size" in m.group(2)
    ]
    selectores = sorted(sel for sel, _ in reglas)
    assert selectores == [".card-grafico__numero",
                          ".rosco-tasa__cifras .card-grafico__numero"], (
        f"hay reglas de más fijando el tamaño del número: {selectores}. Si una "
        "va por detrás con la misma especificidad, gana en silencio"
    )


def test_no_quedan_restos_de_la_maqueta_vieja_de_roscos():
    """Las clases de las dos maquetas anteriores se quedaron sin marcado.

    CSS huérfano no rompe nada hasta que coincide con un selector nuevo y le
    gana, que es justo lo que pasó con los porcentajes.
    """
    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    sin_comentarios = re.sub(r"/\*[\s\S]*?\*/", "", css)
    html = "".join((RAIZ / "frontend" / n).read_text(encoding="utf-8")
                   for n in ("index.html",))
    for muerta in (".tasa-kpi", ".donut-par", ".card-grafico--col"):
        assert muerta not in sin_comentarios, (
            f"vuelve a haber CSS de `{muerta}`, de la maqueta anterior de los "
            "roscos; si nadie lo usa, sobra, y si alguien lo usa hay que mirar "
            "qué regla está ganando"
        )
        assert muerta.lstrip(".") not in html


def test_el_guion_del_ano_lo_pone_el_css_y_no_el_javascript():
    """Un guion colgando de un rótulo sin nada detrás.

    El año va a continuación de «Protectoras (EPA)», separado por un guion
    gris. Si ese guion se escribiera en el HTML o se concatenara en el texto,
    un rosco que no llegara a pintarse dejaría «Protectoras (EPA) –» con el
    guion suelto. Con `:not(:empty)::before` el guion solo existe cuando hay
    año que separar.
    """
    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")

    assert ".roscos-dos__anio:not(:empty)::before" in css, (
        "el guion del año ya no depende de que haya año"
    )
    for tipo, etiqueta in (("epa", "Protectoras (EPA)"),
                           ("eell", "Entidades locales (EELL)")):
        assert f'{etiqueta}<span class="roscos-dos__anio" id="donut-{tipo}-anio">' in index, (
            f"el año de {tipo.upper()} ya no va en la misma línea que su rótulo"
        )
    assert "Convocatoria de" in HOME_JS, (
        "el JS ha dejado de escribir la frase del año"
    )
    assert "– Convocatoria" not in HOME_JS and "- Convocatoria" not in HOME_JS, (
        "el guion se ha colado en el texto que escribe el JS; ahí no puede ir, "
        "porque entonces sale aunque no haya año"
    )


def test_la_leyenda_del_png_no_queda_desalineada():
    """Las bolitas quedaban por encima del texto en la foto.

    Misma causa que los badges de la ficha: html2canvas apoya la línea de
    texto más abajo que el navegador, así que un `align-items: center` que en
    pantalla cuadra, en la imagen no. Y la imagen sale bien de todo lo demás.
    """
    css = (RAIZ / "frontend/css/styles.css").read_text(encoding="utf-8")
    assert ".captura-png--en-foto .leyenda-item__color" in css, (
        "sin esta corrección, las bolitas de la leyenda vuelven a salir altas"
    )


def test_la_linea_de_concesiones_dice_de_cuando_es():
    """2659 de 7538 invita a calcular un 35 %, y ese 35 % no es de hoy.

    Mezcla seis años, y en los primeros las protectoras cobraban casi todas
    porque el corte por presupuesto no empieza hasta 2024. Las tasas de hoy,
    53 % y 3,2 %, están en la tarjeta de los roscos. El número no es falso: lo
    que faltaba era decir de cuándo es, igual que «sin duplicados entre años»
    acota el de la tarjeta de al lado.

    El año sale de los datos, no escrito a mano: el día que entre una
    convocatoria anterior a 2021, la frase se corrige sola.
    """
    assert "acabaron en concesión desde ${" in HOME_JS, (
        "la línea de concesiones ha perdido el periodo, o lo lleva escrito a "
        "mano en vez de sacarlo de los datos"
    )
    i = HOME_JS.index("solicitudes-referencia")
    bloque = HOME_JS[i:i + 500]
    assert "aniosSol[0]" in bloque or "aniosDe(" in bloque, (
        "el año de la frase no viene de los datos"
    )
    assert not re.search(r"concesión desde 20\d\d", HOME_JS), (
        "el año está escrito a mano dentro de la frase"
    )
