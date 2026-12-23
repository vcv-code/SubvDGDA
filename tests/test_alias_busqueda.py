"""El buscador tiene que encontrar un municipio por sus DOS nombres oficiales.

El BOE publica cada ayuntamiento con una de sus formas oficiales, y no siempre
la misma: unas veces la castellana («AYUNTAMIENTO DE MOGENTE») y otras la
valenciana («AJUNTAMENT DE SAGUNT»). Quien buscaba por la otra no encontraba
nada, y no es cuestión de acentos —eso ya lo arregla la collation _ai_ci— sino
de palabras distintas.

Medido antes de tocar nada: de los 25 ayuntamientos de esta base cuyo municipio
tiene dos nombres oficiales, 18 no aparecían al teclear la otra forma, 5
devolvían UNA ENTIDAD DISTINTA —peor que nada, porque parece que ha encontrado
algo— y 2 acertaban de casualidad, por ser la otra forma subcadena de la
guardada (Sueras/Suera, Pinoso/el Pinós). Los cinco engañosos: «Alacant» traía
Sant Joan d'Alacant y no el Ayuntamiento de Alicante; «Montcada», Montcada i
Reixac en vez del Moncada valenciano; «Xilxes», «Montroy» y «Llucena», una
protectora del mismo pueblo en vez de su ayuntamiento.

La solución no corrige ningún nombre —las dos formas son oficiales y la fuente
no se equivoca al elegir una—, sino que añade un campo `alias_busqueda` que
SOLO entra en el WHERE y no se muestra en ninguna parte. Estos tests vigilan
las dos mitades: que el cruce con el INE siga dando los mismos municipios y
sin falsos, y que el alias encuentre sin filtrarse a la salida.
"""

import csv
import io
import re
from pathlib import Path

import pytest

from backend.app.models import Beneficiario, Convocatoria, Solicitud
from scripts.data_processing.alias_busqueda import (
    alias_de,
    calcular_todos,
    cargar_formas_bilingues,
    mover_articulo,
    nucleo_del_nombre,
)

RAIZ = Path(__file__).resolve().parent.parent

#: Los 25 del cruce, con la forma que publica la fuente y la que faltaba.
#: Escritos aquí a propósito: si el cruce deja de encontrar uno o se inventa
#: otro, el test lo dice por su nombre en vez de cantar solo un número.
ALIAS_ESPERADOS = {
    "P0104300I": ("AYUNTAMIENTO DE IRUÑA DE OCA", "Iruña Oka"),
    "P0106300G": ("AYUNTAMIENTO DE VALDEGOVIA", "Gaubea"),
    "P0301400H": ("AYUNTAMIENTO DE ALICANTE", "Alacant"),
    "P0306500J": ("AYUNTAMIENTO DE ELCHE", "Elx"),
    "P0307700E": ("AYUNTAMIENTO DE HONDÓN DE LAS NIEVES", "el Fondó de les Neus"),
    "P0308900J": ("AYUNTAMIENTO DE MONOVAR", "Monòver"),
    "P0310500D": ("AYUNTAMIENTO DE PINOSO", "el Pinós"),
    "P0312200I": ("AYUNTAMIENTO DE SAN VICENTE DEL RASPEIG", "Sant Vicent del Raspeig"),
    "P0313900C": ("AYUNTAMIENTO DE VILA JOIOSA", "Villajoyosa"),
    "P1202800G": ("AYUNTAMIENTO DE BENICASSIM", "Benicasim"),
    "P1203200I": ("AYUNTAMIENTO DE BURRIANA", "Borriana"),
    "P1205300E": ("AYUNTAMIENTO DE CHILCHES", "Xilxes"),
    "P1207200E": ("AYUNTAMIENTO DE LUCENA DEL CID", "Llucena"),
    "P1210800G": ("AYUNTAMIENTO DE SUERAS", "Suera"),
    "P1212900C": ("AYUNTAMIENTO DE VILAFRANCA", "Villafranca del Cid"),
    "P1214300D": ("AYUNTAMIENTO DE ALQUERIAS DEL NIÑO PERDIDO", "les Alqueries"),
    "P3111900A": ("AYUNTAMIENTO DE GUESALAZ", "Gesalatz"),
    "P3120200E": ("AYUNTAMIENTO DE PERALTA", "Azkoien"),
    "P4601300I": ("AYUNTAMIENTO DE ALBORAYA", "Alboraia"),
    "P4617200C": ("AYUNTAMIENTO DE MOGENTE", "Moixent"),
    "P4617300A": ("AYUNTAMIENTO DE MONCADA", "Montcada"),
    "P4617700B": ("AYUNTAMIENTO DE MONTICHELVO", "Montitxelvo"),
    "P4617800J": ("AYUNTAMIENTO DE MONTROI", "Montroy"),
    "P4622200F": ("AJUNTAMENT DE SAGUNT", "Sagunto"),
    "P4625700B": ("AYUNTAMIENTO DE VILLALONGA", "Vilallonga"),
}

