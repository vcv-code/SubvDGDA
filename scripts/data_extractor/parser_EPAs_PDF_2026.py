"""
parser_EPAs_PDF_2026.py
=======================
Parser para la resolución definitiva de concesión EPA de 2026.

POR QUÉ UN PARSER DE PDF Y NO EL DEL BOE. Las EPAs de 2021 a 2025 se extraen
del XML del BOE, que publica los anexos completos en tablas limpias. En 2026 esa
vía todavía no existe: la resolución es de 30 de noviembre de 2026, se publicó
en la BDNS el 21 de diciembre, y a 22 de diciembre no hay nada en el BOE
—comprobado día a día en el sumario de todo diciembre de 2026—. El retraso es
normal: 2023 tardó 18 días desde la firma, 2024 catorce y 2025 veintisiete. Así
que durante unas semanas el único documento oficial es este PDF.

Cuando el BOE publique, el XML NO sustituye a esto. Habrá dos extracciones
independientes de la misma resolución, y compararlas es gratis y vale la pena:
si no coinciden al céntimo, una de las dos está mal.

    Documento: data/raw/epas/2026/resolucion-def-EPA2026.pdf
    Origen:    https://www.pap.hacienda.gob.es/bdnstrans/GE/es/convocatorias/904714
               (documento 1580782, datPublicacion 2026-12-21)
    SHA-256:   6f11791bd0c7e56982d0057570852b61ffc34f6e75cadad0ccf446a8f537b4c4

LOS ANEXOS DE 2026 NO SIGNIFICAN LO MISMO QUE LOS DE EELL 2026. Conviene
decirlo porque el año y el número coinciden y el contenido no:

    anexo   EPA 2026                                   EELL 2026
    -----   ---------------------------------------    -----------------------
    I       ENTIDADES BENEFICIARIAS                    ENTIDADES BENEFICIARIAS
    II      EXCLUIDAS (con motivos)                    SOLICITUDES INADMITIDAS
    III     ADMITIDAS NO BENEFICIARIAS (sin crédito)   SOLICITUDES DESISTIDAS
    IV      —                                          NO BENEFICIARIAS

En EPA 2026 solo hay tres anexos y las desistidas no tienen el suyo: van dentro
del anexo II, con el motivo 42 («desistimiento voluntario de la solicitud
durante el trámite de audiencia»). Se guardan como «excluida» porque es lo que
dice el resuelvo segundo —«acordar la exclusión de las 122 solicitudes
relacionadas en el anexo II»—, y el motivo queda en `causa_exclusion` para quien
quiera afinar más.

LA CAPA DE TEXTO ESTÁ ROTA, igual que en EELL 2026: el PDF no trae tabla
ToUnicode y pdfplumber devuelve «(cid:83)(cid:69)...». El número coincide con el
carácter en Latin-1, así que se recupera con chr(). Si algún año el PDF viene
bien, descifrar() no estorba.

POR QUÉ ESTE PARSER NO LEE CELDAS, SINO PALABRAS CON SUS COORDENADAS. La
tentación es pedirle a pdfplumber las tablas y leer las celdas por su orden.
Con este documento eso no funciona, y falla callando:

  · Los nombres largos se parten en dos renglones, y pdfplumber no los devuelve
    como una celda con salto de línea: devuelve una fila de datos y otra fila
    suelta con el resto. «ASOCIACION PROTECTORA / ANIMALEJOS CALALBERCHE» son
    dos filas, y la segunda no lleva ni expediente ni NIF.
  · El trozo que sobra no siempre va debajo. El contenido de cada celda está
    centrado en vertical, así que el primer renglón de un nombre de dos líneas
    sale POR ENCIMA del renglón donde está el expediente. Pegar «lo que viene
    sin expediente» a la fila anterior invierte la mitad de los casos.
  · El índice de la celda se desplaza según el texto esté centrado o no: en una
    fila el nombre viene en la columna 4 y en la siguiente, en la 5.
  · Y en tres páginas (12, 23 y 28) la línea de actuación partida sale como una
    TABLA APARTE de dos filas, fuera de la tabla de datos.

Leído así, DIECISÉIS entidades se quedaban con el nombre cortado —«ASOCIACION
PROTECTORA» a secas— y quince perdían la línea de actuación, porque «COLONIAS»
y «FELINAS» caían en filas distintas. Nada de eso da error: da datos.

Esas dos cifras están contadas, no estimadas: se extrajo el documento de las dos
maneras y se compararon los 759 registros uno a uno. La primera cuenta fue de
«siete», sacada a ojo de las filas que pdfplumber emitía aparte en el anexo I, y
se quedaba a menos de la mitad.

No es un defecto cosmético: es exactamente el error que una lectora nos encontró
publicado («Ayuntamiento de Los», que era Los Montesinos) en los datos de EELL
2023, y que venía de este mismo mecanismo.

Así que se usa la rejilla de la tabla solo para lo que es de fiar —dónde empieza
y acaba cada registro, y dónde cada columna— y el texto se coloca por su
posición en la página:

  · LAS BANDAS. La celda de la columna del expediente está fusionada a lo alto
    de todo el registro, renglones partidos incluidos. Su rectángulo es, por
    tanto, el registro entero.
  · LAS COLUMNAS. Cada rótulo de la cabecera («ENTIDAD», «LINEA ACTUACIÓN»,
    «MOTIVOS DE EXCLUSIÓN»...) trae su propio rectángulo. Cada palabra se
    asigna a la columna cuyo rectángulo contiene su centro.

Con eso, un trozo de nombre va al nombre y un trozo de línea va a la línea
estén donde estén, y no hace falta adivinar por el contenido. Adivinar —«si
pone FELINAS es la línea»— funcionaría hoy y fallaría el día que una entidad se
llame «Felinas de...».

QUÉ SE COMPRUEBA ANTES DE DEVOLVER NADA (validar()):
  · los tres recuentos que declara la resolución (448 / 122 / 189),
  · que sumen las 759 solicitudes presentadas y que 448 + 189 sean las 637
    evaluadas,
  · que los importes del anexo I sumen el crédito de 1.994.971,58 €,
  · que la puntuación más baja concedida en cada línea sea el corte que declara
    el resuelvo primero (41,00 y 45,55) —esto es lo que detecta una cifra leída
    de la columna equivocada—,
  · que el orden de cada línea sea 1..N sin huecos ni repetidos, contando el
    anexo I y el III juntos, que es como lo numera el documento,
  · que no haya registros sin NIF, sin nombre, sin expediente o con el
    expediente repetido,
  · y que ninguna palabra del documento se quede sin banda o sin columna.
Si algo no cuadra, revienta. Estos datos acaban publicados diciendo cuánto
dinero recibió cada protectora.
"""

