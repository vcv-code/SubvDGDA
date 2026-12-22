"""
Parser de la resolución definitiva de concesión EPA 2026.

Lo que de verdad se vigila aquí son los NOMBRES. Los recuentos ya los comprueba
el propio parser antes de devolver nada, y si fallaran no habría JSON que leer;
estos tests existen porque un nombre cortado no rompe ningún recuento.

En este documento los nombres largos se parten en dos renglones, y pdfplumber no
los devuelve como una celda con salto de línea sino como dos filas, la segunda
sin expediente ni NIF. Leído a lo fácil, dieciséis entidades se quedan con el
nombre a medias —«ASOCIACION PROTECTORA» a secas— y quince pierden la línea de
actuación. Nada de eso da error: da datos, y los datos se publican.

No es un riesgo teórico. En los datos de EELL 2023 estuvo publicado
«Ayuntamiento de Los», que era Los Montesinos, y venía exactamente de este
mecanismo: nos lo encontró una lectora. De ahí que la mitad de este fichero sean
nombres concretos escritos a mano desde el PDF.

Los números contra los que se contrasta no son de nadie: los declara la propia
resolución en su antecedente segundo, sus fundamentos quinto y sexto y sus
resuelvos primero a tercero.
"""
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
PDF = RAIZ / "data/raw/epas/2026/resolucion-def-EPA2026.pdf"
JSON = RAIZ / "data/processed/epas/2026/epas_2026.json"

pytestmark = pytest.mark.skipif(
    not JSON.exists(),
    reason="falta el JSON de EPA 2026; se genera con el parser desde el PDF")


@pytest.fixture(scope="module")
def datos():
    return json.loads(JSON.read_text(encoding="utf-8"))


# ─────────────────────────────────────────────
# LO QUE DECLARA LA RESOLUCIÓN
# ─────────────────────────────────────────────

def test_cada_anexo_lleva_el_estado_que_le_toca(datos):
    """En EPA 2026 los anexos no significan lo mismo que en EELL 2026, donde el
    III son las desistidas. Aquí el III son las que se quedaron sin crédito:
    189 entidades que sí cumplían y sí puntuaron. Publicarlas como desistidas
    —que es lo que diría un parser copiado del de EELL— sería decir que
    renunciaron."""
    por_anexo = {}
    for r in datos:
        por_anexo.setdefault(r["_meta"]["anexo"], set()).add(r["estado"])
    assert por_anexo == {"I": {"concedida"},
                         "II": {"excluida"},
                         "III": {"no_beneficiaria"}}


def test_los_recuentos_son_los_que_declara_la_resolucion(datos):
    from collections import Counter
    recuento = Counter(r["estado"] for r in datos)
    assert recuento["concedida"] == 448        # resuelve primero
    assert recuento["excluida"] == 122         # fundamento quinto
    assert recuento["no_beneficiaria"] == 189  # fundamento sexto
    assert len(datos) == 759                   # antecedente segundo
    # 637 evaluadas = las concedidas más las que se quedaron sin crédito
    assert recuento["concedida"] + recuento["no_beneficiaria"] == 637


def test_el_dinero_cuadra_al_centimo_con_el_credito(datos):
    concedidas = [r for r in datos if r["estado"] == "concedida"]
    total = round(sum(r["importe"] for r in concedidas), 2)
    assert total == 1_994_971.58
    # El reparto entre líneas estaba fijado de antemano: a colonias felinas le
    # toca el millón redondo, y eso no sale de la valoración.
    colonias = round(sum(r["importe"] for r in concedidas
                         if r["linea"] == "colonias_felinas"), 2)
    assert colonias == 1_000_000.00