#: Falsos positivos que daba el cruce por subcadena, cada uno de una provincia
#: distinta de la del municipio con el que casaba. Ninguno debe recibir alias.
FALSOS_DE_SUBCADENA = [
    ("P4102300C", "AYUNTAMIENTO DE BURGUILLOS",        "Burguillos (Sevilla) no es Burgi (Navarra)"),
    ("P2217000F", "AYUNTAMIENTO PERALTA DE ALCOFEA",   "Peralta de Alcofea (Huesca) no es Peralta/Azkoien (Navarra)"),
    ("P0309400J", "AYUNTAMIENTO MURO DE ALCOY",        "Muro de Alcoy no es Alcoi"),
    ("P5000500B", "AYUNTAMIENTO DE EL BURGO DE EBRO",  "El Burgo de Ebro no es Elburgo/Burgelu"),
    ("P0803300C", "AYUNTAMIENTO DE MONT-ROIG DEL CAMP","Mont-roig del Camp (Tarragona) no es Montroi (Valencia)"),
]

#: Ya publicados con las dos lenguas: no necesitan alias porque ya se
#: encuentran tecleando cualquiera de las dos.
YA_BILINGUES = [
    ("P0102000A", "AYUNTAMIENTO DE ERRIBERAGOITIA/RIBERA ALTA"),
    ("P0104700J", "KANPEZUKO UDALA / AYUNTAMIENTO DE CAMPEZO"),
]


# ──────────────────────────────────────────────
# El cruce con el INE
# ──────────────────────────────────────────────

def test_el_cruce_da_exactamente_los_municipios_conocidos():
    """Ni uno de más ni uno de menos, y con el alias que toca."""
    obtenido = {cif: (nombre, alias) for cif, nombre, alias in calcular_todos()}
    assert obtenido == ALIAS_ESPERADOS, (
        "el cruce con el INE ha cambiado.\n"
        f"  faltan:  {sorted(set(ALIAS_ESPERADOS) - set(obtenido))}\n"
        f"  sobran:  {sorted(set(obtenido) - set(ALIAS_ESPERADOS))}\n"
        "Si es por datos nuevos, actualiza ALIAS_ESPERADOS y la migración "
        "(python -m scripts.data_processing.alias_busqueda --migracion)."
    )


@pytest.mark.parametrize("cif,nombre,porque", FALSOS_DE_SUBCADENA)
def test_no_se_cruza_por_subcadena(cif, nombre, porque):
    """Los falsos que daba el cruce ingenuo siguen descartados.

    Todos casaban por subcadena con un municipio de OTRA provincia. Exigir que
    la provincia del NIF coincida y que el núcleo del nombre sea igual —no
    contenido— es lo que los deja fuera.
    """
    assert alias_de(cif, nombre) is None, f"falso positivo: {porque}"


@pytest.mark.parametrize("cif,nombre", YA_BILINGUES)
def test_el_que_ya_trae_las_dos_lenguas_no_recibe_alias(cif, nombre):
    assert alias_de(cif, nombre) is None


def test_una_asociacion_nunca_recibe_alias():
    """El alias es de municipios. Una protectora que se llame como uno, no.

    El nombre de una asociación es su razón social, no un topónimo: nadie tiene
    autoridad para decir que «ASOC PROYECTO CER XILXES» se llama también de
    otra manera.
    """
    assert alias_de("G09717109", "ASOC PROYECTO CER XILXES") is None
    assert alias_de(None, "AYUNTAMIENTO DE ALICANTE") is None


