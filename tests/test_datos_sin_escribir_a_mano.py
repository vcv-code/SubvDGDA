"""
Cifras que no deben estar escritas en el HTML, y el top acumulado de EPA.

Por qué existe este fichero
---------------------------
Todo lo que se comprueba aquí nació del mismo fallo repetido: una cifra o un
año escritos a mano en la página mientras el dato de verdad lo elige la API.
No falla nada, no hay error en consola y nadie se entera; simplemente la
página empieza a contar algo que ya no es cierto. Ha pasado tres veces:

· La portada anunciaba un rango de años fijo.
· La nota del asterisco de EELL decía 5 entidades recurrentes cuando el KPI,
  ya dinámico, decía 14.
· El modal de causas de EELL explicaba 2025 mientras la gráfica pintaba 2026,
  porque el año lo decide `causas_anio`.

Los dos últimos tests van por otra cosa: la gráfica de top beneficiarios de
EPA prometía «importe acumulado» en el subtítulo y pintaba el top de un solo
año. De los diez nombres del top de 2025 solo dos están en el acumulado, así
que no era un matiz de redacción.
"""
import re
from pathlib import Path

import pytest

from backend.app.models import Beneficiario, Concesion, Convocatoria, Solicitud

RAIZ = Path(__file__).parent.parent
FRONT = RAIZ / "frontend"


def _pagina(nombre):
    return (FRONT / nombre).read_text(encoding="utf-8")


def _js(nombre):
    return (FRONT / "js" / nombre).read_text(encoding="utf-8")


# ── El rango de años de la cabecera ──────────────────────────────────────
def test_las_dos_paginas_de_estadisticas_no_llevan_el_rango_de_anios_escrito():
    """El subtítulo decía «(2021–2025)» y «(2023–2026)» a mano.

    En cuanto entra una convocatoria nueva, la cabecera anuncia un periodo
    que ya no es el que muestran los gráficos.
    """
    for pagina in ("estadisticas-epas.html", "estadisticas-eell.html"):
        html = _pagina(pagina)
        intro = re.search(r'class="bloque-subtitulo".*?</p>', html, re.S)
        assert intro, f"{pagina}: no encuentro el subtítulo de la cabecera"
        assert not re.search(r"\d{4}\s*[–-]\s*\d{4}", intro.group(0)), (
            f"{pagina}: el subtítulo lleva un rango de años escrito a mano. "
            "Debe ponerlo el JS con mostrarRangoAnios()."
        )
        assert 'id="rango-anios"' in html, (
            f"{pagina}: falta el hueco donde el JS escribe el rango."
        )


def test_el_js_de_las_dos_paginas_escribe_el_rango():
    for js in ("estadisticas-epas.js", "estadisticas-eell.js"):
        fuente = _js(js)
        assert "function mostrarRangoAnios" in fuente, f"{js}: falta la función"
        # Y que se llame de verdad, no solo que exista.
        llamadas = fuente.count("mostrarRangoAnios(")
        assert llamadas >= 2, (
            f"{js}: mostrarRangoAnios está definida pero no se llama."
        )


def test_las_metas_no_prometen_un_periodo_cerrado():
    """Una meta no puede ser dinámica para un rastreador, así que se dice
    «desde 2021» en lugar de «2021–2025»: así no caduca."""
    for pagina in ("estadisticas-epas.html", "estadisticas-eell.html"):
        html = _pagina(pagina)
        for meta in re.findall(r"<meta[^>]+>", html):
            if "description" not in meta:
                continue
            assert not re.search(r"\d{4}\s*[–-]\s*\d{4}", meta), (
                f"{pagina}: esta meta promete un periodo cerrado y caducará: {meta}"
            )


# ── La nota del asterisco de EELL ────────────────────────────────────────
def test_la_nota_de_recurrencia_no_lleva_cifras_escritas():
    """Las cifras y el KPI salían de sitios distintos y se descuadraron.

    Los NOMBRES sí van a mano, y eso es correcto: en la base están en
    mayúsculas y sin acentos («DIPUTACION DE CUENCA»), así que generarlos
    escribiría «Diputacion» y «de el Carpio de Tajo». Por eso aquí solo se
    mira el trozo que el JS rellena.
    """
    html = _pagina("estadisticas-eell.html")
    hueco = re.search(r'<span id="nota-recurrencia">(.*?)</span>', html, re.S)
    assert hueco, "falta el span id=nota-recurrencia"
    assert not re.search(r"\d", hueco.group(1)), (
        "el texto de respaldo de la nota lleva cifras; si la petición falla, "
        f"la página afirmaría algo sin haberlo calculado: {hueco.group(1).strip()!r}"
    )


def test_el_js_genera_la_nota_de_recurrencia():
    fuente = _js("estadisticas-eell.js")
    assert "function poblarNotaRecurrencia" in fuente
    assert "poblarNotaRecurrencia(datos)" in fuente, "se define pero no se llama"
    # La frase de «rompe la tendencia» solo si de verdad la rompe.
    assert "* 1.5" in fuente, (
        "falta el margen que impide anunciar que se rompe la tendencia por una "
        "diferencia de nada"
    )


# ── El modal de causas de EPA ────────────────────────────────────────────
def test_el_modal_de_causas_de_epa_no_nombra_un_anio_fijo():
    """La gráfica elige el año con `causas_anio`; el texto decía «En 2025».

    Con las definitivas de EPA 2026 a punto de salir, esto habría quedado
    explicando un año distinto del que pintan las barras.
    """
    fuente = _js("estadisticas-epas.js")
    inicio = fuente.index("function poblarGraficoCausasFrecuentes")
    cuerpo = fuente[inicio:]
    modal = cuerpo[cuerpo.index("configurarModal("):]
    modal = modal[:modal.index("`);")]
    assert not re.search(r"\b20\d{2}\b", modal), (
        "el modal de causas de EPA nombra un año concreto; debe usar "
        f"exclusiones.causas_anio: {modal[:200]!r}"
    )
    assert "${anioCausas}" in modal, "el año no se interpola"


# ── Top beneficiarios de EPA: acumulado, no un año suelto ────────────────
@pytest.fixture
def db_epa_tres_anios(db):
    """Tres convocatorias y dos protectoras, hechas para separar las dos
    lecturas posibles del top:

    · «Constante» cobra poco cada año (1.000 €) pero las tres veces: 3.000 €.
    · «Puntual» cobra 2.000 € una sola vez, y es la primera del último año.

    Si la gráfica lee el top de un año suelto, gana Puntual. Si suma las
    convocatorias, gana Constante. No hay forma de confundirlas.
    """
    convs = []
    for anio in (2023, 2024, 2025):
        c = Convocatoria(titulo_convoc=f"EPA {anio}", tipo_convoc="epa",
                         anio_convocatoria=anio, periodo_meses=12)
        convs.append(c)
    db.add_all(convs)
    db.flush()

    constante = Beneficiario(cif="G10000001", nombre="Constante", tipo_benef="asociacion")
    puntual   = Beneficiario(cif="G10000002", nombre="Puntual",   tipo_benef="asociacion")
    db.add_all([constante, puntual])
    db.flush()

    for c in convs:
        s_ = Solicitud(id_convoc=c.id_convoc, id_benef=constante.id_benef,
                       num_expediente=f"EXP{c.anio_convocatoria}/000001", estado="concedida")
        db.add(s_)
        db.flush()
        db.add(Concesion(id_solic=s_.id_solic, importe=1000.00))

    ultima = convs[-1]
    s_ = Solicitud(id_convoc=ultima.id_convoc, id_benef=puntual.id_benef,
                   num_expediente="EXP2025/000002", estado="concedida")
    db.add(s_)
    db.flush()
    db.add(Concesion(id_solic=s_.id_solic, importe=2000.00))
    db.commit()


