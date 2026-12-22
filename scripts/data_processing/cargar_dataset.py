"""
cargar_dataset.py
Carga data/final/dataset_unificado.json en la base de datos bdns_dgda.

Orden de inserción (respeta FKs):
  1. convocatorias       → una fila por (anio, tipo)
  2. beneficiarios       → una fila por CIF único (registros principales +
                           municipios miembro de agrupaciones EELL 2025)
  3. solicitudes         → una fila por registro
  4. concesiones         → solo registros con estado='concedida'
  5. agrupaciones        → una fila por concesión que sea agrupación EELL
  6. agrupacion_miembros → una fila por municipio miembro de cada agrupación
  7. causas_exclusion    → catálogo código→motivo por (tipo, año), desde
                           data/final/causas_exclusion.json

Uso:
  Desde la raíz del proyecto:
    python -m scripts.data_processing.cargar_dataset

  Variables de entorno opcionales (si la BD no está en Docker local):
    DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
"""

import json
import os
import sys

import pymysql
import pymysql.cursors

from scripts.data_processing import bdns_lookup


# ──────────────────────────────────────────────
# Conexión
# ──────────────────────────────────────────────

# Se aceptan DOS juegos de nombres. Los DB_* son los que usa el backend dentro
# de Docker; los MYSQL_* son los que define docker/.env, porque son los que
# espera la imagen de MariaDB al crear la base de datos.
#
# Sin el segundo juego, este script se quedaba con los valores por defecto de
# abajo en cuanto se ejecutaba fuera de un contenedor —que es siempre, porque
# carga el dataset desde el host— y fallaba con "Access denied" en cualquier
# despliegue cuyo .env tuviera una contraseña propia. En desarrollo no se veía
# porque el .env de ejemplo usa justo estos valores por defecto.
def _cfg(*nombres, defecto):
    for n in nombres:
        v = os.environ.get(n)
        if v:
            return v
    return defecto


DB_HOST     = _cfg("DB_HOST",                     defecto="127.0.0.1")
DB_PORT     = int(_cfg("DB_PORT",                 defecto="3307"))   # puerto mapeado en docker-compose
DB_NAME     = _cfg("DB_NAME",     "MYSQL_DATABASE", defecto="bdns_dgda")
DB_USER     = _cfg("DB_USER",     "MYSQL_USER",     defecto="bdns_user")
DB_PASSWORD = _cfg("DB_PASSWORD", "MYSQL_PASSWORD", defecto="bdns_pass")


def conectar():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


# ──────────────────────────────────────────────
# Títulos de convocatoria (para la columna titulo_convoc)
# ──────────────────────────────────────────────

_TITULO = {
    (2021, "epa"):  "Subvenciones a entidades protectoras de animales 2021",
    (2022, "epa"):  "Subvenciones a entidades protectoras de animales 2022",
    (2023, "epa"):  "Subvenciones a entidades protectoras de animales 2023 (semestral)",
    (2024, "epa"):  "Subvenciones a entidades protectoras de animales 2024 (semestral)",
    (2025, "epa"):  "Subvenciones a entidades protectoras de animales 2025",
    (2023, "eell"): "Subvenciones a entidades locales para protección animal 2023",
    (2024, "eell"): "Subvenciones a entidades locales para protección animal 2024",
    (2025, "eell"): "Subvenciones a entidades locales para protección animal 2025",
    (2026, "eell"): "Subvenciones a entidades locales para protección animal 2026",
}

