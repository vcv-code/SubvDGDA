"""
unificar_datasets.py
====================
Carga todos los JSON procesados de EPAs y EELL,
normaliza campos, añade 'tipo', elimina duplicados
y genera data/final/dataset_unificado.json.

Esquema final de cada registro:
{
    "anio":          int,
    "tipo":          "epa" | "eell",
    "num_expediente": str,
    "entidad":       str | None,
    "cif":           str | None,
    "puntuacion":    float | None,
    "importe":       float,        # 0.0 si no consta
    "estado":          str,          # concedida | no_beneficiaria | excluida | desistida
    "tramo":           int | None,  # 1, 2 o 3 en EELL 2025 y 2026; None en el resto.
                                    # En 2026 lo traen también las no beneficiarias,
                                    # porque el corte de puntos fue distinto por tramo.
    "causa_exclusion": str | None,  # código(s) de causa, solo en excluidas EELL; None en el resto
    "provincia":       str | None,  # derivada del CIF para EELL; None para EPA
    "ccaa":            str | None,  # derivada del CIF para EELL; None para EPA
    "periodo_meses":   int,         # duración del periodo subvencionable
                                    # EPA: 6 (2023/2024) o 12 (resto).
                                    # EELL: 6 en 2023 y 12 en el resto — NO
                                    # siempre 12, como decía aquí antes.
    "es_agrupacion":   bool,        # True en EELL 2025 y 2026 concedidas como agrupación; False en el resto
    "municipios_agrupacion": list | None,
                             # Solo cuando es_agrupacion=True.
                             # Lista de {cif, nombre, importe_asignado} con todos los
                             # municipios miembro, incluido el representante.
                             # None en el resto de registros.
}

Notas sobre el periodo subvencionable:
  EPA  2021, 2022, 2025 → anual (12 meses)
  EPA  2023, 2024       → semestral (6 meses)
  EELL 2023             → semestral (6 meses): oct 2023 a mar 2024
  EELL 2024, 2025, 2026 → anual (12 meses)
  Tenerlo en cuenta al comparar importes entre años.

  Ojo además con el AÑO que financia cada convocatoria, que no es el suyo: las
  EPA de 2021-2024 y todas las EELL pagan gastos del año siguiente. El detalle,
  con la cita del BOE de cada una, está en `_PERIODO_SUBVENCIONABLE`
  (scripts/data_processing/cargar_dataset.py).

Notas sobre EELL 2023/2024 (PDF):
  El parser PDF devuelve todos los registros con estado='concedida'.
  Los que tienen importe=0 se reclasifican como 'no_beneficiaria'
  (superaron el baremo pero no recibieron fondos al quedar fuera del cupo).
  Los realmente excluidos (ANEXO III) no se capturan de forma fiable
  desde el PDF — para tenerlos habría que re-parsear o añadirlos manualmente.
"""

import json
import os
import re
from collections import Counter


# Algunos parsers (PDF y XML) generan secuencias "uXXXX" sin barra invertida
# para caracteres acentuados (p.ej. "PUu00C7OL" → "PUÇOL", "u00D3" → "Ó").
# Solo aplicamos el arreglo en el rango Latin-1 Suplemento (U+00A0–U+00FF)
# para evitar tocar texto legitimo que contenga la letra "u" seguida de hex.
_UNICODE_ESCAPE_RX = re.compile(r'u([0-9A-Fa-f]{4})')


def _arreglar_escapes_unicode(texto):
    def repl(m):
        code = int(m.group(1), 16)
        if 0x00A0 <= code <= 0x00FF:
            return chr(code)
        return m.group(0)
    return _UNICODE_ESCAPE_RX.sub(repl, texto)


# =========================
# MAPEO PROVINCIA → CCAA
# Basado en códigos INE de provincia (2 dígitos).
# Se extrae de las posiciones 1-2 del CIF de entidades locales
# (formato: letra_tipo + 2_dígitos_provincia + resto).
# =========================

# Entidades con CIF de código de provincia no estándar (mancomunidades supra-municipales,
# consells comarcals, ciudades autónomas). Se identifican por CIF completo.
# Mancomunidades que cruzan varias provincias llevan provincia=None y solo ccaa.
#
# POR QUÉ ESTA TABLA NO BASTA PARA PROTEGERNOS SOLA. Los prefijos raros de las
# entidades supramunicipales (53, 56, 64, 67, 75, 79, 85…) NO son códigos de
# provincia, así que una entidad que falte aquí se queda sin provincia y se ve
# al momento. Pero 51 y 52 SÍ son códigos de provincia —Ceuta y Melilla—, así
# que una entidad supramunicipal con ese prefijo no se queda en blanco: se va
# a Ceuta o a Melilla con toda naturalidad y no salta nada. Es justo lo que
# pasó con la Cuadrilla de la Llanada Alavesa, y lo detectó una lectora, no
# nosotras. Si aparece una entidad nueva con prefijo 51 o 52, comprobar que de
# verdad es de Ceuta o de Melilla antes de darla por buena.
_CIF_OVERRIDE = {
    "P5606301I": (None,       "Extremadura"),               # Mancomunidad Cijara (Cáceres/Badajoz)
    "P5612701B": ("Badajoz",  "Extremadura"),               # Mancomunidad Siberia
    "P5390001E": ("Alicante", "Comunidad Valenciana"),      # Mancomunidad L'Alacantí
    "P6400601H": ("Córdoba",  "Andalucía"),                 # Mancomunidad Los Pedroches
    "P6700008C": ("Girona",   "Cataluña"),                  # Consell Comarcal Alt Empordà
    "P6700010I": ("Girona",   "Cataluña"),                  # Consell Comarcal Pla de l'Estany
    "S7900010E": ("Melilla",  "Ciudad Autónoma de Melilla"),# Ciudad Autónoma de Melilla
    "G79458618": ("Madrid",   "Comunidad de Madrid"),       # Mancomunidad El Molar/S.Agustín/Guadalix
    # Cuadrilla de la Llanada Alavesa / Arabako Lautadako Kuadrilla. Prefijo 51,
    # que es el de Ceuta, y por eso aparecía en Ceuta. Es alavesa: la BDNS
    # registra tres concesiones a este NIF con ese nombre.
    "P5100003B": ("Álava",      "País Vasco"),
    # La Ciudad de Ceuta sí es de Ceuta, pero su NIF empieza por 61 y se quedaba
    # sin provincia NI comunidad, mientras que su gemela de Melilla (S7900010E)
    # sí estaba resuelta aquí. Era una asimetría, no una decisión.
    "S6100007A": ("Ceuta",      "Ciudad Autónoma de Ceuta"),
    # Los dos consells comarcals de Lleida llevan prefijo 75, que no es código
    # de provincia: se quedaban sin provincia ni comunidad.
    "P7500003D": ("Lleida",     "Cataluña"),                # Consell Comarcal de l'Urgell
    "P7500012E": ("Lleida",     "Cataluña"),                # Consell Comarcal del Pla d'Urgell
    # Prefijo 85, tampoco es código de provincia. Fuerteventura es Las Palmas.
    "P8503001C": ("Las Palmas", "Canarias"),                # Mancomunidad Centro Sur de Fuerteventura
    # GÁTOVA: el único caso de la tabla que NO es una entidad supramunicipal,
    # sino un municipio corriente cuyo CIF se quedó anticuado. Gátova era de
    # Castellón y pasó a Valencia por la Ley Orgánica 15/1995, de 27 de
    # diciembre (BOE núm. 310, de 28-12-1995), cuyo artículo único dice que el
    # municipio «queda agregado a la provincia de Valencia». El NIF nunca se
    # reexpidió y sigue empezando por 12, así que la provincia derivada salía
    # mal. Lo avisó una lectora. La comunidad ya era correcta por casualidad:
    # Castellón y Valencia están las dos en la Comunidad Valenciana.
    "P1206600G": ("Valencia",   "Comunidad Valenciana"),    # Gátova (Valencia desde 1995)
}

