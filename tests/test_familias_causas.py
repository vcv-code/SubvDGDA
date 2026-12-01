"""
Las familias de causas de exclusión: el catálogo, la agregación y la gráfica.

QUÉ ES UNA FAMILIA. El requisito que falla —el programa municipal de colonias
felinas, el cronograma del Anexo II, las declaraciones responsables…— por
encima del código con el que lo numere cada resolución.

POR QUÉ HACE FALTA. Los códigos NO son comparables entre convocatorias: 2024
numera con letras (A-M) y las demás con números, y el «5» de 2023 no es el «5»
de 2025. Sin familias, la gráfica de causas de la página de EELL solo podía
mostrar un año, y encima con el número de código pelado en el eje, que no dice
nada sin pasar el cursor.

QUÉ SE VIGILA AQUÍ. Tres cosas que, si se rompen, no dan error — la gráfica
simplemente pierde barras y nadie se entera:

1. Que todos los códigos EELL del catálogo tengan familia, y que la familia
   exista. Una convocatoria nueva cargada sin familias desaparecería entera de
   la gráfica.
2. Que la agregación cuente SOLICITUDES y no marcas. Una solicitud que incumple
   tres declaraciones responsables lleva tres códigos de la misma familia; al
   contarlos por separado esa barra se hincha frente a las demás (en los datos
   reales son 226 marcas y 105 solicitudes).
3. Que EPA, que todavía no tiene familias, siga respondiendo sin ellas en vez
   de fallar.
"""
import json
from pathlib import Path

import pytest

from backend.app.models import (
    Beneficiario, CausaExclusion, Convocatoria, Solicitud,
)

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO = json.loads(
    (RAIZ / "data/final/causas_exclusion.json").read_text(encoding="utf-8")
)
JS = (RAIZ / "frontend/js/estadisticas-eell.js").read_text(encoding="utf-8")


# ── El catálogo ──────────────────────────────────────────────────────────

def test_todos_los_codigos_eell_tienen_familia():
    """El fallo que esto evita es silencioso: los códigos sin familia no dan
    error, simplemente no aparecen en la gráfica."""
    huerfanos = [
        f"{anio}/{codigo}"
        for anio, causas in CATALOGO["eell"].items()
        for codigo, info in causas.items()
        if not info.get("familia")
    ]
    assert not huerfanos, (
        "Estos códigos de EELL no tienen familia y quedarían fuera de la "
        "gráfica de causas sin avisar: " + ", ".join(huerfanos)
    )


def test_las_familias_usadas_estan_declaradas():
    """La familia va como identificador corto y su nombre legible vive en
    `_meta.familias`. Una errata dejaría el nombre vacío."""
    declaradas = set(CATALOGO["_meta"]["familias"])
    usadas = {
        info["familia"]
        for causas in CATALOGO["eell"].values()
        for info in causas.values()
        if info.get("familia")
    }
    assert usadas <= declaradas, (
        "Familias usadas que no están en _meta.familias: "
        + ", ".join(sorted(usadas - declaradas))
    )


def test_no_sobran_familias_declaradas():
    """Una familia declarada y sin usar suele ser el resto de un cambio de
    nombre a medias: el identificador viejo se queda y el nuevo no se añade."""
    declaradas = set(CATALOGO["_meta"]["familias"])
    usadas = {
        info["familia"]
        for causas in CATALOGO["eell"].values()
        for info in causas.values()
        if info.get("familia")
    }
    assert not (declaradas - usadas), (
        "Familias declaradas que no usa ningún código: "
        + ", ".join(sorted(declaradas - usadas))
    )


def test_los_nombres_de_familia_caben_en_la_columna():
    """`familia` es VARCHAR(80) en la base. Un nombre más largo lo truncaría
    MariaDB al insertar, y la etiqueta saldría cortada a media palabra."""
    largos = {
        nombre for nombre in CATALOGO["_meta"]["familias"].values() if len(nombre) > 80
    }
    assert not largos, f"Nombres de familia de más de 80 caracteres: {largos}"


# ── La agregación del backend ────────────────────────────────────────────
# Con datos puestos a mano, y no contra la base real: lo que hay que demostrar
# es el CRITERIO de recuento, y para eso un caso pequeño y evidente dice más
# que una cifra grande que habría que recalcular a mano para comprobarla.