# Periodo subvencionable de cada convocatoria: qué gastos financia.
#
# NO coincide con el año de la convocatoria, y esa es justo la confusión que
# esta tabla existe para deshacer: las EPA de 2021 a 2024 financiaban el año
# SIGUIENTE, y a partir de 2025 se realinearon; las EELL siguen desfasadas.
# Consecuencia que sorprende: ninguna convocatoria EPA financió el año 2021.
#
# El dato no está en ningún campo de la API de la BDNS. Solo aparece en la prosa
# del extracto del BOE, que la BDNS sí devuelve dentro de `anuncios[].texto`,
# en el apartado «Objeto». Parsear esa prosa automáticamente sería frágil, así
# que se transcribe aquí una vez, con la cita literal al lado.
#
#   (año, tipo) -> (meses, año o años financiados, matiz o None)
_PERIODO_SUBVENCIONABLE = {
    # «... en el año 2022 ...»
    (2021, "epa"):  (12, "2022", None),
    # «... en el año 2023 ...»
    (2022, "epa"):  (12, "2023", None),
    # «... en el primer semestre de 2024 ...»
    (2023, "epa"):  (6,  "2024", "1.er semestre"),
    # «... en el segundo semestre del año 2024 ...»
    (2024, "epa"):  (6,  "2024", "2.º semestre"),
    # «... en el año 2025 ...»
    (2025, "epa"):  (12, "2025", None),
    # Esta es la única de la tabla cuyo año NO sale de una frase de la
    # resolución. Se leyó entera la definitiva de 30-11-2026 y no declara
    # ventana de gasto en ninguna parte: lo único que dice «2026» es el título,
    # «subvenciones destinadas a entidades de protección animal para el año
    # 2026», que es el nombre de la convocatoria y no el periodo del gasto.
    #
    # Se registra 2026 porque en EPA la justificación va contra facturas del
    # mismo año de la convocatoria. Ojo a la asimetría si algún día hay que
    # revisarlo: EPA 2021 y 2022 financiaron el año SIGUIENTE, así que la pauta
    # de la serie no sirve de apoyo; el apoyo es cómo se justifica hoy. Si la
    # resolución o las bases llegan a declarar la ventana, se cita aquí y se
    # quita esta nota.
    (2026, "epa"):  (12, "2026", None),
    # «... entre el 1 de octubre de 2023 y el 31 de marzo del año 2024 ...»
    # Es de SEIS meses, no de doce: durante mucho tiempo se dio por hecho que
    # todas las EELL eran anuales y no lo son.
    (2023, "eell"): (6,  "2023–24", "oct a mar"),
    # «... entre el 1 de enero de 2025 y el 31 de diciembre del año 2025 ...»
    (2024, "eell"): (12, "2025", None),
    # «... entre el 1 de enero de 2026 y el 31 de diciembre del año 2026 ...»
    (2025, "eell"): (12, "2026", None),
    # «El plazo de ejecución de los proyectos subvencionados comprenderá del
    # 1 de enero al 31 de diciembre de 2027» (resuelvo SEXTO de la resolución
    # definitiva, 24-11-2026). Hasta que salió ese documento esto estaba en
    # blanco a propósito: la pauta de los años anteriores apuntaba a 2027, pero
    # el extracto del BOE no lo decía y una deducción no es una fuente.
    (2026, "eell"): (12, "2027", None),
}

# Compatibilidad: la duración en meses sale de la tabla de arriba.
_PERIODO = {clave: v[0] for clave, v in _PERIODO_SUBVENCIONABLE.items()}

# Fechas oficiales obtenidas de la API BDNS (fecha_convocatoria)
# y de la API del BOE (fecha_resolucion = fecha de publicación en BOE).
_FECHAS = {
    (2021, "epa"):  ("2021-10-26", "2022-01-14"),
    (2022, "epa"):  ("2022-08-24", "2022-12-23"),
    (2023, "epa"):  ("2023-05-19", "2023-11-20"),
    (2024, "epa"):  ("2024-06-17", "2024-11-14"),
    (2025, "epa"):  ("2025-05-05", "2025-12-30"),
    # Igual que la de EELL 2026, la definitiva de EPA 2026 no está en el BOE:
    # a 22-12-2026 seguía sin publicarse allí, y los años anteriores tardaron
    # 18, 14 y 27 días. Así que aquí la fecha NO es la del BOE como en 2021-2025:
    # es la de publicación en la BDNS, el `datPublicacion` del documento
    # «Resolución de concesión» que devuelve
    # GET /bdnstrans/api/convocatorias?vpd=GE&numConv=904714.
    # SI EL BOE LA PUBLICA MÁS ADELANTE: decidir si se cambia por la del BOE
    # —que es el criterio de 2021-2025— o se deja esta. No mezclar sin dejarlo
    # escrito, que son dos cosas distintas en la misma columna.
    (2026, "epa"):  ("2026-05-11", "2026-12-21"),
    (2023, "eell"): ("2023-05-19", "2024-01-11"),
    (2024, "eell"): ("2024-05-31", "2024-11-20"),
    (2025, "eell"): ("2025-03-27", "2025-12-31"),
    # La definitiva de 2026 NO va al BOE: su resuelvo NOVENO manda publicarla en
    # la BDNS y en el portal del Ministerio, y dice que eso sustituye a la
    # notificación individual. Así que aquí la fecha de resolución no puede ser
    # la del BOE como en los años anteriores: es la de publicación en la BDNS,
    # el `datPublicacion` del documento «Resolucion de concesión» que devuelve
    # GET /bdnstrans/api/convocatorias?vpd=GE&numConv=897468. Coincide con la
    # de firma del PDF (24-11-2026 a las 15:16).
    (2026, "eell"): ("2026-04-08", "2026-11-24"),
}