_PROVINCIA_CCAA = {
    "01": ("Álava",                    "País Vasco"),
    "02": ("Albacete",                 "Castilla-La Mancha"),
    "03": ("Alicante",                 "Comunidad Valenciana"),
    "04": ("Almería",                  "Andalucía"),
    "05": ("Ávila",                    "Castilla y León"),
    "06": ("Badajoz",                  "Extremadura"),
    "07": ("Illes Balears",            "Illes Balears"),
    "08": ("Barcelona",                "Cataluña"),
    "09": ("Burgos",                   "Castilla y León"),
    "10": ("Cáceres",                  "Extremadura"),
    "11": ("Cádiz",                    "Andalucía"),
    "12": ("Castellón",                "Comunidad Valenciana"),
    "13": ("Ciudad Real",              "Castilla-La Mancha"),
    "14": ("Córdoba",                  "Andalucía"),
    "15": ("A Coruña",                 "Galicia"),
    "16": ("Cuenca",                   "Castilla-La Mancha"),
    "17": ("Girona",                   "Cataluña"),
    "18": ("Granada",                  "Andalucía"),
    "19": ("Guadalajara",              "Castilla-La Mancha"),
    "20": ("Gipuzkoa",                 "País Vasco"),
    "21": ("Huelva",                   "Andalucía"),
    "22": ("Huesca",                   "Aragón"),
    "23": ("Jaén",                     "Andalucía"),
    "24": ("León",                     "Castilla y León"),
    "25": ("Lleida",                   "Cataluña"),
    "26": ("La Rioja",                 "La Rioja"),
    "27": ("Lugo",                     "Galicia"),
    "28": ("Madrid",                   "Comunidad de Madrid"),
    "29": ("Málaga",                   "Andalucía"),
    "30": ("Murcia",                   "Región de Murcia"),
    "31": ("Navarra",                  "Comunidad Foral de Navarra"),
    "32": ("Ourense",                  "Galicia"),
    "33": ("Asturias",                 "Principado de Asturias"),
    "34": ("Palencia",                 "Castilla y León"),
    "35": ("Las Palmas",               "Canarias"),
    "36": ("Pontevedra",               "Galicia"),
    "37": ("Salamanca",                "Castilla y León"),
    "38": ("Santa Cruz de Tenerife",   "Canarias"),
    "39": ("Cantabria",                "Cantabria"),
    "40": ("Segovia",                  "Castilla y León"),
    "41": ("Sevilla",                  "Andalucía"),
    "42": ("Soria",                    "Castilla y León"),
    "43": ("Tarragona",                "Cataluña"),
    "44": ("Teruel",                   "Aragón"),
    "45": ("Toledo",                   "Castilla-La Mancha"),
    "46": ("Valencia",                 "Comunidad Valenciana"),
    "47": ("Valladolid",               "Castilla y León"),
    "48": ("Bizkaia",                  "País Vasco"),
    "49": ("Zamora",                   "Castilla y León"),
    "50": ("Zaragoza",                 "Aragón"),
    "51": ("Ceuta",                    "Ciudad Autónoma de Ceuta"),
    "52": ("Melilla",                  "Ciudad Autónoma de Melilla"),
}


def provincia_ccaa_de_cif(cif):
    """
    Extrae provincia y CCAA del CIF de una entidad local.
    El CIF de entidades locales tiene el formato:
      letra_tipo (1 car) + código_provincia (2 dígitos) + resto
    Primero comprueba el diccionario de overrides manuales (mancomunidades
    supra-municipales, consells comarcals, ciudades autónomas).
    Devuelve (provincia, ccaa) o (None, None) si no se puede derivar.
    """
    if not cif or len(cif) < 3:
        return None, None
    override = _CIF_OVERRIDE.get(cif)
    if override:
        return override[0], override[1]
    codigo = cif[1:3]
    entrada = _PROVINCIA_CCAA.get(codigo)
    if entrada:
        return entrada[0], entrada[1]
    return None, None


# =========================
# LIMPIEZA DE CAMPOS
# =========================

def limpiar_cif(valor):
    if valor is None:
        return None
    v = str(valor).strip()
    if v == "" or v.lower() == "none" or v in ["–", "-"]:
        return None
    return v


def limpiar_importe(valor):
    if valor is None or valor == "":
        return 0.0
    try:
        return float(valor)
    except:
        return 0.0


def limpiar_estado(valor):
    if valor is None:
        return None
    v = str(valor).strip().lower()
    if v == "" or v == "none":
        return None
    return v


def limpiar_puntuacion(valor):
    if valor is None:
        return None
    try:
        return float(valor)
    except:
        return None


def limpiar_entidad(valor):
    if valor is None:
        return None
    # rstrip('.') quita el punto final tipográfico que el BOE añade a casi todos los
    # nombres en sus tablas. No hay nombres con puntos solo en medio (verificado en
    # el dataset de junio 2026: 2478/3103 con punto final, 0 con punto solo intermedio).
    v = str(valor).strip().rstrip('.').strip()
    if v == "" or v.lower() == "none":
        return None
    return _arreglar_escapes_unicode(v)


# =========================
# CORRECCIONES DE ORIGEN
# =========================
# Erratas del BOE verificadas una a una contra fuentes oficiales. Se corrigen
# aquí, en el único punto por el que pasan todos los registros, y NO en la base
# de datos, para que sobrevivan a un `reset-db` y a cualquier recarga.
#
# El criterio es el mismo que en `resolver_anio_epa`: solo se toca lo que está
# PROBADO. Un CIF sin autoridad para corregirlo sería inventar, y la web se
# apoya en reproducir fielmente lo publicado.