import os
import re

import pdfplumber

ANIO = 2026

# Lo que la resolución declara en su propio texto. Son la red de seguridad: si
# la extracción no da esto, está mal.
#   antecedente SEGUNDO ......... 759 entidades, 759 proyectos
#   fundamento QUINTO ........... 122 excluidas
#   fundamento SEXTO ............ de 637 evaluadas, 189 sin crédito
#   resuelve PRIMERO ............ 448 concedidas, 1.994.971,58 €, cortes 41 y 45,55
DECLARADO = {"concedida": 448, "excluida": 122, "no_beneficiaria": 189}
SOLICITUDES_PRESENTADAS = 759
SOLICITUDES_EVALUADAS = 637
CREDITO = 1_994_971.58
CORTE_POR_LINEA = {"colonias_felinas": 41.00, "animales_abandonados": 45.55}

# 2026B542 — el formato de expediente de las EPAs desde 2021
RE_EXPEDIENTE = re.compile(r"^\d{4}B\d{2,}$")
# El carácter de control puede ser letra o dígito. Entran las asociaciones
# (G…) y los tres ayuntamientos que el anexo II excluye por no reunir la
# condición de beneficiaria (P…).
RE_NIF = re.compile(r"^[A-Z]\d{7}[0-9A-J]$")

LINEAS = {"COLONIAS FELINAS": "colonias_felinas",
          "ANIMALES ABANDONADOS": "animales_abandonados"}

ESTADO_POR_ANEXO = {"I": "concedida", "II": "excluida", "III": "no_beneficiaria"}