# Ojo con la fecha de convocatoria de 2026: el extracto se titula «Resolución de
# 7 de abril de 2026» y aquí consta el 8. No es una errata — el 8 es la fecha de
# recepción en la BDNS (`fechaRecepcion`), que es el criterio que se usa en todos
# los años. Quien compare la cita legal con la web verá un día de diferencia.


# ──────────────────────────────────────────────
# Paso 1: Convocatorias
# ──────────────────────────────────────────────

def cargar_convocatorias(cursor, registros):
    """Inserta una convocatoria por (anio, tipo). Devuelve dict {(anio,tipo): id_convoc}.

    Para `num_convoc`, `titulo_convoc` y `fecha_convocatoria` la fuente preferida
    es el snapshot de BDNS (`bdns_lookup.cargar_indice_bdns()`). Si BDNS no tiene
    el registro de esa convocatoria (caso tipico: anios futuros aun no publicados),
    se usan los diccionarios hardcodeados `_TITULO` y `_FECHAS` como fallback.

    `fecha_resolucion` no esta en los snapshots de BDNS, asi que siempre sale
    de `_FECHAS` o queda NULL (el cron la rellenara cuando se publique).
    """
    convocs = sorted(set((r["anio"], r["tipo"]) for r in registros))

    # Cargar el indice de BDNS una sola vez.
    indice_bdns = bdns_lookup.cargar_indice_bdns()
    print(f"  Indice BDNS cargado: {len(indice_bdns)} convocatorias oficiales disponibles")

    # No hay UNIQUE KEY natural en convocatorias; usamos SELECT para evitar duplicados
    mapa = {}
    fuentes = {"bdns": 0, "hardcoded": 0}
    discrepancias = []
    for anio, tipo in convocs:
        cursor.execute(
            "SELECT id_convoc FROM convocatorias WHERE anio_convocatoria = %s AND tipo_convoc = %s",
            (anio, tipo),
        )
        fila = cursor.fetchone()
        if fila:
            mapa[(anio, tipo)] = fila["id_convoc"]
        else:
            periodo, periodo_anio, periodo_matiz = _PERIODO_SUBVENCIONABLE.get(
                (anio, tipo), (12, None, None))
            fecha_resol = _FECHAS.get((anio, tipo), (None, None))[1]

            bdns = indice_bdns.get((anio, tipo))
            if bdns:
                fuentes["bdns"] += 1
                titulo     = bdns["titulo"]
                fecha_conv = bdns["fecha_convocatoria"]
                num_convoc = bdns["num_convoc"]

                # Validacion cruzada: avisar si la fecha hardcodeada difiere de BDNS.
                # No falla la carga (la fuente oficial gana); solo lo registra para auditoria.
                fecha_hc = _FECHAS.get((anio, tipo), (None, None))[0]
                if fecha_hc and fecha_conv and str(fecha_conv) != fecha_hc:
                    discrepancias.append(
                        f"{tipo.upper()} {anio}: BDNS={fecha_conv} / hardcoded={fecha_hc}"
                    )
            else:
                fuentes["hardcoded"] += 1
                titulo     = _TITULO.get((anio, tipo), f"Convocatoria {tipo.upper()} {anio}")
                fecha_conv = _FECHAS.get((anio, tipo), (None, None))[0]
                num_convoc = None

            cursor.execute(
                "INSERT INTO convocatorias "
                "(num_convoc, titulo_convoc, tipo_convoc, anio_convocatoria, periodo_meses, "
                " periodo_anio, periodo_matiz, fecha_convocatoria, fecha_resolucion) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (num_convoc, titulo, tipo, anio, periodo, periodo_anio, periodo_matiz,
                 fecha_conv, fecha_resol),
            )
            mapa[(anio, tipo)] = cursor.lastrowid

    print(f"  Convocatorias: {len(mapa)} filas "
          f"(BDNS: {fuentes['bdns']}, hardcoded: {fuentes['hardcoded']})")
    if discrepancias:
        print("  AVISO — fechas que difieren entre BDNS y hardcoded:")
        for d in discrepancias:
            print(f"    · {d}")
    return mapa


# ──────────────────────────────────────────────
# Paso 2: Beneficiarios
# ──────────────────────────────────────────────