# CIF erróneo -> CIF bueno. Sin esta tabla la entidad aparece partida en dos
# fichas y su histórico se ve incompleto.
CIF_CORREGIDO = {
    # Transposición de dos dígitos en el BOE de 2024 (…37041 -> …34071). El CIF
    # bueno es el de 2022, 2023 y 2025 —tres años frente a uno— y lo confirma la
    # concesión de 2022 publicada en la BDNS (convocatoria 645245).
    "G16734071": "G16737041",
    # Rectificación oficial: BOE-A-2023-13752, «Corrección de errores de la
    # Resolución de 12 de diciembre de 2022 [...] Convocatoria 2022», que dice
    # literalmente que donde pone G72307358 debe poner G72296254.
    "G72307358": "G72296254",
    # El BOE de 2024 la publica como B54999156 y el de 2025 como G54999156. La
    # entidad está inscrita en el Registro de Asociaciones de Alicante (consulta
    # pública del Ministerio del Interior), y una asociación no puede llevar un
    # NIF con «B», que es de sociedad limitada. La letra buena es la G.
    "B54999156": "G54999156",
    # ATENCIÓN: el único de la tabla NO verificado contra una fuente externa.
    # G56705338 (2024) frente a G56725328 (2025): ambos validan, difieren en dos
    # posiciones y ninguno aparece en la web asociado a entidad alguna. Se adopta
    # el de 2025 por ser la publicación más reciente de la misma autoridad.
    # Decisión consciente, revisable si aparece una fuente mejor.
    "G56705338": "G56725328",
    # Una «s» minúscula de más al final, en la relación definitiva de EPA 2024
    # (página 13: «2024B243 G67946921s SÍ COLONIAS»). Es el único valor de todo
    # el dataset que ni siquiera tiene FORMA de CIF, y por eso partía a la
    # asociación de Daimiel en dos fichas: 2022 y 2023 con el CIF bueno, 2024
    # con este. Lo zanjan tres cosas a la vez: G67946921 pasa el dígito de
    # control y «G67946921s» no puede pasarlo (sobra un carácter); son dos años
    # frente a uno; y `concesiones/busqueda?nifCif=G67946921` devuelve la
    # concesión de 2022 a nombre de esta misma asociación, mientras que la
    # forma con «s» devuelve cero.
    "G67946921s": "G67946921",
    # Llíria publicado dos veces con el MISMO dígito de control escrito de dos
    # maneras: «P4614900A» en EELL 2023 y «P46149001» en EELL 2026. El control
    # de P4614900 es 1, y la norma admite escribirlo como cifra («1») o como
    # letra («A», que es la posición 1 de «JABCDEFGHI»). Por eso los dos pasan
    # la comprobación de forma Y la del dígito de control: ninguna de las dos
    # defensas del pipeline podía cazarlo, y el ayuntamiento quedaba partido en
    # dos fichas de beneficiario, inflando en uno el recuento de entidades.
    #
    # Se adopta la forma con letra porque es la que usa la BDNS: `concesiones/
    # busqueda?nifCif=P4614900A` devuelve 195 concesiones a nombre del
    # Ayuntamiento de Llíria y `nifCif=P46149001` devuelve CERO. No es cuestión
    # de cuál valida —validan los dos—, sino de cuál es el que existe.
    "P46149001": "P4614900A",
}

# (tipo, año, expediente) -> CIF bueno. Para filas en las que la resolución
# escribe el CIF de OTRA entidad. Va por expediente y no por CIF porque el CIF
# equivocado es, a la vez, el CIF correcto de otra fila del mismo documento:
# cambiarlo en todas partes se llevaría por delante a su dueño legítimo.
#
# LOS DOS CASOS DE EELL 2023, Y CÓMO SE SUPO. La resolución definitiva repite
# dos CIF, y son los dos únicos que se repiten en sus 593 registros:
#
#   EXP2023/008788  AYUNTAMIENTO DE CASAVIEJA    P4608700C  (CIF de Carlet)
#   EXP2023/008471  AYUNTAMIENTO DE CARLET       P4608700C
#   EXP2023/008510  AYUNTAMIENTO DE CASTILFORTE  P1303100J  (CIF de Carrión)
#   EXP2023/008756  AYUNTAMIENTO DE CARRION CAL. P1303100J
#
# En agosto de 2026 se dio por hecho que lo que estaba mal era el NOMBRE, y se
# renombró Casavieja como Carlet y Castilforte como Carrión. Era al revés, y se
# descubrió en diciembre porque una lectora avisó de que Carlet salía dos veces
# en Valencia. Lo que está mal es el CIF:
#
#   · La relación PROVISIONAL del mismo año lista los cuatro como entidades
#     separadas y en orden alfabético, cada una con su expediente: Casavieja
#     está entre CASATEJADA y CASTELLAR, donde le toca. Son dos documentos
#     independientes escribiendo el mismo nombre.
#   · Casavieja (Ávila) se presenta de verdad a estas convocatorias: sale en
#     2025 y 2026 con su CIF propio, P0505400B. Castilforte (Guadalajara) sale
#     en 2024 con el suyo, P1909200F.
#   · Que el fallo aparezca dos veces y con la misma forma —un municipio «CAS»
#     llevando el CIF de un municipio «CAR» vecino en la lista alfabética—
#     apunta a un error de mecanografía al pasar la lista, no a dos municipios
#     publicados con el nombre de otro.
#
# Ninguna de las cuatro filas recibió dinero: las cuatro son no_beneficiaria
# con importe 0, así que esto no mueve ni un euro. Mueve dos solicitudes de
# provincia: Valencia y Ciudad Real pierden una de 2023, Ávila y Guadalajara
# ganan una.
# EL MISMO FALLO EN EPA 2022. La resolución de 2022 repite cuatro CIF; dos son
# la misma entidad escrita de dos maneras y dos son entidades distintas:
#
#   SUBV2022666  ASSOCIACIO L'ALDEA PROJECTE CAT.          G01708437
#   SUBV2022656  FEDERACION ... DEFENSA ANIMAL DE LAS PALMAS  G01708437
#
# Aquí lo zanjan nuestros propios datos, sin necesidad de fuente externa:
# L'Aldea sale con G01708437 en 2022, 2023, 2024 y 2026 —cuatro años—, y la
# Federación de Las Palmas sale con G76317825 en 2023 y en 2024. La BDNS lo
# confirma además por el otro lado: `concesiones/busqueda?nifCif=G01708437`
# devuelve dos concesiones, las dos a nombre de L'Aldea.
CIF_DE_OTRO = {
    ("eell", 2023, "EXP2023/008788"): "P0505400B",   # Casavieja, Ávila
    ("eell", 2023, "EXP2023/008510"): "P1909200F",   # Castilforte, Guadalajara
    ("epa",  2022, "SUBV2022656"):    "G76317825",   # FAUDA, Las Palmas
}

# QUEDA UN CUARTO CASO SIN RESOLVER, Y NO SE TOCA. En EPA 2022, el CIF
# G88249727 lo llevan dos asociaciones distintas:
#
#   SUBV2022020  ASOCIACION DE GATOS POBLADORES.  G88249727
#   SUBV2022071  ASOC HUELLAS MALAGUEÑAS.         G88249727
#
# Ninguna de las dos vuelve a aparecer en ningún otro año, así que nuestros
# datos no pueden desempatar, y la BDNS no tiene concesiones de ninguna. Dos
# directorios mercantiles (Iberinform y Cinco Días) dan a Huellas Malagueñas,
# domiciliada en Nerja, el CIF G93487171 —que además es de la serie de Málaga,
# mientras que G88249727 es de la de Madrid—, pero un directorio comercial no
# es el registro oficial. Corregirlo con eso sería ir por delante de la prueba.
#
# Consecuencia de dejarlo: las dos asociaciones se cuentan como una sola ficha
# en 2022. Es el mismo defecto que el de Carlet, reconocido y sin arreglar.