def test_el_corte_de_cada_linea_es_el_que_dice_el_resuelvo_primero(datos):
    """La prueba más barata de que cada cifra viene de su columna: si una
    puntuación se hubiera leído del importe o del orden, la mínima concedida de
    su línea dejaría de coincidir con el corte declarado."""
    concedidas = [r for r in datos if r["estado"] == "concedida"]
    cortes = {"colonias_felinas": 41.00, "animales_abandonados": 45.55}
    for linea, corte in cortes.items():
        puntos = [r["puntuacion"] for r in concedidas if r["linea"] == linea]
        assert min(puntos) == corte

    # Y por el otro lado: la mejor de las que se quedaron sin crédito tiene que
    # quedar por debajo del corte de su línea.
    sin_credito = [r for r in datos if r["estado"] == "no_beneficiaria"]
    for linea, corte in cortes.items():
        puntos = [r["puntuacion"] for r in sin_credito if r["linea"] == linea]
        assert max(puntos) < corte


def test_el_importe_es_la_puntuacion_por_una_constante_de_la_linea(datos):
    """Cada línea reparte su crédito a tanto el punto. No es una curiosidad: es
    una comprobación cruzada de tres columnas a la vez. Si una puntuación o un
    importe se hubieran leído de la fila de al lado, ese registro se saldría de
    la constante aunque los totales siguieran cuadrando."""
    concedidas = [r for r in datos if r["estado"] == "concedida"]
    for linea in ("colonias_felinas", "animales_abandonados"):
        ratios = [r["importe"] / r["puntuacion"] for r in concedidas
                  if r["linea"] == linea]
        assert max(ratios) - min(ratios) < 0.01, \
            f"{linea}: los euros por punto van de {min(ratios)} a {max(ratios)}"


def test_el_orden_de_cada_linea_va_de_uno_a_ene_sin_huecos(datos):
    """El orden es el puesto dentro de la línea y sigue corriendo del anexo I
    al III: el 229 de animales abandonados es la primera que se quedó sin
    crédito. Un hueco en la serie es un registro perdido o duplicado."""
    evaluados = [r for r in datos
                 if r["estado"] in ("concedida", "no_beneficiaria")]
    for linea in ("colonias_felinas", "animales_abandonados"):
        ordenes = sorted(r["orden"] for r in evaluados if r["linea"] == linea)
        assert ordenes == list(range(1, len(ordenes) + 1))


# ─────────────────────────────────────────────
# LOS NOMBRES
# ─────────────────────────────────────────────

# Los DIECISÉIS nombres que la lectura por celdas dejaba a medias, con el
# nombre entero copiado del documento. Cada uno está comprobado contra la capa
# de texto del PDF, que une los renglones de una celda en orden de lectura y es
# por tanto una segunda lectura independiente de la que hace el parser.
#
# El número importa: «siete» fue la primera cuenta, sacada de las filas que
# pdfplumber emitía aparte en el anexo I. Contando de verdad —comparando la
# lectura por celdas con la lectura por coordenadas, registro a registro— son
# dieciséis nombres y quince líneas de actuación.
NOMBRES_PARTIDOS = {
    "2026B001": "ASOCIACIÓN EN DEFENSA Y AYUDA DE LOS ANIMALES ABANDONADOS "
                "(ASOCIACIÓN ADAANA)",
    "2026B003": "ASOCIACIÓN PROTECTORA DE ANIMALES Y MEDIO AMBIENTE, LOS NOGALES",
    "2026B006": "BUSKAT, ASOCIACIÓN PARA LA DEFENSA DE LOS ANIMALES DE BUSTURIALDEA",
    "2026B293": "ASOC. PROTECTORA DE ANIMALES RESCATE BERJA",
    "2026B294": "ASOCIACION DE AYUDA A ANIMALES ABANDONADOS DEJAN HUELLA",
    "2026B298": "ASOC. MASSAMAGATS, AYUDANOS A AYUDARLES",
    "2026B310": "ASOCIACION PROTECTORA CER GATOS ELCHE",
    "2026B325": "ASOCIACION PROTECTORA DE ANIMALES LINDA PULGOSA",
    "2026B328": "ASOCIACIÓN PROTECTORA DE ANIMALES DE VILLALONGA",
    "2026B337": "ASOCIACIÓN AMIGOS DEL PERRO DESCALZO",
    "2026B354": "ASOCIACION PROTECTORA ANIMALEJOS CALALBERCHE",
    "2026B356": "MICHINOS, COLONIA FELINA DE CEREZO DE ABAJO",
    "2026B367": "ASOCIACIÓN PLATAFORMA ANIMALISTA DE LORCA",
    "2026B402": "ASOCIACIÓN PROTECTORA DE ANIMALES Y PLANTAS THE ANIMAL'S HOME",
    "2026B425": "ASOCIACION PROTECTORA DE ANIMALES DE DENIA (APAD)",
    # Este se parte entre dos PÁGINAS: la mitad está al final de la 24 y el
    # resto al principio de la 25. Cortado, acababa en «...PARA EL CONTROL Y».
    "2026B569": ("KATUETXE HERNANIKO ELKARTEA PARA EL CONTROL Y "
                 "PROTECCIÓN DE LOS GATOS CALLEJEROS"),
}

