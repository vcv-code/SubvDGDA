"""
El tipo de cada beneficiario: protectora o entidad local.

Por qué existe este fichero
---------------------------
`cargar_dataset` no sabe lo que es una entidad: lo deduce de la convocatoria
en la que aparece. A las de EPA se presentan protectoras y a las de EELL,
ayuntamientos, así que acierta en 3.355 de 3.361 casos. Falla cuando alguien
se presenta a la que no le toca, y eso pasa todos los años: **doce entidades
aparecen en los dos tipos de convocatoria**.

El resultado se ve en la portada —«1.341 protectoras y 2.020 entidades
locales»— y el error no da ningún síntoma: la cifra sale, suma bien con el
total y nadie sospecha. Se descubrió cuadrando la API contra la base el
28-11-2026, cuando dos ayuntamientos aparecían contados como protectoras.

Lo que se vigila aquí no es la cifra concreta, que cambiará cada año al cargar
una convocatoria nueva, sino que **ningún caso dudoso entre sin que alguien lo
haya mirado**.
"""
import json
import re
from pathlib import Path

import pytest

from scripts.data_processing.cargar_dataset import (
    TIPO_BENEF_REVISADO,
    TIPO_BENEF_REVISADO_SIN_CAMBIO,
)

RAIZ = Path(__file__).parent.parent
DATASET = json.loads(
    (RAIZ / "data" / "final" / "dataset_unificado.json").read_text(encoding="utf-8")
)
MIGRACION = RAIZ / "scripts" / "migraciones" / "2026-11-30_tipo_beneficiario.sql"

#: La P está reservada a corporaciones locales; la Q y la S, a organismos
#: públicos. Ninguna de las tres puede ser una protectora.
#: OJO con la G: la usan las asociaciones, pero TAMBIÉN algunas mancomunidades,
#: que sí son entidades locales. Por eso no hay regla en ese sentido.
LETRAS_DE_ADMINISTRACION = ("P", "Q", "S")


def _tipos_por_cif():
    """Reproduce lo que hace el cargador: el tipo sale de la primera
    convocatoria en la que aparece la entidad, y luego manda la revisión."""
    tipos, convocatorias = {}, {}
    for r in DATASET:
        cif = r.get("cif")
        if not cif:
            continue
        convocatorias.setdefault(cif, set()).add(r["tipo"])
        if cif not in tipos:
            tipos[cif] = "asociacion" if r["tipo"] == "epa" else "entidad_local"
    for cif in tipos:
        tipos[cif] = TIPO_BENEF_REVISADO.get(cif, tipos[cif])
    return tipos, convocatorias


def test_ningun_ayuntamiento_cuenta_como_protectora():
    """La letra P del CIF es exclusiva de corporaciones locales: no admite
    excepciones, al revés que la G.

    Es el caso que se escapó: el Ayuntamiento de Algete y el de Chumillas se
    presentaron a la convocatoria de protectoras —donde los excluyeron por
    «no ser una entidad de protección animal»— y se quedaron con esa etiqueta.
    """
    tipos, _ = _tipos_por_cif()
    fallos = [cif for cif, t in tipos.items()
              if t == "asociacion" and cif[:1] in LETRAS_DE_ADMINISTRACION]
    assert not fallos, (
        "CIF de administración pública clasificados como protectora: "
        f"{fallos}. Añádelos a TIPO_BENEF_REVISADO en cargar_dataset.py y a "
        "una migración, porque el dataset no reescribe los que ya están."
    )


def test_toda_entidad_que_se_presento_a_las_dos_convocatorias_esta_revisada():
    """El punto exacto donde la deducción puede fallar.

    Si una entidad solo aparece en un tipo de convocatoria, la deducción
    acierta por construcción. El riesgo está en las que aparecen en los dos:
    ahí gana la que se leyó primero, que es el orden del fichero y no un
    criterio. Este test obliga a mirar cada caso nuevo UNA vez.

    No falla porque la cifra cambie: falla porque ha entrado un caso que nadie
    ha visto. Al cargar una convocatoria nueva es normal que salte; se mira
    cada entidad, se decide, y se apunta en la lista que corresponda.
    """
    _, convocatorias = _tipos_por_cif()
    revisadas = set(TIPO_BENEF_REVISADO) | set(TIPO_BENEF_REVISADO_SIN_CAMBIO)
    cruzadas = {cif for cif, tipos in convocatorias.items() if len(tipos) == 2}
    sin_revisar = sorted(cruzadas - revisadas)
    assert not sin_revisar, (
        "Entidades que se presentaron a los dos tipos de convocatoria y que "
        f"nadie ha clasificado a mano: {sin_revisar}.\n"
        "Para cada una: mira si el BOE la excluyó por «no ser una entidad de "
        "protección animal» o por «no reunir la condición de beneficiaria» —eso "
        "dice lo que NO es— y apúntala en TIPO_BENEF_REVISADO (si hay que "
        "corregirla) o en TIPO_BENEF_REVISADO_SIN_CAMBIO (si está bien)."
    )


