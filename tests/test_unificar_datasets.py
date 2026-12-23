"""
Tests unitarios para las funciones de normalización de unificar_datasets.py.

Se prueban las transformaciones puras (sin I/O ni BD): normalización de
estados EPA y EELL, limpieza de importes, entidades y puntuaciones.
"""
from pathlib import Path

import pytest
from scripts.data_processing.unificar_datasets import (
    normalizar_estado_epa,
    normalizar_estado_eell,
    limpiar_importe,
    limpiar_entidad,
    limpiar_puntuacion,
    limpiar_estado,
    indexar_solicitudes_epa,
    resolver_anio_epa,
    corregir_identidad,
    corregir_miembros_agrupacion,
    CIF_CORREGIDO,
    NOMBRE_CORREGIDO,
    CIF_AUSENTE,
    CIF_DE_OTRO,
    provincia_ccaa_de_cif,
    _CIF_OVERRIDE,
)

RAIZ = Path(__file__).parent.parent


# ─────────────────────────────────────────────
# normalizar_estado_epa
# El BOE llama "denegada" a dos realidades distintas según el año.
# ─────────────────────────────────────────────

def test_denegada_hasta_2023_es_excluida():
    assert normalizar_estado_epa("denegada", 2021) == "excluida"
    assert normalizar_estado_epa("denegada", 2022) == "excluida"
    assert normalizar_estado_epa("denegada", 2023) == "excluida"

def test_denegada_desde_2024_es_no_beneficiaria():
    assert normalizar_estado_epa("denegada", 2024) == "no_beneficiaria"
    assert normalizar_estado_epa("denegada", 2025) == "no_beneficiaria"

def test_otros_estados_epa_no_cambian():
    for estado in ("concedida", "excluida", "desistida", "no_beneficiaria"):
        assert normalizar_estado_epa(estado, 2024) == estado
        assert normalizar_estado_epa(estado, 2021) == estado


# ─────────────────────────────────────────────
# normalizar_estado_eell
# Concedida con importe 0 → no_beneficiaria (datos PDF sin importe real).
# ─────────────────────────────────────────────

def test_concedida_sin_importe_es_no_beneficiaria():
    assert normalizar_estado_eell("concedida", 0.0) == "no_beneficiaria"
    assert normalizar_estado_eell("concedida", None) == "no_beneficiaria"

def test_concedida_con_importe_permanece():
    assert normalizar_estado_eell("concedida", 5000.0) == "concedida"

def test_otros_estados_eell_no_cambian():
    for estado in ("excluida", "desistida", "no_beneficiaria"):
        assert normalizar_estado_eell(estado, 0.0) == estado


# ─────────────────────────────────────────────
# limpiar_importe
# ─────────────────────────────────────────────

def test_importe_none_da_cero():
    assert limpiar_importe(None) == 0.0

def test_importe_string_vacio_da_cero():
    assert limpiar_importe("") == 0.0

def test_importe_float_valido():
    assert limpiar_importe(3445.36) == 3445.36

def test_importe_entero():
    assert limpiar_importe(1000) == 1000.0

def test_importe_no_parseable_da_cero():
    assert limpiar_importe("no es un número") == 0.0


# ─────────────────────────────────────────────
# limpiar_entidad
# ─────────────────────────────────────────────

def test_entidad_none_da_none():
    assert limpiar_entidad(None) is None

def test_entidad_vacia_da_none():
    assert limpiar_entidad("") is None
    assert limpiar_entidad("   ") is None

def test_entidad_none_string_da_none():
    assert limpiar_entidad("None") is None

def test_entidad_normal_queda_igual():
    assert limpiar_entidad("  Asociación Gatos Madrid  ") == "Asociación Gatos Madrid"


# ─────────────────────────────────────────────
# limpiar_puntuacion
# ─────────────────────────────────────────────

def test_puntuacion_none_da_none():
    assert limpiar_puntuacion(None) is None

def test_puntuacion_float():
    assert limpiar_puntuacion(76.5) == 76.5

def test_puntuacion_no_numerica_da_none():
    assert limpiar_puntuacion("no válido") is None


# ─────────────────────────────────────────────
# limpiar_estado
# ─────────────────────────────────────────────

def test_estado_none_da_none():
    assert limpiar_estado(None) is None

def test_estado_vacio_da_none():
    assert limpiar_estado("") is None

def test_estado_normaliza_a_minusculas():
    assert limpiar_estado("Concedida") == "concedida"
    assert limpiar_estado("EXCLUIDA") == "excluida"


# ─────────────────────────────────────────────
# resolver_anio_epa
# Resoluciones tardías: una solicitud del año N cuya resolución no se publica
# hasta el BOE de N+1 debe atribuirse a la convocatoria N, no al fichero N+1.
# Solo se reatribuye si el mismo expediente Y el mismo CIF están en el año N.
# ─────────────────────────────────────────────

@pytest.fixture
def indice_epa():
    """Réplica reducida del dataset real con los cuatro casos cross-year."""
    return indexar_solicitudes_epa({
        2021: [
            # El BOE de 2021 publica un expediente numerado como 2022...
            {"num_expediente": "SUBV2022021", "cif": "G01779131"},
            # ...y otro con errata de año en el número (2032).
            {"num_expediente": "SUBV2032021", "cif": "G98657232"},
        ],
        2022: [
            # Mismo número que en 2021 pero OTRA entidad: el BOE lo reutilizó.
            {"num_expediente": "SUBV2022021", "cif": "G66561812"},
            {"num_expediente": "SUBV2022659", "cif": "G90180365"},
        ],
        2023: [
            {"num_expediente": "2023B628", "cif": "G45844933"},
            # Resolución tardía del expediente de 2022, misma entidad.
            {"num_expediente": "SUBV2022659", "cif": "G90180365"},
        ],
        2024: [
            # Resolución tardía del expediente de 2023, misma entidad.
            {"num_expediente": "2023B628", "cif": "G45844933"},
        ],
    })


def test_anio_declarado_igual_al_fichero_no_cambia(indice_epa):
    item = {"anio": 2023, "num_expediente": "2023B628", "cif": "G45844933"}
    assert resolver_anio_epa(item, 2023, indice_epa) == 2023

def test_sin_anio_declarado_usa_el_del_fichero(indice_epa):
    item = {"anio": None, "num_expediente": "LO_QUE_SEA", "cif": "G00000000"}
    assert resolver_anio_epa(item, 2025, indice_epa) == 2025

def test_resolucion_tardia_se_reatribuye_a_su_convocatoria(indice_epa):
    """La Sexta Huella: expediente de 2022 resuelto en el BOE de 2023."""
    item = {"anio": 2022, "num_expediente": "SUBV2022659", "cif": "G90180365"}
    assert resolver_anio_epa(item, 2023, indice_epa) == 2022

