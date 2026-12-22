#!/usr/bin/env python3
"""
check_bdns.py — Comprueba nuevas convocatorias DGDA en la API BDNS y detecta resoluciones.

Lógica (orden de ejecución):
  1. Comprueba si las convocatorias del año actual con fecha_resolucion=NULL
     ya tienen resolución publicada en la API BDNS. Si la tienen, actualiza
     la BD → el banner de la home desaparece automáticamente.
  2. Si aún faltan convocatorias por registrar, consulta la API BDNS para
     detectar nuevas convocatorias DGDA del año actual.
  3. Para cada convocatoria nueva:
     · Detecta el tipo (eell / epa) por palabras clave del título.
     · Inserta en convocatorias con fecha_resolucion = NULL.
     · Actualiza el fichero de estado del año.
  4. Guarda el estado actualizado.

El paso 1 corre siempre (aunque EELL y EPA ya estén registradas) para que
las resoluciones se detecten automáticamente sin intervención manual.
"""

import json
import logging
import os
import sys
import time
import unicodedata
from datetime import datetime

import pymysql
import requests

BDNS_API  = "https://www.infosubvenciones.es/bdnstrans/api"
YEAR      = datetime.now().year
LOG_DIR   = "/app/logs/cron"
STATE_FILE = f"{LOG_DIR}/estado_{YEAR}.json"
LOG_FILE  = f"{LOG_DIR}/bdns_check.log"

DB_HOST     = os.environ.get("DB_HOST", "db")
DB_PORT     = int(os.environ.get("DB_PORT", 3306))
DB_NAME     = os.environ.get("DB_NAME", "bdns_dgda")
DB_USER     = os.environ.get("DB_USER", "bdns_user")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "bdns_pass")

# Reintentos para llamadas a la API BDNS — backoff exponencial 2s, 4s, 8s
MAX_INTENTOS_BDNS = 3
BACKOFF_INICIAL   = 2

os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger()
log.addHandler(logging.StreamHandler(sys.stdout))


# ──────────────────────────────────────────────
# Estado
# ──────────────────────────────────────────────

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return {"eell": False, "epa": False}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


# ──────────────────────────────────────────────
# Base de datos
# ──────────────────────────────────────────────

def get_db():
    return pymysql.connect(
        host=DB_HOST, port=DB_PORT, db=DB_NAME,
        user=DB_USER, password=DB_PASSWORD, charset="utf8mb4",
    )


def convocatoria_existe(conn, num_convoc):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id_convoc FROM convocatorias WHERE num_convoc = %s",
            (str(num_convoc),),
        )
        return cur.fetchone() is not None


_TITULO_NORMALIZADO = {
    "epa":  "Subvenciones a entidades de protección animal {year}",
    "eell": "Subvenciones a entidades locales para protección animal {year}",
}


# Periodo subvencionable de las convocatorias que este cron puede descubrir.
#
# Es un ESPEJO de _PERIODO_SUBVENCIONABLE en cargar_dataset.py: el cron corre en
# su propio contenedor y no comparte código con el pipeline. Un test comprueba
# que las dos tablas coinciden en los años que ambas conocen.
#
# El dato solo existe en la prosa del extracto del BOE (apartado «Objeto»), así
# que un año nuevo entra con None y el log lo avisa, en vez de deducirlo.
#
#   (año, tipo) -> (meses, año financiado, matiz)
_PERIODO_SUBVENCIONABLE = {
    (2026, "epa"):  (12, "2026", None),
    # «El plazo de ejecución de los proyectos subvencionados comprenderá del
    # 1 de enero al 31 de diciembre de 2027» (resuelvo SEXTO de la resolución
    # definitiva de EELL 2026, 24-11-2026). El extracto del BOE no lo decía y
    # aquí estuvo en blanco hasta que salió ese documento.
    # Esta tabla está duplicada a propósito —el cron no comparte código con el
    # pipeline— y hay un test que exige que ambas coincidan.
    (2026, "eell"): (12, "2027", None),
}


