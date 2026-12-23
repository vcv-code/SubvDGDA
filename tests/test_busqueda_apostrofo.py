"""El buscador no debe distinguir cómo está escrito el apóstrofo.

Los boletines publican el mismo nombre de cuatro maneras distintas:

    AJUNTAMENT DE L'ESCALA     apóstrofo recto      (lo habitual, 82 nombres)
    ASOC. PROTECTORA D´ANIMALS acento agudo         (4 nombres)
    WHITINA’S CATS             apóstrofo tipográfico (3 nombres)
    AJUNTAMENT DANGLES         comido del todo       (el PDF de 2024 y 2025)

Con un LIKE a secas las cuatro son textos diferentes, así que escribir el
nombre bien devolvía cero resultados: medido en producción, "WHITINA'S" no
encontraba a WHITINA’S CATS y "D'ANIMALS" dejaba fuera a las dos protectoras
escritas con "D´ANIMALS". Tres entidades eran inencontrables por su nombre.

El arreglo quita el apóstrofo de los dos lados de la comparación. Eso cubre
además un caso que la corrección de nombres no alcanza: las asociaciones cuya
grafía rota no se puede corregir porque la fuente no publica la buena en
ningún año (PROTECTORA DANIMALS AGOSAGAT, CENTRE DADOPCIO DANIMALS). No se
pueden arreglar sin inventar, pero sí se pueden encontrar.

Estos tests corren sobre el SQLite de los tests, así que de paso comprueban
que el REPLACE anidado es portable y no una función propietaria de MariaDB.
"""

import pytest
from backend.app.models import Convocatoria, Beneficiario, Solicitud


# Las cuatro grafías del mismo nombre, tal como las publica el origen.
GRAFIAS = [
    ("recto",       "ASSOCIACIO PROTECTORA D'ANIMALS DE PRUEBA"),
    ("agudo",       "ASSOCIACIO PROTECTORA D\u00b4ANIMALS DE PRUEBA"),
    ("tipografico", "ASSOCIACIO PROTECTORA D\u2019ANIMALS DE PRUEBA"),
    ("comido",      "ASSOCIACIO PROTECTORA DANIMALS DE PRUEBA"),
]

# Lo que teclea quien busca. Mismas cuatro formas.
TERMINOS = [g[1].split()[2] for g in GRAFIAS]  # D'ANIMALS, D´ANIMALS, D’ANIMALS, DANIMALS


def _sembrar(db, nombre):
    conv = Convocatoria(titulo_convoc="EPA 2024", tipo_convoc="epa",
                        anio_convocatoria=2024, periodo_meses=12)
    db.add(conv)
    db.flush()
    benef = Beneficiario(cif="G00000009", nombre=nombre, tipo_benef="asociacion")
    db.add(benef)
    db.flush()
    db.add(Solicitud(id_convoc=conv.id_convoc, id_benef=benef.id_benef,
                     num_expediente="EXP900", estado="concedida"))
    db.commit()


@pytest.mark.parametrize("etiqueta,nombre", GRAFIAS)
@pytest.mark.parametrize("termino", TERMINOS)
def test_cualquier_grafia_encuentra_cualquier_grafia(db, client, etiqueta, nombre, termino):
    """Las 4x4 combinaciones de nombre guardado y término tecleado coinciden."""
    _sembrar(db, nombre)
    data = client.get("/solicitudes/", params={"buscar": termino}).json()
    assert data["total"] == 1, (
        f"el nombre guardado con apóstrofo {etiqueta} no se encuentra "
        f"tecleando {termino!r}"
    )


@pytest.mark.parametrize("etiqueta,nombre", GRAFIAS)
def test_el_nombre_entero_tambien_encuentra(db, client, etiqueta, nombre):
    """Buscar el nombre completo en su forma recta vale para las cuatro."""
    _sembrar(db, nombre)
    data = client.get(
        "/solicitudes/",
        params={"buscar": "PROTECTORA D'ANIMALS DE PRUEBA"},
    ).json()
    assert data["total"] == 1, f"grafía {etiqueta}"


def test_el_apostrofo_no_afloja_el_and_entre_palabras(db, client):
    """Ignorar el apóstrofo no debe convertir la búsqueda en un OR.

    Es la contrapartida del arreglo: al pelar el apóstrofo, tokens como "D'ES"
    se quedan en "DES", que es subcadena de medio padrón. Lo que impide que eso
    ensanche los resultados es que cada palabra sigue teniendo que aparecer.
    """
    _sembrar(db, "ASSOCIACIO PROTECTORA D'ANIMALS DE PRUEBA")
    data = client.get(
        "/solicitudes/",
        params={"buscar": "D'ANIMALS INEXISTENTE"},
    ).json()
    assert data["total"] == 0


def test_buscar_sin_apostrofo_sigue_dando_lo_mismo(db, client):
    """No-regresión: una palabra corriente no cambia de comportamiento.

    Quitar caracteres solo puede crear coincidencias nuevas, nunca destruir una
    que no cruzara un apóstrofo. Verificado además sobre los 3.550 nombres
    reales: de 3.997 tokens, ninguno pierde resultados y 28 ganan.
    """
    _sembrar(db, "ASSOCIACIO PROTECTORA D'ANIMALS DE PRUEBA")
    assert client.get("/solicitudes/", params={"buscar": "PROTECTORA"}).json()["total"] == 1
    assert client.get("/solicitudes/", params={"buscar": "INEXISTENTE"}).json()["total"] == 0


def test_el_umbral_del_expediente_mide_el_patron_ya_pelado(db, client):
    """Un token de 4 que al pelarse queda en 3 no debe buscar en expedientes.

    El umbral existe para que tokens cortos no casen con casi cualquier
    num_expediente. Si se midiera el token sin pelar, "D'ES" (4) pasaría el
    umbral y buscaría "%DES%" contra los expedientes; midiendo el patrón se
    queda en 3 y no lo hace.
    """
    _sembrar(db, "ASSOCIACIO PROTECTORA D'ANIMALS DE PRUEBA")
    # El expediente sembrado es EXP900; "P90" pelado sigue teniendo 3.
    data = client.get("/solicitudes/", params={"buscar": "P'90"}).json()
    assert data["total"] == 0, "un patrón de 3 no debe llegar al num_expediente"


def test_los_dos_buscadores_usan_el_mismo_filtro():
    """El buscador y el export de CSV no pueden divergir.

    Estaban duplicados literalmente: el mismo bloque de 14 líneas copiado en
    los dos endpoints. Arreglar uno y olvidar el otro era cuestión de tiempo.
    """
    import inspect
    from backend.app.routers import solicitudes as mod

    fuente = inspect.getsource(mod)
    assert fuente.count("_filtrar_por_texto(consulta, buscar)") == 2, (
        "los dos endpoints deben delegar en el mismo filtro"
    )
    assert "Beneficiario.nombre.ilike" not in fuente, (
        "quedan comparaciones de nombre que no pasan por _filtrar_por_texto"
    )