def test_resolucion_tardia_de_2023_resuelta_en_2024(indice_epa):
    """Amibichos: expediente de 2023 resuelto en el BOE de 2024."""
    item = {"anio": 2023, "num_expediente": "2023B628", "cif": "G45844933"}
    assert resolver_anio_epa(item, 2024, indice_epa) == 2023

def test_numero_reutilizado_por_otra_entidad_no_se_reatribuye(indice_epa):
    """SUBV2022021: mismo número en 2021 y 2022 pero CIF distinto.

    Es el falso positivo que justifica comprobar el CIF: sin esa comprobación
    ambas entidades colapsarían bajo la misma clave de deduplicación.
    """
    item = {"anio": 2022, "num_expediente": "SUBV2022021", "cif": "G01779131"}
    assert resolver_anio_epa(item, 2021, indice_epa) == 2021

def test_anio_con_errata_no_se_reatribuye(indice_epa):
    """SUBV2032021: declara 2032, año para el que no hay fichero."""
    item = {"anio": 2032, "num_expediente": "SUBV2032021", "cif": "G98657232"}
    assert resolver_anio_epa(item, 2021, indice_epa) == 2021

def test_mismo_expediente_distinto_cif_no_se_reatribuye(indice_epa):
    """Aunque el año declarado exista, si el CIF no casa se queda en su fichero."""
    item = {"anio": 2022, "num_expediente": "SUBV2022659", "cif": "G99999999"}
    assert resolver_anio_epa(item, 2023, indice_epa) == 2023

def test_indice_agrupa_por_anio_de_fichero(indice_epa):
    assert ("SUBV2022659", "G90180365") in indice_epa[2022]
    assert ("SUBV2022659", "G90180365") not in indice_epa[2021]


# ─────────────────────────────────────────────
# corregir_identidad
# Erratas del BOE verificadas contra fuentes oficiales. Sin estas correcciones
# la entidad sale partida en dos fichas y su histórico se ve incompleto.
# ─────────────────────────────────────────────

def test_gat_i_cua_2024_se_une_a_los_demas_anios():
    """El BOE de 2024 transpuso dos dígitos: …37041 -> …34071."""
    cif, nombre, corregido = corregir_identidad("G16734071", "ASSOCIACIÓ GAT I CUA", 2024)
    assert cif == "G16737041"
    assert corregido is True

def test_gat_i_cua_queda_con_una_sola_grafia():
    """Los cuatro años tienen que dar el mismo nombre, no dos."""
    grafias = {
        corregir_identidad(c, n, a)[1]
        for c, n, a in [("G16737041", "ASSOCIACION GAT I CUA", 2022),
                        ("G16737041", "ASSOCIACION GAT I CUA", 2023),
                        ("G16734071", "ASSOCIACIÓ GAT I CUA", 2024),
                        ("G16737041", "ASSOCIACION GAT I CUA", 2025)]
    }
    assert grafias == {"ASSOCIACIÓ GAT I CUA"}

def test_gatos_de_el_puerto_unifica_el_nif_rectificado():
    cif, nombre, _ = corregir_identidad("G72307358", "GATOS DEL PUERTO", 2022)
    assert cif == "G72296254"
    assert nombre == 'ASOCIACIÓN "GATOS DE EL PUERTO"'

def test_cocoa_recupera_el_cif_que_faltaba_en_2021():
    cif, _, corregido = corregir_identidad(None, "LAS ALMAS DE COCOA", 2021)
    assert cif == "G67811000"
    assert corregido is True

def test_cocoa_sin_cif_solo_se_rellena_en_su_anio():
    """La tabla va por (nombre, año) para no asignar a ciegas a un homónimo."""
    assert corregir_identidad(None, "LAS ALMAS DE COCOA", 2030)[0] is None

# ─────────────────────────────────────────────
# Filas que llevan el CIF de otra entidad
#
# Este bloque sustituye a un test que afirmaba lo contrario. Hasta diciembre
# de 2026 se daba por hecho que en EELL 2023 lo que estaba mal era el NOMBRE,
# y se renombraba Casavieja como Carlet y Castilforte como Carrión de
# Calatrava. Eso dejaba a Carlet dos veces en Valencia y a Carrión dos veces
# en Ciudad Real, y borraba de 2023 a dos ayuntamientos que sí se habían
# presentado. Lo vio una lectora, no un test.
# ─────────────────────────────────────────────

def test_las_filas_con_el_cif_de_otro_se_reasignan():
    """
    En EELL 2023 dos municipios llevan el CIF de otro. Lo que está mal es el
    CIF, no el nombre: la relación provisional del mismo año los lista como
    entidades separadas y en orden alfabético, y los dos vuelven en años
    posteriores con su CIF propio (Casavieja en 2025 y 2026, Castilforte
    en 2024).
    """
    assert corregir_identidad(
        "P4608700C", "AYUNTAMIENTO DE CASAVIEJA", 2023,
        tipo="eell", expediente="EXP2023/008788") == \
        ("P0505400B", "AYUNTAMIENTO DE CASAVIEJA", True)
    assert corregir_identidad(
        "P1303100J", "AYUNTAMIENTO DE CASTILFORTE", 2023,
        tipo="eell", expediente="EXP2023/008510") == \
        ("P1909200F", "AYUNTAMIENTO DE CASTILFORTE", True)


def test_la_fila_del_dueno_legitimo_del_cif_no_se_toca():
    """
    Lo que hace delicada esta corrección: el CIF equivocado es, a la vez, el
    CIF correcto de otra fila del mismo documento. Por eso va por expediente
    y no por CIF — cambiarlo en todas partes se llevaría por delante a Carlet
    y a Carrión, que son sus dueños legítimos.
    """
    assert corregir_identidad("P4608700C", "AYUNTAMIENTO DE CARLET", 2023,
                              tipo="eell", expediente="EXP2023/008471")[0] == "P4608700C"
    assert corregir_identidad("P1303100J", "AYUNTAMIENTO DE CARRION CALATRAVA", 2023,
                              tipo="eell", expediente="EXP2023/008756")[0] == "P1303100J"


def test_la_federacion_de_las_palmas_recupera_su_cif():
    """
    El mismo fallo en EPA 2022: la Federación de Las Palmas sale con el CIF
    de L'Aldea. Aquí lo zanjan nuestros propios datos —L'Aldea lleva
    G01708437 en 2022, 2023, 2024 y 2026, y la Federación lleva G76317825 en
    2023 y 2024— y lo confirma la BDNS, cuyas dos concesiones registradas
    para G01708437 son de L'Aldea.
    """
    assert corregir_identidad(
        "G01708437", "FEDERACION DE ASOCIACIONES UNIDAS POR LA DEFENSA ANIMAL "
        "DE LAS PALMAS", 2022, tipo="epa", expediente="SUBV2022656")[0] == "G76317825"
    assert corregir_identidad(
        "G01708437", "ASSOCIACIO L'ALDEA PROJECTE CAT", 2022,
        tipo="epa", expediente="SUBV2022666")[0] == "G01708437"