def test_el_endpoint_de_epa_devuelve_el_top_acumulado(client, db_epa_tres_anios):
    datos = client.get("/estadisticas/epas").json()
    top = datos.get("top_acumulado")
    assert top, "el endpoint de EPA no devuelve top_acumulado"

    importes = [b["importe"] for b in top]
    assert importes == sorted(importes, reverse=True), "no viene ordenado"

    por_nombre = {b["nombre"]: b for b in top}
    assert por_nombre["Constante"]["importe"] == 3000.00
    assert por_nombre["Constante"]["convocatorias"] == 3
    assert por_nombre["Puntual"]["importe"] == 2000.00
    assert por_nombre["Puntual"]["convocatorias"] == 1


def test_el_top_acumulado_no_es_el_del_ultimo_anio(client, db_epa_tres_anios):
    """Candado: si alguien vuelve a leer `por_anio[último].top_beneficiarios`,
    el subtítulo («sumando todas las convocatorias») vuelve a ser falso.

    Con los datos reales solo coinciden 2 de los 10 nombres, así que no era
    un matiz de redacción.
    """
    datos = client.get("/estadisticas/epas").json()

    primero_acumulado = datos["top_acumulado"][0]
    primero_ultimo_anio = datos["por_anio"][-1]["top_beneficiarios"][0]

    assert primero_acumulado["nombre"] == "Constante"
    assert primero_ultimo_anio["nombre"] == "Puntual", (
        "la fixture ya no distingue las dos lecturas; revísala antes de fiarte "
        "de este test"
    )


def test_la_pagina_lee_el_top_del_sitio_correcto():
    """Desde el 1-12-2026 hay DOS tops y cada uno tiene que decir cuál es.

    El acumulado suma 2021 a hoy; el otro es una sola convocatoria. Puestos
    uno al lado del otro, si los rótulos no lo dejan claro se leen como si
    fueran el mismo dato contado dos veces.
    """
    fuente = _js("estadisticas-epas.js")
    assert "poblarGraficoTopBeneficiarios(datos.top_acumulado" in fuente, (
        "la página no está pasando el acumulado a su gráfica"
    )
    assert "poblarGraficoTopUltima(datos.top_ultima_convocatoria" in fuente, (
        "la página no está pasando el top de la última convocatoria a su gráfica"
    )

    html = _pagina("estadisticas-epas.html")
    tarjeta = re.search(
        r'<p class="card-grafico__titulo">Top 10 acumulado</p>\s*'
        r'<p class="card-grafico__subtitulo">(.*?)</p>', html, re.S)
    assert tarjeta, "no encuentro el subtítulo de la tarjeta del top acumulado"
    subtitulo = re.sub(r"\s+", " ", tarjeta.group(1)).strip()
    assert "todas las convocatorias" in subtitulo, (
        "el subtítulo del acumulado debe decir que suma todas las "
        f"convocatorias, porque es lo que pinta: {subtitulo!r}"
    )


def test_el_anio_del_top_de_la_ultima_convocatoria_no_va_escrito_a_mano():
    """El rótulo de esa gráfica lleva un año, y es de los que caducan solos.

    La convocatoria de 2026 ya existe y está sin resolver: en cuanto se
    cargue, «la última» pasa a ser otra. Un año escrito en el HTML seguiría
    diciendo 2025 y nadie lo notaría, porque la gráfica se vería perfecta.

    Por eso el año lo pone el JS desde `anio_ultima_convocatoria`, que el
    backend calcula como el mayor año CON CONCESIONES —no el mayor que
    exista—, y el HTML solo deja un rótulo genérico de respaldo.
    """
    html = _pagina("estadisticas-epas.html")
    titulo = re.search(
        r'<p class="card-grafico__titulo" id="top-ultima-titulo">\s*(.*?)\s*</p>',
        html, re.S)
    assert titulo, "no encuentro el título del top de la última convocatoria"
    assert not re.search(r"20\d\d", titulo.group(1)), (
        f"el título lleva un año escrito a mano: {titulo.group(1)!r}. Tiene "
        f"que ponerlo el JS desde los datos, o caduca sin avisar."
    )

    fuente = _js("estadisticas-epas.js")
    assert "topUltimaTitulo.textContent" in fuente, (
        "el JS ya no escribe el año en el título"
    )
    assert not re.search(r"Top 10 de 20\d\d", fuente), (
        "el año ha acabado escrito a mano también en el JS"
    )


def test_el_eje_del_top_no_lleva_limites_a_mano():
    """Estaba fijado a min 7000 / max 8500, a la medida de los datos de 2025:
    con cualquier otro reparto las barras se salen o se aplastan."""
    fuente = _js("estadisticas-epas.js")
    inicio = fuente.index("function poblarGraficoTopBeneficiarios")
    cuerpo = fuente[inicio:fuente.index("function", inicio + 10)]
    assert "min:" not in cuerpo, "el eje del top vuelve a llevar un mínimo fijo"
    assert "beginAtZero: true" in cuerpo, (
        "el eje debe empezar en cero: truncado, 410 € de diferencia parecían un abismo"
    )


# ── El filtro de comunidades del buscador de exclusiones ─────────────────
def test_los_dos_filtros_de_ccaa_del_buscador_cubren_lo_mismo():
    """Al de exclusiones le faltaban Ceuta y Melilla, y hay una solicitud
    excluida en Ceuta que no se podía filtrar."""
    html = _pagina("buscador.html")
    listas = {}
    for sel in ("filtro-ccaa", "exc-filtro-ccaa"):
        bloque = re.search(r'<select id="%s".*?</select>' % sel, html, re.S)
        assert bloque, f"no encuentro el select {sel}"
        listas[sel] = {
            v for v in re.findall(r'<option value="([^"]*)"', bloque.group(0)) if v
        }
    falta = listas["filtro-ccaa"] - listas["exc-filtro-ccaa"]
    sobra = listas["exc-filtro-ccaa"] - listas["filtro-ccaa"]
    assert not falta, f"al filtro de exclusiones le faltan: {sorted(falta)}"
    assert not sobra, f"el filtro de exclusiones tiene de más: {sorted(sobra)}"


def test_los_dos_filtros_de_ccaa_se_leen_igual():
    """
    Cubrir lo mismo no basta: también tienen que *leerse* igual.

    El test de arriba compara los `value`, que es lo que se manda a la API, y
    por eso no vio la otra mitad del problema: el mismo territorio aparecía
    como «Comunitat Valenciana» en el buscador y «Comunidad Valenciana» en el
    de exclusiones, y Ceuta y Melilla salían en mitad de la lista en uno y al
    final en el otro. Nada falla —los dos filtran bien—, pero el usuario que
    pasa de una pestaña a la otra ve dos listas distintas.
    """
    html = _pagina("buscador.html")
    listas = {}
    for sel in ("filtro-ccaa", "exc-filtro-ccaa"):
        bloque = re.search(r'<select id="%s".*?</select>' % sel, html, re.S).group(0)
        listas[sel] = re.findall(
            r'<option value="([^"]*)">([^<]*)</option>', bloque)

    a, b = listas["filtro-ccaa"], listas["exc-filtro-ccaa"]

    etiquetas = {v: t for v, t in a}
    discrepan = [(v, etiquetas[v], t) for v, t in b
                 if v in etiquetas and etiquetas[v] != t]
    assert not discrepan, (
        "el mismo territorio se escribe distinto en cada filtro:\n" + "\n".join(
            f"  {v!r}: el buscador dice {x!r} y el de exclusiones {y!r}"
            for v, x, y in discrepan)
    )

    assert [v for v, _ in a] == [v for v, _ in b], (
        "los dos filtros no llevan las comunidades en el mismo orden; "
        f"el buscador: {[v for v, _ in a]}\n"
        f"el de exclusiones: {[v for v, _ in b]}"
    )