# CIF -> nombre bueno. Dos casos distintos:
#   - Municipios cuyo NOMBRE está mal en el BOE (el CIF sí es correcto, y por
#     eso la provincia y las estadísticas ya salían bien). Verificados contra
#     las webs municipales y contra el diccionario de municipios del INE.
#   - Entidades unificadas arriba, que traían dos grafías: se fija la mayoritaria
#     para que la ficha no cambie de nombre según el año.
#   - Nombres que el propio origen publica con la codificación rota: el
#     apóstrofo o una letra acentuada salen como «¿». No es un fallo de
#     lectura nuestro —el XML del BOE trae ese carácter—, pero tampoco es el
#     nombre de la entidad. Se corrige solo cuando otra publicación de la
#     MISMA autoridad escribe el nombre bien, que es la fuente.
NOMBRE_CORREGIDO = {
    # Carlet ya no hace falta: su única fila de 2023 (EXP2023/008471) se llama
    # «AYUNTAMIENTO DE CARLET» en el propio documento. La fila que decía
    # «Casavieja» no era suya — ver CIF_DE_OTRO.
    #
    # Carrión sí se queda, pero por otro motivo: el origen lo escribe de cuatro
    # maneras distintas según el año («CARRION CALATRAVA», «AYUNTAMIENTO
    # CARRION CALATRAVA», «AYUNTAMIENTO DE CARRION DE CALATRAVA»), y sin esto
    # la ficha se quedaría con la grafía del primer año que entre. El nombre
    # bueno es el del INE.
    "P1303100J": "AYUNTAMIENTO DE CARRIÓN DE CALATRAVA",
    "G16737041": "ASSOCIACIÓ GAT I CUA",                   # grafía valenciana correcta
    "G72296254": 'ASOCIACIÓN "GATOS DE EL PUERTO"',        # 3 años frente a 1
    # 2024 publica «PROTECTORA D¿ANIMALS LYDIA ARGILÉS» y 2025, la misma
    # Dirección General, «D'ANIMALS». El «¿» está en el origen: la resolución
    # de 2026 lo repite. Es el apóstrofo catalán del nombre de la entidad.
    "G25477191": "PROTECTORA D'ANIMALS LYDIA ARGILÉS",
    # 2024 cierra el paréntesis con «...EN ALICANTE¿ DE ALICANTE)», con el «¿»
    # y con «DE ALICANTE» repetido. La resolución de 2026 publica el nombre
    # limpio, y es la más reciente de la misma autoridad.
    "G54952270": ("ASOCIACIÓN ABAIFA (ASOCIACION BENEFICA PARA LA ADOPCION E "
                  "INSERCION DE LOS FELINOS EN ALICANTE)"),
    # EELL 2023 lo publica cortado en seco como «AYUNTAMIENTO DE LOS» —el
    # artículo sin el nombre—. Lo avisó una lectora. Es Los Montesinos, y lo
    # dice el propio origen: 2024, 2025 y 2026 publican «AYUNTAMIENTO DE LOS
    # MONTESINOS» con ese mismo CIF. Tres años frente a uno, sin salir de casa.
    # Lo confirma además `concesiones/busqueda?nifCif=P0314100I`, que devuelve
    # cinco concesiones de la Generalitat Valenciana con el nombre completo, y
    # el INE, donde es «Montesinos, Los» (03903) —el único municipio de
    # Alicante cuyo nombre encaja con un corte en «DE LOS»—.
    #
    # Se veía en la web porque el cargador es aditivo: 2023 es el primer año de
    # esta entidad, así que la ficha se quedó con el nombre cortado aunque los
    # tres años siguientes lo trajeran bien.
    "P0314100I": "AYUNTAMIENTO DE LOS MONTESINOS",
    # EPA 2021 publicó el nombre con una ANOTACIÓN INTERNA del Ministerio
    # pegada dentro: «... DE MURO D'ALCOI (TIENE UNA CARPETA DENTRO, VINO 2
    # VECES)». No es parte del nombre de nadie: es una nota de trabajo que se
    # coló en el documento publicado. Como el cargador es aditivo y 2021 es el
    # primer año de esta entidad, la ficha se quedaba con esa coletilla y así
    # se estaba sirviendo en producción. La misma Dirección General publica
    # este nombre, letra por letra, en 2023, 2024 y 2025 —tres años frente a
    # uno—. 2022 lo publica igual pero sin acentos ni apóstrofos, así que no
    # se toma de ahí: la grafía buena es la de los tres años que la respetan.
    "G54922125": ("POTES I ARRELS, ASSOCIACIÓ PROTECTORA D'ANIMALS I MEDI "
                  "AMBIENT DE MURO D'ALCOI"),

    # ── El apóstrofo comido (22 nombres, 23-12-2026) ────────────────────────
    #
    # El origen publica una veintena de nombres catalanes y valencianos con el
    # apóstrofo fuera y las letras pegadas: «AJUNTAMENT DANGLÉS» por d'Anglès,
    # «LA VALL DUIXO» por la Vall d'Uixó, «MORA DEBRE» por Móra d'Ebre. No es
    # un fallo de lectura nuestro: está así en el PDF, comprobado abriéndolos.
    #
    # Lo que lo hace corregible sin inventar nada es que la MISMA autoridad lo
    # publica bien en otro año, que es exactamente la regla de este diccionario:
    #   · En EELL, las resoluciones de 2023, 2024 y 2025 lo pegan y la de 2026
    #     ya lo separa.
    #   · En EPA el año malo es 2022 —el mismo que ya estaba anotado arriba por
    #     publicar «sin acentos ni apóstrofos» en Potes i Arrels—, y 2023, 2024,
    #     2025 y 2026 lo escriben bien. Ahí son tres o cuatro años frente a uno.
    #
    # Se copia la grafía de la fuente TAL CUAL, sin mejorarla: por eso quedan
    # «D'ARTA» y no «d'Artà», «D'AGER» y no «d'Àger», «MORA D'EBRE» y no «Móra
    # d'Ebre», y «VALL D'UIXO» sin tilde. Poner los acentos sería corregir por
    # nuestra cuenta un nombre que la fuente no acentúa, y eso ya no es copiar.
    #
    # Importa porque el cargador es aditivo y toma el nombre del PRIMER año que
    # ve de cada CIF: 22 de estos 37 casos estaban sirviéndose en la web con la
    # forma rota, y los otros 9 con la buena, según qué año entró antes. Es
    # azar, no criterio.
    #
    # NO están aquí seis casos que parecen lo mismo y no lo son: Esporles,
    # Inca, Artesa de Lleida, Atzeneta, Ontinyent y la Lliga de Barcelona. Ahí
    # la diferencia entre años no es un apóstrofo perdido sino la lengua en que
    # se publica («AYUNTAMIENTO DE INCA» / «AJUNTAMENT D'INCA»), y elegir lengua
    # no es corregir una errata.
    #
    # Entidades locales — forma buena de EELL 2026:
    "P0700400E": "AJUNTAMENT D'ALGAIDA",
    "P0700600J": "AJUNTAMENT D'ARTA",
    "P0810600G": "AJUNTAMENT DE LLIÇA D'AMUNT",
    "P1212600I": "AYUNTAMIENTO DE LA VALL D'UIXO",
    "P1700800D": "AJUNTAMENT D'ANGLÉS",
    "P1706800H": "AJUNTAMENT DE L'ESCALA",
    "P1708900D": "AJUNTAMENT D'HOSTALRIC",
    "P2500200G": "AJUNTAMENT D'AGER",
    "P2504100E": "AJUNTAMENT D'ARTESA DE SEGRE",
    "P2506900F": "AJUNTAMENT D'ES BÒRDES",
    "P4309400B": "AYUNTAMIENTO DE MORA D'EBRE",
    "P4318600F": "AJUNTAMENT DE L'AMPOLLA",
    "P4611800F": "AYUNTAMIENTO DE L'ELIANA",
    "P4615300C": "AJUNTAMENT DE LLOCNOU D'EN FENOLLET",
    "P4618500E": "AYUNTAMIENTO DE L'OLLERIA",
    # Vilobí ya venía bien en 2025 y 2026; la rota es la de 2024, que es la que
    # entró primero y por tanto la que se veía.
    "P1724800F": "AJUNTAMENT DE VILOBÍ D'ONYAR",
    # El Pla de l'Estany es el único que la fuente escribe con el apóstrofo
    # TIPOGRÁFICO (’, U+2019) en vez del normal ('). Se normaliza al normal, y
    # no es un capricho: la búsqueda del buscador es literal sobre ese carácter
    # —`ilike` sin normalizar—, así que un nombre guardado con ’ no lo encuentra
    # quien lo teclee con el apóstrofo de su teclado. Comprobado: «WHITINA'S»
    # devuelve 0 resultados y «WHITINA’S», 5.
    "P6700010I": "CONSELL COMARCAL DEL PLA DE L'ESTANY",
    #
    # Protectoras — el año malo es EPA 2022:
    "G02639227": "ASSOCIACIÓ ANIMALISTA D'ALÒS DE BALAGUER",
    "G05447842": "CAT'S CLUB BENIDORM",
    "G55647994": ("ASSOCIACIO CONTRA L'ABANDONAMENT I MALTRACTAMENT ANIMAL "
                  "(ACOLAMA)"),
    "G55772057": "ASSOCIACIO PETJADES DE L'EBRE",
    "G63685853": "ASSOCIACIÓ PROTECTORA D'ANIMALS DE GRANOLLERS",
    #
    # ── Segunda tanda (19 nombres, 23-12-2026) ───────────────────────────────
    #
    # Salió de un aviso de una lectora: en Badajoz figuraba «DORTE DE PELEAS»
    # y el municipio es «Corte de Peleas». Tirando de ese hilo se cruzaron los
    # 2.067 nombres de entidad local contra la relación de municipios del INE
    # (`data/raw/ine/diccionario_municipios.xlsx`, 8.132 municipios), que hasta
    # ahora solo se usaba para comprobar provincias.
    #
    # POR QUÉ ESTO NO SE VIO EN LA PRIMERA TANDA, que es lo que importa para no
    # repetirlo: aquel método comparaba las grafías de un mismo CIF ENTRE AÑOS
    # de nuestros propios datos, y por construcción no puede detectar un nombre
    # que está mal en TODOS los años. Trece de los de abajo no aparecen bien
    # en ninguna de nuestras fuentes, así que eran invisibles. Hace falta una
    # autoridad externa, y hay dos: el INE da el municipio y la provincia, y la
    # BDNS da el nombre con el que la propia Administración registra ese NIF.
    # Cada una de las 19 entradas está confirmada por las dos.
    #
    # La forma que se escribe aquí es LITERALMENTE la que devuelve la BDNS, así
    # que se sigue sin inventar nada y se mantiene el criterio de la tanda
    # anterior: no se añaden acentos que la fuente no pone («D'ODENA» y no
    # «d'Òdena», «ALMODOVAR» y no «Almodóvar»).
    #
    # NO están aquí unos treinta nombres que tampoco casan con el INE y que no
    # son erratas: el nombre castellanizado o en la otra lengua oficial
    # (Bunyol/Buñol, Puigverd de Lérida/de Lleida, Massanet/Maçanet, San
    # Acisclo/Sant Iscle), grafías antiguas legítimas (Estellenchs, Benisanet,
    # Pedret y Marzà) y nombres abreviados (Vejer, Olías, Malgrat, Añón, VVA de
    # los Infantes). Mismo criterio que dejó fuera a Ontinyent y Esporles.
    #
    # Erratas de letra de la fuente. El BOE las publica así; el municipio no
    # existe con esa grafía y las dos autoridades dan la buena:
    "P0604000J": "AYUNTAMIENTO DE CORTE DE PELEAS",
    "P2206100F": "AYUNTAMIENTO DE BARBASTRO",
    "P1400500C": "AYUNTAMIENTO DE ALMODOVAR DEL RIO",
    "P4101600G": "AYUNTAMIENTO DE BOLLULLOS DE LA MITACION",
    # Este sale TRUNCADO en el BOE de 2023: el nombre es literalmente
    # «AYUNTAMIENTO DE», sin municipio, seguido del NIF. Es además el único de
    # los 19 que ha cobrado (19.153,00 € en EELL 2023), así que era el nombre
    # roto más visible de toda la base.
    "P3801000E": "AYUNTAMIENTO DE BUENAVISTA DEL NORTE",
    # El ÚNICO de los 19 que no es culpa de la fuente, y conviene que conste:
    # el PDF de EELL 2025 escribe «AYUNTAMIENTO DE MAZARAMBROZ» bien en la
    # tabla de miembros con NIF, y mal en el paréntesis que describe la
    # agrupación («agrup. Pulgar, Mazambroz» — donde el BOE además escribe
    # «AYUTAMIENTOS»). Al hacer el volcado de apoyo se copió el del paréntesis.
    # Aparece SOLO como miembro de la agrupación de Sonseca, sin solicitud
    # propia, que es la razón de que el diccionario se aplique también a
    # `municipios_agrupacion` (ver `corregir_miembros_agrupacion`).
    "P4509700C": "AYUNTAMIENTO DE MAZARAMBROZ",
    #
    # DOS que sí tienen forma buena en la fuente, y por eso NO se les repara el
    # apóstrofo: se usa directamente la grafía que publica EELL 2026. Es el
    # criterio de la primera tanda —«la forma buena la da la misma autoridad en
    # otro año»— y manda sobre la BDNS, que aquí daría la forma catalana.
    # De paso el nombre resultante es más encontrable: quien busque «Ibiza» no
    # daba con «AJUNTAMENT D'EIVISSA», y ese es el nombre por el que la mayoría
    # lo buscará. Encaja además con la forma mayoritaria de estos datos: 1.682
    # entidades llevan «AYUNTAMIENTO» frente a 264 «AJUNTAMENT», y lo habitual
    # es la palabra institucional en castellano y el topónimo en su lengua
    # («AYUNTAMIENTO DE AIGUAFREDA», «DE ALFARRÀS», «DE ARGENÇOLA»).
    "P0702600H": "AYUNTAMIENTO DE IBIZA (EIVISSA)",   # 2024: «AJUNTAMENT DEIVISSA»
    "P1700700F": "AYUNTAMIENTO DE AMER",              # 2025: «AJUNTAMENT DAMER»
    #
    # Apóstrofos comidos que la primera tanda no podía ver, porque estos nombres
    # están rotos en TODOS los años en que aparecen. Aquí no hay forma buena de
    # la fuente con la que contrastar, así que se repara el defecto mínimo —se
    # devuelve el apóstrofo— sobre la grafía que ya hay, y la referencia es la
    # BDNS. Cambiarles además la lengua sí sería una decisión editorial:
    "P0700100A": "AJUNTAMENT D'ALARO",
    "P0814200B": "AJUNTAMENT D'ODENA",
    "P0815200A": "AJUNTAMENT D'ORRIUS",
    "P2500300E": "AJUNTAMENT D'AGRAMUNT",
    "P2500600H": "AJUNTAMENT DE L'ALBAGES",
    "P2502500H": "AJUNTAMENT D'ANGLESOLA",
    "P2519800C": "AJUNTAMENT DEL PALAU D'ANGLESOLA",
    "P4300700D": "AJUNTAMENT DE L'ALEIXAR",
    "P4301200D": "AJUNTAMENT D'ALTAFULLA",
    "P4301400J": "AJUNTAMENT D'AMPOSTA",
    "P4600400H": "AJUNTAMENT D'AGULLENT",
}