def test_la_correccion_por_expediente_lleva_tipo_y_ano():
    """
    La clave lleva tipo y año a propósito: un número de expediente no tiene
    por qué ser único entre convocatorias, y reasignar un CIF a la fila
    equivocada sería exactamente el fallo que se está arreglando.
    """
    assert corregir_identidad("P4608700C", "X", 2024,
                              tipo="eell", expediente="EXP2023/008788")[0] == "P4608700C"
    assert corregir_identidad("P4608700C", "X", 2023,
                              tipo="epa", expediente="EXP2023/008788")[0] == "P4608700C"


def test_sin_expediente_la_funcion_se_comporta_como_antes():
    """Quien llame sin expediente no ve ningún cambio de comportamiento."""
    assert corregir_identidad("P4608700C", "AYUNTAMIENTO DE CASAVIEJA", 2023) == \
        ("P4608700C", "AYUNTAMIENTO DE CASAVIEJA", False)


def test_las_reasignaciones_apuntan_a_un_cif_de_verdad():
    """Una entrada vacía o a medias sería una línea muerta que despista."""
    import re
    for (tipo, anio, expediente), destino in CIF_DE_OTRO.items():
        assert tipo in ("epa", "eell"), f"{expediente}: tipo {tipo!r}"
        assert isinstance(anio, int), f"{expediente}: año {anio!r}"
        assert re.match(r"^[A-Z]\d{7}[0-9A-J]$", destino), \
            f"{expediente}: {destino!r} no tiene forma de CIF"


def test_carrion_sigue_unificando_su_grafia():
    """
    Carrión se queda en NOMBRE_CORREGIDO, pero por otro motivo del que
    estaba: el origen lo escribe de cuatro maneras según el año y sin esto
    la ficha se quedaría con la grafía del primer año que entre.
    """
    for grafia in ("AYUNTAMIENTO DE CARRION CALATRAVA",
                   "AYUNTAMIENTO CARRION CALATRAVA",
                   "AYUNTAMIENTO DE CARRION DE CALATRAVA"):
        assert corregir_identidad("P1303100J", grafia, 2024)[1] == \
            "AYUNTAMIENTO DE CARRIÓN DE CALATRAVA"


def test_carlet_ya_no_necesita_correccion_de_nombre():
    """
    Su única fila de 2023 se llama «AYUNTAMIENTO DE CARLET» en el propio
    documento. La entrada que había en NOMBRE_CORREGIDO venía de la lectura
    equivocada y, si volviera, volvería el duplicado.
    """
    assert "P4608700C" not in NOMBRE_CORREGIDO

def test_los_nombres_con_la_codificacion_rota_en_el_origen():
    """
    El origen publica algunos nombres con el apóstrofo convertido en «¿».

    No es un fallo de lectura nuestro: el XML del BOE de 2024 trae ese
    carácter y la resolución de 2026 lo repite. Pero tampoco es el nombre de
    la entidad, y así salía publicado en la web. Se corrige porque otra
    publicación de la misma Dirección General lo escribe bien, que es la
    fuente: 2025 para la primera y 2026 para la segunda.
    """
    assert corregir_identidad(
        "G25477191", "PROTECTORA D¿ANIMALS LYDIA ARGILÉS", 2024)[1] == \
        "PROTECTORA D'ANIMALS LYDIA ARGILÉS"
    assert corregir_identidad(
        "G54952270",
        "ASOCIACIÓN ABAIFA (ASOCIACION BENEFICA PARA LA ADOPCION E INSERCION "
        "DE LOS FELINOS EN ALICANTE¿ DE ALICANTE)", 2024)[1] == \
        ("ASOCIACIÓN ABAIFA (ASOCIACION BENEFICA PARA LA ADOPCION E INSERCION "
         "DE LOS FELINOS EN ALICANTE)")


def test_la_correccion_vale_para_todos_los_anios_de_esa_entidad():
    """
    `NOMBRE_CORREGIDO` va por CIF, no por (CIF, año): el año en que el nombre
    salía bien tiene que seguir saliendo igual, para que la ficha no cambie
    de nombre según el año que se mire.
    """
    for anio in (2024, 2025, 2026):
        assert corregir_identidad(
            "G25477191", "PROTECTORA D'ANIMALS LYDIA ARGILÉS", anio)[1] == \
            "PROTECTORA D'ANIMALS LYDIA ARGILÉS"


def test_ningun_nombre_corregido_lleva_rastro_de_codificacion_rota():
    """Lo que se escribe en la tabla no puede traer el defecto que arregla."""
    for cif, nombre in NOMBRE_CORREGIDO.items():
        for rastro in ("¿", "Ã", "\ufffd"):
            assert rastro not in nombre, f"{cif} sigue con «{rastro}»: {nombre!r}"


# ── El apóstrofo comido ──────────────────────────────────────────────────────

# CIF -> (lo que publica el año malo, lo que publica el año bueno). Los dos
# textos son de la fuente; ninguno está escrito de nuestra cosecha.
APOSTROFO_COMIDO = {
    "P0700400E": ("AJUNTAMENT DALGAIDA", "AJUNTAMENT D'ALGAIDA"),
    "P0700600J": ("AJUNTAMENT DARTA", "AJUNTAMENT D'ARTA"),
    "P0810600G": ("AJUNTAMENT DE LLIÇA DAMUNT", "AJUNTAMENT DE LLIÇA D'AMUNT"),
    "P1212600I": ("AYUNTAMIENTO DE LA VALL DUIXO",
                  "AYUNTAMIENTO DE LA VALL D'UIXO"),
    "P1700800D": ("AJUNTAMENT DANGLÉS", "AJUNTAMENT D'ANGLÉS"),
    "P1706800H": ("AJUNTAMENT DE LESCALA", "AJUNTAMENT DE L'ESCALA"),
    "P1708900D": ("AJUNTAMENT DHOSTALRIC", "AJUNTAMENT D'HOSTALRIC"),
    "P1724800F": ("AJUNTAMENT DE VILOBÍ DONYAR",
                  "AJUNTAMENT DE VILOBÍ D'ONYAR"),
    "P2500200G": ("AJUNTAMENT DAGER", "AJUNTAMENT D'AGER"),
    "P2504100E": ("AJUNTAMENT DARTESA DE SEGRE",
                  "AJUNTAMENT D'ARTESA DE SEGRE"),
    "P2506900F": ("AJUNTAMENT DES BORDES", "AJUNTAMENT D'ES BÒRDES"),
    "P4309400B": ("AYUNTAMIENTO DE MORA DEBRE", "AYUNTAMIENTO DE MORA D'EBRE"),
    "P4318600F": ("AJUNTAMENT DE LAMPOLLA", "AJUNTAMENT DE L'AMPOLLA"),
    "P4611800F": ("AYUNTAMIENTO DE LELIANA", "AYUNTAMIENTO DE L'ELIANA"),
    "P4615300C": ("AJUNTAMENT DE LLOCNOU DEN FENOLLET",
                  "AJUNTAMENT DE LLOCNOU D'EN FENOLLET"),
    "P4618500E": ("AYUNTAMIENTO DE LOLLERIA", "AYUNTAMIENTO DE L'OLLERIA"),
    "P6700010I": ("CONSELL COMARCAL DEL PLA DE LESTANY",
                  "CONSELL COMARCAL DEL PLA DE L'ESTANY"),
    "G02639227": ("ASSOCIACIÓ ANIMALISTA DALÒS DE BALAGUER",
                  "ASSOCIACIÓ ANIMALISTA D'ALÒS DE BALAGUER"),
    "G05447842": ("CAT S CLUB BENIDORM", "CAT'S CLUB BENIDORM"),
    "G55647994": ("ASSOCIACIO CONTRA LABANDONAMENT I MALTRACTAMENT ANIMAL "
                  "(ACOLAMA)",
                  "ASSOCIACIO CONTRA L'ABANDONAMENT I MALTRACTAMENT ANIMAL "
                  "(ACOLAMA)"),
    "G55772057": ("ASSOCIACIO PETJADES DE LEBRE",
                  "ASSOCIACIO PETJADES DE L'EBRE"),
    "G63685853": ("ASSOCIACIO PROTECTORA DANIMALS DE GRANOLLERS",
                  "ASSOCIACIÓ PROTECTORA D'ANIMALS DE GRANOLLERS"),
}


