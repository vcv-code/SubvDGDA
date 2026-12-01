"""
Parser de la resolución definitiva EELL 2026.

LO QUE DE VERDAD SE VIGILA AQUÍ es que no se vuelva a usar el parser de 2023 y
2024 con un PDF de 2026. Los anexos conservaron el número pero cambiaron de
contenido:

    anexo   2023 / 2024          2026
    II      desestimadas         INADMITIDAS
    III     excluidas            DESISTIDAS
    IV      desistidas           NO BENEFICIARIAS por insuficiencia de crédito

El parser antiguo no fallaría con el PDF nuevo: devolvería 1.142 registros con
el estado cambiado, y las 949 entidades que se quedaron sin presupuesto
acabarían publicadas como si hubieran desistido. Por eso la comprobación más
importante de este fichero no es un recuento: es que el estado de cada anexo
sea el que le toca.

Los números contra los que se contrasta no son de nadie: los declara la propia
resolución en sus resuelvos primero a cuarto y en los totales de cada tramo.
"""
import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
PDF = RAIZ / "data/raw/eell/2026/resolucion-def-EELL2026.pdf"
JSON = RAIZ / "data/processed/eell/2026/resolucion-def-EELL2026.json"

pytestmark = pytest.mark.skipif(
    not JSON.exists(),
    reason="falta el JSON de 2026; se genera con el parser desde el PDF")


@pytest.fixture(scope="module")
def datos():
    return json.loads(JSON.read_text(encoding="utf-8"))


def _de(datos, estado):
    return [r for r in datos if r["estado"] == estado]


def test_cada_anexo_lleva_el_estado_que_le_toca(datos):
    """La comprobación que justifica que este parser exista.

    Si alguien reutiliza el parser base, este test cae: allí el anexo IV son
    las desistidas y aquí son las que se quedaron sin crédito.
    """
    esperado = {"I": "concedida", "II": "excluida",
                "III": "desistida", "IV": "no_beneficiaria"}
    visto = {}
    for r in datos:
        visto.setdefault(r["_meta"]["anexo"], set()).add(r["estado"])
    for anexo, estado in esperado.items():
        assert visto.get(anexo) == {estado}, \
            f"el anexo {anexo} trae {visto.get(anexo)} y debería traer {{'{estado}'}}"


def test_los_recuentos_son_los_que_declara_la_resolucion(datos):
    assert len(datos) == 1142, "la resolución registra 1.142 solicitudes"
    assert len(_de(datos, "concedida")) == 36
    assert len(_de(datos, "excluida")) == 112
    assert len(_de(datos, "desistida")) == 45
    assert len(_de(datos, "no_beneficiaria")) == 949


def test_el_dinero_cuadra_con_el_credito_y_con_cada_tramo(datos):
    """Los totales por tramo vienen impresos al pie de cada tabla del anexo I,
    y los tres suman el crédito máximo de la convocatoria. Que cuadre a la
    décima es lo que descarta un importe mal leído."""
    concedidas = _de(datos, "concedida")
    for tramo, esperado in {1: 868_799.02, 2: 836_165.75, 3: 245_035.23}.items():
        suma = round(sum(r["importe"] for r in concedidas if r["tramo"] == tramo), 2)
        assert suma == esperado, f"tramo {tramo}: {suma} != {esperado}"
    assert round(sum(r["importe"] for r in concedidas), 2) == 1_950_000.00


def test_los_miembros_de_cada_agrupacion_suman_lo_del_representante(datos):
    """En una agrupación cobra el representante y reparte. Si los miembros no
    suman su importe, hay un dato mal extraído — y aquí cada cifra es dinero
    público atribuido a un ayuntamiento con nombre y apellidos."""
    agrupadas = [r for r in _de(datos, "concedida") if r.get("es_agrupacion")]
    assert len(agrupadas) == 21, "21 de las 36 beneficiarias concurren agrupadas"
    for r in agrupadas:
        suma = round(sum(m["importe_asignado"] for m in r["municipios_agrupacion"]), 2)
        assert suma == round(r["importe"], 2), \
            f"{r['entidad'][:40]}: miembros {suma} != concedido {r['importe']}"


def test_las_agrupaciones_no_inflan_el_numero_de_beneficiarias(datos):
    """Los municipios miembros no son beneficiarios: no tienen expediente ni
    puntuación propios. Si se contaran como entidades, las 36 beneficiarias
    pasarían a ser casi un centenar."""
    cifs_beneficiarias = {r["cif"] for r in _de(datos, "concedida")}
    miembros = [m for r in _de(datos, "concedida")
                for m in (r.get("municipios_agrupacion") or [])]
    assert len(miembros) == 83
    # Un miembro suelto no puede aparecer además como solicitud propia.
    expedientes = {r["cif"] for r in datos if r["num_expediente"]}
    colados = [m for m in miembros
               if m["cif"] not in cifs_beneficiarias and m["cif"] in expedientes
               and any(r["cif"] == m["cif"] and r["estado"] == "concedida" for r in datos)]
    assert not colados, f"miembros contados también como beneficiarias: {colados}"