def test_la_provincia_del_nif_tiene_que_cuadrar():
    """El mismo nombre con un NIF de otra provincia no recibe alias.

    Es la comprobación que hace imposible el falso de «Peralta»: el NIF
    municipal no lleva el código del municipio, pero sí los dos dígitos de la
    provincia, y eso basta para descartar un homónimo de otra.
    """
    assert alias_de("P3120200E", "AYUNTAMIENTO DE PERALTA") == "Azkoien"
    assert alias_de("P2220200E", "AYUNTAMIENTO DE PERALTA") is None   # Huesca


def test_el_nucleo_ignora_la_palabra_institucional_en_las_cuatro_lenguas():
    assert nucleo_del_nombre("AYUNTAMIENTO DE MOGENTE") == "MOGENTE"
    assert nucleo_del_nombre("AJUNTAMENT DE SAGUNT") == "SAGUNT"
    assert nucleo_del_nombre("CONCELLO DE SADA") == "SADA"
    # El genitivo vasco NO se deshace: «IRUNGO UDALA» da «IRUNGO», no «IRUN».
    # Es una limitación asumida —sería morfología, no una lista auditable— y hoy
    # no cuesta ningún alias: los quince municipios que la fuente publica en
    # euskera ya traen las dos formas en el propio nombre.
    assert nucleo_del_nombre("IRUNGO UDALA") == "IRUNGO"
    assert nucleo_del_nombre("AYUNTAMIENTO DE L'ALCORA") == "ALCORA"


def test_el_nucleo_no_se_come_letras_del_toponimo():
    """La trampa que costó dos intentos: quitar «de l'» a ciegas mutila nombres.

    «Lleida» empieza por L y «Duesaigües» por D, así que un recorte a ciegas
    del artículo las deja en «leida» y «uesaigües».
    """
    assert nucleo_del_nombre("AJUNTAMENT DE LLEIDA") == "LLEIDA"
    assert nucleo_del_nombre("AJUNTAMENT DE DUESAIGUES") == "DUESAIGUES"
    assert nucleo_del_nombre("AYUNTAMIENTO DE LA YUNTA") == "YUNTA"


def test_el_articulo_pospuesto_del_ine_vuelve_a_su_sitio():
    """El INE escribe «Alqueries, les»; el alias se guarda como se lee."""
    assert mover_articulo("Alqueries, les") == "les Alqueries"
    assert mover_articulo("Fondó de les Neus, el") == "el Fondó de les Neus"
    assert mover_articulo("Sagunto") == "Sagunto"


def test_el_listado_del_ine_sigue_teniendo_los_municipios_de_dos_lenguas():
    formas = cargar_formas_bilingues()
    assert sum(len(v) for v in formas.values()) == 130, (
        "ha cambiado el número de municipios que el INE publica en dos lenguas; "
        "si es un xlsx nuevo, vuelve a generar la migración"
    )


# ──────────────────────────────────────────────
# El efecto en el buscador
# ──────────────────────────────────────────────

def _sembrar(db, nombre, alias, cif="P0301400H"):
    conv = Convocatoria(titulo_convoc="EELL 2024", tipo_convoc="eell",
                        anio_convocatoria=2024, periodo_meses=12)
    db.add(conv)
    db.flush()
    benef = Beneficiario(cif=cif, nombre=nombre, alias_busqueda=alias,
                         tipo_benef="entidad_local")
    db.add(benef)
    db.flush()
    db.add(Solicitud(id_convoc=conv.id_convoc, id_benef=benef.id_benef,
                     num_expediente="EXP800", estado="concedida"))
    db.commit()


@pytest.mark.parametrize("termino", ["ALICANTE", "Alicante", "ALACANT", "Alacant", "alacant"])
def test_se_encuentra_por_las_dos_formas(db, client, termino):
    _sembrar(db, "AYUNTAMIENTO DE ALICANTE", "Alacant")
    data = client.get("/solicitudes/", params={"buscar": termino}).json()
    assert data["total"] == 1, f"«{termino}» no encuentra la entidad"


def test_el_alias_tambien_vale_en_el_csv(db, client):
    """El CSV usa el mismo filtro que el buscador; si divergen, el usuario se
    descarga algo distinto de lo que ve en pantalla."""
    _sembrar(db, "AYUNTAMIENTO DE ALICANTE", "Alacant")
    resp = client.get("/solicitudes/export", params={"buscar": "Alacant"})
    filas = list(csv.DictReader(io.StringIO(resp.text)))
    assert len(filas) == 1
    assert filas[0]["entidad"] == "AYUNTAMIENTO DE ALICANTE"