CCAA_DE_ESPANA = {
    "Andalucía", "Aragón", "Principado de Asturias", "Illes Balears", "Canarias",
    "Cantabria", "Castilla-La Mancha", "Castilla y León", "Cataluña",
    "Ciudad Autónoma de Ceuta", "Ciudad Autónoma de Melilla", "Comunidad Valenciana",
    "Extremadura", "Galicia", "La Rioja", "Comunidad de Madrid", "Región de Murcia",
    "Comunidad Foral de Navarra", "País Vasco",
}


def test_el_desplegable_de_ccaa_cubre_toda_espana():
    """La lista está escrita en el HTML (pendiente de endpoint), así que lo
    que hay que exigir es que no se quede corta.

    Se compara contra las 19 comunidades y ciudades autónomas, no contra lo
    que hoy tiene datos: el día que se presente el primer ayuntamiento de una
    comunidad que falte, nadie se daría cuenta de que no se puede filtrar.
    Los valores deben coincidir EXACTAMENTE con los de `solicitudes.ccaa`,
    porque el filtro va por igualdad.
    """
    html = _pagina("buscador.html")
    for sel in ("filtro-ccaa", "exc-filtro-ccaa"):
        bloque = re.search(r'<select id="%s".*?</select>' % sel, html, re.S).group(0)
        en_select = {v for v in re.findall(r'<option value="([^"]*)"', bloque) if v}
        falta = CCAA_DE_ESPANA - en_select
        sobra = en_select - CCAA_DE_ESPANA
        assert not falta, f"{sel}: faltan comunidades: {sorted(falta)}"
        assert not sobra, f"{sel}: hay valores que no son una CCAA: {sorted(sobra)}"


# ── La referencia de escala de la portada ────────────────────────────────
def test_la_referencia_por_habitante_no_lleva_la_cifra_escrita():
    """Bajo el importe total de la portada va «unos 34 céntimos por habitante».

    Es una cifra calculada, no un adorno: sube sola cada vez que entra una
    convocatoria nueva. Escrita a mano en el HTML se quedaría en 34 para
    siempre, y el número grande de al lado seguiría creciendo encima.
    """
    html = _pagina("index.html")
    bloque = re.search(
        r'id="card-importe".*?</div>', html, re.S)
    assert bloque, "la tarjeta del importe de la portada ha cambiado de id"
    texto = re.sub(r"<!--.*?-->", "", bloque.group(0), flags=re.S)
    assert "habitante" not in texto or not re.search(r"\d", texto), (
        "La referencia por habitante tiene la cifra escrita en el HTML. "
        "La calcula referenciaDeEscala() en home.js."
    )
    assert 'id="importe-por-habitante"' in texto, (
        "La tarjeta del importe ha perdido el hueco de la referencia de escala."
    )


def test_el_js_calcula_la_referencia_por_habitante_y_la_pinta():
    """Que la función exista no basta: la otra mitad del fallo es definirla y
    no llamarla nunca, y entonces el hueco se queda vacío sin dar error."""
    js = _js("home.js")
    assert "function referenciaDeEscala(" in js
    assert "importe-por-habitante" in js, (
        "referenciaDeEscala existe pero nadie escribe su resultado en la "
        "tarjeta."
    )


def test_el_periodo_de_la_referencia_sale_de_los_datos():
    """El «en los seis años» tiene que contarlos, no llevarlos puestos.

    Es exactamente el fallo que ya cazó `aniosDe`: al cargar EELL 2026 los
    KPIs pasaron a incluirlo y las gráficas con la lista fija siguieron en
    2025 sin avisar de nada.
    """
    js = _js("home.js")
    cuerpo = re.search(
        r"function referenciaDeEscala\(.*?\n\}", js, re.S).group(0)
    assert "aniosDe(porAnio)" in cuerpo, (
        "La referencia por habitante no cuenta los años de los datos."
    )
    assert not re.search(r"\b20\d\d\b", cuerpo), (
        "Hay un año escrito a mano dentro de referenciaDeEscala."
    )


def test_la_poblacion_usada_es_un_dato_externo_con_fuente_y_del_orden_correcto():
    """La población es el único número de fuera que entra en la portada.

    Sin cita no se puede comprobar, y una errata de un cero no se ve: con
    4.959.649 habitantes la web diría «3,38 € por habitante» tan tranquila.
    """
    js = _js("home.js")
    valor = re.search(r"const POBLACION_ESPANA = ([\d_]+);", js)
    assert valor, "ha desaparecido la constante de población"
    poblacion = int(valor.group(1).replace("_", ""))
    assert 40_000_000 < poblacion < 60_000_000, (
        f"POBLACION_ESPANA = {poblacion:,}, que no es la población de España."
    )
    contexto = js[max(0, valor.start() - 900):valor.start()]
    assert "INE" in contexto, (
        "La población no cita su fuente. Es un dato externo: sin fuente no hay "
        "forma de comprobarlo ni de saber cuándo toca revisarlo."
    )


def test_la_referencia_anual_divide_de_verdad_y_descarta_el_ano_a_medias():
    """Dos trampas en la misma frase, y ninguna da error.

    1. Decir «al año» sin dividir. 16,8 M€ entre la población salen 34
       céntimos, pero eso es el total de seis años: al año son 6. Anunciado
       «al año» sin dividir, la página multiplica por seis el esfuerzo público
       y la cifra sigue siendo perfectamente creíble.

    2. Dividir entre todos los años cuando el último va a medias. 2026 solo
       trae entidades locales; repartir el dinero de seis años entre seis
       rebaja la cifra de 6,0 a 5,6 céntimos. Y rebajarla es justo lo que le
       conviene a la frase, así que es el error que hay que vigilar: los dos
       redondean a 6 hoy, pero no tiene por qué seguir siendo así.
    """
    js = _js("home.js")
    cuerpo = re.search(r"function referenciaDeEscala\(.*?\n\}", js, re.S).group(0)

    assert "al año" in cuerpo, "la frase ya no es anual; este test sobra o hay que rehacerlo"
    assert re.search(r"/\s*completos\.length", cuerpo), (
        "La referencia se anuncia «al año» pero no divide entre los años."
    )
    assert "aniosIncompletos" in cuerpo, (
        "La media anual incluye el año que va a medias, y eso la rebaja."
    )


def test_el_gasto_del_estado_cita_su_fuente_y_es_del_orden_correcto():
    """El segundo dato externo de la portada, y el más resbaladizo.

    «Presupuestos del Estado» no es un número, son varios agregados distintos,
    y el porcentaje cambia de decimal según cuál se elija. Por eso se redondea
    a una cifra significativa y por eso el orden de magnitud se vigila aquí:
    equivocarse de agregado no se ve, pero equivocarse de mil sí.
    """
    js = _js("home.js")
    valor = re.search(r"const GASTO_ESTADO_ANUAL = ([\d_]+);", js)
    assert valor, "ha desaparecido la constante del gasto del Estado"
    gasto = int(valor.group(1).replace("_", ""))
    assert 200_000_000_000 < gasto < 900_000_000_000, (
        f"GASTO_ESTADO_ANUAL = {gasto:,}, que no es un presupuesto del Estado."
    )
    contexto = js[max(0, valor.start() - 1100):valor.start()]
    assert "PGE" in contexto or "Presupuestos Generales" in contexto, (
        "El gasto del Estado no dice de qué presupuesto sale."
    )