# (nombre, año) -> CIF. Para registros que salieron en el BOE SIN CIF y cuya
# entidad sí lo tiene en otros años. Va con el año para no asignar a ciegas un
# CIF a cualquier homónimo futuro.
CIF_AUSENTE = {
    # Confirmado además por la BDNS, que registra la concesión de 2022 de esta
    # asociación con ese NIF.
    ("LAS ALMAS DE COCOA", 2021): "G67811000",
}

# Cómo comprobar un NIF dudoso, por orden de solidez:
#   1. Corrección de errores en el BOE (es lo que zanjó Gatos de El Puerto).
#   2. BDNS: concesiones/busqueda?nifCif=<CIF>. Solo cubre CONCEDIDAS, y de
#      nuestras convocatorias solo tiene cargada la de 2022 (645245).
#   3. Consulta pública de asociaciones del Ministerio del Interior: no publica
#      el NIF, pero sí confirma que la entidad es una asociación —y por tanto
#      que su NIF empieza por G—, que es lo que resolvió Torrevieja.
#   4. La propia entidad: muchas protectoras publican su CIF para donativos.


def corregir_identidad(cif, nombre, anio, tipo=None, expediente=None):
    """Aplica las correcciones de origen. Devuelve (cif, nombre, corregido).

    `tipo` y `expediente` solo hacen falta para `CIF_DE_OTRO`, que corrige
    filas sueltas; sin ellos la función se comporta como antes.

    El orden importa: primero se arregla el CIF de la fila, porque
    `NOMBRE_CORREGIDO` va indexado por el CIF ya corregido. Y quien llama
    deriva la provincia DESPUÉS, así que el CIF bueno arrastra la provincia
    buena sin tocar nada más.
    """
    original = (cif, nombre)

    if cif is None and nombre is not None:
        cif = CIF_AUSENTE.get((nombre, anio))

    if expediente is not None:
        cif = CIF_DE_OTRO.get((tipo, anio, expediente), cif)

    if cif is not None:
        cif = CIF_CORREGIDO.get(cif, cif)
        nombre = NOMBRE_CORREGIDO.get(cif, nombre)

    return cif, nombre, (cif, nombre) != original