#: Entidades cuyo `tipo_benef` deduciríamos mal, revisadas una a una.
#:
#: POR QUÉ HACE FALTA
#: El tipo se deduce de la convocatoria en la que aparece la entidad (ver
#: `cargar_beneficiarios`). Acierta en 3.355 de 3.361 casos, porque a las
#: convocatorias de EPA se presentan protectoras y a las de EELL,
#: ayuntamientos. Falla cuando alguien se presenta a la que no le toca, y eso
#: pasa: 12 entidades aparecen en los dos tipos de convocatoria.
#:
#: CÓMO SE DECIDIÓ CADA UNA
#: Con la resolución del BOE, no a ojo. La causa de exclusión nº 1 de cada
#: convocatoria dice literalmente «no es una entidad de protección animal»
#: (EPA) o «no reúne la condición de beneficiaria» (EELL): cuando el
#: Ministerio excluye a alguien por eso, está diciendo que la etiqueta que le
#: pondríamos es la equivocada. La letra del CIF confirma: **P es exclusiva de
#: corporaciones locales**, y G/V son de asociaciones —aunque también las usan
#: algunas mancomunidades, por lo que G NO basta por sí sola—.
#:
#: Ninguna de estas seis cobró: todas salieron excluidas o desistidas. Esto no
#: cambia importes ni concesiones, solo el reparto del KPI de la portada.
TIPO_BENEF_REVISADO = {
    # Ayuntamientos que se presentaron a la convocatoria de protectoras.
    # Excluidos de EPA 2025 por la causa 1, «la entidad solicitante no es una
    # entidad de protección animal». CIF que empieza por P.
    "P1608400F": "entidad_local",   # Ayuntamiento de Chumillas
    "P2800900I": "entidad_local",   # Ayuntamiento de Algete
    # Los tres siguientes salieron al cargar EPA 2026, que es cuando se
    # presentaron a la convocatoria de protectoras. Los tres fueron excluidos
    # por la causa 1 de ese año, «la entidad no reúne la condición de
    # beneficiaria», así que es el propio Ministerio quien dice que no son
    # protectoras. Los tres aparecen además en convocatorias de EELL, que es
    # donde les toca.
    #
    # NO necesitan migración: los tres entraron en la base por su convocatoria
    # de EELL, que es anterior, y ahí ya quedaron como `entidad_local`. Como el
    # cargador no reescribe el tipo de un beneficiario que ya existe, cargar
    # EPA 2026 encima no los estropea. Esto está aquí para que una carga desde
    # cero —un `reset-db`— los clasifique bien igualmente.
    "P0806500E": "entidad_local",   # Ajuntament de Castellví de Rosanes
    "P2303800C": "entidad_local",   # Ayuntamiento de La Guardia de Jaén
    "P3736500D": "entidad_local",   # Ayuntamiento de Villares de la Reina

    # Asociaciones que se presentaron a la convocatoria de entidades locales.
    # Las dos primeras, excluidas por la causa 1 de EELL: el Ministerio dice
    # que no reúnen la condición de beneficiaria. Las dos últimas desistieron
    # antes de que nadie las evaluara, así que no hay resolución que lo diga;
    # se clasifican por el nombre y el CIF, que no dejan lugar a dudas.
    "G06968168": "asociacion",      # Asociación Vecinal Margarida
    "G09726068": "asociacion",      # El Refugio de Lluna
    "G13661483": "asociacion",      # Associació Protectora Gatcanyet
    "G70706387": "asociacion",      # Asoc. Felina Purísima Concepción
}