# Rótulo de cabecera → campo. Los rótulos de dos palabras vienen partidos en dos
# renglones («LINEA» / «ACTUACIÓN»), y cada mitad apunta a la misma columna.
CAMPO_POR_ROTULO = {
    "Nº": "num_expediente", "EXPEDIENTE": "num_expediente",
    "NIF": "cif", "CIF": "cif",
    "ENTIDAD": "entidad",
    "LINEA": "linea", "ACTUACIÓN": "linea",
    "PUNTUACIÓN": "puntuacion", "TOTAL": "puntuacion",
    "IMPORTE": "importe", "CONCEDIDO": "importe",
    "ORDEN": "orden",
    "MOTIVOS": "causa_exclusion", "EXCLUSIÓN": "causa_exclusion",
}


# pdfplumber no devuelve palabras sueltas, devuelve TIRADAS de texto, y en el
# anexo II la cabecera sale junta: «MOTIVOS DE». Comparar la tirada entera
# contra la tabla de rótulos la dejaba fuera, y entonces la banda de cabecera
# parecía traer un dato en la columna de los motivos. Enumeradas todas las
# tiradas del documento que no pertenecen a ningún registro, esa es la única
# con más de una palabra; «DE» es el único relleno que aparece.
RELLENO_DE_ROTULO = {"DE"}


def descifrar(texto):
    """Devuelve el texto con los «(cid:N)» convertidos en caracteres.

    El PDF no trae tabla ToUnicode. Da la casualidad de que el código coincide
    con el carácter en Latin-1, así que basta chr(). Si el texto viene bien,
    esta función no toca nada.
    """
    if not texto:
        return ""
    return re.sub(r"\(cid:(\d+)\)", lambda m: chr(int(m.group(1))), texto)


def limpiar(texto):
    return re.sub(r"\s+", " ", descifrar(texto)).strip() if texto else ""


def a_float(texto):
    """'3.462,96 €' -> 3462.96 ; '47,45' -> 47.45 ; '' -> None"""
    if not texto:
        return None
    t = re.sub(r"[€\s]", "", texto).replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def es_membrete(tabla_texto):
    """True si la tabla es la caja del membrete del Ministerio.

    Se mira el CONTENIDO y no la posición. Y se quitan los espacios antes de
    comparar, porque en once páginas pdfplumber parte la primera letra en otra
    celda y devuelve «S D» + «ECRETARÍA DE ESTADO»: buscar la frase entera
    dejaba pasar ese membrete. Por eso se busca sin la S inicial.
    """
    texto = "".join(limpiar(c) for fila in tabla_texto for c in fila).upper()
    texto = texto.replace(" ", "")
    return ("ECRETARÍADEESTADO" in texto or "ERECHOSSOCIALES" in texto
            or "AGENDA2030" in texto)


def _tabla_de_datos(pagina):
    """La tabla de datos de la página, o None si la página no trae ninguna.

    Se queda con la ancha: el membrete ocupa 127 puntos en una esquina y los
    trozos sueltos que pdfplumber inventa (la línea de actuación partida de las
    páginas 12, 23 y 28) ocupan 72. La de datos cruza la página entera.
    """
    candidatas = [t for t in pagina.find_tables()
                  if (t.bbox[2] - t.bbox[0]) > 400 and len(t.rows) >= 2]
    if not candidatas:
        return None
    tabla = max(candidatas, key=lambda t: t.bbox[2] - t.bbox[0])
    return None if es_membrete(tabla.extract()) else tabla


def _anexo_de_tabla(tabla, anterior):
    """A qué anexo pertenece una tabla, mirando su cabecera.

    No vale clasificar por página: en la 30 termina el anexo I con su fila de
    total y empieza el II. Las tablas de continuación repiten la cabecera en
    cada página; si alguna no la trajera, hereda la de la anterior.
    """
    cabecera = " ".join(limpiar(c) for fila in tabla.extract()[:4]
                        for c in fila).upper()
    if "NO BENEFICIARIAS" in cabecera:
        return "III"
    if "MOTIVOS" in cabecera or "EXCLUIDAS" in cabecera:
        return "II"
    if "ENTIDADES BENEFICIARIAS" in cabecera or "CONCEDIDO" in cabecera:
        return "I"
    return anterior


