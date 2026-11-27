"""
La gráfica «¿A qué tamaño de municipio va?» de la página de EELL.

POR QUÉ EXISTE ESA GRÁFICA. Es la pregunta que más se repite sobre estas
ayudas —si el dinero acaba siempre en las ciudades grandes— y la página no la
contestaba en ninguna parte. El tramo que asigna la resolución es población
del municipio (T1 hasta 10.000 hab., T2 de 10.001 a 50.000, T3 más de 50.000),
así que el dato estaba, solo que sin pintar.

LA TRAMPA DE ESTA GRÁFICA. El tramo **solo existe desde la convocatoria de
2025**: en 2023 y 2024 el campo es NULL. Una gráfica que no dijera de qué años
habla se leería como el reparto de las cuatro convocatorias, y son 76 de 191
concesiones. De ahí casi todo lo que se vigila aquí.

Y la segunda: las dos series van en PORCENTAJE porque tienen unidades
distintas (concesiones y euros). Compartir eje con unidades distintas es la
manera de dibujar una comparación que no significa nada.
"""
import re
from pathlib import Path

import pytest

from backend.app.models import (
    Beneficiario, Concesion, Convocatoria, Solicitud,
)

RAIZ = Path(__file__).resolve().parent.parent
JS = (RAIZ / "frontend/js/estadisticas-eell.js").read_text(encoding="utf-8")
HTML = (RAIZ / "frontend/estadisticas-eell.html").read_text(encoding="utf-8")
ENTIDAD = (RAIZ / "frontend/entidad.html").read_text(encoding="utf-8")


@pytest.fixture
def db_tramos(db):
    """Tres concesiones con tramo (2025) y una sin él (2024), como en los datos
    reales: la convocatoria vieja no repartía por tramos."""
    c24 = Convocatoria(titulo_convoc="EELL 2024", tipo_convoc="eell",
                       anio_convocatoria=2024, periodo_meses=12)
    c25 = Convocatoria(titulo_convoc="EELL 2025", tipo_convoc="eell",
                       anio_convocatoria=2025, periodo_meses=12)
    db.add_all([c24, c25])
    db.flush()

    benefs = []
    for i in range(4):
        b = Beneficiario(cif=f"P020000{i}A", nombre=f"Ayto. {i}", tipo_benef="entidad_local")
        db.add(b)
        benefs.append(b)
    db.flush()

    datos = [
        (c24, benefs[0], "T24", 10_000.0, None),   # sin tramo: año antiguo
        (c25, benefs[1], "T25a", 10_000.0, 1),
        (c25, benefs[2], "T25b", 20_000.0, 2),
        (c25, benefs[3], "T25c", 70_000.0, 3),
    ]
    for conv, benef, exp, importe, tramo in datos:
        s = Solicitud(id_convoc=conv.id_convoc, id_benef=benef.id_benef,
                      num_expediente=exp, estado="concedida")
        db.add(s)
        db.flush()
        db.add(Concesion(id_solic=s.id_solic, importe=importe, tramo=tramo))
    db.commit()


# ── Los datos ────────────────────────────────────────────────────────────

def test_las_concesiones_sin_tramo_no_inventan_un_cuarto_grupo(client, db_tramos):
    """Meterlas en un «sin asignar» daría a entender que es un tamaño más de
    municipio. No lo es: es un dato que esa convocatoria no publicaba."""
    datos = client.get("/estadisticas/eell").json()
    tramos = {t["tramo"] for t in datos["por_tramo"]}
    assert tramos == {1, 2, 3}
    assert sum(t["concesiones"] for t in datos["por_tramo"]) == 3, (
        "la concesión de 2024, que no tiene tramo, se ha colado en el reparto"
    )


def test_los_anios_son_solo_los_que_reparten_por_tramos(client, db_tramos):
    """El subtítulo de la gráfica sale de aquí. Si incluyera 2024, diría que
    habla de una convocatoria que no usaba tramos."""
    assert client.get("/estadisticas/eell").json()["tramos_anios"] == [2025]


def test_el_importe_por_tramo_es_el_de_sus_concesiones(client, db_tramos):
    por_tramo = {t["tramo"]: t for t in client.get("/estadisticas/eell").json()["por_tramo"]}
    assert por_tramo[1]["importe_total"] == 10_000.0
    assert por_tramo[3]["importe_total"] == 70_000.0