@pytest.mark.parametrize("cif,rota,buena", [
    (cif, rota, buena) for cif, (rota, buena) in APOSTROFO_COMIDO.items()
])
def test_el_apostrofo_que_el_origen_se_come(cif, rota, buena):
    """
    El origen publica estos nombres con el apóstrofo fuera y las letras
    pegadas: «AJUNTAMENT DANGLÉS» por d'Anglès, «LA VALL DUIXO» por la Vall
    d'Uixó. Está así en los PDF, no es un fallo de lectura.

    Se corrige porque la MISMA autoridad lo publica bien en otro año, que es
    la regla de `NOMBRE_CORREGIDO`: en EELL lo arregla la resolución de 2026,
    y en EPA el año malo es 2022 —el mismo que ya constaba por publicar «sin
    acentos ni apóstrofos»— frente a tres o cuatro años que lo escriben bien.
    """
    assert corregir_identidad(cif, rota, 2024)[1] == buena


@pytest.mark.parametrize("cif", sorted(APOSTROFO_COMIDO))
def test_el_nombre_bueno_no_se_vuelve_a_tocar(cif):
    """El año que ya lo publicaba bien tiene que salir igual: la ficha no
    puede cambiar de nombre según el año que se mire."""
    buena = APOSTROFO_COMIDO[cif][1]
    assert corregir_identidad(cif, buena, 2026)[1] == buena


def test_ningun_nombre_corregido_usa_un_apostrofo_que_el_buscador_no_encuentra():
    """
    El apóstrofo tiene que ser el normal (U+0027), no el tipográfico (’) ni la
    tilde aguda (´).

    No es tipografía, es que el nombre se pueda encontrar: la búsqueda del
    buscador hace `ilike` sobre el nombre tal cual, sin normalizar, así que un
    nombre guardado con ’ es invisible para quien lo teclee con el apóstrofo
    de su teclado. Comprobado en vivo: «WHITINA'S» devolvía 0 resultados y
    «WHITINA’S», 5.

    Por eso el Pla de l'Estany se guarda con ', aunque la resolución de 2026
    lo publique con ’: es la única desviación deliberada respecto a la fuente
    en todo este bloque, y está para que la entidad sea localizable.
    """
    for cif, nombre in NOMBRE_CORREGIDO.items():
        for raro, como in (("’", "tipográfico U+2019"), ("´", "tilde aguda U+00B4")):
            assert raro not in nombre, (
                f"{cif} lleva el apóstrofo {como} y no se podrá encontrar "
                f"tecleándolo normal: {nombre!r}"
            )


@pytest.mark.parametrize("cif,castellano,valenciano", [
    ("P0702000A", "AYUNTAMIENTO DE ESPORLES",       "AJUNTAMENT D'ESPORLES"),
    ("P0702700F", "AYUNTAMIENTO DE INCA",           "AJUNTAMENT D'INCA"),
    ("P2504000G", "AYUNTAMIENTO DE ARTESA DE LLEIDA",
                  "AJUNTAMENT D'ARTESA DE LLEIDA"),
    ("P4600300J", "AYUNTAMIENTO DE ATZENETA DE ALBAIDA",
                  "AJUNTAMENT D'ATZENETA D'ALBAIDA"),
    ("P4618600C", "AYUNTAMIENTO DE ONTENIENTE",     "AJUNTAMENT D'ONTINYENT"),
])
def test_elegir_lengua_no_es_corregir_una_errata(cif, castellano, valenciano):
    """
    Seis casos se parecen al apóstrofo comido y no lo son: la diferencia entre
    años no es un apóstrofo perdido sino la LENGUA en que se publica el nombre
    —«AYUNTAMIENTO DE INCA» frente a «AJUNTAMENT D'INCA»—, y las dos formas
    son correctas.

    Quedan fuera de `NOMBRE_CORREGIDO` a propósito. Si alguna vez se decide en
    qué lengua se publican los nombres, será una decisión editorial y no una
    corrección de datos; este test está para que no se cuelen por el camino.
    """
    assert cif not in NOMBRE_CORREGIDO, (
        f"{cif} no es una errata: «{castellano}» y «{valenciano}» son el mismo "
        f"municipio en dos lenguas, y elegir lengua es otra decisión"
    )
    # Y que el unificador los deje pasar tal cual, en los dos sentidos
    assert corregir_identidad(cif, castellano, 2023)[1] == castellano
    assert corregir_identidad(cif, valenciano, 2026)[1] == valenciano


def test_los_municipios_reales_no_se_tocan():
    """
    Casavieja (Ávila) y Castilforte (Guadalajara) tienen su propio CIF y sus
    propias solicitudes en otros años. Que aparezcan ahí con el CIF bueno es
    justo la prueba de que las dos filas de 2023 son suyas.
    """
    assert corregir_identidad("P0505400B", "AYUNTAMIENTO DE CASAVIEJA", 2025) == \
        ("P0505400B", "AYUNTAMIENTO DE CASAVIEJA", False)
    assert corregir_identidad("P1909200F", "AYUNTAMIENTO DE CASTILFORTE", 2024) == \
        ("P1909200F", "AYUNTAMIENTO DE CASTILFORTE", False)

def test_una_entidad_cualquiera_pasa_intacta():
    assert corregir_identidad("G12345678", "PROTECTORA X", 2024) == \
        ("G12345678", "PROTECTORA X", False)
    assert corregir_identidad(None, "SIN CIF NI TABLA", 2024) == \
        (None, "SIN CIF NI TABLA", False)