def test_el_alias_no_se_muestra_en_ninguna_parte(db, client):
    """Es un campo para encontrar, no para publicar.

    Lo que se muestra tiene que seguir siendo literalmente lo que publica el
    BOE. Si el alias se colara en la salida, estaríamos enseñando un nombre que
    la fuente no ha escrito.
    """
    _sembrar(db, "AYUNTAMIENTO DE ALICANTE", "Alacant")
    resp = client.get("/solicitudes/", params={"buscar": "Alacant"})
    benef = resp.json()["resultados"][0]["beneficiario"]
    assert benef["nombre"] == "AYUNTAMIENTO DE ALICANTE"
    assert not [k for k in benef if "alias" in k.lower()]
    assert "Alacant" not in resp.text

    csv_resp = client.get("/solicitudes/export", params={"buscar": "Alacant"})
    assert "alias" not in csv_resp.text.splitlines()[0].lower()
    assert "Alacant" not in csv_resp.text


def test_una_entidad_sin_alias_se_sigue_encontrando_igual(db, client):
    """No-regresión: el alias es nulo en casi todas, y el COALESCE no debe
    estorbar a la inmensa mayoría que no lo tiene."""
    _sembrar(db, "AYUNTAMIENTO DE PRUEBA", None, cif="P9999999Z")
    assert client.get("/solicitudes/", params={"buscar": "PRUEBA"}).json()["total"] == 1
    assert client.get("/solicitudes/", params={"buscar": "ALACANT"}).json()["total"] == 0


def test_el_alias_no_amplia_por_su_cuenta(db, client):
    """Buscar otra cosa no debe traer la entidad solo porque tenga alias."""
    _sembrar(db, "AYUNTAMIENTO DE ALICANTE", "Alacant")
    assert client.get("/solicitudes/", params={"buscar": "MADRID"}).json()["total"] == 0
    # Y las dos palabras juntas siguen siendo un AND: una de otra entidad corta.
    assert client.get("/solicitudes/", params={"buscar": "Alacant Madrid"}).json()["total"] == 0


def test_los_dos_endpoints_comparten_el_filtro():
    """El buscador y el CSV tienen que seguir llamando a la misma función.

    Ya estuvieron duplicados una vez: el arreglo del apóstrofo hubo que hacerlo
    en dos sitios, y el del alias habría pasado igual.
    """
    import inspect

    from backend.app.routers import solicitudes as mod

    fuente = inspect.getsource(mod)
    assert fuente.count("_filtrar_por_texto(consulta, buscar)") == 2
    assert len(re.findall(r"_coincide_el_texto\(", fuente)) == 2, (
        "el filtro por texto debe definirse y usarse en un solo sitio"
    )


def test_el_cargador_escribe_el_alias():
    """El cargador tiene que calcular y guardar el alias al insertar.

    Se comprueba sobre el código porque `cargar_dataset.py` habla pymysql con
    MariaDB y los tests corren sobre SQLite, así que no hay forma de ejecutarlo
    aquí. Es la pieza que hace que un ayuntamiento nuevo reciba su alias solo,
    sin tocar ninguna lista: si alguien quita esta llamada, los nombres que
    entren el año que viene se quedarían sin alias y nadie se enteraría hasta
    que alguien buscara por la otra lengua.
    """
    import inspect

    from scripts.data_processing import cargar_dataset

    fuente = inspect.getsource(cargar_dataset.cargar_beneficiarios)
    assert "alias_busqueda.alias_de(" in fuente, (
        "el cargador ya no calcula el alias de búsqueda"
    )
    assert fuente.count("alias_busqueda, tipo_benef") == 2, (
        "los dos INSERT de beneficiarios (con CIF y sin CIF) deben guardar el alias"
    )


# ──────────────────────────────────────────────
# Las palabras de enlace catalanas
# ──────────────────────────────────────────────
#
# Son parte del mismo problema: no bastaba con que el municipio se encontrara
# por sus dos nombres si una preposición en la otra lengua tumbaba la búsqueda
# entera. El filtro es un AND, así que cada palabra que no se ignora es una
# condición más. En castellano «de» y «los» ya estaban en la lista, así que
# «protectora de los animales» y «protectora animales» daban lo mismo (502);
# en catalán no: «protectora dels animals» daba 4 y «protectora animals», 80.