#: Casos que PARECEN errores y no lo son. Van aquí para que nadie los
#: «corrija» dentro de seis meses, y para que el test sepa que están vistos.
TIPO_BENEF_REVISADO_SIN_CAMBIO = {
    # Mancomunidades: son entidades locales aunque su CIF empiece por G o V.
    # Las tres fueron excluidas por documentación (cronograma, requisitos), no
    # por no poder ser beneficiarias, lo que confirma que sí lo eran.
    "G20079703",   # Debabarrena Eskualdeko Mankomunitatea
    "G79458618",   # Mancomunidad de Servicios El Molar y San Agustín
    "V07220809",   # Mancomunitat de Tramuntana

    # El nombre dice «asociación» y el CIF empieza por G, pero en EELL 2025
    # quedó `no_beneficiaria`: fue ADMITIDA y solo se quedó sin crédito. Si no
    # pudiera ser beneficiaria, la habrían excluido por la causa 1 como a las
    # de arriba. Se respeta el criterio del Ministerio.
    "G45483740",   # Asoc. Comarcal Castillos del Medio Tajo

    # Ni protectoras ni entidades locales: dos personas físicas y dos
    # empresas, las cuatro excluidas por no poder ser beneficiarias. El campo
    # solo admite dos valores, así que cada una se queda del lado de la
    # convocatoria a la que se presentó. Son 4 de 3.361 y ninguna cobró; darles
    # categoría propia obligaría a enseñarlas en la portada (ruido) o a
    # esconderlas (y entonces el desglose dejaría de sumar el total).
    "7525****L",   # persona física, EPA 2023, desistida
    "A14087126",   # Saneamientos de Córdoba, S.A. — EELL 2023, excluida
    "B55505747",   # Jesús Activitats i Serveis SL — EELL 2023, excluida
    # La cuarta, «María Teresa Sagrado Vives», no tiene CIF en el BOE y se
    # identifica por nombre, así que no puede ir en una lista de CIF.

    # Las otras diez que aparecen en los DOS tipos de convocatoria. Todas son
    # protectoras —CIF G y el nombre no deja dudas— que algún año probaron
    # suerte en la convocatoria de entidades locales. Están bien clasificadas;
    # se listan para que el test sepa que se han mirado una a una.
    "G76355692",   # Asoc. SOS Vida Animal GC
    "G72779721",   # Asociación Bigotitos Felinos
    "G13980404",   # Asociación El Capitán Animal Project
    "G09604265",   # Asociación Felinisave
    "G66791922",   # Associació Petjades Gats i Gossos de Puig-reig
    "G19332253",   # CES Ronroneos Felices
    "G70682372",   # Chiguitos Felinos
    "G12937660",   # Gats de Barri
    "G93724136",   # Perritos del Higuerón
    "G67549162",   # Progat Bigues i Riells
}


def cargar_beneficiarios(cursor, registros):
    """Inserta una fila por CIF único. Devuelve dict {cif_o_nombre: id_benef}.

    Recorre dos fuentes:
      1. Registros principales del dataset (todos los años y tipos).
      2. Municipios miembro de agrupaciones EELL 2025: son entidades locales
         individuales que solo aparecen dentro de municipios_agrupacion y no
         tienen registro propio en el dataset, por lo que hay que insertarlos
         aquí para poder referenciarlos con FK desde agrupacion_miembros.
    """
    vistos = {}  # cif_o_nombre → (cif, nombre, tipo_benef)

    # Fuente 1: registros principales
    for r in registros:
        cif   = r.get("cif") or None
        nombre = r["entidad"]
        # Por defecto, el tipo sale de la convocatoria. Para las seis entidades
        # que se presentaron a la que no les tocaba, manda la revisión.
        tipo   = "asociacion" if r["tipo"] == "epa" else "entidad_local"
        tipo   = TIPO_BENEF_REVISADO.get(cif, tipo)
        clave  = cif if cif else f"__nombre__{nombre}"
        if clave not in vistos:
            vistos[clave] = (cif, nombre, tipo)

    # Fuente 2: municipios miembro de agrupaciones (EELL 2025)
    for r in registros:
        for mun in (r.get("municipios_agrupacion") or []):
            cif_mun    = mun.get("cif") or None
            nombre_mun = mun.get("nombre")
            if not nombre_mun:
                continue
            clave_mun = cif_mun if cif_mun else f"__nombre__{nombre_mun}"
            if clave_mun not in vistos:
                vistos[clave_mun] = (cif_mun, nombre_mun, "entidad_local")

    mapa = {}  # cif_o_nombre → id_benef
    for clave, (cif, nombre, tipo) in vistos.items():
        if cif:
            cursor.execute("SELECT id_benef FROM beneficiarios WHERE cif = %s", (cif,))
            fila = cursor.fetchone()
            if fila:
                mapa[clave] = fila["id_benef"]
            else:
                cursor.execute(
                    "INSERT INTO beneficiarios (cif, nombre, tipo_benef) VALUES (%s, %s, %s)",
                    (cif, nombre, tipo),
                )
                mapa[clave] = cursor.lastrowid
        else:
            # Sin CIF: busca por nombre exacto
            cursor.execute("SELECT id_benef FROM beneficiarios WHERE nombre = %s AND cif IS NULL", (nombre,))
            fila = cursor.fetchone()
            if fila:
                mapa[clave] = fila["id_benef"]
            else:
                cursor.execute(
                    "INSERT INTO beneficiarios (cif, nombre, tipo_benef) VALUES (%s, %s, %s)",
                    (None, nombre, tipo),
                )
                mapa[clave] = cursor.lastrowid

    print(f"  Beneficiarios: {len(mapa)} filas")
    return mapa