def test_las_tablas_no_se_pisan_entre_si():
    """Un CIF corregido no puede ser a su vez clave de otra corrección."""
    assert not set(CIF_CORREGIDO.values()) & set(CIF_CORREGIDO)

def test_torrevieja_lleva_g_por_ser_asociacion():
    """Inscrita en el Registro de Asociaciones de Alicante: una asociación no
    puede tener un NIF con «B», que es de sociedad limitada."""
    cif, _, corregido = corregir_identidad(
        "B54999156", "ASOCIACIÓN PROYECTO CES GATOS TORREVIEJA", 2024)
    assert cif == "G54999156"
    assert corregido is True

def test_leperos_adopta_el_cif_de_la_publicacion_mas_reciente():
    """Único caso sin fuente externa: se adopta el de 2025 a conciencia."""
    assert corregir_identidad("G56705338", "SOS PELUDOS LEPEROS", 2024)[0] == \
        "G56725328"

def test_ningun_cif_corregido_apunta_a_otro_corregido():
    """Una corrección no puede encadenarse con otra: el resultado sería
    dependiente del orden y silenciosamente inestable."""
    assert not set(CIF_CORREGIDO.values()) & set(CIF_CORREGIDO)


# ─────────────────────────────────────────────
# Ubicación en la interfaz
# Los municipios que el BOE nombra abreviados («Burguillos», «La Mata», «El
# Cuervo», «La Frontera») existen en más de una provincia. No son erratas y no
# se corrigen: se desambiguan mostrando la provincia, que ya viene del CIF.
# ─────────────────────────────────────────────

def test_la_ficha_de_entidad_tiene_hueco_para_la_ubicacion():
    from pathlib import Path
    html = Path("frontend/entidad.html").read_text(encoding="utf-8")
    assert 'id="entidad-ubicacion"' in html
    assert 'id="entidad-provincia"' in html
    js = Path("frontend/js/entidad.js").read_text(encoding="utf-8")
    assert "s.provincia" in js

def test_el_modal_del_buscador_muestra_provincia_y_no_solo_ccaa():
    from pathlib import Path
    js = Path("frontend/js/modal-entidad.js").read_text(encoding="utf-8")
    assert "conUbic.provincia" in js
    html = Path("frontend/buscador.html").read_text(encoding="utf-8")
    assert "Ubicación" in html


# ─────────────────────────────────────────────
# Periodo subvencionable
# El año que financia una convocatoria NO es el suyo: las EPA de 2021-2024 y
# todas las EELL pagan gastos del año siguiente. Es la confusión que la columna
# «Periodo subvencionable» de la portada existe para deshacer.
# ─────────────────────────────────────────────

def test_la_eell_de_2023_es_semestral_no_anual():
    """Su extracto fija «entre el 1 de octubre de 2023 y el 31 de marzo del año
    2024»: seis meses. Durante mucho tiempo se dio por hecho que todas las EELL
    eran anuales."""
    from scripts.data_processing.cargar_dataset import _PERIODO_SUBVENCIONABLE
    assert _PERIODO_SUBVENCIONABLE[(2023, "eell")][0] == 6

def test_los_semestres_de_2024_son_epa_2023_y_epa_2024():
    from scripts.data_processing.cargar_dataset import _PERIODO_SUBVENCIONABLE
    assert _PERIODO_SUBVENCIONABLE[(2023, "epa")][1:] == ("2024", "1.er semestre")
    assert _PERIODO_SUBVENCIONABLE[(2024, "epa")][1:] == ("2024", "2.º semestre")

def test_ninguna_convocatoria_epa_financio_2021():
    """Consecuencia del desfase que sorprende a quien mira la tabla."""
    from scripts.data_processing.cargar_dataset import _PERIODO_SUBVENCIONABLE
    financiados = {v[1] for (a, t), v in _PERIODO_SUBVENCIONABLE.items() if t == "epa"}
    assert "2021" not in financiados

def test_la_eell_de_2026_financia_2027_porque_lo_dice_su_resolucion():
    """Este test decía lo contrario hasta el 24 de noviembre de 2026.

    El extracto del BOE no fijaba ventana de gasto, y la pauta de los años
    anteriores apuntaba a 2027, así que el campo estaba en blanco a propósito:
    una deducción no es una fuente. La resolución definitiva sí lo declara —
    «El plazo de ejecución de los proyectos subvencionados comprenderá del 1 de
    enero al 31 de diciembre de 2027», resuelvo SEXTO—, y entonces el dato deja
    de ser deducido y pasa a estar citado.

    Lo que el test protege sigue siendo lo mismo: que el año financiado salga
    de un documento. Si alguien lo cambia, que tenga que venir aquí y decir de
    dónde lo saca.
    """
    from scripts.data_processing.cargar_dataset import _PERIODO_SUBVENCIONABLE
    assert _PERIODO_SUBVENCIONABLE[(2026, "eell")] == (12, "2027", None)

def test_periodo_meses_deriva_de_la_tabla_unica():
    """_PERIODO no puede desincronizarse de _PERIODO_SUBVENCIONABLE."""
    from scripts.data_processing.cargar_dataset import _PERIODO, _PERIODO_SUBVENCIONABLE
    assert _PERIODO == {k: v[0] for k, v in _PERIODO_SUBVENCIONABLE.items()}

def test_la_portada_pinta_la_columna_de_periodo():
    from pathlib import Path
    html = Path("frontend/index.html").read_text(encoding="utf-8")
    assert html.count("Periodo subvencionable</th>") == 2      # EPA y EELL
    assert "Fecha de convocatoria" not in html                 # sin artículos
    js = Path("frontend/js/home.js").read_text(encoding="utf-8")
    assert "c.periodo_anio" in js and "convoc-periodo__matiz" in js

def test_las_cabeceras_pueden_partirse_en_movil():
    """Con cinco columnas, `nowrap` en las cabeceras desborda la tabla."""
    from pathlib import Path
    css = Path("frontend/css/styles.css").read_text(encoding="utf-8")
    movil = css[css.index(".tabla-wrapper .tabla-convoc th"):][:220]
    assert "nowrap" not in movil


def test_el_cron_y_el_pipeline_no_se_desincronizan():
    """`check_bdns.py` corre en su propio contenedor y no comparte código con el
    pipeline, así que duplica la tabla de periodos. Los años que ambos conocen
    tienen que coincidir, o una convocatoria mostraría un periodo distinto según
    quién la insertara."""
    import ast
    from pathlib import Path
    from scripts.data_processing.cargar_dataset import _PERIODO_SUBVENCIONABLE as pipeline

    fuente = Path("docker/cron/scripts/check_bdns.py").read_text(encoding="utf-8")
    arbol = ast.parse(fuente)
    cron = next(
        ast.literal_eval(n.value)
        for n in arbol.body
        if isinstance(n, ast.Assign)
        and any(getattr(t, "id", None) == "_PERIODO_SUBVENCIONABLE" for t in n.targets)
    )
    comunes = set(cron) & set(pipeline)
    assert comunes, "el cron no conoce ningún año del pipeline"
    for clave in comunes:
        assert cron[clave] == pipeline[clave], f"{clave} difiere entre cron y pipeline"