def _sembrar_catalan(db):
    conv = Convocatoria(titulo_convoc="EPA 2024", tipo_convoc="epa",
                        anio_convocatoria=2024, periodo_meses=12)
    db.add(conv)
    db.flush()
    for i, nombre in enumerate((
        "ASSOCIACIO PROTECTORA D'ANIMALS DE PRUEBA",
        "ASSOCIACIO PELS GATS DE PRUEBA",
        "ELS 400 GATS",
    )):
        benef = Beneficiario(cif=f"G0000000{i}", nombre=nombre, tipo_benef="asociacion")
        db.add(benef)
        db.flush()
        db.add(Solicitud(id_convoc=conv.id_convoc, id_benef=benef.id_benef,
                         num_expediente=f"EXP70{i}", estado="concedida"))
    db.commit()


@pytest.mark.parametrize("con_enlace,sin_enlace", [
    ("protectora dels animals", "protectora animals"),
    ("associacio pels gats", "associacio gats"),
    ("associacio per als gats", "associacio gats"),
    ("associacio amb els gats", "associacio gats"),
])
def test_las_palabras_de_enlace_catalanas_no_estrechan_la_busqueda(
        db, client, con_enlace, sin_enlace):
    """Escribir el nombre como suena no debe devolver menos resultados."""
    _sembrar_catalan(db)
    con = client.get("/solicitudes/", params={"buscar": con_enlace}).json()["total"]
    sin = client.get("/solicitudes/", params={"buscar": sin_enlace}).json()["total"]
    assert con == sin, f"«{con_enlace}» ({con}) debería dar lo mismo que «{sin_enlace}» ({sin})"


def test_els_sigue_encontrando_a_quien_lo_lleva_en_el_nombre():
    """«ELS 400 GATS» lo lleva como parte del nombre, no como artículo.

    Ignorar «els» no le hace daño porque quedan «400» y «gats», pero conviene
    dejarlo escrito: la pérdida solo existiría si una entidad se llamara
    únicamente con palabras ignoradas, y no hay ninguna.
    """
    from backend.app.routers.solicitudes import _palabras_clave

    assert _palabras_clave("ELS 400 GATS") == ["400", "gats"]


def test_das_y_dos_no_se_ignoran():
    """Decisión tomada a mano y que conviene no deshacer por simetría.

    En catalán y gallego son contracciones, pero en castellano son topónimos:
    **Das** es un municipio de Girona, y están **Dos Hermanas**, **Dos Aguas**
    y **Dos Torres**. Ignorarlas estropearía esas búsquedas a cambio de un
    único nombre gallego de la base («CONCELLO DAS PONTES DE GARCIA RODRIGUEZ»),
    que se encuentra igual por «Pontes».
    """
    from backend.app.routers.solicitudes import _STOPWORDS, _palabras_clave

    assert "das" not in _STOPWORDS
    assert "dos" not in _STOPWORDS
    assert _palabras_clave("Dos Hermanas") == ["dos", "hermanas"]


# ── Lo que el servidor necesita tiene que estar en el repo ────────────────

def _versionado_en_git(ruta_relativa):
    """¿Está ese fichero bajo control de versiones? None si no hay git."""
    import subprocess
    try:
        r = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", ruta_relativa],
            cwd=RAIZ, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.returncode == 0


def test_el_diccionario_del_ine_viaja_con_el_repo():
    """Costó un aviso en producción el 23-12-2026, y conviene que no se repita.

    `data/raw/ine/` estuvo en `.gitignore` con un argumento razonable: es un
    fichero de terceros que se descarga del INE. Dejó de serlo cuando pasó a
    usarlo el **cargador**, que corre en el servidor: allí el fichero no estaba
    y `cargar_dataset` avisó de que no calculaba alias.

    Aquel día no hizo daño —los 25 alias los había puesto la migración y la
    convocatoria que se cargaba no traía ni una entidad local—, pero al cargar
    una convocatoria de entidades locales sí lo haría, **y en silencio**: el
    aviso se pierde en medio de la salida y nadie revisa a mano si a un
    ayuntamiento nuevo le falta el alias.

    La regla general, que es lo que de verdad vigila este test: un fichero que
    necesite algo que corre en el servidor tiene que estar en el repositorio,
    venga de donde venga.
    """
    versionado = _versionado_en_git("data/raw/ine/diccionario_municipios.xlsx")
    if versionado is None:
        pytest.skip("sin git disponible")
    assert versionado, (
        "data/raw/ine/diccionario_municipios.xlsx NO está versionado. Lo lee "
        "alias_busqueda.py, al que llama cargar_dataset.py, que corre en el "
        "servidor: si no viaja con el repo, allí no hay alias de búsqueda y "
        "la carga solo lo AVISA, no falla."
    )


