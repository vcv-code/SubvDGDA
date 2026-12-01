"""
parser_eell_PDF_2026.py
=======================
Parser para la resolución definitiva EELL de 2026.

POR QUÉ NO SIRVE EL PARSER BASE. Los anexos cambiaron de significado, y lo
hicieron sin cambiar de número, que es la peor forma de cambiar:

    anexo   2023 / 2024              2026
    -----   --------------------     ----------------------------------------
    I       beneficiarias            ENTIDADES BENEFICIARIAS
    II      desestimadas             SOLICITUDES INADMITIDAS
    III     excluidas                SOLICITUDES DESISTIDAS
    IV      desistidas               SOLICITUDES NO BENEFICIARIAS (sin crédito)

Pasarle el PDF de 2026 al parser base no daría error: produciría mil registros
con el estado equivocado. Las 949 entidades que se quedaron fuera por falta de
presupuesto saldrían marcadas como «desistidas», que es justo lo contrario de
lo que les pasó. De ahí que este parser sea un fichero aparte y no un parámetro.

LA CAPA DE TEXTO DEL PDF ESTÁ ROTA. El documento del Ministerio viene sin tabla
ToUnicode, así que pdfplumber devuelve «(cid:83)(cid:69)...» en vez de letras.
Por suerte el número es el propio carácter en Latin-1, de modo que se recupera
con chr(). Si algún año el PDF viene bien, descifrar() no estorba: solo actúa
cuando encuentra el patrón.

LAS AGRUPACIONES SON NUEVAS. En 2026 varias entidades concurren agrupadas: el
representante recibe el importe total y lo reparte. En el anexo aparecen como
una fila de beneficiaria seguida de una fila por municipio miembro. Los
miembros NO son beneficiarios —no tienen expediente ni puntuación propios—, así
que se guardan dentro del registro del representante, en «es_agrupacion» y
«municipios_agrupacion». Contarlos como entidades infla el número de
beneficiarias de 36 a más de un centenar.

Esos dos nombres de campo, y los de dentro («nombre», «importe_asignado»), no
son los que pediría uno de cero: son los que ya usa el dataset unificado desde
EELL 2025, y con ellos `cargar_dataset.py` rellena las tablas «agrupaciones» y
«agrupacion_miembros» sin tocar nada. Se respetan a propósito, porque lo
contrario sería cambiar código que ya funciona para acomodar a este parser.

QUÉ SE COMPRUEBA ANTES DE DEVOLVER NADA (validar()):
  · los cuatro recuentos que la propia resolución declara (36/112/45/949),
  · que sumen las 1.142 solicitudes registradas,
  · los totales por tramo y que sumen el crédito de 1.950.000,00 €,
  · y que en cada agrupación los importes de los miembros sumen el del
    representante.
Si algo no cuadra, revienta. Un dato mal extraído aquí acaba publicado como
dinero concedido a un ayuntamiento concreto.
"""

import os
import re

import pdfplumber

# Lo que la resolución declara en su propio texto (resuelvo primero a cuarto).
# Son la red de seguridad: si la extracción no da esto, está mal.
DECLARADO = {
    "concedida": 36,
    "excluida": 112,        # «inadmitidas» en la terminología de 2026
    "desistida": 45,
    "no_beneficiaria": 949,
}
SOLICITUDES_REGISTRADAS = 1142
CREDITO_MAXIMO = 1_950_000.00
TOTALES_TRAMO = {1: 868_799.02, 2: 836_165.75, 3: 245_035.23}

# AC2000000818722 · REGAGE26e00055213363 — los dos formatos que conviven en 2026
RE_EXPEDIENTE = re.compile(r"\b(?:AC\d{10,}|REGAGE\d{2}e\d{11,})\b")
# El carácter de control puede ser letra (ayuntamientos: P1204300F) o dígito
# (asociaciones: G06968168). Exigir letra dejaba fuera a las cinco entidades
# del anexo II que no son administraciones.
RE_NIF = re.compile(r"\b[PSGQV]\d{7}[0-9A-J]\b")
RE_IMPORTE = re.compile(r"\d{1,3}(?:\.\d{3})*,\d{2}\s*€")
RE_PORCENTAJE = re.compile(r"\d{1,3},\d{2}\s*%")