# Las quince a las que, además, la lectura por celdas les quitaba la línea de
# actuación, porque «COLONIAS» y «FELINAS» caían en filas distintas.
SIN_LINEA_AL_LEER_POR_CELDAS = [
    "2026B004", "2026B012", "2026B016", "2026B293", "2026B298", "2026B304",
    "2026B310", "2026B325", "2026B330", "2026B337", "2026B342", "2026B354",
    "2026B378", "2026B396", "2026B425",
]


def test_son_dieciseis_los_nombres_que_hay_que_vigilar(datos):
    """Que la lista de arriba no se quede corta en silencio."""
    assert len(NOMBRES_PARTIDOS) == 16
    assert len(SIN_LINEA_AL_LEER_POR_CELDAS) == 15


@pytest.mark.parametrize("expediente", SIN_LINEA_AL_LEER_POR_CELDAS)
def test_las_lineas_partidas_en_dos_renglones_llegan_enteras(datos, expediente):
    registro = next(r for r in datos if r["num_expediente"] == expediente)
    assert registro["linea"] in ("colonias_felinas", "animales_abandonados")


@pytest.mark.parametrize("expediente,nombre", sorted(NOMBRES_PARTIDOS.items()))
def test_los_nombres_partidos_en_dos_renglones_llegan_enteros(datos, expediente, nombre):
    registro = next(r for r in datos if r["num_expediente"] == expediente)
    assert registro["entidad"] == nombre


def test_ninguna_entidad_se_queda_sin_nombre_ni_a_medias(datos):
    """Un nombre cortado no se detecta solo, pero sí se detecta que acabe donde
    ningún nombre acaba: en una preposición, una conjunción o un artículo. Así
    se vio «Ayuntamiento de Los»."""
    assert all(r["entidad"] for r in datos), "hay registros sin nombre"
    colgados = [r["num_expediente"] for r in datos
                if r["entidad"].split()[-1].upper()
                in {"DE", "DEL", "LA", "LAS", "EL", "LOS", "Y", "E", "PARA",
                    "POR", "CON", "EN", "A", "AL", "I", "DELS", "DE LA"}]
    assert not colgados, f"nombres que acaban en palabra de enlace: {colgados}"


def test_el_texto_se_lee_pese_a_la_capa_rota(datos):
    """El PDF viene sin tabla ToUnicode y pdfplumber devuelve
    «(cid:83)(cid:69)...». Si la descodificación dejara de aplicarse, los
    nombres saldrían como códigos y no lo notaría nadie hasta verlo publicado."""
    assert not any("(cid:" in r["entidad"] for r in datos)
    nombres = " ".join(r["entidad"] for r in datos)
    assert "ASOCIACION" in nombres
    assert "Ó" in nombres and "É" in nombres, "se han perdido los acentos"