def corregir_miembros_agrupacion(miembros):
    """Aplica `NOMBRE_CORREGIDO` también a los municipios de una agrupación.

    Los miembros se copiaban tal cual del fichero de origen, sin pasar por
    `corregir_identidad`, y eso dejaba un hueco: un ayuntamiento con el nombre
    corregido seguía apareciendo con la forma rota en la tabla de miembros de
    su agrupación. Pasaba desapercibido porque hasta ahora ninguno de los CIF
    del diccionario era miembro de ninguna agrupación.

    Mazarambroz es justo ese caso y por eso aparece el hueco: no tiene
    solicitud propia —solo existe como miembro de la agrupación de Sonseca—,
    así que corregirlo en `entidad` no habría servido de nada.

    Solo toca el nombre. El CIF y el importe asignado se dejan intactos: si
    alguna vez hiciera falta corregir un CIF aquí, es otra decisión y tiene que
    verse, no colarse.
    """
    if not miembros:
        return miembros
    corregidos = []
    for m in miembros:
        bueno = NOMBRE_CORREGIDO.get(m.get("cif"))
        corregidos.append({**m, "nombre": bueno} if bueno else m)
    return corregidos


# =========================
# NORMALIZACIÓN DE ESTADO EELL
# Los JSON de PDF tienen solo 'concedida'.
# Los que tienen importe=0 se reclasifican como 'no_beneficiaria'.
# =========================

def normalizar_estado_eell(estado, importe):
    if estado == "concedida" and (importe is None or importe == 0.0):
        return "no_beneficiaria"
    return estado


# =========================
# NORMALIZACIÓN DE ESTADO EPA
# El BOE llama "denegadas" a dos realidades distintas según el año:
#   - 2021-2023: son exclusiones formales con causa (→ 'excluida').
#     En esos años todas las protectoras recibían algo; las que no,
#     tenían una causa administrativa explícita.
#   - 2024-2025: son no beneficiarias por puntuación insuficiente (→ 'no_beneficiaria').
#     A partir de 2024 el cupo presupuestario no alcanza a todas.
# Con esto 'denegada' desaparece del dataset final.
# =========================

def normalizar_estado_epa(estado, anio):
    if estado == "denegada":
        return "excluida" if anio <= 2023 else "no_beneficiaria"
    return estado


# =========================
# CARGADORES POR TIPO
# =========================

def indexar_solicitudes_epa(datos_por_anio):
    """
    Índice {anio_fichero: {(num_expediente, cif), ...}} usado para detectar
    resoluciones tardías. Ver `resolver_anio_epa`.
    """
    indice = {}
    for anio_fichero, data in datos_por_anio.items():
        indice[anio_fichero] = {
            (str(item.get("num_expediente") or "").strip(),
             str(item.get("cif") or "").strip())
            for item in data
        }
    return indice


def resolver_anio_epa(item, anio_fichero, indice):
    """
    Devuelve el año de convocatoria al que pertenece un registro EPA.

    Por defecto es el año del fichero fuente (el BOE en que se publicó). La
    excepción son las RESOLUCIONES TARDÍAS: una solicitud presentada en el año N
    cuya resolución no sale hasta el BOE del año N+1. En ese caso el JSON de
    origen trae `anio` = N (el año codificado en el número de expediente) y hay
    que atribuir el registro —y su importe— a la convocatoria N, no al N+1.

    Solo se reatribuye cuando está PROBADO que es la misma solicitud: el mismo
    número de expediente Y el mismo CIF tienen que existir también en el fichero
    del año declarado. Esa condición deja fuera los dos falsos positivos:

      - SUBV2022021: en el BOE de 2021 es Amores Perros Cádiz (G01779131) y en
        el de 2022 es Can Terrassa (G66561812). El BOE reutilizó el número para
        otra entidad; el CIF no coincide, así que cada una se queda en su año.
      - SUBV2032021: trae `anio` 2032 por una errata del número de expediente.
        No hay fichero de 2032, así que se queda en el año de su BOE.

    Sin esta comprobación, reatribuir por el `anio` del JSON volvería a colapsar
    registros distintos bajo la misma clave de deduplicación.
    """
    anio_declarado = item.get("anio")
    if anio_declarado is None or anio_declarado == anio_fichero:
        return anio_fichero

    clave = (str(item.get("num_expediente") or "").strip(),
             str(item.get("cif") or "").strip())
    if clave in indice.get(anio_declarado, ()):
        return anio_declarado

    return anio_fichero