def descifrar(texto):
    """Devuelve el texto con los «(cid:N)» convertidos en caracteres.

    El PDF de 2026 no trae tabla ToUnicode. Da la casualidad de que el código
    coincide con el carácter en Latin-1, así que basta chr(). Si el texto viene
    bien, esta función no toca nada.
    """
    if not texto:
        return ""
    return re.sub(r"\(cid:(\d+)\)", lambda m: chr(int(m.group(1))), texto)


def limpiar(celda):
    return re.sub(r"\s+", " ", descifrar(celda)).strip() if celda else ""


def compactar(celda):
    """Une los NIF y expedientes que el PDF parte al ajustar la columna.

    En el anexo IV la columna del NIF es estrecha y el valor sale como
    «P460120 0A»; los expedientes largos salen como «REGAGE26e000551 68082».
    Sin esto no los reconoce ninguna expresión y se pierden casi mil
    registros — que es exactamente lo que pasó la primera vez.
    """
    if not celda or " " not in celda:
        return celda
    junto = celda.replace(" ", "")
    if RE_NIF.fullmatch(junto) or RE_EXPEDIENTE.fullmatch(junto):
        return junto
    return celda


def a_float(texto):
    """'61.409,73 €' -> 61409.73 ; '12,72%' -> 12.72 ; '' -> None"""
    if not texto:
        return None
    t = re.sub(r"[€%\s]", "", texto).replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def a_int(texto):
    t = re.sub(r"\D", "", texto or "")
    return int(t) if t else None


def _paginas_de_anexos(pdf):
    """Primera página de cada anexo, localizando el rótulo «ANEXO N».

    No se fija en el número de página porque cambia de un año a otro; busca el
    rótulo y el título que lo sigue, y así además queda constancia de qué
    significaba cada anexo en esta convocatoria.
    """
    limites = {}
    for i, pagina in enumerate(pdf.pages):
        lineas = descifrar(pagina.extract_text()).split("\n")
        for n, linea in enumerate(lineas):
            m = re.fullmatch(r"\s*ANEXO\s+([IV]+)\s*", linea)
            if not m:
                continue
            titulo = next((x.strip() for x in lineas[n + 1:n + 3] if x.strip()), "")
            limites.setdefault(m.group(1), (i, titulo))
    if set(limites) != {"I", "II", "III", "IV"}:
        raise ValueError(f"No se han encontrado los cuatro anexos: {sorted(limites)}")
    return limites


ESTADO_POR_ANEXO = {"I": "concedida", "II": "excluida",
                    "III": "desistida", "IV": "no_beneficiaria"}


def _anexo_de_tabla(tabla, anterior):
    """A qué anexo pertenece una tabla, mirando su cabecera.

    Clasificar por página no vale: en la página 24 terminan las desistidas y
    empiezan las no beneficiarias, y cuatro ayuntamientos acababan contados
    como lo contrario de lo que les pasó. Las tablas de continuación repiten
    cabecera; cuando no la traen, heredan la de la tabla anterior.
    """
    cabecera = " ".join(limpiar(c) for fila in tabla[:2] for c in fila).upper()
    if "CAUSA INADMISIÓN" in cabecera:
        return "II"
    if "CAUSA DESISTIMIENTO" in cabecera:
        return "III"
    if "NO BENEFICIARIAS" in cabecera or "CRITERIO DESEMPATE" in cabecera:
        return "IV"
    if "ENTIDADES BENEFICIARIAS" in cabecera or "IMPORTE" in cabecera:
        return "I"
    return anterior


def _tablas(pagina):
    """Las tablas de datos de la página, sin la caja de membrete.

    El membrete del Ministerio se detecta por su CONTENIDO y no por ser la
    primera tabla: en varias páginas pdfplumber encuentra además trocitos de
    cabecera partida («TRAMO / POBLACI / ÓN»), y descartar por posición se
    llevaba por delante tablas con datos.
    """
    utiles = []
    for t in pagina.extract_tables():
        if len(t) < 2:
            continue
        texto = " ".join(limpiar(c) for fila in t for c in fila).upper()
        if "SECRETARÍA DE ESTADO" in texto or "AGENDA 2030" in texto:
            continue
        if len(t[0]) < 3:          # columnas sueltas de una cabecera partida
            continue
        utiles.append(t)
    return utiles