# ─────────────────────────────────────────────
# La provincia que se deduce del CIF
#
# Todo esto nació de cuatro avisos de una lectora. Tres eran fallos distintos
# con la misma pinta desde fuera —una fila en el sitio equivocado— y cada uno
# tenía una causa diferente. Los tests van por causa, no por síntoma.
# ─────────────────────────────────────────────

def test_gatova_es_de_valencia_aunque_su_cif_diga_castellon():
    """Gátova pasó de Castellón a Valencia por la Ley Orgánica 15/1995. El NIF
    nunca se reexpidió y sigue empezando por 12, que es el código de Castellón,
    así que la provincia derivada salía mal. La comunidad ya era correcta por
    casualidad: las dos provincias son de la Comunidad Valenciana."""
    provincia, ccaa = provincia_ccaa_de_cif("P1206600G")
    assert provincia == "Valencia"
    assert ccaa == "Comunidad Valenciana"
    assert "P1206600G"[1:3] == "12", "si cambia el CIF, este test ya no prueba nada"


def test_la_cuadrilla_alavesa_no_es_de_ceuta():
    """El caso que más costó ver. Las entidades supramunicipales llevan CIF con
    un prefijo que no es su provincia; el de esta empieza por 51, que resulta
    ser el código de Ceuta, así que no se quedaba en blanco: daba un resultado
    creíble y falso."""
    provincia, ccaa = provincia_ccaa_de_cif("P5100003B")
    assert provincia == "Álava"
    assert ccaa == "País Vasco"


def test_los_prefijos_51_y_52_son_la_trampa_silenciosa():
    """Un prefijo raro que NO es código de provincia (53, 56, 67, 75, 85…) deja
    la provincia en None y se ve enseguida. Los prefijos 51 y 52 sí son códigos
    de provincia, así que una entidad supramunicipal con ese prefijo se va a
    Ceuta o Melilla sin que salte nada. Este test fija la diferencia para que
    quede claro por qué el override es obligatorio ahí y no una comodidad."""
    assert provincia_ccaa_de_cif("P9900001A") == (None, None), (
        "un prefijo inexistente debe quedarse en blanco, que es lo que avisa"
    )
    # En cambio 51 sí resuelve solo, y por eso hace falta la tabla.
    assert provincia_ccaa_de_cif("P5199999X")[0] == "Ceuta"


def test_ceuta_y_melilla_estan_resueltas_las_dos():
    """La Ciudad de Melilla estaba en el override y la de Ceuta no, así que
    Ceuta se quedaba sin provincia ni comunidad. Era una asimetría, no una
    decisión: las dos ciudades autónomas tienen que comportarse igual."""
    assert provincia_ccaa_de_cif("S6100007A") == ("Ceuta", "Ciudad Autónoma de Ceuta")
    assert provincia_ccaa_de_cif("S7900010E") == ("Melilla", "Ciudad Autónoma de Melilla")


def test_las_entidades_supramunicipales_pendientes_ya_tienen_provincia():
    """Los dos consells d'Urgell (prefijo 75) y la mancomunidad de Fuerteventura
    (prefijo 85) se quedaban sin provincia ni comunidad. Identidades
    confirmadas en la BDNS por su NIF."""
    assert provincia_ccaa_de_cif("P7500003D") == ("Lleida", "Cataluña")
    assert provincia_ccaa_de_cif("P7500012E") == ("Lleida", "Cataluña")
    assert provincia_ccaa_de_cif("P8503001C") == ("Las Palmas", "Canarias")


def test_el_override_manda_sobre_el_prefijo():
    """Si alguien reordenara `provincia_ccaa_de_cif` y mirase el prefijo antes
    que la tabla, Gátova y la Cuadrilla volverían a salir mal en silencio."""
    for cif, (provincia, ccaa) in _CIF_OVERRIDE.items():
        assert provincia_ccaa_de_cif(cif) == (provincia, ccaa), cif


def test_un_municipio_corriente_sigue_saliendo_de_su_prefijo():
    """El override es la excepción. La inmensa mayoría de los ayuntamientos
    tienen que seguir resolviéndose por el prefijo, sin tabla de por medio."""
    assert provincia_ccaa_de_cif("P4608700C") == ("Valencia", "Comunidad Valenciana")
    assert provincia_ccaa_de_cif("P0505400B") == ("Ávila", "Castilla y León")
    assert provincia_ccaa_de_cif("P1909200F") == ("Guadalajara", "Castilla-La Mancha")


def test_los_cif_del_override_no_estan_tambien_en_las_otras_tablas():
    """Un CIF que se reescribe en `CIF_CORREGIDO` y además tiene override de
    provincia sería una trampa: el override quedaría muerto, porque la
    provincia se deriva DESPUÉS de corregir el CIF."""
    assert not (set(_CIF_OVERRIDE) & set(CIF_CORREGIDO)), (
        "este CIF se reescribe antes de derivar la provincia: su override no se usaría"
    )


# ─────────────────────────────────────────────
# Nombres y CIF que el origen publica rotos
# ─────────────────────────────────────────────

def test_la_s_de_mas_del_cif_de_daimiel_se_quita():
    """La relación definitiva de EPA 2024 publica «G67946921s». Es el único
    valor del dataset que ni siquiera tiene forma de CIF, y partía a la misma
    asociación en dos fichas."""
    cif, _, corregido = corregir_identidad("G67946921s", "DA IGUAL", 2024)
    assert cif == "G67946921"
    assert corregido


def test_el_cif_bueno_de_daimiel_pasa_el_digito_de_control_y_el_malo_no():
    """Lo que zanja el caso sin salir de los datos: uno es un CIF y el otro no
    puede serlo, porque le sobra un carácter."""
    import re

    def control_ok(cif):
        if not re.match(r"^[A-Z]\d{7}[0-9A-J]$", cif):
            return False
        suma = 0
        for i, d in enumerate(cif[1:8]):
            n = int(d)
            if i % 2 == 0:
                n *= 2
                n = n // 10 + n % 10
            suma += n
        digito = (10 - suma % 10) % 10
        return cif[8] in (str(digito), "JABCDEFGHI"[digito])

    assert control_ok("G67946921")
    assert not control_ok("G67946921s")


def test_los_montesinos_recupera_el_nombre_que_el_origen_corto():
    """EELL 2023 lo publicó como «AYUNTAMIENTO DE LOS», el artículo suelto.
    2024, 2025 y 2026 lo traen entero con el mismo CIF."""
    _, nombre, corregido = corregir_identidad("P0314100I", "AYUNTAMIENTO DE LOS", 2023)
    assert nombre == "AYUNTAMIENTO DE LOS MONTESINOS"
    assert corregido