def cargar_epas(archivos):
    """
    Carga registros EPA desde sus JSON.
    Campos origen: anio, num_expediente, entidad, cif, puntuacion, importe, estado
    """
    registros = []
    contador_sin_exp = {}   # {anio: contador} para IDs sintéticos únicos

    # Pre-lectura de todos los ficheros: `resolver_anio_epa` necesita saber qué
    # expedientes hay en los demás años para detectar resoluciones tardías.
    datos_por_anio = {}
    for ruta, anio_fallback in archivos:
        if not os.path.exists(ruta):
            print(f"  AVISO: no encontrado → {ruta}")
            continue
        datos_por_anio[anio_fallback] = json.load(open(ruta, encoding="utf-8"))

    indice = indexar_solicitudes_epa(datos_por_anio)

    for ruta, anio_fallback in archivos:
        if anio_fallback not in datos_por_anio:
            continue

        data = datos_por_anio[anio_fallback]

        sin_exp_en_archivo = 0
        reatribuidos_en_archivo = 0
        corregidos_en_archivo = 0
        for item in data:
            # Saltar filas de totales parseadas como entidades
            # (ej: la fila "TOTAL" de la tabla de importes en EPA 2024 y 2025)
            cif_check = str(item.get("cif", "") or "").strip().lower().rstrip(".")
            if cif_check in ("total", "totales"):
                continue

            expediente_raw = item.get("num_expediente")

            # Registros sin num_expediente (ej: excluidas EPA 2025 que el BOE no numera):
            # se les asigna un ID sintético único para no perderlos.
            if not expediente_raw:
                contador_sin_exp[anio_fallback] = contador_sin_exp.get(anio_fallback, 0) + 1
                expediente_raw = f"SIN_EXP_{anio_fallback}_{contador_sin_exp[anio_fallback]:03d}"
                sin_exp_en_archivo += 1

            importe = limpiar_importe(item.get("importe"))
            estado = limpiar_estado(item.get("estado"))

            # Normalizar: campo puede llamarse 'puntuacion'
            puntuacion = limpiar_puntuacion(
                item.get("puntuacion") or item.get("puntos")
            )

            # Año de convocatoria: el del fichero salvo resolución tardía
            # comprobada (mismo expediente y mismo CIF en el año declarado).
            anio_item = resolver_anio_epa(item, anio_fallback, indice)
            if anio_item != anio_fallback:
                reatribuidos_en_archivo += 1

            estado = normalizar_estado_epa(estado, anio_item)

            cif_epa, entidad_epa, hubo_correccion = corregir_identidad(
                limpiar_cif(item.get("cif")),
                limpiar_entidad(item.get("entidad")),
                anio_item,
                tipo="epa",
                expediente=str(expediente_raw).strip(),
            )
            if hubo_correccion:
                corregidos_en_archivo += 1

            registros.append({
                "anio": anio_item,
                "tipo": "epa",
                "num_expediente": str(expediente_raw).strip(),
                "entidad": entidad_epa,
                "cif": cif_epa,
                "puntuacion": puntuacion,
                "importe": importe,
                "estado": estado,
                "linea": item.get("linea") or None,
                "tramo": None,           # las EPAs no tienen tramo
                # Causa de exclusión capturada del BOE: código(s) en 2022-2025,
                # texto literal en 2021 (ese anexo no usa códigos). None en el resto.
                "causa_exclusion": (str(item["causa_exclusion"]).strip()
                                    if item.get("causa_exclusion") else None),
                # La provincia de una asociación NO se puede sacar de su CIF, y no
                # es una precaución teórica: ASSOCIACIÓ GAT I CUA (G16737041) está
                # en Cruïlles, Monells i Sant Sadurní de l\'Heura (Girona, 17) y
                # esos dos dígitos dicen 16, que es Cuenca. En la mayoría de las
                # protectoras del dataset ni siquiera son un código de provincia
                # válido (G54…, G56…, G72…: series nacionales por encima de 52).
                # Derivarla publicaría ubicaciones falsas. Hace falta otra fuente.
                "provincia": None,
                "ccaa": None,
                # Propiedad de la convocatoria, por eso sigue a anio_item
                # (no al fichero) en las resoluciones tardías reatribuidas.
                "periodo_meses": 6 if anio_item in (2023, 2024) else 12,
                "es_agrupacion": False,
                "municipios_agrupacion": None,
            })

        aviso_sin_exp = f" ({sin_exp_en_archivo} sin expediente → ID sintético)" if sin_exp_en_archivo else ""
        aviso_reatrib = f" ({reatribuidos_en_archivo} resolución/es tardía/s reatribuida/s a su convocatoria)" if reatribuidos_en_archivo else ""
        aviso_correc = f" ({corregidos_en_archivo} errata/s de origen corregida/s)" if corregidos_en_archivo else ""
        print(f"  EPA {anio_fallback}: {len(data)} registros cargados desde {os.path.basename(ruta)}{aviso_sin_exp}{aviso_reatrib}{aviso_correc}")

    return registros


def cargar_eell(archivos):
    """
    Carga registros EELL desde sus JSON.
    Campos origen: num_expediente, entidad, cif, puntos, importe, estado
    El campo 'anio' no está en los JSON de PDF — se pasa como parámetro.
    El campo '_meta' se descarta.
    """
    registros = []
    contador_sin_exp = {}   # {anio: contador} para IDs sintéticos únicos

    for ruta, anio in archivos:
        corregidos_en_archivo = 0
        sin_exp_en_archivo = 0
        if not os.path.exists(ruta):
            print(f"  AVISO: no encontrado → {ruta}")
            continue

        data = json.load(open(ruta, encoding="utf-8"))

        for item in data:
            expediente_raw = item.get("num_expediente")

            # Antes aquí había un `continue` que descartaba sin avisar los
            # registros sin número de expediente. Ningún año anterior tenía,
            # así que nunca se notó; la resolución de EELL 2026 trae once
            # solicitudes «Sin Nº de expediente» —presentadas fuera de plazo,
            # no llegaron a tener número— y las once desaparecían. Peor aún:
            # desaparecían juntas, porque al compartir expediente vacío la
            # deduplicación posterior las colapsaba en una.
            #
            # Se les da un ID sintético, igual que en `cargar_epas` para las
            # excluidas de EPA 2025 que el BOE no numera. Son solicitudes
            # reales, de entidades con nombre, y su causa de exclusión es
            # precisamente la que interesa publicar.
            if not expediente_raw:
                contador_sin_exp[anio] = contador_sin_exp.get(anio, 0) + 1
                expediente_raw = f"SIN_EXP_EELL_{anio}_{contador_sin_exp[anio]:03d}"
                sin_exp_en_archivo += 1

            importe = limpiar_importe(item.get("importe"))
            estado_raw = limpiar_estado(item.get("estado"))
            estado = normalizar_estado_eell(estado_raw, importe)

            # Normalizar: campo puede llamarse 'puntos' o 'puntuacion'
            puntuacion = limpiar_puntuacion(
                item.get("puntuacion") or item.get("puntos")
            )

            # tramo: solo presente en EELL 2025 concedidas; None en el resto
            tramo_raw = item.get("tramo")
            tramo = int(tramo_raw) if tramo_raw is not None else None

            causa_raw = item.get("causa_exclusion")
            causa = str(causa_raw).strip() if causa_raw else None

            cif_limpio, entidad_eell, hubo_correccion = corregir_identidad(
                limpiar_cif(item.get("cif")),
                limpiar_entidad(item.get("entidad")),
                anio,
                tipo="eell",
                expediente=str(expediente_raw).strip(),
            )
            if hubo_correccion:
                corregidos_en_archivo += 1
            # La provincia se deriva DESPUÉS de corregir, no antes.
            provincia, ccaa = provincia_ccaa_de_cif(cif_limpio)

            registros.append({
                "anio": anio,
                "tipo": "eell",
                "num_expediente": str(expediente_raw).strip(),
                "entidad": entidad_eell,
                "cif": cif_limpio,
                "puntuacion": puntuacion,
                "importe": importe,
                "estado": estado,
                "tramo": tramo,
                "causa_exclusion": causa,
                "provincia": provincia,
                "ccaa": ccaa,
                # La EELL de 2023 NO fue anual: su extracto en el BOE fija el
                # periodo «entre el 1 de octubre de 2023 y el 31 de marzo del
                # año 2024», seis meses. El resto sí son anuales.
                "periodo_meses": 6 if anio == 2023 else 12,
                "es_agrupacion": bool(item.get("es_agrupacion", False)),
                "municipios_agrupacion": corregir_miembros_agrupacion(
                    item.get("municipios_agrupacion")),
                # _meta se descarta intencionalmente
            })

        aviso_correc = f" ({corregidos_en_archivo} errata/s de origen corregida/s)" if corregidos_en_archivo else ""
        aviso_sin_exp = f" ({sin_exp_en_archivo} sin expediente → ID sintético)" if sin_exp_en_archivo else ""
        print(f"  EELL {anio}: {len(data)} registros cargados desde "
              f"{os.path.basename(ruta)}{aviso_correc}{aviso_sin_exp}")

    return registros