def test_el_porcentaje_no_promete_mas_precision_de_la_que_tiene():
    """Una cifra significativa, a propósito: con otro agregado presupuestario
    el cuarto decimal se mueve. Escribir «0,00048 %» sería inventar precisión."""
    js = _js("home.js")
    cuerpo = re.search(r"function referenciaDeEscala\(.*?\n\}", js, re.S).group(0)
    assert "maximumSignificantDigits: 1" in cuerpo, (
        "El porcentaje del gasto del Estado ha dejado de redondearse a una "
        "cifra significativa."
    )


# ── El desglose de entidades únicas de la portada ────────────────────────
def test_el_desglose_de_entidades_no_esta_escrito_en_el_html():
    """El respaldo no puede llevar cifras.

    Si la API no manda el reparto, la tarjeta se queda con el texto del HTML.
    Con una cifra escrita ahí, una respuesta incompleta haría que la portada
    afirmara un número que nadie ha calculado — y se quedaría afirmándolo.
    """
    html = _pagina("index.html")
    bloque = re.search(r'id="card-entidades".*?</div>', html, re.S)
    assert bloque, "la tarjeta de entidades únicas ha cambiado de id"
    texto = re.sub(r"<!--.*?-->", "", bloque.group(0), flags=re.S)
    assert 'id="entidades-desglose"' in texto, (
        "la tarjeta ha perdido el hueco del desglose por tipo"
    )
    assert not re.search(r"\d", re.sub(r'id="[^"]*"', "", texto)), (
        "hay una cifra escrita a mano en la tarjeta de entidades únicas"
    )


def test_el_desglose_sale_del_backend_y_no_se_suma_en_el_navegador():
    """La trampa: sumar `por_anio` para sacar el reparto.

    Ahí una entidad que haya pedido tres años seguidos aparece tres veces, así
    que la suma da un número mayor que el total de la propia tarjeta. No da
    error: solo deja de cuadrar, y 1339 + 2022 tiene que dar 3361.
    """
    js = _js("home.js")
    assert "entidades_unicas_epa" in js and "entidades_unicas_eell" in js, (
        "el desglose ya no viene del backend"
    )
    i = js.index("entidades-desglose")
    bloque = js[i:i + 700]
    assert "por_anio" not in bloque, (
        "el desglose se está calculando sumando por_anio, y así una entidad "
        "que repite año cuenta varias veces"
    )


def test_el_backend_reparte_las_entidades_unicas_sin_perder_ninguna(client, db):
    """Las dos partes tienen que sumar el total.

    Una entidad sin solicitudes no cuenta en ninguna de las tres cifras, y una
    con varias cuenta una sola vez: es lo que significa «únicas».
    """
    from backend.app.models import Beneficiario, Convocatoria, Solicitud

    conv = Convocatoria(num_convoc="1", titulo_convoc="C", tipo_convoc="epa",
                        anio_convocatoria=2025)
    conv2 = Convocatoria(num_convoc="2", titulo_convoc="C2", tipo_convoc="eell",
                         anio_convocatoria=2025)
    db.add_all([conv, conv2])
    db.flush()

    prote = Beneficiario(nombre="PROTE", cif="G1", tipo_benef="asociacion")
    ayto  = Beneficiario(nombre="AYTO",  cif="P1", tipo_benef="entidad_local")
    nadie = Beneficiario(nombre="NADIE", cif="G2", tipo_benef="asociacion")
    db.add_all([prote, ayto, nadie])
    db.flush()

    # La protectora pide dos veces: tiene que contar UNA.
    db.add_all([
        Solicitud(id_convoc=conv.id_convoc,  id_benef=prote.id_benef, estado="concedida"),
        Solicitud(id_convoc=conv2.id_convoc, id_benef=prote.id_benef, estado="excluida"),
        Solicitud(id_convoc=conv2.id_convoc, id_benef=ayto.id_benef,  estado="concedida"),
    ])
    db.commit()

    d = client.get("/estadisticas/").json()
    assert d["entidades_unicas_epa"] == 1, "la que repite año se ha contado dos veces"
    assert d["entidades_unicas_eell"] == 1
    assert d["entidades_unicas_epa"] + d["entidades_unicas_eell"] == d["entidades_unicas"], (
        "el desglose no suma el total: la portada mostraría dos cifras que no "
        "cuadran con el número grande de encima"
    )


@pytest.fixture
def db_epa_con_empate(db):
    """Tres entidades, dos de ellas con EXACTAMENTE el mismo importe.

    Es el caso real: el importe sale de multiplicar la puntuación por una
    constante, así que dos entidades con la misma puntuación cobran lo mismo
    al céntimo. En la convocatoria de 2025 hay once entidades para los diez
    puestos del top y dos empatadas justo en el corte, con 7.546,98 €.

    Las empatadas se insertan EN ORDEN ALFABÉTICO INVERSO a propósito: si el
    desempate no existe, el orden de inserción manda y el test lo nota.
    """
    c = Convocatoria(titulo_convoc="EPA 2025", tipo_convoc="epa",
                     anio_convocatoria=2025, periodo_meses=12)
    db.add(c)
    db.flush()

    # «Zeta» antes que «Alfa», y las dos con el mismo importe
    for i, (cif, nombre, importe) in enumerate((
            ("G20000001", "Mayor", 3000.00),
            ("G20000002", "Zeta",  1000.00),
            ("G20000003", "Alfa",  1000.00))):
        b = Beneficiario(cif=cif, nombre=nombre, tipo_benef="asociacion")
        db.add(b)
        db.flush()
        s_ = Solicitud(id_convoc=c.id_convoc, id_benef=b.id_benef,
                       num_expediente=f"EXP2025/00000{i}", estado="concedida")
        db.add(s_)
        db.flush()
        db.add(Concesion(id_solic=s_.id_solic, importe=importe))
    db.commit()


def test_los_tops_de_epa_desempatan_por_nombre(client, db_epa_con_empate):
    """Sin desempate fijo, la gráfica puede nombrar a una organización
    distinta entre recargas y no falla nada.

    Cuál de las dos empatadas aparece dependería del orden en que la base
    devuelva las filas, que no está garantizado. Y la gráfica lleva nombres
    de entidades reales: que cambien solos no es un detalle.
    """
    datos = client.get("/estadisticas/epas").json()
    for clave in ("top_acumulado", "top_ultima_convocatoria"):
        top = datos[clave]
        assert [b["nombre"] for b in top] == ["Mayor", "Alfa", "Zeta"], (
            f"{clave} no desempata por nombre: "
            f"{[(b['nombre'], b['importe']) for b in top]}"
        )


