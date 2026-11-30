"""
Coherencia interna de `data/final/dataset_unificado.json`.

Por qué existe este fichero
---------------------------
El dataset es el fichero del que sale todo: la base de datos, la web y las
cifras que se citan fuera. Se publica en el repo, así que cualquiera puede
sumarlo por su cuenta, y si sus totales no coinciden con los de la web, el
que queda mal es el proyecto.

Lo que se vigila aquí son incoherencias que **no rompen nada**: la web seguiría
enseñando el número correcto porque `cargar_dataset` filtra por estado al
crear las concesiones, y el fichero diría otra cosa sin que nadie lo notara.
"""
import json
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).parent.parent
DATASET = json.loads(
    (RAIZ / "data" / "final" / "dataset_unificado.json").read_text(encoding="utf-8")
)
BENEFICIARIAS_2025 = RAIZ / "data" / "raw" / "eell" / "2025" / "eell_2025_beneficiarias.xlsx"


def test_solo_las_concedidas_llevan_importe():
    """Un `no_beneficiaria` con dinero es una contradicción.

    Pasó con el Ayuntamiento de Ejea de los Caballeros: 79 puntos, que es
    exactamente el umbral de corte de EELL 2025. El xlsx del BOE trae, para
    algunas de las que se quedan en la línea, lo que habrían recibido, y el
    parser lo copiaba sin mirar el estado.

    En la web no se veía —`cargar_dataset` solo crea concesiones para las
    concedidas— pero el dataset sumaba 63.365,28 € de más que la base.
    """
    con_dinero = [
        (r["tipo"], r["anio"], r["num_expediente"], r["entidad"], r["importe"])
        for r in DATASET
        if r["estado"] != "concedida" and (r["importe"] or 0) > 0
    ]
    assert not con_dinero, (
        "registros que no cobraron y llevan importe:\n  "
        + "\n  ".join(str(x) for x in con_dinero)
    )


def test_toda_concedida_lleva_importe():
    """El fallo simétrico: una concedida a cero desaparece del total sin que
    falte ninguna fila, así que el recuento de concesiones cuadra y el dinero
    no."""
    sin_dinero = [
        (r["tipo"], r["anio"], r["num_expediente"], r["entidad"])
        for r in DATASET
        if r["estado"] == "concedida" and not (r["importe"] or 0) > 0
    ]
    assert not sin_dinero, (
        "concedidas sin importe:\n  " + "\n  ".join(str(x) for x in sin_dinero)
    )


def test_el_total_del_fichero_es_el_de_las_concedidas():
    """Si alguien suma la columna entera tiene que salirle lo que dice la web.

    Es el síntoma que destapó lo de Ejea: el fichero sumaba 16.848.845,14 y la
    base 16.785.479,86.
    """
    total = sum(r["importe"] or 0 for r in DATASET)
    concedido = sum(r["importe"] or 0 for r in DATASET if r["estado"] == "concedida")
    assert round(total, 2) == round(concedido, 2), (
        f"el fichero suma {total:,.2f} y lo concedido es {concedido:,.2f}"
    )


def test_los_expedientes_no_se_repiten_dentro_de_una_convocatoria():
    """Dos filas con el mismo expediente duplican a una entidad: cuenta dos
    veces en los totales y, si una está concedida, el dinero también."""
    repes = [
        clave for clave, n in Counter(
            (r["tipo"], r["anio"], r["num_expediente"]) for r in DATASET
        ).items() if n > 1
    ]
    assert not repes, f"expedientes repetidos: {repes[:10]}"


def test_las_beneficiarias_de_eell_2025_cuadran_con_el_boe():
    """Compara contra el anexo oficial, y de paso documenta una errata suya.

    **El BOE publicó a dos municipios con el mismo NIF**: `P4601200A` aparece
    en el Ayuntamiento de Alborache, que es el suyo (código INE 46012), y
    también en el de Bellreguard, que es el 46048 (`P4604800E`). Si el parser
    cruzara los dos ficheros por NIF, uno de los dos pisaría al otro y se
    perderían 22.500 €.

    No pasa porque cruza por **expediente**, que sí es único. Este test fija
    ese comportamiento: compara por expediente y comprueba que el NIF
    duplicado sigue ahí, para que nadie «arregle» el cruce cambiándolo.
    """
    import openpyxl

    wb = openpyxl.load_workbook(BENEFICIARIAS_2025, read_only=True, data_only=True)
    filas = [
        f for f in wb["Entidades_beneficiarias"].iter_rows(values_only=True)
        if f[1] and str(f[1]).strip() != "NIF"
    ]
    wb.close()

    oficial = {str(f[2]).strip(): float(f[4]) for f in filas}
    nuestro = {
        r["num_expediente"]: r["importe"]
        for r in DATASET
        if r["tipo"] == "eell" and r["anio"] == 2025 and r["estado"] == "concedida"
    }

    assert set(nuestro) == set(oficial), (
        f"en el dataset y no en el BOE: {sorted(set(nuestro) - set(oficial))}; "
        f"en el BOE y no en el dataset: {sorted(set(oficial) - set(nuestro))}"
    )
    distintos = {e: (oficial[e], nuestro[e]) for e in oficial
                 if abs(oficial[e] - nuestro[e]) > 0.005}
    assert not distintos, f"importes que no coinciden con el BOE: {distintos}"
    assert round(sum(oficial.values()), 2) == 1_950_000.00

    nifs = [str(f[1]).strip() for f in filas]
    assert len(set(nifs)) < len(nifs), (
        "el anexo del BOE ya no trae el NIF duplicado: si lo han corregido, "
        "este test sobra; mientras esté, cruzar por NIF perdería una entidad"
    )