def _palabras(pagina):
    """Las palabras derechas de la página, ya descifradas.

    Se descartan las tumbadas: el sello de firma electrónica del Portal de
    Subvenciones corre en vertical por el margen izquierdo («ODAMRIF TEC...»,
    que es «FIRMADO CET» al revés) y, leído como texto, se colaría en la
    primera columna.
    """
    palabras = []
    for p in pagina.extract_words(extra_attrs=["upright"]):
        if not p["upright"]:
            continue
        texto = limpiar(p["text"])
        if texto:
            palabras.append({"texto": texto, "x0": p["x0"], "x1": p["x1"],
                             "top": p["top"], "bottom": p["bottom"]})
    return palabras


def _columnas(tabla, palabras):
    """{campo: (x0, x1)} a partir de los rótulos de la cabecera.

    Cada rótulo viene en su propia celda de la rejilla, y es ese rectángulo
    —no el del texto, que va centrado y es más estrecho— el que marca la
    columna. Un rótulo de dos palabras apunta dos veces a la misma celda.
    """
    celdas = [c for fila in tabla.rows for c in fila.cells if c]
    columnas = {}
    for palabra in palabras:
        campo = CAMPO_POR_ROTULO.get(palabra["texto"].upper())
        if not campo or campo in columnas:
            continue
        centro_x = (palabra["x0"] + palabra["x1"]) / 2
        centro_y = (palabra["top"] + palabra["bottom"]) / 2
        celda = next((c for c in celdas
                      if c[0] <= centro_x <= c[2] and c[1] <= centro_y <= c[3]),
                     None)
        if celda:
            columnas[campo] = (celda[0], celda[2])
    return columnas


def _bandas(tabla, columnas):
    """Los rectángulos verticales de cada registro, en orden de lectura.

    La celda de la columna del expediente está fusionada a lo alto de todo el
    registro, así que su alto ES el del registro, con los renglones partidos
    dentro. Las bandas de la cabecera salen también y se descartan luego, al
    ver que no contienen ningún expediente.
    """
    if "num_expediente" not in columnas:
        return []
    x0_col, x1_col = columnas["num_expediente"]
    ancho = x1_col - x0_col
    bandas = []
    for fila in tabla.rows:
        for celda in fila.cells:
            if not celda:
                continue
            # La misma columna, con holgura: la celda de la cabecera está
            # subdividida y la de datos no, así que los bordes no coinciden
            # al punto.
            if abs((celda[2] - celda[0]) - ancho) < 12 and abs(celda[0] - x0_col) < 12:
                bandas.append((celda[1], celda[3]))
    return sorted(set(bandas))


def _bandas_fuera_de_registro(tabla):
    """Las bandas que no son de ningún registro: el rótulo y la fila del total.

    Se reconocen por llevar una celda que cruza media tabla o más: el rótulo
    del anexo ocupa el ancho entero y el «TOTAL» del final del anexo I abarca
    desde el expediente hasta la puntuación, con el importe al lado.
    """
    ancho = tabla.bbox[2] - tabla.bbox[0]
    return [(c[1], c[3]) for fila in tabla.rows for c in fila.cells
            if c and (c[2] - c[0]) > 0.6 * ancho]


def _es_rotulo(texto, campo=None):
    """True si la tirada de texto es solo cabecera (de `campo`, si se indica).

    Se mira palabra a palabra para que «MOTIVOS DE» cuente igual que «MOTIVOS».
    Con `campo`, además, el rótulo tiene que ser el de esa misma columna: así,
    si algún año un rótulo cayera en la columna de al lado, no se daría por
    bueno en silencio.
    """
    tokens = [t for t in texto.upper().split() if t not in RELLENO_DE_ROTULO]
    if not tokens:
        return False
    if campo is None:
        return all(t in CAMPO_POR_ROTULO for t in tokens)
    return all(CAMPO_POR_ROTULO.get(t) == campo for t in tokens)


def _celdas_de_banda(palabras, banda, columnas):
    """{campo: texto} con las palabras de una banda, en orden de lectura.

    No cuentan los rótulos de la cabecera cuando están en su propia columna
    («ENTIDAD» en la columna de la entidad, «TOTAL» en la de la puntuación):
    en este documento la cabecera se repite en cada página y, según el año, la
    rejilla la mete dentro de una banda o la deja fuera. Dejarla fuera aquí es
    lo que permite distinguir una banda de cabecera —que se queda vacía— de la
    cola de un nombre partido entre dos páginas, que no.
    """
    arriba, abajo = banda
    por_campo = {}
    for palabra in palabras:
        centro_y = (palabra["top"] + palabra["bottom"]) / 2
        if not (arriba <= centro_y < abajo):
            continue
        centro_x = (palabra["x0"] + palabra["x1"]) / 2
        campo = next((k for k, (a, b) in columnas.items() if a <= centro_x <= b), None)
        if campo is None:
            continue
        if _es_rotulo(palabra["texto"], campo):
            continue
        por_campo.setdefault(campo, []).append(palabra)
    return {campo: " ".join(p["texto"] for p in
                            sorted(ps, key=lambda p: (round(p["top"], 1), p["x0"])))
            for campo, ps in por_campo.items()}