# ── La cifra redonda que se comparte en redes ────────────────────────────
def test_la_meta_del_buscador_no_se_queda_corta():
    """`og:description` del buscador promete «más de N.000 registros».

    Esa frase es lo que se ve al pegar el enlace en WhatsApp o en una red, y
    es la única cifra del sitio que no puede salir de la API: va en una meta
    que leen los rastreadores antes de que corra ningún JavaScript. Así que
    se escribe a mano por fuerza, y por eso envejece sin que nadie lo note:
    decía «más de 6.000» cuando ya había 8.297, porque nunca se revisó desde
    que se escribió.

    El test no exige exactitud —es una cifra redonda a propósito—, solo que
    no se quede más de un millar por detrás. Al cargar una convocatoria nueva
    saltará, que es justo el momento de repasarla.
    """
    import json

    html = _pagina("buscador.html")
    meta = re.search(r'property="og:description" content="([^"]+)"', html)
    assert meta, "el buscador ha perdido la meta og:description"
    promesa = re.search(r"más de ([\d.]+) registros", meta.group(1))
    assert promesa, (
        "la meta del buscador ya no dice «más de N registros»; si se ha "
        "reescrito a propósito, actualiza este test"
    )
    prometidos = int(promesa.group(1).replace(".", ""))

    datos = json.loads(
        (RAIZ / "data/final/dataset_unificado.json").read_text(encoding="utf-8")
    )
    reales = len(datos)

    assert prometidos <= reales, (
        f"la meta promete {prometidos:,} registros y solo hay {reales:,}: "
        "la cifra tiene que ser cierta"
    ).replace(",", ".")
    assert reales - prometidos < 2000, (
        f"la meta dice «más de {prometidos:,}» y ya hay {reales:,} registros. "
        "Súbela al millar siguiente en frontend/buscador.html."
    ).replace(",", ".")


# ─────────────────────────────────────────────────────────────
# La gráfica del punto de corte y la tabla que tiene al lado
#
# Es el caso con más papeletas de este fichero para acabar mal: una tabla y una
# gráfica, pegadas, contando lo mismo. Si un día una se alimenta de la API y la
# otra lleva los números a mano, enseñarán cosas distintas sin que falle nada.
# ─────────────────────────────────────────────────────────────

def _codigo_de_la_grafica_del_corte():
    """El cuerpo de `crearGraficoUmbral`, SIN comentarios.

    Sin quitarlos, los tests que buscan años o cifras escritas a mano saltaban
    por los propios comentarios, que citan 2021 y 2022 para explicar por qué se
    filtran. El comentario puede nombrar el dato; el código, no.
    """
    js = _js("home.js")
    cuerpo = js[js.index("function crearGraficoUmbral"):js.index("function poblarUmbrales")]
    return "\n".join(
        l for l in cuerpo.splitlines() if not l.strip().startswith("//")
    )


def test_la_grafica_del_corte_y_la_tabla_leen_la_misma_fuente():
    js = (FRONT / "js" / "home.js").read_text(encoding="utf-8")
    assert "poblarUmbrales(datos.umbrales)" in js
    assert "crearGraficoUmbral(datos.umbrales)" in js, (
        "la gráfica del punto de corte debe leer el mismo `umbrales` que la tabla"
    )


def test_los_puntos_de_corte_no_van_escritos_a_mano():
    """Ni en el HTML ni en el JS de la gráfica.

    Se mira solo la función de la gráfica: el texto de conclusiones del modal sí
    cita las cifras, y debe hacerlo, porque es prosa que explica la serie.
    """
    cuerpo = _codigo_de_la_grafica_del_corte()
    for valor in ("77.55", "45.55", "77,55", "45,55"):
        assert valor not in cuerpo, (
            f"«{valor}» está escrito en la gráfica; tiene que venir de la API"
        )


def test_la_grafica_del_corte_esta_conectada():
    """Los id del HTML y los que busca el JS.

    Un id mal escrito no da error: `document.getElementById` devuelve null, la
    función hace return y la gráfica simplemente no aparece. Nadie se entera.
    """
    html = (FRONT / "index.html").read_text(encoding="utf-8")
    js = (FRONT / "js" / "home.js").read_text(encoding="utf-8")
    for ident in ("home-grafico-umbral", "btn-dl-umbral"):
        assert f'"{ident}"' in html, f"falta el id {ident} en index.html"
        assert f"'{ident}'" in js, f"home.js no usa el id {ident}"


def test_el_bloque_del_corte_avisa_de_que_los_baremos_no_son_comparables():
    """Las tres series comparten eje Y, y eso sugiere que son comparables.

    No lo son: en protectoras la puntuación llega a 100 todos los años y en
    entidades locales la más alta observada va de 80 a 90. Sin el aviso, la
    gráfica da a entender que un ayuntamiento con 80 puntos lo hizo mejor que
    una protectora con 45, y son baremos distintos.

    El aviso estuvo en el subtítulo de la tarjeta y ahora está en el párrafo de
    EELL de `.umbral-intro`, porque la tarjeta se quedó estrecha y el subtítulo
    ocupaba tres líneas. Lo que el test exige no es DÓNDE está, sino que esté
    dentro del bloque del umbral y fuera de los comentarios: la primera versión
    buscaba la frase en todo el bloque y pasaba igualmente al cambiar el texto
    por «son equivalentes», porque un comentario HTML de al lado contiene las
    mismas palabras. Lo cazó una inyección de fallo.
    """
    html = (FRONT / "index.html").read_text(encoding="utf-8")
    bloque = html[html.index('id="seccion-umbral"'):html.index("/umbral-duo")]
    visible = re.sub(r"<!--.*?-->", "", bloque, flags=re.S)
    assert "no son comparables" in visible, (
        "el bloque del punto de corte debe avisar, en texto visible y no en un "
        "comentario, de que los baremos de EPA y EELL no se pueden comparar"
    )
    # Y donde se dice, se dice con el dato que lo sostiene.
    intro = visible[visible.index('class="umbral-intro"'):]
    assert "100 puntos" in intro and "no son comparables" in intro, (
        "el aviso debe ir en la introducción del bloque, junto a las "
        "puntuaciones máximas de cada convocatoria"
    )


def test_la_tabla_del_corte_va_antes_que_su_grafica():
    """El orden del DOM es lo que decide qué queda arriba al apilarse.

    En tablet y móvil la rejilla colapsa a una columna, y lo que pidió Vero es
    que se vea primero la tabla —que da el número exacto— y debajo la gráfica.
    No hay `order` en el CSS: si alguien mueve el bloque en el HTML, el orden
    en móvil cambia sin que se note en el escritorio.
    """
    html = (FRONT / "index.html").read_text(encoding="utf-8")
    bloque = html[html.index('class="umbral-duo"'):html.index("/umbral-duo")]
    assert bloque.index("tabla-umbral") < bloque.index("home-grafico-umbral")