def test_sin_ninguna_concesion_con_tramo_el_bloque_llega_vacio(client):
    """La gráfica no se pinta y la página sigue entera: así podría retirarse el
    tramo en una convocatoria futura sin romper nada."""
    datos = client.get("/estadisticas/eell").json()
    assert datos["por_tramo"] == []
    assert datos["tramos_anios"] == []


def test_las_dos_medias_separan_agrupaciones_de_ayuntamientos(client, db_tramos):
    """El KPI de importe medio las junta, y por eso no es «lo que recibe un
    ayuntamiento»: una agrupación recibe una sola ayuda por muchos municipios.
    Aquí no hay agrupaciones, así que la media individual es la de todas."""
    datos = client.get("/estadisticas/eell").json()
    assert datos["importe_medio_individual"] == datos["importe_medio"]
    assert datos["importe_medio_agrupacion"] == 0.0


# ── La gráfica ───────────────────────────────────────────────────────────

def test_el_subtitulo_dice_de_que_anios_habla():
    """Lo escribe el JS desde `tramos_anios`. Sin esa frase, la gráfica se lee
    como el reparto de las cuatro convocatorias y son 76 de 191 concesiones."""
    assert "tramos_anios" in JS or "aniosTramos" in JS
    assert "tramos-poblacion-sub" in JS, "el subtítulo ya no se rellena desde los datos"
    assert "las únicas que usan tramos" in JS, (
        "el subtítulo ha perdido la advertencia de que no todas las "
        "convocatorias reparten por tramos"
    )


def test_las_dos_series_van_en_porcentaje():
    """Concesiones y euros en el mismo eje no se pueden comparar, y comparar
    las dos ES el dato: un tramo con más porcentaje de dinero que de
    concesiones recibe ayudas más grandes."""
    bloque = JS[JS.index("function poblarGraficoTramosPoblacion"):]
    bloque = bloque[:bloque.index("\nfunction ")]
    assert "'% de las concesiones'" in bloque and "'% del importe'" in bloque
    assert "totalConces" in bloque and "totalImporte" in bloque, (
        "los porcentajes ya no se calculan sobre el total: si se pintan los "
        "valores absolutos, las dos series dejan de ser comparables"
    )


def test_los_tramos_de_poblacion_coinciden_con_la_leyenda_del_buscador():
    """Los umbrales están escritos en tres sitios (la leyenda de la ficha, la
    del buscador y las etiquetas de esta gráfica). Que digan lo mismo no puede
    quedar en la buena memoria de nadie."""
    for umbral in ("10.000", "50.000", "10.001"):
        assert umbral in ENTIDAD, f"la leyenda de la ficha ha perdido {umbral}"
        assert umbral in JS, (
            f"las etiquetas de la gráfica de tramos ya no dicen {umbral}: no "
            "coinciden con la leyenda de los badges T1/T2/T3"
        )


# ── La tarjeta de ranking que ocupó el hueco ─────────────────────────────

def test_el_ranking_de_ccaa_muestra_las_dos_magnitudes():
    """Eran dos listas separadas, una por magnitud. El dato interesante es que
    los primeros puestos NO coinciden, y con dos listas había que compararlas a
    ojo para verlo."""
    assert "poblarRankingCcaa" in JS
    for viejo in ("poblarTop5Ccaa", "poblarTop5Concesiones",
                  "top5-ccaa-lista", "top5-concesiones-lista"):
        assert viejo not in JS and viejo not in HTML, (
            f"queda rastro de las dos listas separadas: {viejo}"
        )
    bloque = JS[JS.index("function poblarRankingCcaa"):]
    bloque = bloque[:bloque.index("\nfunction ")]
    assert "importe_total" in bloque and "num_concesiones" in bloque


def test_la_nota_del_ranking_no_afirma_nada_que_no_sea_cierto():
    """La frase dice que los líderes no coinciden. Si algún año coincidieran y
    la frase estuviera escrita a mano, diría lo contrario de lo que se ve."""
    bloque = JS[JS.index("function poblarRankingCcaa"):]
    bloque = bloque[:bloque.index("\nfunction ")]
    assert "lider.ccaa === mayor.ccaa" in bloque, (
        "la nota del ranking ya no comprueba si los dos primeros puestos "
        "coinciden antes de afirmar que no lo hacen"
    )
    # Y que no haya nombres de comunidad escritos a mano en la nota.
    for ccaa in ("Castilla-La Mancha", "Andalucía", "Comunidad Valenciana"):
        assert ccaa not in bloque, f"«{ccaa}» está escrita a mano en el ranking"


