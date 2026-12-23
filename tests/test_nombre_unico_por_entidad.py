"""Qué nombre se guarda cuando la fuente publica varios del mismo CIF.

Por qué existe este fichero
---------------------------
850 de los 3.501 CIF del dataset aparecen con más de una grafía. En la base
solo cabe una, y durante mucho tiempo se guardaba **la del primer registro que
pasara por el cargador**, que es tanto como decir «la que decida el orden del
fichero». El 23-12-2026 se vio el efecto: al cargar EPA 2026, seis nombres que
llevaban años publicados cambiaron solos, y uno llevaba dentro la composición
entera de una agrupación —«CONCELLO DE CELANOVA (AGRUPACIÓN CON LOS CONCELLOS
DE TOÉN, A MERCA)»— y así se veía en la web.

Nada de eso daba error. Por eso hay tests.

Lo que se vigila es que la elección sea **determinista y estable**: la misma
entrada da siempre el mismo nombre, y una convocatoria nueva no puede cambiar
un nombre ya publicado.
"""
import json
from pathlib import Path

import pytest

from scripts.data_processing.cargar_dataset import (
    NOMBRE_ELEGIDO, elegir_nombre, normalizar_nombre,
)

RAIZ = Path(__file__).parent.parent
DATASET = RAIZ / "data/final/dataset_unificado.json"


@pytest.fixture(scope="module")
def dataset():
    return json.loads(DATASET.read_text(encoding="utf-8"))


# ── La coletilla de la agrupación ─────────────────────────────────────────

def test_la_coletilla_de_agrupacion_no_es_parte_del_nombre():
    """«El Ayuntamiento de Polán» se llama igual vaya solo o agrupado."""
    largo = ("AYUNTAMIENTO DE QUERO (AGRUPACIÓN CON LOS AYUNTAMIENTOS DE "
             "PUEBLA DE ALMORADIEL, LILLO, EL ROMERAL)")
    assert normalizar_nombre(largo) == "AYUNTAMIENTO DE QUERO"


def test_la_coletilla_se_reconoce_con_y_sin_tilde():
    """La fuente escribe las dos: AGRUPACIÓN y AGRUPACION."""
    for forma in ("(AGRUPACIÓN CON LOS CONCELLOS DE TOÉN)",
                  "(AGRUPACION CON LOS AYUNTAMIENTOS DE HORMIGOS)"):
        assert normalizar_nombre(f"CONCELLO DE CELANOVA {forma}") == "CONCELLO DE CELANOVA"


def test_si_la_coletilla_se_comiera_el_nombre_entero_se_deja_como_estaba():
    """Un nombre vacío rompe la ficha, y no hay nada que ganar."""
    assert normalizar_nombre("(AGRUPACIÓN CON LOS AYUNTAMIENTOS DE X)") == \
        "(AGRUPACIÓN CON LOS AYUNTAMIENTOS DE X)"


def test_ninguna_entidad_del_dataset_conserva_la_coletilla_al_elegir(dataset):
    con_coletilla = [r for r in dataset if "(AGRUPACI" in (r.get("entidad") or "")]
    assert con_coletilla, "el dataset ya no trae agrupaciones: revisa este test"
    for r in con_coletilla:
        assert "(AGRUPACI" not in elegir_nombre([(r.get("anio"), r["entidad"])])


def test_la_composicion_de_la_agrupacion_no_se_pierde(dataset):
    """Se quita del NOMBRE, no del dataset: ahí sigue entera.

    Es lo que permite quitarla sin perder nada, incluidas las seis agrupaciones
    excluidas de 2026, cuyos miembros no están en `municipios_agrupacion`
    porque esos solo se extraen de las concedidas.
    """
    assert any("(AGRUPACI" in (r.get("entidad") or "") for r in dataset), (
        "el dataset publicado debe conservar el nombre literal de la fuente"
    )


# ── El espacio que no se ve ───────────────────────────────────────────────

def test_el_espacio_duro_pasa_a_espacio_normal():
    assert normalizar_nombre("DEFENSA\u00a0ANIMAL") == "DEFENSA ANIMAL"


def test_los_espacios_de_mas_se_colapsan():
    assert normalizar_nombre("ASOCIACIÓN   FELINA  ") == "ASOCIACIÓN FELINA"


# ── Estabilidad: el año más antiguo ───────────────────────────────────────

def test_gana_el_nombre_del_ano_mas_antiguo():
    """Lo que importa aquí no es «el mejor», es que no se mueva.

    Con el más reciente, 733 nombres cambiarían solo por haber cargado 2026.
    """
    assert elegir_nombre([(2026, "NOMBRE NUEVO"), (2022, "NOMBRE VIEJO")]) == "NOMBRE VIEJO"


def test_una_convocatoria_nueva_no_cambia_un_nombre_ya_publicado():
    """El candado de verdad: añadir años no puede mover lo ya publicado."""
    historico = [(2022, "ASOC PROTECTORA DE EJEMPLO"), (2024, "ASOCIACION PROTECTORA DE EJEMPLO")]
    antes = elegir_nombre(historico)
    despues = elegir_nombre(historico + [(2027, "PROTECTORA DE EJEMPLO")])
    assert antes == despues == "ASOC PROTECTORA DE EJEMPLO"


def test_el_orden_en_que_llegan_no_influye():
    """Determinista: no puede depender del orden del fichero."""
    g = [(2024, "UNO"), (2022, "DOS"), (2026, "TRES")]
    assert elegir_nombre(g) == elegir_nombre(list(reversed(g))) == "DOS"


# ── La única excepción: los acentos ───────────────────────────────────────