def test_la_nota_interna_del_ministerio_no_es_parte_del_nombre():
    """EPA 2021 publicó «(TIENE UNA CARPETA DENTRO, VINO 2 VECES)» pegado al
    nombre de la entidad. Como el cargador es aditivo y 2021 es su primer año,
    esa coletilla se estaba sirviendo en producción."""
    roto = ("POTES I ARRELS, ASSOCIACIÓ PROTECTORA D'ANIMALS I MEDI AMBIENT DE "
            "MURO D'ALCOI (TIENE UNA CARPETA DENTRO, VINO 2 VECES)")
    _, nombre, _ = corregir_identidad("G54922125", roto, 2021)
    assert nombre == ("POTES I ARRELS, ASSOCIACIÓ PROTECTORA D'ANIMALS I MEDI "
                      "AMBIENT DE MURO D'ALCOI")
    assert "CARPETA" not in nombre
    assert "VINO 2 VECES" not in nombre


def test_ningun_nombre_corregido_arrastra_anotaciones_de_trabajo():
    """Red de seguridad por si alguien copia y pega un nombre del BOE sin
    mirarlo: estas coletillas son notas internas, nunca nombres de entidad."""
    sospechosas = ("CARPETA", "VINO 2 VECES", "REVISAR", "DUPLICAD", "OJO",
                   "PENDIENTE", "COMPROBAR")
    for cif, nombre in NOMBRE_CORREGIDO.items():
        for palabra in sospechosas:
            assert palabra not in nombre.upper(), f"{cif}: {nombre}"


def test_lliria_unifica_las_dos_escrituras_del_mismo_control():
    """EELL 2023 publicó «P4614900A» y EELL 2026 «P46149001»: el mismo
    ayuntamiento con el mismo dígito de control escrito de dos maneras."""
    cif, _, corregido = corregir_identidad("P46149001", "AYUNTAMIENTO DE LLÍRIA", 2026)
    assert cif == "P4614900A"
    assert corregido


def test_las_dos_escrituras_de_lliria_pasan_el_digito_de_control():
    """Por esto no lo cazó ninguna de las dos defensas del pipeline.

    A diferencia del caso de Daimiel —donde el CIF malo no podía pasar el
    control porque le sobraba un carácter—, aquí las dos formas son válidas:
    el control de P4614900 es 1, y 1 se escribe «1» o «A». La comprobación de
    forma y la del dígito dan las dos por buenas, así que la única señal era
    que dos CIF distintos nombraban al mismo ayuntamiento.
    """
    import re

    def control_ok(cif):
        if not re.match(r"^[A-Z]\d{7}[0-9A-J]$", cif):
            return False
        suma = 0
        for i, d in enumerate(cif[1:8]):
            n = int(d)
            if i % 2 == 0:
                n *= 2
                n = n // 10 + n % 10
            suma += n
        digito = (10 - suma % 10) % 10
        return cif[8] in (str(digito), "JABCDEFGHI"[digito])

    assert control_ok("P4614900A")
    assert control_ok("P46149001")


def test_el_cif_bueno_de_lliria_no_se_corrige_a_su_vez():
    """La forma con letra es el destino, no un origen: tocarla desharía la
    corrección."""
    assert "P4614900A" not in CIF_CORREGIDO
    assert CIF_CORREGIDO["P46149001"] == "P4614900A"


# ── Segunda tanda: municipios que la fuente escribe mal ──────────────────────
#
# El aviso de una lectora («en Badajoz pone DORTE DE PELEAS y es CORTE DE
# PELEAS») destapó una familia que la primera tanda NO PODÍA ver: aquel método
# comparaba las grafías de un mismo CIF entre años de nuestros propios datos, y
# eso nunca detecta un nombre que está mal en todos los años.
#
# Aquí la autoridad es doble y externa: el INE da el municipio y su provincia
# —que cuadra con el prefijo del NIF— y la BDNS da el nombre con el que la
# propia Administración registra ese NIF. La forma escrita es literalmente la
# que devuelve la BDNS.
MUNICIPIO_MAL_ESCRITO = {
    # Erratas de letra del BOE: el municipio no existe con esa grafía.
    "P0604000J": ("AYUNTAMIENTO DE DORTE DE PELEAS",
                  "AYUNTAMIENTO DE CORTE DE PELEAS"),
    "P2206100F": ("AYUNTAMIENTO DE BARBASTO", "AYUNTAMIENTO DE BARBASTRO"),
    "P1400500C": ("AYUNTAMIENTO DE ALMOVODAR DEL RIO",
                  "AYUNTAMIENTO DE ALMODOVAR DEL RIO"),
    "P4101600G": ("AYUNTAMIENTO DE BOLLULOS DE LA MITACION",
                  "AYUNTAMIENTO DE BOLLULLOS DE LA MITACION"),
    # Truncado en el BOE de 2023: el nombre es literalmente «AYUNTAMIENTO DE».
    # Es el único de los 19 que ha cobrado (19.153,00 € en EELL 2023).
    "P3801000E": ("AYUNTAMIENTO DE", "AYUNTAMIENTO DE BUENAVISTA DEL NORTE"),
    # El único que no es culpa de la fuente: el PDF lo escribe bien en la tabla
    # de miembros y mal en el paréntesis de la agrupación, y se copió el malo.
    "P4509700C": ("AYUNTAMIENTO DE MAZAMBROZ", "AYUNTAMIENTO DE MAZARAMBROZ"),
    # Los dos que SÍ tienen forma buena en la fuente (EELL 2026): se usa esa, no
    # se les repara el apóstrofo. Manda el criterio de la primera tanda —la
    # forma buena la da la misma autoridad en otro año— por encima de la BDNS,
    # que aquí daría la catalana. Y de paso quedan más encontrables: quien
    # busque «Ibiza» no daba con «AJUNTAMENT D'EIVISSA».
    "P0702600H": ("AJUNTAMENT DEIVISSA", "AYUNTAMIENTO DE IBIZA (EIVISSA)"),
    "P1700700F": ("AJUNTAMENT DAMER", "AYUNTAMIENTO DE AMER"),
    # Apóstrofos comidos en TODOS los años: sin forma buena con la que
    # contrastar, se repara el defecto mínimo sobre la grafía que hay.
    "P0700100A": ("AJUNTAMENT DALARO", "AJUNTAMENT D'ALARO"),
    "P0814200B": ("AJUNTAMENT DODENA", "AJUNTAMENT D'ODENA"),
    "P0815200A": ("AJUNTAMENT DORRIUS", "AJUNTAMENT D'ORRIUS"),
    "P2500300E": ("AJUNTAMENT DAGRAMUNT", "AJUNTAMENT D'AGRAMUNT"),
    "P2500600H": ("AJUNTAMENT DE LALBAGES", "AJUNTAMENT DE L'ALBAGES"),
    "P2502500H": ("AJUNTAMENT DANGLESOLA", "AJUNTAMENT D'ANGLESOLA"),
    "P2519800C": ("AJUNTAMENT DEL PALAU DANGLESOLA",
                  "AJUNTAMENT DEL PALAU D'ANGLESOLA"),
    "P4300700D": ("AJUNTAMENT DE LALEIXAR", "AJUNTAMENT DE L'ALEIXAR"),
    "P4301200D": ("AJUNTAMENT DALTAFULLA", "AJUNTAMENT D'ALTAFULLA"),
    "P4301400J": ("AJUNTAMENT DAMPOSTA", "AJUNTAMENT D'AMPOSTA"),
    "P4600400H": ("AJUNTAMENT DAGULLENT", "AJUNTAMENT D'AGULLENT"),
}