def test_las_agrupaciones_usan_el_vocabulario_que_espera_el_pipeline(datos):
    """Este test existe porque el fallo sería SILENCIOSO.

    `cargar_dataset.py` localiza las agrupaciones con `r.get("es_agrupacion")`
    y sus miembros con `r.get("municipios_agrupacion")`. Al ser `.get()`, un
    campo con otro nombre no da error: simplemente no se cargaría ninguna
    agrupación, las tablas `agrupaciones` y `agrupacion_miembros` quedarían
    vacías para 2026 y en la web no se vería el reparto entre municipios. No
    habría ni un aviso. Por eso los nombres se comprueban aquí, uno a uno.

    Son los de EELL 2025, no los que elegiría este parser por su cuenta.
    """
    agrupadas = [r for r in _de(datos, "concedida") if r.get("es_agrupacion")]
    assert agrupadas, "no se ha detectado ninguna agrupación"
    for r in agrupadas:
        assert isinstance(r["municipios_agrupacion"], list)
        for m in r["municipios_agrupacion"]:
            assert set(m) == {"cif", "nombre", "importe_asignado"}, \
                f"un miembro trae {sorted(m)} y el pipeline espera " \
                "['cif', 'importe_asignado', 'nombre']"

    # Los dos campos van en TODOS los registros, no solo en los agrupados:
    # así una no concedida nunca se confunde con una agrupación sin miembros.
    for r in datos:
        assert "es_agrupacion" in r and "municipios_agrupacion" in r
    for r in datos:
        if not r["es_agrupacion"]:
            assert r["municipios_agrupacion"] is None


def test_todos_los_registros_tienen_la_misma_forma(datos):
    """Los cuatro anexos traen columnas distintas —el II y el III dan causa de
    exclusión, el IV da tramo, puntos y criterio de desempate—, así que es fácil
    acabar con tres formas de registro en el mismo fichero.

    Importa porque el pipeline lee con `.get()`: una clave que falta no da
    error, devuelve None, y entonces «no hay dato» y «se perdió el dato» se
    vuelven indistinguibles. Con la clave siempre puesta, la diferencia la
    marca el propio fichero.
    """
    formas = {frozenset(r) for r in datos}
    assert len(formas) == 1, \
        f"hay {len(formas)} formas de registro distintas: " \
        f"{[sorted(set.symmetric_difference(*(set(f) for f in formas)))]}"
    assert "tramo" in next(iter(formas))


def test_el_vocabulario_es_el_mismo_que_el_de_2025(datos):
    """Si algún año se renombran los campos, que se note en el año nuevo y no
    al descubrir que la web de 2025 y la de 2026 no muestran lo mismo."""
    anterior = RAIZ / "data/processed/eell/2025/eell_2025_completo.json"
    if not anterior.exists():
        pytest.skip("no está el dataset de 2025 con el que comparar")
    d25 = json.loads(anterior.read_text(encoding="utf-8"))
    m25 = next(m for r in d25 if r.get("es_agrupacion")
               for m in r["municipios_agrupacion"])
    m26 = next(m for r in datos if r.get("es_agrupacion")
               for m in r["municipios_agrupacion"])
    assert set(m25) == set(m26)


def test_estan_las_solicitudes_sin_numero_de_expediente(datos):
    """Once solicitudes se presentaron fuera de plazo y no llegaron a tener
    número. Un filtro por la palabra «expediente» las borraba del listado, y
    desaparecían del recuento sin que nada lo avisara."""
    sin_numero = [r for r in datos if not r["num_expediente"]]
    assert len(sin_numero) == 11
    assert all(r["estado"] == "excluida" for r in sin_numero)
    assert all("plazo" in (r["causa_exclusion"] or "").lower() for r in sin_numero)


def test_las_asociaciones_conservan_su_cif(datos):
    """El CIF de una asociación acaba en dígito (G06968168) y el de un
    ayuntamiento en letra (P1204300F). Exigir letra dejaba fuera a las cinco
    entidades del anexo II que no son administraciones."""
    assert all(r["cif"] for r in datos), "hay registros sin CIF"
    asociaciones = [r for r in datos if r["cif"].startswith("G")]
    assert len(asociaciones) >= 5


def test_el_texto_se_lee_pese_a_la_capa_rota(datos):
    """El PDF del Ministerio viene sin tabla ToUnicode y pdfplumber devuelve
    «(cid:83)(cid:69)...». Si la descodificación dejara de aplicarse, los
    nombres saldrían como códigos y nadie lo notaría hasta verlo publicado."""
    assert not any("(cid:" in (r["entidad"] or "") for r in datos)
    nombres = " ".join(r["entidad"] for r in datos)
    assert "AYUNTAMIENTO" in nombres
    assert "Ó" in nombres or "É" in nombres, "se han perdido los acentos"


def test_el_parser_se_niega_a_devolver_datos_que_no_cuadren():
    """validar() lanza en vez de avisar, a propósito: un registro mal extraído
    aquí se publica como dinero concedido a un ayuntamiento concreto."""
    import sys
    sys.path.insert(0, str(RAIZ))
    from scripts.data_extractor.parser_eell_PDF_2026 import validar

    datos = json.loads(JSON.read_text(encoding="utf-8"))
    assert validar(datos) is True

    datos[0] = dict(datos[0], importe=(datos[0]["importe"] or 0) + 1000)
    with pytest.raises(ValueError, match="no cuadra"):
        validar(datos)