# ──────────────────────────────────────────────
# Paso 3: Solicitudes
# ──────────────────────────────────────────────

def cargar_solicitudes(cursor, registros, mapa_convoc, mapa_benef):
    """Inserta solicitudes. Devuelve dict {indice_registro: id_solic}."""
    mapa_solic = {}
    insertadas = 0
    omitidas   = 0

    for i, r in enumerate(registros):
        id_convoc = mapa_convoc[(r["anio"], r["tipo"])]

        cif   = r.get("cif") or None
        clave = cif if cif else f"__nombre__{r['entidad']}"
        id_benef = mapa_benef[clave]

        num_exp    = r.get("num_expediente") or None
        puntuacion = r.get("puntuacion")
        estado     = r["estado"]

        # Comprueba si ya existe (num_expediente + id_convoc)
        if num_exp:
            cursor.execute(
                "SELECT id_solic FROM solicitudes WHERE num_expediente = %s AND id_convoc = %s",
                (num_exp, id_convoc),
            )
            fila = cursor.fetchone()
            if fila:
                mapa_solic[i] = fila["id_solic"]
                omitidas += 1
                continue

        cursor.execute(
            "INSERT INTO solicitudes (id_convoc, id_benef, num_expediente, puntuacion, estado, provincia, ccaa, causa_exclusion) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (id_convoc, id_benef, num_exp, puntuacion, estado,
             r.get("provincia") or None, r.get("ccaa") or None,
             r.get("causa_exclusion") or None),
        )
        mapa_solic[i] = cursor.lastrowid
        insertadas += 1

    print(f"  Solicitudes: {insertadas} insertadas, {omitidas} ya existían")
    return mapa_solic


# ──────────────────────────────────────────────
# Paso 4: Concesiones
# ──────────────────────────────────────────────

def cargar_concesiones(cursor, registros, mapa_solic):
    """Inserta concesiones solo para registros con estado='concedida'.
    Devuelve dict {indice_registro: id_conces} para uso posterior en agrupaciones."""
    mapa_conces = {}
    insertadas  = 0
    omitidas    = 0

    for i, r in enumerate(registros):
        if r["estado"] != "concedida":
            continue

        id_solic = mapa_solic.get(i)
        if id_solic is None:
            continue

        importe = r.get("importe") or 0.00
        linea   = r.get("linea")   or None
        tramo   = r.get("tramo")   or None

        cursor.execute(
            "SELECT id_conces FROM concesiones WHERE id_solic = %s", (id_solic,)
        )
        fila = cursor.fetchone()
        if fila:
            mapa_conces[i] = fila["id_conces"]
            omitidas += 1
            continue

        cursor.execute(
            "INSERT INTO concesiones (id_solic, importe, linea, tramo) VALUES (%s, %s, %s, %s)",
            (id_solic, importe, linea, tramo),
        )
        mapa_conces[i] = cursor.lastrowid
        insertadas += 1

    print(f"  Concesiones: {insertadas} insertadas, {omitidas} ya existían")
    return mapa_conces


# ──────────────────────────────────────────────
# Paso 5: Agrupaciones + Miembros
# ──────────────────────────────────────────────