def test_la_migracion_dice_lo_mismo_que_el_cargador():
    """Son dos sitios que tienen que coincidir y no se llaman entre ellos.

    El cargador arregla las bases nuevas; la migración, las que ya existen,
    porque `cargar_dataset` es aditivo y no reescribe el tipo de un
    beneficiario que ya está. Si uno de los dos se queda atrás, la web
    enseñará una cifra distinta según cómo se montara la base, y eso no da
    ningún error.
    """
    sql = MIGRACION.read_text(encoding="utf-8")
    # Solo los UPDATE, no la cabecera: el comentario de arriba también nombra
    # los CIF y contarlo ahí no probaría que la sentencia los toca.
    en_sql = {}
    for m in re.finditer(
            r"UPDATE beneficiarios SET tipo_benef = '(\w+)'(.*?);", sql, re.S):
        for cif in re.findall(r"'([A-Z0-9*]{9})'", m.group(2)):
            en_sql[cif] = m.group(1)
    assert en_sql == TIPO_BENEF_REVISADO, (
        f"la migración corrige {en_sql} y el cargador {TIPO_BENEF_REVISADO}"
    )


def test_una_entidad_recolocada_cobra_en_la_convocatoria_que_le_corresponde():
    """Lo que se exigía aquí antes era que NINGUNA recolocada hubiera cobrado.

    Valía mientras las seis estaban excluidas o desistidas, y entonces el
    arreglo solo movía el reparto del KPI sin tocar un euro. Al cargar EPA 2026
    dejó de valer: «El Refugio de Lluna» (G09726068) y la «Asoc. Felina
    Purísima Concepción» (G70706387) ganaron 3.235,42 € y 5.911,49 €. El test
    saltó, que es justo para lo que estaba puesto.

    Lo que hay que exigir ahora no es que no cobren, sino que **cobren donde su
    tipo dice que les toca**. Una entidad que clasificamos como `asociacion`
    solo puede llevarse dinero de la convocatoria de protectoras, y una
    `entidad_local` solo de la de entidades locales. Si alguna vez una se
    llevara dinero del otro lado, o la clasificación está mal o hemos entendido
    mal la convocatoria, y en cualquiera de los dos casos hay que mirarlo.

    Esto es más fuerte que lo anterior, no más débil: el test de antes se
    quedaba mudo en cuanto una recolocada cobrara: este sigue vigilando.
    """
    ESPERADO = {"asociacion": "epa", "entidad_local": "eell"}
    descolocadas = [
        (r["cif"], r["tipo"], TIPO_BENEF_REVISADO[r["cif"]], r["anio"])
        for r in DATASET
        if r.get("cif") in TIPO_BENEF_REVISADO
        and r["estado"] == "concedida"
        and r["tipo"] != ESPERADO[TIPO_BENEF_REVISADO[r["cif"]]]
    ]
    assert not descolocadas, (
        "estas entidades recolocadas cobraron en la convocatoria que NO "
        f"corresponde a su tipo: {sorted(descolocadas)}. O la clasificación "
        "está mal, o hay que repasar el importe por tipo y las entidades con "
        "ayuda."
    )


def test_el_dinero_de_las_recolocadas_esta_contado_donde_toca():
    """La otra mitad: que recolocarlas no descuadre ninguna cifra publicada.

    El tipo de beneficiario solo se usa para repartir el KPI de la portada
    entre protectoras y entidades locales. Los importes se agrupan por
    CONVOCATORIA, no por tipo, así que mover a una entidad de un cubo a otro no
    puede cambiar ni el total ni el importe de ninguna línea. Este test lo fija
    para que nadie ate nunca los importes al tipo de beneficiario.
    """
    total = sum(r.get("importe") or 0 for r in DATASET if r["estado"] == "concedida")
    por_convocatoria = {}
    for r in DATASET:
        if r["estado"] == "concedida":
            por_convocatoria[r["tipo"]] = por_convocatoria.get(r["tipo"], 0) + (r.get("importe") or 0)
    assert abs(sum(por_convocatoria.values()) - total) < 0.005
    # Y las recolocadas están dentro de ese total, no aparte.
    de_recolocadas = sum(
        r.get("importe") or 0 for r in DATASET
        if r["estado"] == "concedida" and r.get("cif") in TIPO_BENEF_REVISADO
    )
    assert de_recolocadas <= total


@pytest.mark.parametrize("cif,tipo", sorted(TIPO_BENEF_REVISADO.items()))
def test_cada_correccion_corresponde_a_una_entidad_real(cif, tipo):
    """Un CIF mal copiado en la lista no corrige nada y no avisa: la entidad
    equivocada se queda como estaba y la lista parece completa."""
    nombres = {r["entidad"] for r in DATASET if r.get("cif") == cif}
    assert nombres, f"{cif} no aparece en el dataset"