def _parsear_pagina(tabla, palabras, anexo, pagina, nombre_pdf):
    """Los registros de una página, lo que arrastra de la anterior y lo suelto.

    `arrastre` son los trozos de la primera banda cuando esa banda no tiene
    expediente: es la cola de un registro que empezó en la página anterior.
    Pasa una vez en este documento, en la página 25, y se lleva por delante
    media entidad: KATUETXE HERNANIKO ELKARTEA PARA EL CONTROL Y | PROTECCIÓN
    DE LOS GATOS CALLEJEROS. Sin esto el nombre queda cortado en la «Y», que es
    exactamente la clase de error que este parser existe para no repetir.
    """
    columnas = _columnas(tabla, palabras)
    faltan = {"num_expediente", "cif", "entidad"} - set(columnas)
    if faltan:
        raise ValueError(f"{nombre_pdf} p{pagina + 1}: la cabecera del anexo "
                         f"{anexo} no da las columnas {sorted(faltan)}")

    registros, recogidas, arrastre = [], set(), {}
    for banda in _bandas(tabla, columnas):
        celdas = _celdas_de_banda(palabras, banda, columnas)
        expediente = celdas.get("num_expediente", "")
        if not RE_EXPEDIENTE.match(expediente):
            # Sin expediente: o es una banda de cabecera, que se queda vacía
            # porque sus rótulos no cuentan, o es la cola de la página
            # anterior. Lo segundo solo puede pasar antes del primer registro.
            if celdas and not registros:
                for campo in ("entidad", "linea"):
                    if not celdas.get(campo):
                        continue
                    # Se acumula, no se sustituye. Hoy solo hay una banda de
                    # cola, pero si un nombre se partiera en dos renglones al
                    # otro lado del salto de página, sustituir borraría el
                    # primero sin que nada lo avisara.
                    arrastre[campo] = (f"{arrastre[campo]} {celdas[campo]}"
                                       if arrastre.get(campo) else celdas[campo])
                # Solo se dan por recogidas las palabras del nombre y de la
                # línea. Si en esa banda apareciera algo en otra columna —un
                # NIF, una cifra— no es la cola de nada, así que se deja sin
                # recoger a propósito para que validar() la cante en vez de
                # que se la trague esta rama.
                for palabra in palabras:
                    centro_y = (palabra["top"] + palabra["bottom"]) / 2
                    centro_x = (palabra["x0"] + palabra["x1"]) / 2
                    if not (banda[0] <= centro_y < banda[1]):
                        continue
                    campo = next((k for k, (a, b) in columnas.items()
                                  if a <= centro_x <= b), None)
                    if campo in ("entidad", "linea"):
                        recogidas.add(id(palabra))
            continue
        linea = (celdas.get("linea") or "").upper()
        registros.append({
            "anio": ANIO,
            "num_expediente": expediente,
            "entidad": celdas.get("entidad") or None,
            "cif": celdas.get("cif") or None,
            "puntuacion": a_float(celdas.get("puntuacion")),
            "importe": a_float(celdas.get("importe")),
            "estado": ESTADO_POR_ANEXO[anexo],
            "linea": LINEAS.get(linea),
            # El anexo I y el III no traen motivos; la clave va igual, a None,
            # para que todos los registros tengan la misma forma. Un None
            # explícito dice «aquí no hay dato»; una clave ausente no se
            # distingue de un fallo de extracción.
            "causa_exclusion": celdas.get("causa_exclusion") or None,
            # El orden es el puesto dentro de su línea de actuación y sigue
            # corriendo del anexo I al III: el 229 de animales abandonados es
            # la primera que se quedó sin crédito.
            "orden": int(celdas["orden"]) if celdas.get("orden", "").isdigit() else None,
            "_meta": {"pagina": pagina + 1, "pdf": nombre_pdf, "anexo": anexo},
        })
        for palabra in palabras:
            if banda[0] <= (palabra["top"] + palabra["bottom"]) / 2 < banda[1]:
                recogidas.add(id(palabra))

    return registros, arrastre, columnas, recogidas


