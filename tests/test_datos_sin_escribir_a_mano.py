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