def insertar_convocatoria(conn, tipo, num_convoc, titulo, fecha_str):
    try:
        fecha = datetime.strptime(fecha_str, "%Y-%m-%d").date() if fecha_str else None
    except (ValueError, TypeError):
        fecha = None
    titulo_final = _TITULO_NORMALIZADO.get(tipo, titulo).format(year=YEAR)
    meses, periodo_anio, periodo_matiz = _PERIODO_SUBVENCIONABLE.get(
        (YEAR, tipo), (12, None, None))
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO convocatorias
                (num_convoc, titulo_convoc, tipo_convoc, anio_convocatoria,
                 fecha_convocatoria, fecha_resolucion, periodo_meses,
                 periodo_anio, periodo_matiz)
            VALUES (%s, %s, %s, %s, %s, NULL, %s, %s, %s)
            """,
            (str(num_convoc), titulo_final, tipo, YEAR, fecha,
             meses, periodo_anio, periodo_matiz),
        )
    conn.commit()
    if periodo_anio is None:
        # Igual que con fecha_fin_plazo: el dato no se puede deducir, así que se
        # inserta vacío y se avisa, en vez de inventar un año.
        log.warning(
            "ACCIÓN REQUERIDA: la convocatoria %s (%s) se ha insertado SIN periodo "
            "subvencionable. Lee el apartado 'Objeto' de su extracto en el BOE y añade "
            "el año a _PERIODO_SUBVENCIONABLE, aquí y en cargar_dataset.py.",
            tipo.upper(), num_convoc,
        )


def actualizar_fecha_resolucion(conn, id_convoc, fecha):
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE convocatorias SET fecha_resolucion = %s WHERE id_convoc = %s",
            (fecha, id_convoc),
        )
    conn.commit()


# ──────────────────────────────────────────────
# API BDNS
# ──────────────────────────────────────────────

# Espejo de `scripts/data_processing/bdns_lookup.py:_INICIO_ESPERADO`.
# La busqueda por descripcion trae tambien premios, certamenes artisticos y
# otras lineas de subvencion de la misma Direccion General. Este script INSERTA
# convocatorias en la base de datos de produccion, asi que clasificar de mas
# significa dar de alta una convocatoria que no toca.
#
# Hasta ahora solo lo evitaba la suerte: se procesa en orden de numero
# ascendente y `state[tipo]` corta tras la primera de cada tipo, de modo que la
# buena entraba antes que el premio por llevar numero menor. En 2026 fue asi
# (904714 antes que 904804), pero no hay nada que lo garantice.
_INICIO_ESPERADO = "SUBVENCIONES A ENTIDADES"


def detectar_tipo(descripcion):
    """Tipo de convocatoria, o None si no es una de las que recoge el proyecto.

    Devolver None es el camino seguro: quien llama lo registra como «Tipo no
    detectado — Omitida» y queda en el log para revisarlo. Clasificar de mas
    inserta una convocatoria equivocada sin avisar a nadie.
    """
    desc = (descripcion or "").upper()
    if _INICIO_ESPERADO not in desc:
        return None
    if "ENTIDADES LOCALES" in desc or "EELL" in desc:
        return "eell"
    if "ENTIDADES PRIVADAS" in desc or "ASOCIACIONES" in desc or "PROTECCI" in desc:
        return "epa"
    return None


def parsear_fecha(fecha_str):
    """Acepta DD/MM/YYYY o YYYY-MM-DD. Devuelve date o None."""
    if not fecha_str:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(fecha_str, fmt).date()
        except ValueError:
            continue
    return None


def _get_bdns_con_retry(url, params=None):
    """
    Hace GET a la API BDNS con reintentos y backoff exponencial.

    BDNS puede tener fallos transitorios (502 momentáneo, timeout puntual).
    Sin retry, una sola incidencia hace perder hasta 4 días hasta el
    siguiente ciclo del cron. Con 3 intentos y backoff (2s, 4s, 8s) la
    función absorbe blips de hasta ~15 segundos.

    Devuelve la response si tuvo éxito (HTTP 200), None si todos los
    intentos fallaron (errores de red o status != 200).
    """
    for intento in range(1, MAX_INTENTOS_BDNS + 1):
        try:
            resp = requests.get(url, params=params, timeout=30)
            if resp.status_code == 200:
                return resp
            log.warning(
                "BDNS devolvió %d en intento %d/%d para %s",
                resp.status_code, intento, MAX_INTENTOS_BDNS, url,
            )
        except requests.RequestException as e:
            log.warning(
                "Intento %d/%d fallido para %s: %s",
                intento, MAX_INTENTOS_BDNS, url, e,
            )

        if intento < MAX_INTENTOS_BDNS:
            espera = BACKOFF_INICIAL * (2 ** (intento - 1))  # 2, 4, 8
            log.info("Esperando %ds antes de reintentar...", espera)
            time.sleep(espera)

    log.error("BDNS no respondió tras %d intentos: %s", MAX_INTENTOS_BDNS, url)
    return None


# Cómo se reconoce la resolución de concesión en la ficha de la convocatoria.
#
# La API no expone ninguna fecha de resolución: ni el listado (`?numConv=`) ni
# el detalle traen un campo con esa fecha. Lo que sí trae la ficha es la lista
# de `documentos`, cada uno con su `datPublicacion`, y ahí está la resolución.
#
# Mirar solo si el título dice «resolución» no vale. La ficha lleva también la
# resolución provisional de admitidos y excluidos, la definitiva, las
# correcciones de errores de una y otra, y la propuesta de resolución. Darla
# por resuelta con cualquiera de esas cerraría el aviso de la portada en
# agosto, con el procedimiento a medias, que es el fallo peor de los dos: el
# aviso desaparecería diciendo que ya hay resolución cuando no la hay.
#
# Comprobado el 22 de diciembre de 2026 contra las diez convocatorias que
# recoge el proyecto (EPA 2021-2026 y EELL 2023-2026): acierta en nueve, con un
# único documento cada vez, y descarta los más de veinte señuelos. La que se le
# escapa es EPA 2021, cuyo documento se titula solo «Resolución de 21/12/2021»;
# es historia, ya tiene su fecha en la base y no se vuelve a consultar.
#
# Los títulos cambian cada año («Resolución procedimiento», «Resolución del
# procedimiento», «Resolución de concesión», «Resolucion de concesión» sin
# tilde), así que se comparan en minúsculas y sin acentos.
_RESOLUCION_FINAL = ("concesion", "procedimiento")
_NO_ES_LA_FINAL = ("propuesta", "provisional")


def _sin_tildes(texto):
    """Minúsculas y sin acentos, que los títulos vienen cada año de una manera."""
    return "".join(
        c for c in unicodedata.normalize("NFD", texto or "")
        if unicodedata.category(c) != "Mn"
    ).lower()


def es_resolucion_final(descripcion):
    """¿Este documento de la ficha es la resolución de concesión?"""
    desc = _sin_tildes(descripcion)
    if any(palabra in desc for palabra in _NO_ES_LA_FINAL):
        return False
    return any(palabra in desc for palabra in _RESOLUCION_FINAL)


def consultar_resolucion_bdns(num_convoc):
    """
    Devuelve la fecha en que la BDNS publicó la resolución de concesión de
    esta convocatoria, o None si todavía no está.

    Antes esto consultaba `GET /convocatorias/{num_convoc}` buscando un campo
    `fechaResolucion`. Ese endpoint devuelve **404 en todas** las
    convocatorias, resueltas o no, así que la función no detectó nunca nada:
    gastaba tres intentos con esperas de 2, 4 y 8 segundos y devolvía None, y
    el aviso de la portada no se cerraba solo jamás. Comprobado el 22 de
    diciembre de 2026 con las seis convocatorias de EPA.

    La ficha sí se obtiene con `?numConv=`, que es la misma llamada que ya se
    usa a mano para consultar los documentos de una convocatoria.
    """
    resp = _get_bdns_con_retry(
        f"{BDNS_API}/convocatorias", params={"vpd": "GE", "numConv": num_convoc}
    )
    if resp is None:
        return None

    try:
        documentos = resp.json().get("documentos") or []
    except ValueError:
        log.warning(
            "La ficha de la convocatoria %s no vino en JSON; se deja pendiente",
            num_convoc,
        )
        return None

    fechas = [
        fecha
        for fecha in (
            parsear_fecha(d.get("datPublicacion"))
            for d in documentos
            if es_resolucion_final(d.get("descripcion"))
        )
        if fecha
    ]
    if not fechas:
        return None

    # Si algún año publican la resolución y luego una corrección de errores de
    # la propia resolución, valen las dos y se queda la primera: la fecha que
    # interesa es la de la resolución, no la del arreglo. Queda en el log
    # porque significa que la regla ha encontrado más de lo que esperaba.
    if len(fechas) > 1:
        log.warning(
            "La convocatoria %s tiene %d documentos que parecen la resolución "
            "(%s); se registra el primero",
            num_convoc,
            len(fechas),
            ", ".join(str(f) for f in sorted(fechas)),
        )
    return min(fechas)


def comprobar_resoluciones(conn):
    """
    Para cada convocatoria del año actual sin fecha_resolucion en la BD,
    consulta la API BDNS. Si ya tiene resolución publicada la registra
    en la BD → el banner de avisos desaparece automáticamente.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id_convoc, num_convoc, tipo_convoc
            FROM convocatorias
            WHERE fecha_resolucion IS NULL
              AND num_convoc IS NOT NULL
              AND anio_convocatoria = %s
            """,
            (YEAR,),
        )
        pendientes = cur.fetchall()

    if not pendientes:
        return

    log.info(
        "Comprobando resolución en BDNS para %d convocatoria(s) pendiente(s)...",
        len(pendientes),
    )
    for id_convoc, num_convoc, tipo in pendientes:
        fecha_res = consultar_resolucion_bdns(num_convoc)
        if fecha_res:
            actualizar_fecha_resolucion(conn, id_convoc, fecha_res)
            log.info(
                "Resolución detectada y registrada: %s (convoc. %s) — %s",
                tipo.upper(), num_convoc, fecha_res,
            )
        else:
            log.info(
                "Convocatoria %s (%s) aún sin resolución en BDNS.",
                tipo.upper(), num_convoc,
            )


def buscar_en_bdns(termino_busqueda):
    """Devuelve convocatorias DGDA del año actual encontradas en la API BDNS."""
    resultados = []
    page = 0
    while True:
        params = {
            "page": page, "pageSize": 50,
            "order": "numeroConvocatoria", "direccion": "desc",
            "vpd": "GE",
            "descripcion": termino_busqueda,
            "descripcionTipoBusqueda": 0,
            "mrr": "false", "contribucion": "false",
            "fechaDesde": f"01/01/{YEAR}",
            "fechaHasta": datetime.now().strftime("%d/%m/%Y"),
            "tipoAdministracion": "C",
        }
        resp = _get_bdns_con_retry(
            f"{BDNS_API}/convocatorias/busqueda", params=params
        )
        if resp is None:
            log.error("Búsqueda BDNS abandonada para %s tras reintentos", termino_busqueda)
            break
        data = resp.json()

        for c in data.get("content", []):
            nivel3 = (c.get("nivel3") or "").upper()
            desc   = (c.get("descripcion") or "").upper()
            if "DERECHOS DE LOS ANIMALES" in nivel3 and "SUBVENCIONES" in desc:
                resultados.append(c)

        if page >= data.get("totalPages", 1) - 1:
            break
        page += 1

    return resultados


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def main():
    log.info("=== Inicio check_bdns — %s ===", datetime.now().strftime("%Y-%m-%d"))
    state = load_state()

    try:
        conn = get_db()
    except Exception as e:
        log.error("No se pudo conectar a la BD: %s", e)
        sys.exit(1)

    try:
        # Paso 1: detectar resoluciones publicadas en BDNS (corre siempre)
        comprobar_resoluciones(conn)

        # Paso 2: buscar nuevas convocatorias solo si aún faltan
        if state["eell"] and state["epa"]:
            log.info(
                "Temporada %s completada (EELL y EPA registradas). Solo se comprobaron resoluciones.",
                YEAR,
            )
            return

        convocatorias  = buscar_en_bdns("protección animal")
        convocatorias += buscar_en_bdns("colonias felinas")

        if not convocatorias:
            log.info("API BDNS: sin resultados para %s.", YEAR)
        else:
            log.info(
                "API BDNS: %d convocatoria(s) encontrada(s) para %s.",
                len(convocatorias), YEAR,
            )

        for c in convocatorias:
            num   = c.get("numeroConvocatoria")
            titulo = c.get("descripcion", "Sin título")
            fecha  = c.get("fechaRecepcion")
            tipo   = detectar_tipo(titulo)

            if tipo is None:
                log.warning(
                    "Tipo no detectado para convocatoria %s — '%s'. Omitida.", num, titulo
                )
                continue

            if state[tipo]:
                log.info("Convocatoria %s (%s) ya procesada este año.", tipo.upper(), num)
                continue

            if convocatoria_existe(conn, num):
                log.info(
                    "Convocatoria %s ya existe en BD. Marcando %s como encontrada.",
                    num, tipo.upper(),
                )
                state[tipo] = True
            else:
                insertar_convocatoria(conn, tipo, num, titulo, fecha)
                log.info(
                    "NUEVA convocatoria %s insertada: %s — '%s' (%s)",
                    tipo.upper(), num, titulo, fecha or "sin fecha",
                )
                # La convocatoria se inserta sin fecha de fin de plazo (BDNS no la da
                # de forma fiable). Aviso para que se rellene desde el panel admin.
                log.warning(
                    "ACCIÓN REQUERIDA: la convocatoria %s (%s) se ha insertado SIN fecha de fin de plazo. "
                    "Rellénala en el panel admin (Avisos / Banners) para que el banner muestre 'plazo abierto/cerrado'.",
                    tipo.upper(), num,
                )
                state[tipo] = True

    finally:
        conn.close()
        save_state(state)
        log.info("Estado guardado: %s", state)
        log.info("=== Fin check_bdns ===\n")


if __name__ == "__main__":
    main()