def test_todo_lo_que_lee_el_cargador_esta_versionado():
    """La versión general del test de arriba, para lo que venga después.

    Saca del propio código las rutas de datos que abre el cargador —y lo que
    el cargador importa— y exige que estén todas en el repo. Si mañana alguien
    añade una fuente nueva y se olvida de versionarla, salta aquí y no en el
    servidor tres meses después.
    """
    import re

    ficheros = [
        RAIZ / "scripts/data_processing/cargar_dataset.py",
        RAIZ / "scripts/data_processing/alias_busqueda.py",
    ]
    rutas = set()
    for f in ficheros:
        for ruta in re.findall(r'RAIZ / "([^"]+\.(?:json|xlsx|csv|xml))"',
                               f.read_text(encoding="utf-8")):
            rutas.add(ruta)

    assert rutas, "no se encontró ninguna ruta de datos: ¿cambió la forma de escribirlas?"

    sin_versionar = []
    for ruta in sorted(rutas):
        versionado = _versionado_en_git(ruta)
        if versionado is None:
            pytest.skip("sin git disponible")
        if not versionado:
            sin_versionar.append(ruta)

    assert not sin_versionar, (
        f"el cargador lee estos ficheros y NO están en el repo, así que no "
        f"llegarán al servidor: {sin_versionar}"
    )


# ── La nomenclatura del INE: el artículo va al final, tras una coma ───────

def test_un_municipio_se_encuentra_con_el_articulo_al_final():
    """«Montesinos, Los» tiene que encontrar lo mismo que «Los Montesinos».

    Lo abrió el aviso de una investigadora que cruza estos datos con el
    listado del INE, donde esa es la forma **oficial**: el artículo va al
    final y separado por coma. Buscando así no salía nada.

    Y el motivo no era el artículo, que ya se ignoraba, sino que **la coma
    viajaba pegada a la palabra**: se buscaba «montesinos,» con coma, y eso
    no casa con «LOS MONTESINOS».
    """
    from backend.app.routers.solicitudes import _palabras_clave

    assert _palabras_clave("Montesinos, Los") == _palabras_clave("Los Montesinos")
    assert _palabras_clave("Palmas de Gran Canaria, Las") == \
        _palabras_clave("Las Palmas de Gran Canaria")
    assert _palabras_clave("Carpio de Tajo, El") == _palabras_clave("El Carpio de Tajo")


def test_la_puntuacion_se_quita_solo_de_los_bordes():
    """Dentro sí significa, y quitarla rompería dos búsquedas que funcionan."""
    from backend.app.routers.solicitudes import _palabras_clave

    # El expediente lleva barra y no se toca: es la forma de buscar por número.
    assert _palabras_clave("EXP/100024") == ["exp/100024"]
    assert _palabras_clave("EXP2023/008689") == ["exp2023/008689"]
    # Y hay municipios con guion en medio.
    assert _palabras_clave("Alegría-Dulantzi") == ["alegría-dulantzi"]


def test_el_apostrofo_no_lo_quita_esta_funcion():
    """Tiene su propio tratamiento, y en los DOS lados de la comparación.

    Quitarlo aquí solo de los bordes no serviría de nada —va en medio— y
    pelarlo entero sin hacer lo mismo con la columna rompería las búsquedas
    que hoy funcionan.
    """
    from backend.app.routers.solicitudes import _palabras_clave

    assert _palabras_clave("L'ESCALA") == ["l'escala"]
    assert _palabras_clave("D'ANIMALS") == ["d'animals"]


def test_una_consulta_de_pura_puntuacion_no_deja_tokens_vacios():
    """Un token vacío en el AND devolvería la tabla entera."""
    from backend.app.routers.solicitudes import _palabras_clave

    assert _palabras_clave(",") == []
    assert _palabras_clave("... ¿? ,,,") == []