def test_el_sello_de_firma_no_se_cuela_en_los_datos(datos):
    """El sello del Portal de Subvenciones corre tumbado por el margen
    izquierdo y, leído como texto, sale al revés: «ODAMRIF» es «FIRMADO». Cae
    justo en la columna del expediente."""
    plano = " ".join(f"{r['entidad']} {r['num_expediente']} {r['cif']}"
                     for r in datos)
    for rastro in ("ODAMRIF", "OLLORAC", "CSV", "hacienda.gob.es"):
        assert rastro not in plano


# ─────────────────────────────────────────────
# LA FORMA DEL REGISTRO
# ─────────────────────────────────────────────

def test_todos_los_registros_tienen_la_misma_forma(datos):
    """Los tres anexos traen columnas distintas: el II da motivos de exclusión
    y no da puntuación, el III da puntuación y no da importe. Es fácil acabar
    con tres formas de registro en el mismo fichero.

    Importa porque el pipeline lee con `.get()`: una clave que falta no da
    error, devuelve None, y entonces «aquí no hay dato» y «se perdió el dato»
    dejan de distinguirse.
    """
    formas = {frozenset(r) for r in datos}
    assert len(formas) == 1, f"hay {len(formas)} formas de registro distintas"


def test_el_vocabulario_es_el_que_espera_el_unificador(datos):
    """`cargar_epas` lee estos nombres de campo. Si el parser los cambiara, no
    fallaría nada: el dataset saldría con los campos a None."""
    anterior = RAIZ / "data/processed/epas/2025/epas_2025.json"
    if not anterior.exists():
        pytest.skip("no está el dataset de 2025 con el que comparar")
    d25 = json.loads(anterior.read_text(encoding="utf-8"))
    campos_2025 = {k for r in d25 for k in r}
    assert campos_2025 <= set(datos[0]), \
        f"faltan campos que sí trae 2025: {sorted(campos_2025 - set(datos[0]))}"
    for r in datos[:5]:
        assert r["anio"] == 2026


def test_las_lineas_de_actuacion_usan_el_vocabulario_de_siempre(datos):
    """Dos valores y nada más. Un tercero querría decir que una línea se ha
    leído a medias («COLONIAS» sin su «FELINAS»), que es lo que pasaba al
    juntar las filas por su índice de celda."""
    assert {r["linea"] for r in datos} == {"colonias_felinas",
                                           "animales_abandonados", None}
    # Solo las excluidas van sin línea: no llegaron a evaluarse.
    sin_linea = [r for r in datos if r["linea"] is None]
    assert all(r["estado"] == "excluida" for r in sin_linea)
    assert len(sin_linea) == 122


def test_las_excluidas_traen_todas_su_motivo(datos):
    """El anexo II numera los motivos del 1 al 42 y una misma solicitud puede
    acumular varios: «10, 11, 15, 19, 23, 26, 29» es una sola entidad. El
    motivo se guarda tal cual, en texto, que es como lo publica el documento."""
    excluidas = [r for r in datos if r["estado"] == "excluida"]
    assert all(r["causa_exclusion"] for r in excluidas)
    codigos = {c.strip() for r in excluidas
               for c in r["causa_exclusion"].split(",")}
    assert all(c.isdigit() and 1 <= int(c) <= 42 for c in codigos), \
        f"motivos con pinta rara: {sorted(codigos)}"
    # Varios motivos en la misma solicitud, que es lo que se perdería al
    # tomarlos por un número suelto.
    assert any("," in r["causa_exclusion"] for r in excluidas)


def test_las_desistidas_van_como_excluidas_y_se_sabe_cuales_son(datos):
    """En EPA 2026 las desistidas no tienen anexo propio: van en el II con el
    motivo 42, «desistimiento voluntario durante el trámite de audiencia». Se
    guardan como «excluida» porque es lo que acuerda el resuelvo segundo, y el
    motivo deja el rastro por si algún día conviene separarlas."""
    desistidas = [r for r in datos
                  if "42" in (r["causa_exclusion"] or "").split(", ")]
    assert len(desistidas) == 3
    assert all(r["estado"] == "excluida" for r in desistidas)