# =========================
# ANEXO I — BENEFICIARIAS
# =========================

def _parsear_beneficiarias(tablas, nombre_pdf):
    registros = []
    tramo = None
    pendiente = None          # beneficiaria a la espera de sus miembros
    texto_miembros = []
    en_agrupacion = [False]   # lista para poder tocarla desde cerrar()

    def cerrar():
        """Vuelca la beneficiaria pendiente con los miembros que le sigan."""
        if pendiente is None:
            return
        miembros, vistos = [], set()
        for trozo in texto_miembros:
            for nif, nombre, importe in re.findall(
                    rf"({RE_NIF.pattern})\s+(.+?)\s+({RE_IMPORTE.pattern})", trozo):
                clave = (nif, a_float(importe))
                if clave in vistos:
                    continue
                vistos.add(clave)
                miembros.append({"cif": nif,
                                 "nombre": re.sub(r"\s+", " ", nombre).strip(),
                                 "importe_asignado": a_float(importe)})
        if miembros:
            pendiente["es_agrupacion"] = True
            pendiente["municipios_agrupacion"] = miembros
        registros.append(pendiente)

    for i, tabla in tablas:
            # pdfplumber devuelve los miembros de una agrupación DOS veces: en
            # una celda fusionada de la tabla principal, en su sitio, y además
            # como tabla suelta al final de la página. Las sueltas llegan
            # después de haber leído ya la beneficiaria siguiente, así que sus
            # miembros se le pegaban a quien no era. Se descartan: lo que
            # contienen ya está en la celda fusionada, y si alguna vez no
            # estuviera, la suma por agrupación de validar() lo cantaría.
            plano = " ".join(limpiar(c) for fila in tabla for c in fila)
            if not RE_EXPEDIENTE.search(plano) and "BENEFICIARIAS" not in plano.upper():
                continue
            for fila in tabla:
                celdas = [compactar(limpiar(c)) for c in fila]
                texto = " ".join(c for c in celdas if c)
                if not texto:
                    continue

                m = re.search(r"ENTIDADES BENEFICIARIAS,\s*TRAMO\s*(\d)", texto)
                if m:
                    # Solo anota el tramo. NO cierra la beneficiaria pendiente:
                    # esta cabecera se repite al principio de cada página, y
                    # cerrar aquí dejaba fuera a los miembros de la agrupación
                    # que continúan en la página siguiente.
                    tramo = int(m.group(1))
                    continue
                if texto.startswith("Nº EXPEDIENTE") or texto.startswith("COFINANCIACIÓN"):
                    continue
                if "TOTAL" in texto and "TRAMO" in texto and not RE_EXPEDIENTE.search(texto):
                    continue

                exp = RE_EXPEDIENTE.search(texto)
                if exp:
                    cerrar()
                    texto_miembros = []
                    en_agrupacion[0] = False
                    no_vacias = [c for c in celdas if c]
                    nifs = RE_NIF.findall(texto)
                    importes = RE_IMPORTE.findall(texto)
                    pct = RE_PORCENTAJE.search(texto)
                    # entidad = la celda larga que no es expediente ni NIF ni cifra
                    entidad = max(
                        (c for c in no_vacias
                         if not RE_EXPEDIENTE.fullmatch(c) and not RE_NIF.fullmatch(c)
                         and not RE_IMPORTE.fullmatch(c) and not RE_PORCENTAJE.fullmatch(c)
                         and not c.isdigit()),
                        key=len, default="")
                    sueltos = [c for c in no_vacias if c.isdigit()]
                    pendiente = {
                        "num_expediente": exp.group(0),
                        "entidad": entidad,
                        "cif": nifs[0] if nifs else None,
                        "puntos": float(sueltos[1]) if len(sueltos) > 1 else None,
                        "importe": a_float(importes[0]) if importes else None,
                        "causa_exclusion": None,
                        "estado": "concedida",
                        "tramo": tramo,
                        "cofinanciacion": a_float(pct.group(0)) if pct else None,
                        "actuaciones": int(sueltos[0]) if sueltos else None,
                        "orden": int(sueltos[2]) if len(sueltos) > 2 else None,
                        # El anexo I no trae columna de desempate; va a None
                        # para que todos los registros tengan la misma forma.
                        "criterio_desempate": None,
                        "es_agrupacion": False,
                        "municipios_agrupacion": None,
                        "_meta": {"pagina": i + 1, "pdf": nombre_pdf, "anexo": "I"},
                    }
                elif pendiente is not None:
                    # Solo se recogen miembros DESPUÉS de la frase que los
                    # introduce. Sin esta condición, una beneficiaria que no
                    # va agrupada se quedaba con las filas de la agrupación
                    # siguiente y su importe dejaba de cuadrar.
                    if "Representante único de la agrupación" in texto:
                        en_agrupacion[0] = True
                    elif en_agrupacion[0]:
                        texto_miembros.append(texto)
    cerrar()
    return registros