@pytest.fixture
def db_familias(db):
    """Dos convocatorias EELL con numeraciones incompatibles, a propósito.

    2023 numera con números y 2024 con letras, como en la realidad. Las dos
    tienen un código de la MISMA familia: si la agregación funciona, las tres
    solicitudes caen en una sola barra pese a no compartir ningún código.

    Y la primera solicitud lleva DOS códigos de esa familia, que es el caso
    que distingue contar solicitudes de contar marcas: tiene que sumar 1.
    """
    c23 = Convocatoria(titulo_convoc="EELL 2023", tipo_convoc="eell",
                       anio_convocatoria=2023, periodo_meses=12)
    c24 = Convocatoria(titulo_convoc="EELL 2024", tipo_convoc="eell",
                       anio_convocatoria=2024, periodo_meses=12)
    db.add_all([c23, c24])
    db.flush()

    b1 = Beneficiario(cif="P0100001A", nombre="Ayto. Uno",  tipo_benef="entidad_local")
    b2 = Beneficiario(cif="P0100002B", nombre="Ayto. Dos",  tipo_benef="entidad_local")
    b3 = Beneficiario(cif="P0100003C", nombre="Ayto. Tres", tipo_benef="entidad_local")
    db.add_all([b1, b2, b3])
    db.flush()

    db.add_all([
        # Dos códigos, una sola familia, una sola solicitud.
        Solicitud(id_convoc=c23.id_convoc, id_benef=b1.id_benef,
                  num_expediente="E1", estado="excluida", causa_exclusion="1;2"),
        Solicitud(id_convoc=c23.id_convoc, id_benef=b2.id_benef,
                  num_expediente="E2", estado="excluida", causa_exclusion="3"),
        # Otro año, otra numeración, misma familia que el código "1" de 2023.
        Solicitud(id_convoc=c24.id_convoc, id_benef=b3.id_benef,
                  num_expediente="E3", estado="excluida", causa_exclusion="A"),
    ])
    db.add_all([
        CausaExclusion(tipo_convoc="eell", anio=2023, codigo="1",
                       motivo="Programa no presentado", familia="Programa municipal"),
        CausaExclusion(tipo_convoc="eell", anio=2023, codigo="2",
                       motivo="Programa sin vigencia",  familia="Programa municipal"),
        CausaExclusion(tipo_convoc="eell", anio=2023, codigo="3",
                       motivo="Fuera de plazo",          familia="Fuera de plazo"),
        CausaExclusion(tipo_convoc="eell", anio=2024, codigo="A",
                       motivo="Programa no presentado", familia="Programa municipal"),
    ])
    db.commit()


def test_una_solicitud_con_dos_codigos_de_la_misma_familia_cuenta_una(client, db_familias):
    """Si alguien cambia el conjunto por una lista, esta barra se infla.

    No es un caso raro: en los datos reales las declaraciones responsables se
    incumplen a pares o a tríos, y son 226 marcas para 105 solicitudes.
    """
    familias = client.get("/estadisticas/eell").json()["exclusiones"]["causas_familias"]
    por_nombre = {f["familia"]: f["solicitudes"] for f in familias}
    assert por_nombre["Programa municipal"] == 2, (
        "Se esperaban 2 solicitudes (una de 2023 con dos códigos de esta "
        f"familia, otra de 2024) y salen {por_nombre.get('Programa municipal')}: "
        "se están contando códigos en vez de solicitudes."
    )
    assert por_nombre["Fuera de plazo"] == 1


def test_la_agregacion_cruza_anios_con_numeraciones_distintas(client, db_familias):
    """El «1» de 2023 y la «A» de 2024 no comparten nada salvo la familia. Es
    justo el motivo de que las familias existan."""
    excl = client.get("/estadisticas/eell").json()["exclusiones"]
    assert excl["familias_anios"] == [2023, 2024]


def test_las_familias_vienen_ordenadas_de_mas_a_menos(client, db_familias):
    """La gráfica corta por las diez primeras y no reordena: si el backend
    dejara de ordenar, se mostrarían diez cualesquiera."""
    familias = client.get("/estadisticas/eell").json()["exclusiones"]["causas_familias"]
    totales = [f["solicitudes"] for f in familias]
    assert totales == sorted(totales, reverse=True)


def test_un_codigo_sin_familia_no_rompe_ni_inventa_una(client, db, db_familias):
    """Una convocatoria cargada sin familias no debe tumbar el endpoint ni
    aparecer agrupada bajo un «otros» que nadie ha decidido."""
    c25 = Convocatoria(titulo_convoc="EELL 2025", tipo_convoc="eell",
                       anio_convocatoria=2025, periodo_meses=12)
    db.add(c25)
    db.flush()
    b = Beneficiario(cif="P0100004D", nombre="Ayto. Cuatro", tipo_benef="entidad_local")
    db.add(b)
    db.flush()
    db.add(Solicitud(id_convoc=c25.id_convoc, id_benef=b.id_benef,
                     num_expediente="E4", estado="excluida", causa_exclusion="9"))
    db.add(CausaExclusion(tipo_convoc="eell", anio=2025, codigo="9",
                          motivo="Sin clasificar", familia=None))
    db.commit()

    excl = client.get("/estadisticas/eell").json()["exclusiones"]
    assert 2025 not in excl["familias_anios"]
    assert sum(f["solicitudes"] for f in excl["causas_familias"]) == 3


def test_epa_sigue_respondiendo_sin_familias(client):
    """EPA todavía no las tiene asignadas. El bloque es opcional a propósito:
    añadirlas algún día no debe exigir tocar nada más."""
    excl = client.get("/estadisticas/epas").json()["exclusiones"]
    assert excl["causas_familias"] == []
    assert excl["familias_anios"] == []


# ── La gráfica ───────────────────────────────────────────────────────────

def test_la_grafica_ya_no_pinta_codigos_pelados():
    """Era el problema de fondo: en el eje salían «2, 5, 6…»."""
    assert "causas_familias" in JS, "la gráfica no lee las familias"
    assert "causas_frecuentes" not in JS, (
        "la página de EELL ha vuelto a pintar los códigos de un solo año; "
        "`causas_frecuentes` es para la de EPAs, que aún no tiene familias"
    )