# =========================
# VALIDACIÓN
# =========================

def validar_y_mostrar(final):
    print("\n========== VALIDACIÓN FINAL ==========")
    print(f"Total registros: {len(final)}")

    print("\nPor año:")
    for anio, n in sorted(Counter(r["anio"] for r in final).items()):
        print(f"  {anio}: {n}")

    print("\nPor tipo:")
    for tipo, n in sorted(Counter(r["tipo"] for r in final).items()):
        print(f"  {tipo}: {n}")

    print("\nPor estado:")
    for estado, n in sorted(Counter(r["estado"] for r in final).items(), key=lambda x: -x[1]):
        print(f"  {estado}: {n}")

    print("\nPor año y tipo:")
    combo = Counter((r["anio"], r["tipo"]) for r in final)
    for (anio, tipo), n in sorted(combo.items()):
        print(f"  {anio} / {tipo}: {n}")

    print("\nCalidad de datos:")
    sin_cif = sum(1 for r in final if r["cif"] is None)
    sin_entidad = sum(1 for r in final if r["entidad"] is None)
    sin_importe = sum(1 for r in final if r["importe"] == 0.0)
    sin_estado = sum(1 for r in final if r["estado"] is None)
    sin_puntuacion = sum(1 for r in final if r["puntuacion"] is None)
    eell_sin_provincia = sum(1 for r in final if r["tipo"] == "eell" and r["provincia"] is None)
    print(f"  Sin CIF:               {sin_cif}")
    print(f"  Sin entidad:           {sin_entidad}")
    print(f"  Importe = 0:           {sin_importe}")
    print(f"  Sin estado:            {sin_estado}")
    print(f"  Sin puntuación:        {sin_puntuacion}")
    print(f"  EELL sin provincia:    {eell_sin_provincia}")

    agrupaciones = [r for r in final if r.get("es_agrupacion")]
    if agrupaciones:
        total_muns = sum(len(r["municipios_agrupacion"]) for r in agrupaciones if r["municipios_agrupacion"])
        print(f"\nAgrupaciones EELL (2025 y 2026):")
        print(f"  Nº agrupaciones:       {len(agrupaciones)}")
        print(f"  Nº municipios miembro: {total_muns}")
        # Desde 2026 hay agrupaciones de más de un año, así que el año va
        # delante: sin él, dos filas «Tramo 1» seguidas parecen de la misma
        # convocatoria.
        for r in sorted(agrupaciones, key=lambda x: (x["anio"], x.get("tramo") or 0)):
            n = len(r["municipios_agrupacion"]) if r["municipios_agrupacion"] else 0
            print(f"    {r['anio']} | Tramo {r['tramo']} | {r['entidad'][:50]:50s} | {n} municipios")

    print("\nComparación con Excel de referencia (JSON procesados, antes de deduplicación):")
    print("  EPAs: 2021=328, 2022=654, 2023=651, 2024=882, 2025=841, 2026=759")
    print("  Nota: 2024 y 2025 traen una fila de TOTALES del PDF que el unificador")
    print("        descarta, de ahí 882 y 841 aquí frente a 881 y 840 en el dataset.")
    print("  Nota EPA 2025: 110 excluidas sin num_expediente → ID sintético SIN_EXP_2025_XXX")
    print("  Nota EPA 2026: el PDF numera también las excluidas, así que NO hay IDs sintéticos.")
    print("  EELL: 2023=593, 2024=1137, 2025=1315, 2026=1142")
    print("  Totales unificados esperados (tras dedup por tipo+expediente+anio):")
    print("    EPA=4110 (SUBV2022271 Peludosos dedup intra-año: se conserva la concedida;")
    print("              SUBV2022659 y 2023B628 reatribuidas a su convocatoria y deduplicadas), EELL=4187, Total=8297")
    print("  Periodos subvencionables: EPA 2021/2022/2025/2026 y EELL 2024/2025/2026 = anual (12m);")
    print("                           EPA 2023/2024 y EELL 2023 = semestral (6m)")
    print("  EELL 2026 financia gastos de 2027 (resuelvo SEXTO de su resolución definitiva).")
    print("  → Al comparar importes entre años tener en cuenta la diferencia de periodo.")

    print("======================================\n")


# =========================
# MAIN
# =========================

def main():

    archivos_epas = [
        ("data/processed/epas/2021/epas_2021.json", 2021),
        ("data/processed/epas/2022/epas_2022.json", 2022),
        ("data/processed/epas/2023/epas_2023.json", 2023),
        ("data/processed/epas/2024/epas_2024.json", 2024),
        ("data/processed/epas/2025/epas_2025.json", 2025),
        # 2026 no viene del BOE: a 22-12-2026 su resolución definitiva aún no
        # se había publicado allí (los años anteriores tardaron 18, 14 y 27
        # días). Sale del PDF que publica la BDNS, parseado por
        # `parser_EPAs_PDF_2026.py`. Su JSON trae tres campos que los demás
        # años no tienen —`causa_exclusion`, `orden` y `_meta`—; el primero sí
        # se usa y los otros dos se ignoran sin más.
        ("data/processed/epas/2026/epas_2026.json", 2026),
    ]

    archivos_eell = [
        ("data/processed/eell/2023/resolucion-def-EELL2023.json", 2023),
        ("data/processed/eell/2024/resolucion-def-EELL2024.json", 2024),
        ("data/processed/eell/2025/eell_2025_completo.json",      2025),
        ("data/processed/eell/2026/resolucion-def-EELL2026.json",  2026),
    ]

    print("Cargando EPAs...")
    registros_epa = cargar_epas(archivos_epas)

    print("\nCargando EELL...")
    registros_eell = cargar_eell(archivos_eell)

    todos = registros_epa + registros_eell

    # Eliminar duplicados por (tipo, num_expediente, anio).
    # Incluir anio permite conservar el mismo número de expediente en años distintos
    # (ej: entidad que desistió en 2022 y consiguió la subvención en 2023).
    # Solo se colapsan duplicados dentro del mismo año (ej: SUBV2022271, Peludosos,
    # que aparece dos veces en el JSON 2022: una como concedida con importe y otra
    # como denegada sin importe, por estar en dos anexos distintos del BOE).
    # Regla de prioridad intra-año: se prefiere el registro con importe > 0
    # (concedida real) sobre cualquier otro. Si ambos tienen importe o ambos no
    # tienen, prevalece el último procesado.
    unique = {}
    for r in todos:
        key = (r["tipo"], r["num_expediente"], r["anio"])
        if key in unique:
            existente = unique[key]
            # Mantener el existente si tiene importe y el nuevo no
            if existente["importe"] > 0 and r["importe"] == 0.0:
                continue
        unique[key] = r

    final = list(unique.values())

    validar_y_mostrar(final)

    # Guardar
    os.makedirs("data/final", exist_ok=True)
    ruta_salida = "data/final/dataset_unificado.json"

    with open(ruta_salida, "w", encoding="utf-8") as f:
        json.dump(final, f, ensure_ascii=False, indent=2)

    print(f"Dataset guardado en: {ruta_salida}")
    print(f"Total registros: {len(final)}")


if __name__ == "__main__":
    main()