# =========================
# ANEXOS II, III y IV
# =========================

def _parsear_listado(tablas, estado, nombre_pdf, anexo, con_causa):
    registros = []
    for i, tabla in tablas:
            for fila in tabla:
                celdas = [compactar(limpiar(c)) for c in fila]
                no_vacias = [c for c in celdas if c]
                texto = " ".join(no_vacias)
                # Una fila de datos se reconoce por llevar NIF; las cabeceras
                # no lo llevan. Filtrar además por el texto descartaba las once
                # solicitudes «Sin Nº de expediente» —las presentadas fuera de
                # plazo—, porque la frase contiene la palabra «expediente».
                nif = RE_NIF.search(texto)
                if not nif:
                    continue
                exp = RE_EXPEDIENTE.search(texto)
                # El anexo II trae varias filas «Sin Nº de expediente»: son
                # solicitudes presentadas fuera de plazo, que no llegaron a
                # tener número. Se guardan igual, con el expediente a None.
                i_nif = next(x for x, c in enumerate(no_vacias) if RE_NIF.fullmatch(c))
                entidad = no_vacias[i_nif + 1] if len(no_vacias) > i_nif + 1 else ""

                reg = {
                    "num_expediente": exp.group(0) if exp else None,
                    "entidad": entidad,
                    "cif": nif.group(0),
                    "puntos": None,
                    "importe": None,
                    "causa_exclusion": None,
                    "estado": estado,
                    # TODOS los registros llevan las mismas claves, aunque en
                    # muchos vayan a None. Los anexos traen columnas distintas
                    # —el II y el III dan causa, el IV da tramo y puntos— y si
                    # cada uno dejara fuera las suyas, el JSON tendría tres
                    # formas de registro distintas. Nada fallaría al leerlo,
                    # porque el pipeline usa `.get()`, y justo por eso conviene:
                    # un `None` explícito dice «aquí no hay dato» y una clave
                    # ausente no se distingue de un error de extracción.
                    "tramo": None,
                    "cofinanciacion": None,
                    "actuaciones": None,
                    "orden": None,
                    "criterio_desempate": None,
                    # Ninguna solicitud no concedida figura como agrupación en
                    # los anexos II a IV, pero los campos van siempre: el
                    # dataset unificado los espera en todos los registros.
                    "es_agrupacion": False,
                    "municipios_agrupacion": None,
                    "_meta": {"pagina": i + 1, "pdf": nombre_pdf, "anexo": anexo},
                }
                if con_causa:
                    reg["causa_exclusion"] = no_vacias[-1] if len(no_vacias) > i_nif + 2 else None
                else:
                    resto = no_vacias[i_nif + 2:]
                    tramo = next((c for c in resto if re.fullmatch(r"T[123]", c)), None)
                    pct = RE_PORCENTAJE.search(texto)
                    cifras = [c for c in resto if c.isdigit()]
                    reg.update({
                        "tramo": int(tramo[1]) if tramo else None,
                        "cofinanciacion": a_float(pct.group(0)) if pct else None,
                        "actuaciones": int(cifras[0]) if cifras else None,
                        "puntos": float(cifras[1]) if len(cifras) > 1 else None,
                        "orden": int(cifras[2]) if len(cifras) > 2 else None,
                        "criterio_desempate": (no_vacias[-1]
                                               if "COFINANCIAC" in no_vacias[-1].upper() else None),
                    })
                registros.append(reg)
    return registros