def test_entre_la_misma_cadena_con_y_sin_acentos_gana_la_acentuada():
    """La fuente perdió las tildes un año y las respeta en otro.

    Mismo criterio que el repo ya usaba con «Potes i Arrels».
    """
    assert elegir_nombre([
        (2022, "ASOCIACION SANTUARIO ESPIRITU LIBRE"),
        (2026, "ASOCIACIÓN SANTUARIO ESPÍRITU LIBRE"),
    ]) == "ASOCIACIÓN SANTUARIO ESPÍRITU LIBRE"


def test_las_abreviaturas_NO_se_corrigen():
    """«ASOC FELINA…» y «ASOCIACIÓN FELINA…» no son la misma cadena.

    Elegir ahí sería decidir por la fuente, que es la misma línea que dejó
    fuera a «Vejer» frente a «Vejer de la Frontera».
    """
    assert elegir_nombre([
        (2024, "ASOC FELINA PURISIMA CONCEPCION"),
        (2026, "ASOCIACIÓN FELINA PURÍSIMA CONCEPCIÓN"),
    ]) == "ASOC FELINA PURISIMA CONCEPCION"


# ── Cómo te llama otro no gana a cómo te llamas tú ────────────────────────

def test_el_nombre_propio_manda_sobre_el_que_le_da_una_agrupacion():
    """Sin esto, Oropesa y Corchuela pasaba a llamarse «de Toledo».

    Lo nombraba así el ayuntamiento que encabezaba su agrupación, el mismo año
    que su propio registro, y el desempate se lo llevaba por alfabético.
    """
    assert elegir_nombre(
        [(2025, "AYUNTAMIENTO DE OROPESA Y CORCHUELA")],
        [(2025, "AYUNTAMIENTO DE OROPESA DE TOLEDO")],
    ) == "AYUNTAMIENTO DE OROPESA Y CORCHUELA"


def test_si_solo_aparece_como_miembro_se_usa_ese_nombre():
    """Hay municipios que no tienen registro propio en ningún año."""
    assert elegir_nombre([], [(2025, "AYUNTAMIENTO DE MAZARAMBROZ")]) == \
        "AYUNTAMIENTO DE MAZARAMBROZ"


# ── Cuando el año no desempata ────────────────────────────────────────────

def test_entre_grafias_del_mismo_ano_gana_la_que_la_fuente_repite_mas():
    """Lo decide la frecuencia, no el alfabeto.

    Hoy esta regla no cambia ni un nombre de los 3.501: es una red para
    entidades que lleguen en años futuros con dos grafías de golpe. Se vigila
    precisamente porque no se nota si desaparece.

    El alfabético queda solo como último recurso, para que la elección sea
    reproducible; como criterio no dice nada: «empieza por A» no es razón.
    """
    assert elegir_nombre([
        (2024, "ZZZ PROTECTORA DE EJEMPLO"),
        (2024, "AAA PROTECTORA DE EJEMPLO"),
        (2024, "ZZZ PROTECTORA DE EJEMPLO"),
    ]) == "ZZZ PROTECTORA DE EJEMPLO"


def test_con_todo_empatado_la_eleccion_sigue_siendo_reproducible():
    """Sin razón ninguna para preferir una, al menos que no cambie sola."""
    g = [(2024, "BBB EJEMPLO"), (2024, "AAA EJEMPLO")]
    assert elegir_nombre(g) == elegir_nombre(list(reversed(g)))


# ── Los empates que no se pueden deshacer ─────────────────────────────────

def test_los_empates_del_mismo_ano_estan_anotados_uno_a_uno(dataset):
    """Dos grafías del mismo CIF y el mismo año: no hay «la de otro año».

    Se conserva la publicada y se anota el porqué, en vez de dejar que gane el
    alfabeto. Son tres y uno es un CIF compartido por dos entidades distintas.
    """
    assert set(NOMBRE_ELEGIDO) == {"G88249727", "G67453621", "G93724136"}
    for cif, nombre in NOMBRE_ELEGIDO.items():
        grafias = {r["entidad"] for r in dataset if r.get("cif") == cif}
        assert nombre in grafias, (
            f"{cif}: el nombre fijado debe ser uno que la fuente publica, "
            f"no uno inventado. Publica: {grafias}"
        )


def test_el_cif_compartido_por_dos_entidades_sigue_marcado(dataset):
    """G88249727 son DOS asociaciones distintas con el mismo CIF.

    No es una grafía que elegir: es un CIF que está mal en una de las dos, y
    hace falta una fuente externa. El test existe para que no se cierre en
    falso dejando que el alfabeto decida.
    """
    nombres = {r["entidad"] for r in dataset if r.get("cif") == "G88249727"}
    assert len(nombres) == 2, "si esto cambia, el caso se resolvió: revisa la nota"
    assert NOMBRE_ELEGIDO["G88249727"] in nombres


# ── Y que la regla se aplique de verdad sobre el dataset real ─────────────

def test_sobre_el_dataset_real_ningun_nombre_elegido_lleva_basura(dataset):
    from collections import defaultdict
    propias, miembros = defaultdict(list), defaultdict(list)
    for r in dataset:
        if r.get("cif"):
            propias[r["cif"]].append((r.get("anio"), r["entidad"]))
    for r in dataset:
        for m in (r.get("municipios_agrupacion") or []):
            if m.get("cif") and m.get("nombre"):
                miembros[m["cif"]].append((r.get("anio"), m["nombre"]))
    for cif in set(propias) | set(miembros):
        nombre = NOMBRE_ELEGIDO.get(cif) or elegir_nombre(
            propias.get(cif, []), miembros.get(cif, []))
        assert nombre and nombre.strip() == nombre
        assert "(AGRUPACI" not in nombre
        assert "\u00a0" not in nombre
        assert "  " not in nombre