def test_tres_ayuntamientos_entran_por_el_anexo_de_excluidas(datos):
    """Las EPAs son para entidades de protección animal, así que el NIF normal
    aquí empieza por G. Tres ayuntamientos solicitaron igual y el anexo II los
    excluye con el motivo 1, «la entidad no reúne la condición de
    beneficiaria». Si el filtro de NIF exigiera G, desaparecerían."""
    ayuntamientos = [r for r in datos if r["cif"].startswith("P")]
    assert len(ayuntamientos) == 3
    assert all(r["estado"] == "excluida" for r in ayuntamientos)
    assert all(r["causa_exclusion"] == "1" for r in ayuntamientos)


def test_no_hay_expedientes_repetidos(datos):
    expedientes = [r["num_expediente"] for r in datos]
    assert len(set(expedientes)) == len(expedientes)
    assert all(e.startswith("2026B") for e in expedientes)


# ─────────────────────────────────────────────
# LAS FUNCIONES PURAS
# ─────────────────────────────────────────────

def test_descifrar_recupera_el_texto_de_la_capa_rota():
    from scripts.data_extractor.parser_EPAs_PDF_2026 import descifrar
    assert descifrar("(cid:71)(cid:65)(cid:84)(cid:79)") == "GATO"
    # Si algún año el PDF viniera bien, la función no debe estorbar.
    assert descifrar("ASOCIACIÓN FELINA") == "ASOCIACIÓN FELINA"
    assert descifrar(None) == ""


def test_a_float_entiende_el_formato_del_documento():
    from scripts.data_extractor.parser_EPAs_PDF_2026 import a_float
    assert a_float("3.462,96 €") == 3462.96
    assert a_float("1.994.971,58 €") == 1994971.58
    assert a_float("47,45") == 47.45
    assert a_float("") is None
    assert a_float("COLONIAS FELINAS") is None


def test_es_rotulo_reconoce_la_cabecera_aunque_venga_en_una_sola_tirada():
    """pdfplumber no devuelve palabras sueltas sino tiradas de texto, y en el
    anexo II la cabecera sale junta: «MOTIVOS DE».

    Comparar la tirada entera contra la tabla de rótulos la dejaba fuera, y
    entonces la banda de cabecera parecía traer un dato en la columna de los
    motivos. Se vio al cerrar un camino por el que esa banda se daba por
    recogida sin estar en ningún registro.
    """
    from scripts.data_extractor.parser_EPAs_PDF_2026 import _es_rotulo
    assert _es_rotulo("MOTIVOS DE") is True
    assert _es_rotulo("MOTIVOS DE", "causa_exclusion") is True
    assert _es_rotulo("ENTIDAD", "entidad") is True
    # El mismo rótulo, pero en la columna de al lado: no se da por bueno.
    assert _es_rotulo("ENTIDAD", "importe") is False
    # Un nombre de entidad no es un rótulo, ni aunque lleve un «DE».
    assert _es_rotulo("PROTECCIÓN DE LOS GATOS") is False
    assert _es_rotulo("DE") is False
    assert _es_rotulo("") is False


# ─────────────────────────────────────────────
# EL PARSER SE NIEGA
# ─────────────────────────────────────────────

def test_el_parser_se_niega_a_devolver_datos_que_no_cuadren():
    """validar() lanza en vez de avisar, a propósito: un registro mal extraído
    aquí se publica como dinero concedido a una protectora concreta."""
    from scripts.data_extractor.parser_EPAs_PDF_2026 import validar

    datos = json.loads(JSON.read_text(encoding="utf-8"))
    assert validar(datos, []) is True

    # Un importe de más: los totales dejan de cuadrar.
    tocado = [dict(r) for r in datos]
    tocado[0]["importe"] = (tocado[0]["importe"] or 0) + 1000
    with pytest.raises(ValueError, match="no cuadra"):
        validar(tocado, [])

    # Un registro de menos: el orden de su línea se queda con un hueco.
    with pytest.raises(ValueError, match="no cuadra"):
        validar(datos[1:], [])

    # Y una palabra que no ha recogido nadie, que es como se detecta un trozo
    # de nombre perdido.
    with pytest.raises(ValueError, match="no cuadra"):
        validar(datos, ["CALLEJEROS"])