def test_la_grafica_del_corte_va_al_lado_de_la_tabla_y_en_columnas_desiguales():
    """Asimétricas, no mitad y mitad, y el corte donde la tabla deja de caber.

    Tres errores, los tres vistos en pantalla y no deducidos:

    · A partes iguales tocaban ~550 px por lado dentro de un contenedor de
      1.200, y la tabla —siete columnas, con celdas como «Colonias 41 ·
      Abandonados 45,55»— se iba a scroll y salía cortada bajo la tarjeta.
    · El corte estaba en `max-width: 1200px`, que mide el VIEWPORT: en una
      ventana de 1280 no llegaba a activarse aunque el contenedor siguiera
      limitado a 1200.
    · Y con el corte en 900 quedaba una franja entre 900 y ~1100 en la que
      seguían lado a lado con la tabla ya sin sitio: se metía por debajo de la
      tarjeta ANTES de llegar a apilarse. El corte tiene que ir donde la tabla
      deja de caber, no donde la pantalla parece pequeña.

    Y el envoltorio de la tabla lleva `min-width: 0` explícito: el mínimo
    automático de un elemento de rejilla es su contenido, no cero, así que sin
    él un `overflow-x: auto` no basta para impedir que se salga de su columna.
    """
    css = (FRONT / "css" / "styles.css").read_text(encoding="utf-8")
    bloque = css[css.index(".umbral-duo"):]
    regla = bloque[:bloque.index("}")]
    assert "minmax(0, 1.55fr) minmax(0, 1fr)" in regla, (
        "la tabla necesita más ancho que la gráfica; a partes iguales se corta"
    )
    envoltorio = bloque[bloque.index(".umbral-duo .umbral-wrapper"):]
    assert "min-width: 0" in envoltorio[:envoltorio.index("}")], (
        "sin min-width: 0 la tabla puede salirse de su columna"
    )
    # El @media que REDEFINE la rejilla, no el primero que aparezca después.
    # Buscar «el primero» era frágil y se rompió en cuanto se añadió otro antes
    # —el de móvil, que hace deslizar la tabla—: el test se puso rojo sin que
    # el corte hubiera cambiado. Un test que depende del orden del fichero
    # vigila el orden, no la regla.
    corte = None
    for m in re.finditer(r"@media \(max-width: (\d+)px\)", bloque):
        cuerpo = bloque[m.start():bloque.index("\n}", m.start()) + 2]
        if "grid-template-columns" in cuerpo and ".umbral-duo" in cuerpo:
            corte = m
            break
    assert corte, "la rejilla del umbral no colapsa en ningún ancho"
    assert int(corte.group(1)) >= 1050, (
        "el apilado debe ocurrir antes de que la tabla se quede sin sitio: con "
        f"el corte en {corte.group(1)}px queda una franja en la que la tabla se "
        "mete por debajo de la tarjeta"
    )
    assert "grid-template-columns: minmax(0, 1fr)" in bloque[corte.start():], (
        "al colapsar debe quedar una sola columna"
    )
    # Y al apilarse no se estira: el mismo ancho máximo que la tabla, con el
    # mismo centrado. Se mira la regla BASE y no la del @media a propósito:
    # lado a lado el tope no hace nada, porque la columna derecha ya es más
    # estrecha, así que dentro del @media solo añadía una forma de que no se
    # aplicara. A ancho completo la gráfica quedaba más ancha que la tabla.
    ancho_tabla = re.search(r"\.umbral-wrapper \{[^}]*max-width: (\d+)px", css, re.S)
    assert ancho_tabla, "la tabla del umbral ya no limita su ancho"
    base = bloque[bloque.index(".umbral-grafico {"):]
    base = base[:base.index("}")]
    assert f"max-width: {ancho_tabla.group(1)}px" in base, (
        "la gráfica debe quedarse en el mismo ancho que la tabla "
        f"({ancho_tabla.group(1)}px) y no estirarse al contenedor entero"
    )
    assert "margin-inline: auto" in base, "y centrada igual que la tabla"


def test_la_grafica_del_corte_no_pinta_los_anos_sin_corte():
    """2021 y 2022 eran dos columnas vacías que solo estiraban la gráfica.

    En esos años no hubo corte en ninguna de las dos convocatorias: las
    protectoras concedían a todas y la de entidades locales aún no existía. Se
    filtran calculando, no recortando a mano, para que el día que entre un año
    nuevo sin corte desaparezca solo. La TABLA sí los conserva, porque ahí
    «Sin corte» es un dato que se lee.
    """
    cuerpo = _codigo_de_la_grafica_del_corte()
    assert ".filter(anio =>" in cuerpo and "u.hubo_corte" in cuerpo, (
        "la gráfica debe quedarse solo con los años en que hubo corte"
    )
    for anio in ("2021", "2022", "2023", "2024", "2025", "2026"):
        assert anio not in cuerpo, f"el año {anio} está escrito a mano en la gráfica"


def test_la_grafica_del_corte_no_lleva_boton_de_conclusiones():
    """Las otras gráficas de la portada sí lo llevan; esta no, a propósito.

    Lo que había que advertir —que los dos baremos no son comparables— está
    encima de la tabla, en los dos párrafos que explican los cortes de las dos
    convocatorias. El botón repetía lo ya dicho.
    """
    cuerpo = _codigo_de_la_grafica_del_corte()
    assert "configurarModal" not in cuerpo
    assert _js("home.js").count("configurarModal(") >= 3, (
        "las demás gráficas de la portada sí deben conservar sus conclusiones"
    )


def test_las_dos_lineas_de_protectoras_comparten_color_y_van_rotuladas():
    """Mismo verde y rótulo sobre la línea, en vez de dos tonos parecidos.

    Son la misma convocatoria con un corte por línea de ayuda, así que no son
    dos cosas distintas. Distinguirlas por color pedía dos verdes que se
    confundían entre sí —el más claro quedaba a 1,36 de contraste del verde de
    entidades locales— o una discontinua que desentonaba.
    """
    cuerpo = _codigo_de_la_grafica_del_corte()
    assert cuerpo.count("borderColor: COLORES.verdeOscuro") == 2, (
        "las dos series de protectoras deben ir del mismo verde"
    )
    # Discontinuo hay exactamente uno, y es el del TRAMO compartido, no el de
    # una serie. Las dos series enteras tienen que ir de trazo continuo: si una
    # fuera punteada, el trazo volvería a ser lo que las distingue, que es justo
    # lo que se quitó al ponerles rótulo. Se comprueba que el único `borderDash`
    # vive dentro de la regla de segmento y no suelto en un dataset.
    assert cuerpo.count("borderDash") == 1, (
        "solo debe haber un borderDash: el del tramo que sale del punto "
        "compartido. Si hay más, alguna serie entera va punteada"
    )
    regla = cuerpo[cuerpo.index("discontinuoDesdeElPuntoCompartido = {"):]
    assert "borderDash" in regla[:regla.index("};")], (
        "el borderDash debe estar dentro de la regla de segmento, no en un "
        "dataset: las dos series se distinguen por rótulo, no por trazo"
    )
    for rotulo in ("'Colonias'", "'Abandonados'"):
        assert f"rotulo: {rotulo}" in cuerpo, f"falta el rótulo {rotulo} sobre la línea"
    js = _js("home.js")
    assert "etiquetasDeLinea" in js and "plugins: [etiquetasDeLinea]" in js, (
        "el plugin que dibuja los rótulos no está enganchado a la gráfica"
    )


def test_el_ano_del_rotulo_y_el_punto_unico_se_calculan():
    """Ni el año del rótulo ni el del punto compartido van escritos a mano.

    Hoy los rótulos caen en 2025, que es donde las dos líneas más se separan
    (35 y 55), y el punto único en 2024, donde las dos valen 30. Las dos cosas
    se calculan: si el año que viene cambian los cortes, se recolocan solas.
    """
    cuerpo = _codigo_de_la_grafica_del_corte()
    assert "mayorHueco" in cuerpo and "Math.abs(colonias[i] - abandonados[i])" in cuerpo
    assert "radiosOcultandoRepetido" in cuerpo
    for anio in ("2024", "2025", "2026"):
        assert f"rotuloIndice: {anio}" not in cuerpo
        assert f"=== {anio}" not in cuerpo, (
            f"el año {anio} está fijado a mano en la gráfica del corte"
        )