# =========================
# VALIDACIÓN
# =========================

def validar(registros):
    """Comprueba la extracción contra lo que la resolución declara de sí misma.

    Lanza ValueError con el detalle. Es deliberado que no avise y siga: estos
    datos acaban publicados diciendo cuánto recibió cada ayuntamiento.
    """
    from collections import Counter
    fallos = []

    recuento = Counter(r["estado"] for r in registros)
    for estado, esperado in DECLARADO.items():
        if recuento[estado] != esperado:
            fallos.append(f"{estado}: {recuento[estado]} extraídas, la resolución dice {esperado}")

    if len(registros) != SOLICITUDES_REGISTRADAS:
        fallos.append(f"total {len(registros)}, la resolución registra {SOLICITUDES_REGISTRADAS}")

    concedidas = [r for r in registros if r["estado"] == "concedida"]
    for tramo, esperado in TOTALES_TRAMO.items():
        suma = round(sum(r["importe"] or 0 for r in concedidas if r.get("tramo") == tramo), 2)
        if abs(suma - esperado) > 0.01:
            fallos.append(f"tramo {tramo}: suma {suma:,.2f} €, el anexo dice {esperado:,.2f} €")

    total = round(sum(r["importe"] or 0 for r in concedidas), 2)
    if abs(total - CREDITO_MAXIMO) > 0.01:
        fallos.append(f"total concedido {total:,.2f} €, el crédito es {CREDITO_MAXIMO:,.2f} €")

    # En una agrupación, lo que reciben los miembros ha de sumar lo que cobra
    # el representante. Es la comprobación que detecta un importe mal leído.
    for r in concedidas:
        miembros = r.get("municipios_agrupacion")
        if not miembros:
            continue
        suma = round(sum(m["importe_asignado"] or 0 for m in miembros), 2)
        if abs(suma - (r["importe"] or 0)) > 0.01:
            fallos.append(f"{r['entidad'][:40]}: miembros suman {suma:,.2f} €, "
                          f"concedido {r['importe']:,.2f} €")

    sin_cif = [r for r in registros if not r["cif"]]
    if sin_cif:
        fallos.append(f"{len(sin_cif)} registros sin CIF")

    if fallos:
        raise ValueError("La extracción no cuadra con la resolución:\n  - "
                         + "\n  - ".join(fallos))
    return True


def parsear_eell_2026(ruta_pdf):
    nombre = os.path.basename(ruta_pdf)
    with pdfplumber.open(ruta_pdf) as pdf:
        _paginas_de_anexos(pdf)   # comprueba que están los cuatro anexos
        por_anexo = {"I": [], "II": [], "III": [], "IV": []}
        actual = None
        for i, pagina in enumerate(pdf.pages):
            for tabla in _tablas(pagina):
                actual = _anexo_de_tabla(tabla, actual)
                if actual:
                    por_anexo[actual].append((i, tabla))

        registros = (
            _parsear_beneficiarias(por_anexo["I"], nombre)
            + _parsear_listado(por_anexo["II"], "excluida", nombre, "II", True)
            + _parsear_listado(por_anexo["III"], "desistida", nombre, "III", True)
            + _parsear_listado(por_anexo["IV"], "no_beneficiaria", nombre, "IV", False)
        )
    validar(registros)
    return registros


if __name__ == "__main__":
    import json
    import sys

    ruta = sys.argv[1] if len(sys.argv) > 1 else "data/raw/eell/2026/resolucion-def-EELL2026.pdf"
    datos = parsear_eell_2026(ruta)
    salida = "data/processed/eell/2026/resolucion-def-EELL2026.json"
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    print(f"{len(datos)} registros -> {salida}")