# ── El KPI de importe medio ──────────────────────────────────────────────
# Dejó de ser «por concesión» para ser «por municipio». Es el mismo dinero
# repartido entre otra cosa, y la diferencia no es pequeña: 40.665 € frente a
# 24.894 € en los datos reales. Si alguien devuelve el KPI a la media por
# concesión sin cambiar el rótulo, la página afirma que un ayuntamiento recibe
# casi el doble de lo que recibe.

@pytest.fixture
def db_agrupacion(db):
    """Dos concesiones: una a un ayuntamiento solo y otra a una agrupación de
    tres municipios, con su desglose. Seis municipios de importe conocido."""
    from backend.app.models import Agrupacion, AgrupacionMiembro

    conv = Convocatoria(titulo_convoc="EELL 2025", tipo_convoc="eell",
                        anio_convocatoria=2025, periodo_meses=12)
    db.add(conv)
    db.flush()

    solo = Beneficiario(cif="P0300001A", nombre="Ayto. Solo", tipo_benef="entidad_local")
    rep_ = Beneficiario(cif="P0300002B", nombre="Ayto. Representante", tipo_benef="entidad_local")
    m2 = Beneficiario(cif="P0300003C", nombre="Ayto. Miembro 2", tipo_benef="entidad_local")
    m3 = Beneficiario(cif="P0300004D", nombre="Ayto. Miembro 3", tipo_benef="entidad_local")
    db.add_all([solo, rep_, m2, m3])
    db.flush()

    s1 = Solicitud(id_convoc=conv.id_convoc, id_benef=solo.id_benef,
                   num_expediente="A1", estado="concedida")
    s2 = Solicitud(id_convoc=conv.id_convoc, id_benef=rep_.id_benef,
                   num_expediente="A2", estado="concedida")
    db.add_all([s1, s2])
    db.flush()

    c1 = Concesion(id_solic=s1.id_solic, importe=20_000.00, tramo=1)
    c2 = Concesion(id_solic=s2.id_solic, importe=60_000.00, tramo=1)
    db.add_all([c1, c2])
    db.flush()

    ag = Agrupacion(id_conces=c2.id_conces, id_represent=rep_.id_benef, num_municipios=3)
    db.add(ag)
    db.flush()
    db.add_all([
        AgrupacionMiembro(id_agrup=ag.id_agrup, id_benef=rep_.id_benef, importe_asignado=20_000.00),
        AgrupacionMiembro(id_agrup=ag.id_agrup, id_benef=m2.id_benef,   importe_asignado=20_000.00),
        AgrupacionMiembro(id_agrup=ag.id_agrup, id_benef=m3.id_benef,   importe_asignado=20_000.00),
    ])
    db.commit()


def test_la_media_por_municipio_desglosa_las_agrupaciones(client, db_agrupacion):
    """80.000 € entre 4 municipios (uno solo + tres de la agrupación) = 20.000.
    La media por concesión serían 40.000: el doble, y es la cifra que la
    página enseñaba antes bajo el rótulo «Importe medio EELL»."""
    datos = client.get("/estadisticas/eell").json()
    assert datos["municipios_beneficiados"] == 4
    assert datos["importe_medio_municipio"] == 20_000.00
    assert datos["importe_medio"] == 40_000.00


def test_el_kpi_de_la_pagina_pinta_la_media_por_municipio():
    """El rótulo dice «por municipio»; el número tiene que serlo."""
    bloque = JS[JS.index("function poblarKpis"):]
    bloque = bloque[:bloque.index("\nfunction ")]
    assert "importe_medio_municipio" in bloque, (
        "el KPI ha vuelto a la media por concesión y el rótulo sigue diciendo "
        "«por municipio»: afirmaría que un ayuntamiento recibe casi el doble"
    )


def test_el_kpi_de_defecto_formal_lleva_las_cifras_absolutas():
    """El 22 % se leía como «los que se quedan sin ayuda», que son el 95 %.
    Con «929 de 4.187 solicitudes» al lado ya no se confunde."""
    assert "kpi-ratio-exclusion-tag" in HTML
    assert "kpiRatioExclusionTag" in JS
    assert "Fuera por un defecto formal" in HTML, (
        "el rótulo ha vuelto a «Ratio de exclusión», que da a entender que es "
        "la proporción de solicitudes que no reciben ayuda"
    )