def test_el_tramo_que_sale_del_punto_compartido_va_discontinuo():
    """Un año de corte único se desdobla al siguiente, y eso se dice punteando.

    En 2024 las dos líneas de ayuda cortaron a la misma puntuación, así que ahí
    hay un dato, no dos. Trazar el tramo continuo lo cuenta como si fueran dos
    trayectorias que arrancan del mismo valor; no trazarlo deja el punto suelto,
    como si no tuviera que ver con lo que viene después. La línea de puntos dice
    las dos cosas: hay continuidad, y ese tramo no une dos datos de la misma
    serie.

    La regla compara valores y no fija el año: si una convocatoria futura
    vuelve a tener corte único, se marca sola.
    """
    cuerpo = _codigo_de_la_grafica_del_corte()
    assert "esPuntoCompartido" in cuerpo and "colonias[i] === abandonados[i]" in cuerpo, (
        "el tramo punteado debe decidirse comparando los dos valores del año"
    )
    assert "borderDash" in cuerpo, (
        "el tramo que sale del punto compartido va punteado, no invisible"
    )
    assert "'transparent'" not in cuerpo, (
        "ya no se oculta el tramo: se puntea, que es lo que pidió verse"
    )
    assert cuerpo.count("segment: discontinuoDesdeElPuntoCompartido,") == 2, (
        "la regla debe aplicarse a las DOS series de protectoras: si solo una "
        "la aplica, la otra lo dibuja continuo"
    )
    assert "segment:" not in cuerpo.split("label: 'Entidades locales")[0], (
        "la línea de entidades locales no tiene dos cortes y no debe cortarse"
    )
    for anio in ("2024", "2025"):
        assert f"=== {anio}" not in cuerpo, f"el año {anio} está fijado a mano"


def test_solo_una_de_las_dos_series_oculta_el_punto_repetido():
    """Si lo ocultaran las dos, 2024 se quedaría sin ningún punto.

    Es el fallo que tuvo la primera versión: las dos series aplicaban la misma
    regla y el año en que coinciden desaparecía del dibujo.
    """
    cuerpo = _codigo_de_la_grafica_del_corte()
    assert "const radiosOcultandoRepetido =" in cuerpo
    assert cuerpo.count("radiosOcultandoRepetido(") == 1, (
        "la regla del punto repetido debe aplicarse a UNA sola serie: si las "
        "dos la aplican, el año en que coinciden se queda sin ningún punto"
    )
    # Y que la que la aplica es la de abandonados, no la de colonias: el
    # `rotulo` de cada serie dice cuál es cuál, y va justo debajo del radio.
    assert re.search(r"pointRadius: \d+,[^\n]*\n\s*rotulo: 'Colonias'", cuerpo), (
        "la serie de colonias debe pintar siempre su punto"
    )
    assert re.search(
        r"pointRadius: radiosOcultandoRepetido\([^\n]*\n\s*rotulo: 'Abandonados'",
        cuerpo,
    ), "la que oculta el punto repetido debe ser la de abandonados"


def test_en_el_movil_la_tabla_del_corte_se_desliza_dentro_de_su_envoltorio():
    """La tabla no puede empujar el ancho de la página entera.

    Son siete columnas —la etiqueta y seis años— y tres de ellas llevan dos
    líneas de subvención con su puntuación, así que el ancho mínimo real ronda
    los 480 px. La regla general de `.tabla-convoc` le daba `min-width: 400px`,
    y ese valor es el peor de los dos mundos: ni cabe en un móvil ni declara lo
    que de verdad necesita. Una tabla que no declara su ancho **no desborda a
    su envoltorio, lo ensancha**, y de ahí el scroll horizontal de toda la
    página que se vio en un móvil.

    Se comprueban las dos mitades, porque cualquiera de las dos sola no
    arregla nada: que la tabla declare un ancho mayor que la pantalla, y que el
    envoltorio esté limitado y recorte.
    """
    css = (FRONT / "css" / "styles.css").read_text(encoding="utf-8")

    movil = [m for m in re.finditer(r"@media \(max-width: 600px\)", css)]
    assert movil, "no hay ningún @media de móvil"

    # El bloque de móvil que habla del umbral.
    bloques = [css[m.start():css.index("\n}", m.start()) + 2] for m in movil]
    delumbral = [b for b in bloques if ".umbral-wrapper" in b]
    assert delumbral, (
        "en el @media de móvil no hay ninguna regla para .umbral-wrapper: "
        "sin ella la tabla del corte ensancha la página entera"
    )
    bloque = delumbral[0]

    ancho = re.search(r"\.umbral-wrapper \.tabla-umbral\s*\{[^}]*min-width:\s*(\d+)px", bloque)
    assert ancho, "la tabla del corte no declara min-width en el móvil"
    assert int(ancho.group(1)) >= 480, (
        f"min-width de {ancho.group(1)}px se queda corto: con siete columnas "
        f"el ancho mínimo real ronda los 480px, y por debajo la tabla se "
        f"apelmaza en vez de deslizarse"
    )

    # Con el ancestro delante, y esto NO es cosmético. `.umbral-wrapper`
    # tiene un `max-width: 640px` más abajo en el fichero, y un @media no añade
    # especificidad: con el selector a secas las dos reglas empatan y gana la
    # de abajo por ser la última, así que el envoltorio seguía creciendo —medía
    # 520px en un viewport de 406— y no recortaba nada. El test pasaba igual,
    # porque mira el texto del CSS y no lo que hace el navegador.
    envoltorio = re.search(r"\.umbral-duo \.umbral-wrapper\s*\{([^}]*)\}", bloque)
    assert envoltorio, (
        "la regla del envoltorio en el móvil tiene que llevar `.umbral-duo` "
        "delante: sin ese ancestro la pisa el max-width de más abajo"
    )
    assert "overflow-x: auto" in envoltorio.group(1), (
        "sin overflow-x la tabla no se desliza, se sale"
    )
    assert "max-width: 100%" in envoltorio.group(1), (
        "un envoltorio que crece con su contenido no desborda nunca, así que "
        "no habría barra que deslizar"
    )


def test_en_el_movil_la_foto_de_la_portada_no_se_pega_al_navbar():
    """La foto del gato se apila arriba del todo y toca el navbar oscuro.

    Al pasar a una columna, la imagen lleva `order: -1` y sube hasta quedar
    justo debajo de la barra de navegación. Con `margin: 0 var(--espacio-md)`
    tenía marco de fondo a los lados pero ninguno arriba, y la foto arrancaba
    pegada al verde oscuro del navbar. Lo que se vigila aquí es solo el lado
    de arriba: abajo no hace falta margen, el texto ya trae su padding.

    El shorthand es fácil de "simplificar" de vuelta a dos valores sin notar
    que eso devuelve el cero de arriba, de ahí el test.
    """
    css = (FRONT / "css" / "styles.css").read_text(encoding="utf-8")

    bloque = re.search(
        r"@media \(max-width: 1024px\)\s*\{.*?\n\}", css, re.S
    )
    assert bloque, "no está el @media de 1024px donde la portada se apila"

    regla = re.search(
        r"\.pagina-inicio \.portada-split__imagen\s*\{([^}]*)\}", bloque.group(0)
    )
    assert regla, "la imagen de la portada no tiene regla en el @media de 1024px"
    cuerpo = regla.group(1)

    assert "order: -1" in cuerpo, (
        "si la imagen deja de ir arriba, este test vigila un hueco que ya no "
        "está donde cree"
    )

    margen = re.search(r"margin:\s*([^;]+);", cuerpo)
    assert margen, "la imagen de la portada no declara margin en el móvil"
    valores = margen.group(1).split()
    arriba = valores[0]
    assert arriba not in ("0", "0px"), (
        f"margin: {margen.group(1)} deja la foto pegada al navbar; el primer "
        f"valor del shorthand es el de arriba y no puede ser cero"
    )