# ─────────────────────────────────────────────
# EL CATÁLOGO DE MOTIVOS DE EXCLUSIÓN
# ─────────────────────────────────────────────
#
# Sin `epa.2026` en `data/final/causas_exclusion.json`, los 122 registros
# excluidos se quedan con los códigos sin resolver y
# `normalizar_causa_exclusion.py` **se niega a guardar el dataset**. Es decir:
# la carga del año se para en seco. Estos tests comprueban que el catálogo y
# los datos encajan antes de llegar ahí.

CATALOGO_2026 = json.loads(
    (RAIZ / "data/final/causas_exclusion.json").read_text(encoding="utf-8")
)["epa"]["2026"]


def _codigos_usados(registros):
    """Los códigos que de verdad aparecen en los datos, uno por token."""
    usados = set()
    for r in registros:
        if r.get("causa_exclusion"):
            for token in str(r["causa_exclusion"]).replace(";", ",").split(","):
                if token.strip():
                    usados.add(token.strip())
    return usados


def test_todos_los_motivos_de_los_datos_estan_en_el_catalogo(datos):
    """
    Si falta un código, el normalizador no guarda y la carga se queda a medias.
    """
    faltan = sorted(_codigos_usados(datos) - set(CATALOGO_2026))
    assert not faltan, f"códigos en los datos que el catálogo no conoce: {faltan}"


def test_el_catalogo_salta_del_29_al_32_como_el_documento():
    """
    La resolución numera hasta el 42 pero **no tiene 30 ni 31**: pasa de
    «ESTATUTOS» a «CERTIFICADO AEAT». Son 40 motivos, no 42. Si alguien
    rellena los dos huecos, se estará inventando dos causas de exclusión.
    """
    codigos = sorted(int(c) for c in CATALOGO_2026)
    assert len(codigos) == 40
    assert codigos[0] == 1 and codigos[-1] == 42
    assert set(range(1, 43)) - set(codigos) == {30, 31}


def test_la_numeracion_de_2026_no_es_la_de_2025():
    """
    Los códigos no son comparables entre años y conviene que quede probado:
    el 1 de 2025 es «no es una entidad de protección animal» y el de 2026 es
    «no reúne la condición de beneficiaria». Mezclarlos daría una gráfica
    plausible y falsa.
    """
    catalogo = json.loads(
        (RAIZ / "data/final/causas_exclusion.json").read_text(encoding="utf-8")
    )["epa"]
    assert catalogo["2025"]["1"]["motivo"] != catalogo["2026"]["1"]["motivo"]


def test_las_tres_que_renunciaron_llevan_el_motivo_42(datos):
    """
    El 42 es «desistimiento voluntario de la solicitud durante el trámite de
    audiencia», y lo llevan exactamente las tres entidades que estaban como
    beneficiarias en la propuesta provisional y renunciaron después.
    """
    assert CATALOGO_2026["42"]["motivo"].startswith("Desistimiento voluntario")
    con42 = [r for r in datos
             if r.get("causa_exclusion") and "42" in
             str(r["causa_exclusion"]).replace(";", ",").split(",")]
    assert len(con42) == 3
    assert all(r["estado"] == "excluida" for r in con42)


def test_ningun_motivo_del_catalogo_viene_vacio_ni_a_medias():
    """Un motivo cortado se publicaría tal cual en el buscador de exclusiones."""
    for codigo, entrada in CATALOGO_2026.items():
        motivo = entrada.get("motivo", "")
        assert len(motivo) > 15, f"el motivo {codigo} parece cortado: {motivo!r}"
        assert motivo.endswith("."), f"el motivo {codigo} no termina en punto"
        assert "(cid:" not in motivo, f"el motivo {codigo} trae texto sin descifrar"