def cargar_agrupaciones(cursor, registros, mapa_benef, mapa_conces):
    """Inserta agrupaciones y sus municipios miembro para concesiones EELL 2025."""
    agrup_ins  = 0
    agrup_omit = 0
    miem_ins   = 0
    miem_omit  = 0

    for i, r in enumerate(registros):
        if not r.get("es_agrupacion") or r["estado"] != "concedida":
            continue

        id_conces = mapa_conces.get(i)
        if id_conces is None:
            continue

        muns = r.get("municipios_agrupacion") or []

        # Representante: el beneficiario principal del registro
        cif_rep = r.get("cif") or None
        clave_rep = cif_rep if cif_rep else f"__nombre__{r['entidad']}"
        id_represent = mapa_benef[clave_rep]

        # Insertar agrupación (o recuperar si ya existe)
        cursor.execute(
            "SELECT id_agrup FROM agrupaciones WHERE id_conces = %s", (id_conces,)
        )
        fila = cursor.fetchone()
        if fila:
            id_agrup = fila["id_agrup"]
            agrup_omit += 1
        else:
            cursor.execute(
                "INSERT INTO agrupaciones (id_conces, id_represent, num_municipios) "
                "VALUES (%s, %s, %s)",
                (id_conces, id_represent, len(muns)),
            )
            id_agrup = cursor.lastrowid
            agrup_ins += 1

        # Insertar miembros
        for mun in muns:
            cif_mun    = mun.get("cif") or None
            nombre_mun = mun.get("nombre")
            clave_mun  = cif_mun if cif_mun else f"__nombre__{nombre_mun}"
            id_benef_mun = mapa_benef.get(clave_mun)
            if id_benef_mun is None:
                print(f"  AVISO: miembro sin id_benef → {clave_mun}")
                continue

            cursor.execute(
                "SELECT id_agrupM FROM agrupacion_miembros "
                "WHERE id_agrup = %s AND id_benef = %s",
                (id_agrup, id_benef_mun),
            )
            if cursor.fetchone():
                miem_omit += 1
                continue

            cursor.execute(
                "INSERT INTO agrupacion_miembros (id_agrup, id_benef, importe_asignado) "
                "VALUES (%s, %s, %s)",
                (id_agrup, id_benef_mun, mun.get("importe_asignado") or 0.0),
            )
            miem_ins += 1

    print(f"  Agrupaciones:        {agrup_ins} insertadas, {agrup_omit} ya existían")
    print(f"  Agrupacion_miembros: {miem_ins} insertadas, {miem_omit} ya existían")


# ──────────────────────────────────────────────
# Paso 6: Catálogo de causas de exclusión
# ──────────────────────────────────────────────

def cargar_causas_exclusion(cursor):
    """Carga data/final/causas_exclusion.json en la tabla causas_exclusion.

    Idempotente. Las (tipo, anio, codigo) que ya existan NO se reinsertan,
    pero sí se les actualiza la familia: es un campo que se añadió después, y
    sin este UPDATE las filas cargadas antes se quedarían con familia NULL en
    cualquier base que no se haya reconstruido desde cero. Esa es exactamente
    la situación de producción, donde `reset-db` no se puede lanzar.

    La familia va en el JSON como identificador corto (`programa_colonias`) y
    se guarda ya traducida al nombre que se pinta, que está en `_meta.familias`.
    Un identificador que no esté en ese mapa detiene la carga en vez de dejar
    la familia a NULL: una errata silenciosa dejaría esos códigos fuera de la
    gráfica de causas sin que nada lo indique.
    """
    ruta = os.path.join(os.path.dirname(__file__), "../../data/final/causas_exclusion.json")
    ruta = os.path.normpath(ruta)

    with open(ruta, encoding="utf-8") as f:
        catalogo = json.load(f)

    nombres_familia = (catalogo.get("_meta") or {}).get("familias") or {}

    def nombre_familia(info, tipo, anio, codigo):
        clave = info.get("familia")
        if clave is None:
            return None            # EPA todavía no tiene familias: es válido
        if clave not in nombres_familia:
            raise SystemExit(
                f"  ERROR: la causa {tipo} {anio} {codigo} declara la familia "
                f"'{clave}', que no está en _meta.familias de "
                "causas_exclusion.json. Corrige el identificador o añade la "
                "familia al catálogo."
            )
        return nombres_familia[clave]

    insertadas = 0
    omitidas   = 0
    familias   = 0
    for tipo, anios in catalogo.items():
        if tipo.startswith("_"):        # bloque _meta
            continue
        for anio, causas in anios.items():
            for codigo, info in causas.items():
                familia = nombre_familia(info, tipo, anio, codigo)
                cursor.execute(
                    "SELECT id_causa, familia FROM causas_exclusion "
                    "WHERE tipo_convoc = %s AND anio = %s AND codigo = %s",
                    (tipo, int(anio), codigo),
                )
                fila = cursor.fetchone()
                if fila:
                    omitidas += 1
                    # `<=>` compara con NULL sin sorpresas: `familia != NULL`
                    # no es ni verdadero ni falso y no actualizaría nada.
                    # La conexión usa DictCursor: las filas son diccionarios,
                    # no tuplas, y `fila[0]` lanzaría KeyError(0).
                    cursor.execute(
                        "UPDATE causas_exclusion SET familia = %s "
                        "WHERE id_causa = %s AND NOT (familia <=> %s)",
                        (familia, fila["id_causa"], familia),
                    )
                    familias += cursor.rowcount
                    continue
                cursor.execute(
                    "INSERT INTO causas_exclusion "
                    "(tipo_convoc, anio, codigo, motivo, articulo, familia) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (tipo, int(anio), codigo, info["motivo"], info.get("articulo"), familia),
                )
                insertadas += 1

    print(f"  Causas de exclusión: {insertadas} insertadas, {omitidas} ya existían"
          + (f", {familias} con familia actualizada" if familias else ""))


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────