def test_el_modelo_de_cita_no_lleva_el_ano_escrito_a_mano():
    """Una cita con el año puesto a mano envejece sin que falle nada.

    La sección «Cómo citar estos datos» del aviso legal lleva un modelo de
    referencia en norma APA, y una referencia necesita un año. Escribirlo en
    el HTML es exactamente el fallo que da nombre a este fichero: el 1 de
    enero la página empieza a ofrecer una cita vieja y nadie se entera,
    porque no hay error, ni hueco, ni consola.

    Lo rellena `fechas.js` con la fecha del navegador —que además es la
    correcta: la fecha de consulta es la de quien lee, no la del servidor—.
    El respaldo del HTML no puede inventar una fecha: `s. f.` es lo que la
    norma pone cuando no consta el año.
    """
    html = (FRONT / "aviso-legal.html").read_text(encoding="utf-8")
    sin_comentarios = re.sub(r"<!--.*?-->", "", html, flags=re.S)

    modelo = re.search(
        r'<p class="cita-modelo">(.*?)</p>', sin_comentarios, re.S
    )
    assert modelo, "no está el modelo de cita en el aviso legal"
    cuerpo = modelo.group(1)

    assert not re.search(r"\b(19|20)\d{2}\b", cuerpo), (
        f"hay un año escrito a mano en el modelo de cita: {cuerpo.strip()[:120]}"
    )
    assert 'data-cita="anio"' in cuerpo, (
        "el año de la cita tiene que salir de fechas.js, no del HTML"
    )
    assert "s.&nbsp;f." in cuerpo or "s. f." in cuerpo, (
        "sin el respaldo «s. f.», si el script no corre la cita se queda con "
        "un paréntesis vacío o, peor, con una fecha inventada"
    )

    # Y el script que lo rellena tiene que estar cargado en ESTA página.
    assert "js/fechas.js" in html, (
        "aviso-legal.html no carga fechas.js: los huecos se quedarían con el "
        "texto de respaldo para siempre, sin que nada falle"
    )


def test_el_buscador_enlaza_al_como_citar_y_el_ancla_existe():
    """Un ancla rota no da error: deja al lector en lo alto de otra página.

    El enlace del pie de resultados apunta a `aviso-legal.html#como-citar`.
    Si alguien renombra el `id` de la sección —o la quita— el enlace sigue
    funcionando: lleva al aviso legal y se queda arriba del todo, a cuatro
    secciones de lo que el lector buscaba. No hay 404 que lo delate.
    """
    buscador = (FRONT / "buscador.html").read_text(encoding="utf-8")
    legal = (FRONT / "aviso-legal.html").read_text(encoding="utf-8")

    enlace = re.search(r'href="aviso-legal\.html#([\w-]+)"', buscador)
    assert enlace, "el buscador no enlaza a la sección de cómo citar"

    ancla = enlace.group(1)
    assert re.search(rf'id="{re.escape(ancla)}"', legal), (
        f"el buscador enlaza a #{ancla}, pero ese id no existe en "
        f"aviso-legal.html: el enlace dejaría al lector arriba del todo"
    )


def test_el_ano_del_copyright_no_esta_escrito_en_ninguna_pagina():
    """Un «© 2026» clavado envejece de golpe en todo el sitio el 1 de enero.

    Estaba escrito a mano en las 21 páginas que llevan pie. No rompe nada
    —un aviso de copyright con el año viejo sigue siendo válido—, pero da
    la impresión de web abandonada justo en la que se presenta como fuente
    al día. Y corregirlo a mano son 21 ediciones cada enero.

    Ahora el año lo pone `fechas.js`. El respaldo del HTML sí lleva un año,
    y debe llevarlo: es el de publicación, un dato cierto, y es lo que ve
    quien entre sin JavaScript. Lo que este test exige es que ese año viva
    **dentro del hueco** y no suelto detrás del «©», que es la diferencia
    entre un respaldo y un número olvidado.
    """
    paginas = sorted(FRONT.glob("*.html"))
    assert paginas, "no se han encontrado páginas en frontend/"

    sueltos, sin_script = [], []

    for pagina in paginas:
        html = pagina.read_text(encoding="utf-8")
        if "©" not in html:
            continue

        # El año pegado al © sin pasar por el hueco.
        if re.search(r"©\s*(19|20)\d{2}", html):
            sueltos.append(pagina.name)

        if 'data-fecha="anio-footer"' in html and "js/fechas.js" not in html:
            sin_script.append(pagina.name)

    assert not sueltos, (
        f"estas páginas llevan el año del copyright escrito a mano: {sueltos}"
    )
    assert not sin_script, (
        f"estas páginas tienen el hueco del año pero no cargan fechas.js, "
        f"así que se quedarían con el año de respaldo para siempre: {sin_script}"
    )


def test_todas_las_paginas_con_pie_tienen_el_hueco_del_ano():
    """Una página que se quede fuera no se nota: su pie parece normal.

    Es el reverso del test de arriba. Aquel caza el año suelto; este caza
    la página que se queda sin pie dinámico porque alguien la creó copiando
    una plantilla vieja. Las dos a la vez, porque ninguna sola basta.
    """
    con_copyright, con_hueco = [], []

    for pagina in sorted(FRONT.glob("*.html")):
        html = pagina.read_text(encoding="utf-8")
        if "Recopilación y Análisis de Subvenciones DGDA" not in html:
            continue
        con_copyright.append(pagina.name)
        if 'data-fecha="anio-footer"' in html:
            con_hueco.append(pagina.name)

    assert con_copyright, "ninguna página lleva el aviso de copyright"
    faltan = sorted(set(con_copyright) - set(con_hueco))
    assert not faltan, (
        f"estas páginas llevan el aviso de copyright sin el hueco del año: {faltan}"
    )


@pytest.mark.parametrize(
    "selector, bloque",
    [
        ('<p class="footer-principal__aclaracion">', "aclaración"),
        ('<div class="footer-principal__creditos">', "créditos"),
    ],
)
def test_las_dos_frases_de_cada_bloque_del_pie_van_cada_una_en_su_linea(selector, bloque):
    """Los dos bloques del pie llevan dos frases, y se leían como una.

    En los créditos son la procedencia de los datos y el aviso de
    copyright; en la aclaración, que la web es independiente y que no
    tramita nada. En los dos casos iban seguidas y en una pantalla de
    portátil la segunda arrancaba a mitad de renglón y se partía por donde
    cayera. Lo vio Vero en el pie de la portada, primero uno y luego el
    otro.

    El salto es cosa del CSS y no del HTML —`display: block` sobre un
    `span`, no un `<br>`—, así que el test comprueba las dos mitades: que
    cada frase vaya envuelta en el marcado que le toca **y** que la regla
    que lo hace visible exista. Con el marcado solo, los dos `span`
    seguirían seguidos en la misma línea y no se notaría que falta nada.
    """
    cierre = "</p>" if selector.startswith("<p") else "</div>"
    paginas = [
        p for p in sorted(FRONT.glob("*.html"))
        if selector in p.read_text(encoding="utf-8")
    ]
    assert paginas, f"ninguna página tiene el bloque de {bloque} del pie"

    sin_partir = []
    for pagina in paginas:
        trozo = re.search(
            re.escape(selector) + r"(.*?)" + re.escape(cierre),
            pagina.read_text(encoding="utf-8"),
            re.S,
        )
        if not trozo:
            continue
        if trozo.group(1).count('class="footer-linea"') != 2:
            sin_partir.append(pagina.name)

    assert not sin_partir, (
        f"en estas páginas el bloque de {bloque} del pie no está partido en "
        f"sus dos frases: {sin_partir}"
    )

    css = (FRONT / "css" / "styles.css").read_text(encoding="utf-8")
    regla = re.search(r"\.footer-linea\s*\{([^}]*)\}", css)
    assert regla, "no existe la regla .footer-linea"
    assert "display: block" in regla.group(1), (
        "sin `display: block` los dos span siguen seguidos en la misma línea: "
        "el marcado estaría puesto y no se vería ninguna diferencia"
    )