@pytest.mark.parametrize("cif,rota,buena", [
    (cif, rota, buena) for cif, (rota, buena) in MUNICIPIO_MAL_ESCRITO.items()
])
def test_el_municipio_que_la_fuente_escribe_mal(cif, rota, buena):
    """Cada uno de los 19 se sustituye por el nombre que dan INE y BDNS."""
    _, nombre, corregido = corregir_identidad(cif, rota, 2025)
    assert nombre == buena, f"{cif}: {rota!r} debería quedar en {buena!r}"
    assert corregido is True


@pytest.mark.parametrize("cif", sorted(MUNICIPIO_MAL_ESCRITO))
def test_el_municipio_bueno_no_se_vuelve_a_tocar(cif):
    """Idempotencia: pasar el nombre ya bueno lo deja igual."""
    buena = MUNICIPIO_MAL_ESCRITO[cif][1]
    _, nombre, _ = corregir_identidad(cif, buena, 2026)
    assert nombre == buena


def test_los_municipios_corregidos_existen_en_el_listado_del_ine():
    """La comprobación de fondo: que el nombre nuevo sea un municipio real.

    Es lo que convierte esto en una corrección y no en una opinión. Si alguien
    añade mañana una entrada inventándose el municipio, este test lo caza
    contra `data/raw/ine/diccionario_municipios.xlsx`, que es la relación
    oficial del INE y ya está en el repo.

    Se compara sin tildes y sin signos porque la fuente no acentúa («D'ODENA»
    por d'Òdena) y porque el INE pone el artículo al final («Albagés, l'»).
    """
    import re
    import unicodedata

    import openpyxl

    def pelar(texto):
        texto = unicodedata.normalize("NFKD", (texto or "").upper())
        texto = "".join(c for c in texto if not unicodedata.combining(c))
        return re.sub(r"[^A-Z0-9]", "", texto.replace("Ç", "C"))

    xlsx = RAIZ / "data/raw/ine/diccionario_municipios.xlsx"
    if not xlsx.exists():                       # pragma: no cover
        pytest.skip("no está el diccionario del INE")

    # Las dos partes se normalizan IGUAL: quitando la palabra institucional y
    # los conectores. Si solo se pelara un lado, «ALMODOVARRIO» no casaría con
    # «ALMODOVARDELRIO» y el test daría un fallo que no existe.
    INSTITUCION = {"AYUNTAMIENTO", "AJUNTAMENT", "DE", "DEL", "LA", "EL",
                   "LOS", "LAS", "D", "L", "EN", "I", "Y"}

    def nucleo(texto):
        return pelar(" ".join(
            p for p in re.split(r"[\s'’´,/()-]+", texto)
            if p and pelar(p) and p.upper() not in INSTITUCION))

    hoja = openpyxl.load_workbook(xlsx, read_only=True).worksheets[0]
    municipios = set()
    for fila in hoja.iter_rows(min_row=2, values_only=True):
        if not fila or not isinstance(fila[4], str):
            continue
        for parte in fila[4].split("/"):            # «Alboraia/Alboraya»
            parte = parte.strip()
            cuerpo = parte.rsplit(",", 1)[0] if "," in parte else parte
            municipios.add(nucleo(cuerpo))
    municipios = {m for m in municipios if len(m) >= 4}

    sin_municipio = []
    for cif, (_, buena) in MUNICIPIO_MAL_ESCRITO.items():
        if not any(m in nucleo(buena) for m in municipios):
            sin_municipio.append(f"{cif}: {buena!r}")
    assert not sin_municipio, (
        "estos nombres corregidos no contienen ningún municipio del INE: "
        + "; ".join(sin_municipio)
    )


def test_la_correccion_alcanza_a_los_miembros_de_una_agrupacion():
    """Mazarambroz solo existe como miembro, no como solicitante.

    `municipios_agrupacion` se copiaba tal cual del origen, sin pasar por las
    correcciones. Mientras ningún CIF del diccionario fue miembro de una
    agrupación el hueco no se notó; Mazarambroz es justo ese caso, y corregirlo
    en `entidad` no habría servido de nada porque no tiene solicitud propia.
    """
    miembros = [
        {"cif": "P4516400A", "nombre": "AYUNTAMIENTO DE SONSECA",
         "importe_asignado": 29271.11},
        {"cif": "P4509700C", "nombre": "AYUNTAMIENTO DE MAZAMBROZ",
         "importe_asignado": 29271.11},
    ]
    salida = corregir_miembros_agrupacion(miembros)
    assert salida[1]["nombre"] == "AYUNTAMIENTO DE MAZARAMBROZ"
    # Lo que NO debe tocar: ni el CIF ni el importe, ni el miembro que ya estaba bien.
    assert salida[1]["cif"] == "P4509700C"
    assert salida[1]["importe_asignado"] == 29271.11
    assert salida[0] == miembros[0]
    assert corregir_miembros_agrupacion(None) is None
    assert corregir_miembros_agrupacion([]) == []


@pytest.mark.parametrize("nombre", [
    "AYUNTAMIENTO DE BUNYOL",            # Buñol en valenciano
    "AYUNTAMIENTO DE PUIGVERD DE LÉRIDA",  # exónimo castellano de Lleida
    "AYUNTAMIENTO DE MASSANET DE CABRENYS",  # grafía antigua de Maçanet
    "AYUNTAMIENTO DE ESTELLENCHS",       # catalán prefabriano, con -ch
    "AYUNTAMIENTO DE VEJER",             # Vejer de la Frontera, abreviado
    "AYUNTAMIENTO DE AÑON",              # Añón de Moncayo, abreviado
])
def test_un_nombre_castellanizado_o_abreviado_no_se_corrige(nombre):
    """Treinta nombres más no casan con el INE y NO son erratas.

    Son el nombre en la otra lengua oficial, una grafía antigua legítima o el
    nombre abreviado. Se quedan como los publica la fuente: elegir lengua o
    completar un topónimo no es corregir una errata, y es la misma línea que
    dejó fuera a Ontinyent y Esporles.
    """
    assert nombre not in NOMBRE_CORREGIDO.values(), (
        f"{nombre!r} no debería estar en NOMBRE_CORREGIDO: no es una errata"
    )