def _palabras_sueltas(palabras, columnas, recogidas, tabla):
    """Las palabras de dentro de la tabla que no ha recogido ningún registro.

    Es la red que avisa de un trozo de nombre perdido, y por eso se afina a
    mano lo que se da por bueno: lo que cae fuera de la tabla (el membrete, el
    sello de firma, el pie), los rótulos de la cabecera y las bandas que no son
    de ningún registro (el título del anexo y la fila del total). Cualquier
    otra cosa que sobre es un dato que se ha perdido, y validar() la canta.
    """
    fuera = _bandas_fuera_de_registro(tabla)
    sueltas = []
    for palabra in palabras:
        if id(palabra) in recogidas:
            continue
        centro_y = (palabra["top"] + palabra["bottom"]) / 2
        centro_x = (palabra["x0"] + palabra["x1"]) / 2
        if not (tabla.bbox[1] <= centro_y <= tabla.bbox[3]):
            continue
        if not any(a <= centro_x <= b for a, b in columnas.values()):
            continue
        if _es_rotulo(palabra["texto"]):
            continue
        if any(a <= centro_y < b for a, b in fuera):
            continue
        sueltas.append(palabra["texto"])
    return sueltas


# =========================
# VALIDACIÓN
# =========================

def validar(registros, sueltas):
    """Comprueba la extracción contra lo que la resolución declara de sí misma.

    Lanza ValueError con el detalle. Es deliberado que no avise y siga.
    """
    from collections import Counter
    fallos = []

    recuento = Counter(r["estado"] for r in registros)
    for estado, esperado in DECLARADO.items():
        if recuento[estado] != esperado:
            fallos.append(f"{estado}: {recuento[estado]} extraídas, "
                          f"la resolución dice {esperado}")

    if len(registros) != SOLICITUDES_PRESENTADAS:
        fallos.append(f"total {len(registros)}, la resolución registra "
                      f"{SOLICITUDES_PRESENTADAS} solicitudes presentadas")

    evaluadas = recuento["concedida"] + recuento["no_beneficiaria"]
    if evaluadas != SOLICITUDES_EVALUADAS:
        fallos.append(f"{evaluadas} evaluadas (concedidas + sin crédito), "
                      f"la resolución dice {SOLICITUDES_EVALUADAS}")

    concedidas = [r for r in registros if r["estado"] == "concedida"]
    total = round(sum(r["importe"] or 0 for r in concedidas), 2)
    if abs(total - CREDITO) > 0.01:
        fallos.append(f"total concedido {total:,.2f} €, "
                      f"el crédito es {CREDITO:,.2f} €")

    # El corte declarado es la prueba más barata de que cada cifra viene de su
    # columna: si una puntuación se hubiera leído del importe o del orden, la
    # mínima de su línea dejaría de coincidir.
    for linea, corte in CORTE_POR_LINEA.items():
        puntos = [r["puntuacion"] for r in concedidas
                  if r["linea"] == linea and r["puntuacion"] is not None]
        if not puntos:
            fallos.append(f"ninguna beneficiaria en la línea {linea}")
        elif abs(min(puntos) - corte) > 0.001:
            fallos.append(f"{linea}: la puntuación más baja concedida es "
                          f"{min(puntos)}, el resuelvo primero fija el corte "
                          f"en {corte}")

    # El orden numera cada línea de actuación de corrido, del anexo I al III.
    evaluados = [r for r in registros
                 if r["estado"] in ("concedida", "no_beneficiaria")]
    for linea in CORTE_POR_LINEA:
        de_la_linea = [r for r in evaluados if r["linea"] == linea]
        sin_orden = [r for r in de_la_linea if r["orden"] is None]
        ordenes = sorted(r["orden"] for r in de_la_linea if r["orden"] is not None)
        if sin_orden:
            fallos.append(f"{linea}: {len(sin_orden)} registros sin orden")
        elif ordenes != list(range(1, len(ordenes) + 1)):
            huecos = sorted(set(range(1, ordenes[-1] + 1)) - set(ordenes))
            fallos.append(f"{linea}: el orden va de {ordenes[0]} a {ordenes[-1]} "
                          f"con {len(ordenes)} registros"
                          + (f", faltan {huecos[:10]}" if huecos else ""))

    sin_linea = [r for r in evaluados if not r["linea"]]
    if sin_linea:
        fallos.append(f"{len(sin_linea)} registros evaluados sin línea de "
                      f"actuación: {[r['num_expediente'] for r in sin_linea][:10]}")

    sin_motivo = [r for r in registros
                  if r["estado"] == "excluida" and not r["causa_exclusion"]]
    if sin_motivo:
        fallos.append(f"{len(sin_motivo)} excluidas sin motivo: "
                      f"{[r['num_expediente'] for r in sin_motivo][:10]}")

    sin_cif = [r for r in registros if not r["cif"]]
    if sin_cif:
        fallos.append(f"{len(sin_cif)} registros sin NIF: "
                      f"{[r['num_expediente'] for r in sin_cif][:10]}")

    mal_cif = [r for r in registros if r["cif"] and not RE_NIF.match(r["cif"])]
    if mal_cif:
        fallos.append(f"{len(mal_cif)} NIF con formato raro: "
                      f"{[(r['num_expediente'], r['cif']) for r in mal_cif][:5]}")

    sin_nombre = [r for r in registros if not r["entidad"]]
    if sin_nombre:
        fallos.append(f"{len(sin_nombre)} registros sin nombre de entidad: "
                      f"{[r['num_expediente'] for r in sin_nombre][:10]}")

    repetidos = [e for e, n in Counter(r["num_expediente"]
                                       for r in registros).items() if n > 1]
    if repetidos:
        fallos.append(f"expedientes repetidos: {repetidos[:10]}")

    if sueltas:
        fallos.append(f"{len(sueltas)} palabras dentro de la tabla que no ha "
                      f"recogido ningún registro: {sueltas[:8]}")

    if fallos:
        raise ValueError("La extracción no cuadra con la resolución:\n  - "
                         + "\n  - ".join(fallos))
    return True