def main():
    ruta = os.path.join(os.path.dirname(__file__), "../../data/final/dataset_unificado.json")
    ruta = os.path.normpath(ruta)

    print(f"Cargando dataset: {ruta}")
    with open(ruta, encoding="utf-8") as f:
        registros = json.load(f)
    print(f"  {len(registros)} registros leídos")

    try:
        conn = conectar()
    except Exception as e:
        print(f"\nERROR al conectar con la base de datos: {e}")
        print("Comprueba que el contenedor Docker está activo y las credenciales son correctas.")
        sys.exit(1)

    try:
        with conn.cursor() as cursor:
            print("\n[1/7] Convocatorias...")
            mapa_convoc = cargar_convocatorias(cursor, registros)

            print("[2/7] Beneficiarios...")
            mapa_benef = cargar_beneficiarios(cursor, registros)

            print("[3/7] Solicitudes...")
            mapa_solic = cargar_solicitudes(cursor, registros, mapa_convoc, mapa_benef)

            print("[4/7] Concesiones...")
            mapa_conces = cargar_concesiones(cursor, registros, mapa_solic)

            print("[5/7] Agrupaciones y miembros...")
            cargar_agrupaciones(cursor, registros, mapa_benef, mapa_conces)

            print("[6/7] Catálogo de causas de exclusión...")
            cargar_causas_exclusion(cursor)

            print("[7/7] Fechas de resolución conocidas...")
            # Este paso existe para las convocatorias que ya estaban en la BD
            # antes de tener resolución: las inserta el cron al descubrirlas en
            # BDNS, con fecha_resolucion a NULL, y el paso [1/7] no las toca
            # porque solo inserta las que faltan. El UPDATE lleva el
            # `IS NULL`, así que no pisa una fecha puesta a mano desde el panel.
            #
            # Aquí había una tercera copia de estas fechas, escrita a mano junto
            # a `_FECHAS` y a la tabla del cron. Se deriva de `_FECHAS` para que
            # añadir un año nuevo no exija acordarse de dos sitios: el síntoma
            # habría sido una convocatoria ya resuelta saliendo en el banner
            # como pendiente.
            resoluciones = [
                (tipo, anio, fecha_resol)
                for (anio, tipo), (_, fecha_resol) in sorted(_FECHAS.items())
                if fecha_resol
            ]
            print(f"  {len(resoluciones)} convocatorias con fecha de resolución conocida")

            # Mismo motivo que las fechas, y el mismo despiste: el paso [1/7]
            # solo INSERTA, así que una convocatoria que ya estaba en la BD
            # —las que descubre el cron— se queda con el periodo que supiera el
            # cron cuando la creó. La de EELL 2026 entró sin año financiado
            # porque entonces no se sabía; al salir su resolución definitiva se
            # supo (2027) y en la BD seguía saliendo «—».
            #
            # Se sincroniza siempre, no solo cuando está a NULL: el caso que
            # interesa es justo ese, que el dato cambie al conocerse. El periodo
            # no se edita desde el panel, así que aquí no se pisa nada escrito
            # a mano.
            periodos = 0
            for (anio, tipo), (meses, p_anio, p_matiz) in sorted(_PERIODO_SUBVENCIONABLE.items()):
                cursor.execute(
                    "UPDATE convocatorias SET periodo_meses=%s, periodo_anio=%s, periodo_matiz=%s "
                    "WHERE tipo_convoc=%s AND anio_convocatoria=%s AND NOT ("
                    "  periodo_meses <=> %s AND periodo_anio <=> %s AND periodo_matiz <=> %s)",
                    (meses, p_anio, p_matiz, tipo, anio, meses, p_anio, p_matiz),
                )
                periodos += cursor.rowcount
            print(f"  {periodos} convocatoria(s) con el periodo subvencionable actualizado")

            for tipo, anio, fecha in resoluciones:
                cursor.execute(
                    "UPDATE convocatorias SET fecha_resolucion=%s "
                    "WHERE tipo_convoc=%s AND anio_convocatoria=%s AND fecha_resolucion IS NULL",
                    (fecha, tipo, anio),
                )

        conn.commit()
        print("\nCarga completada correctamente.")

    except Exception as e:
        conn.rollback()
        print(f"\nERROR durante la carga: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