def parsear_epa_2026(ruta_pdf):
    """Las 759 solicitudes de la resolución, o ValueError si algo no cuadra."""
    nombre = os.path.basename(ruta_pdf)
    registros, sueltas = [], []
    anexos_vistos = set()

    with pdfplumber.open(ruta_pdf) as pdf:
        anexo = None
        for i, pagina in enumerate(pdf.pages):
            tabla = _tabla_de_datos(pagina)
            if tabla is None:
                continue
            anexo = _anexo_de_tabla(tabla, anexo)
            if anexo is None:
                continue
            palabras = _palabras(pagina)
            filas, arrastre, columnas, recogidas = _parsear_pagina(
                tabla, palabras, anexo, i, nombre)

            # La cola de un registro partido entre dos páginas se pega al
            # último que se emitió, que es el de arriba del salto.
            if arrastre:
                if not registros:
                    raise ValueError(f"{nombre} p{i + 1}: hay una cola de "
                                     f"registro sin registro al que pegarla: "
                                     f"{arrastre}")
                anterior = registros[-1]
                if arrastre.get("entidad"):
                    anterior["entidad"] = (f"{anterior['entidad']} "
                                           f"{arrastre['entidad']}").strip()
                if arrastre.get("linea"):
                    completa = f"{arrastre['linea']}".upper()
                    anterior["linea"] = LINEAS.get(completa, anterior["linea"])

            if filas:
                anexos_vistos.add(anexo)
            registros += filas
            sueltas += _palabras_sueltas(palabras, columnas, recogidas, tabla)

    if anexos_vistos != {"I", "II", "III"}:
        raise ValueError(f"No se han encontrado los tres anexos: "
                         f"{sorted(anexos_vistos)}")

    validar(registros, sueltas)
    return registros


if __name__ == "__main__":
    import json
    import sys

    ruta = (sys.argv[1] if len(sys.argv) > 1
            else "data/raw/epas/2026/resolucion-def-EPA2026.pdf")
    datos = parsear_epa_2026(ruta)
    salida = "data/processed/epas/2026/epas_2026.json"
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    print(f"{len(datos)} registros -> {salida}")
