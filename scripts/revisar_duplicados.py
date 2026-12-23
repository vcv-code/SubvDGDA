#!/usr/bin/env python3
"""
revisar_duplicados.py — Busca entidades que probablemente sean la misma.

Los datos vienen del BOE tal cual se publican, y ahí aparecen erratas y
variantes que hacen que una misma entidad se cuente como varias: el CIF con
dos dígitos transpuestos, el nombre en catalán un año y castellanizado al
siguiente, un año sin CIF...

Cuando eso pasa, la entidad no sale en el resumen conjunto y los recuentos de
«recurrentes» la infravaloran.

Este script NO corrige nada. Solo lista lo sospechoso para revisarlo a mano
contra fuentes oficiales (INE para municipios, registro de asociaciones para
las protectoras). Corregir un CIF sin autoridad para hacerlo sería inventar.

Uso:
    python3 scripts/revisar_duplicados.py
"""
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).parent.parent


def _cfg(*nombres, defecto):
    for n in nombres:
        v = os.environ.get(n)
        if v:
            return v
    return defecto


# Provincia según los dos dígitos que siguen a la letra en el CIF de un
# ayuntamiento (P + 2 dígitos de provincia + 3 de municipio + control).
PROVINCIAS = {
    '01': ('Álava', 'País Vasco'),            '02': ('Albacete', 'Castilla-La Mancha'),
    '03': ('Alicante', 'Comunidad Valenciana'), '04': ('Almería', 'Andalucía'),
    '05': ('Ávila', 'Castilla y León'),       '06': ('Badajoz', 'Extremadura'),
    '07': ('Baleares', 'Illes Balears'),      '08': ('Barcelona', 'Cataluña'),
    '09': ('Burgos', 'Castilla y León'),      '10': ('Cáceres', 'Extremadura'),
    '11': ('Cádiz', 'Andalucía'),             '12': ('Castellón', 'Comunidad Valenciana'),
    '13': ('Ciudad Real', 'Castilla-La Mancha'), '14': ('Córdoba', 'Andalucía'),
    '15': ('A Coruña', 'Galicia'),            '16': ('Cuenca', 'Castilla-La Mancha'),
    '17': ('Girona', 'Cataluña'),             '18': ('Granada', 'Andalucía'),
    '19': ('Guadalajara', 'Castilla-La Mancha'), '20': ('Gipuzkoa', 'País Vasco'),
    '21': ('Huelva', 'Andalucía'),            '22': ('Huesca', 'Aragón'),
    '23': ('Jaén', 'Andalucía'),              '24': ('León', 'Castilla y León'),
    '25': ('Lleida', 'Cataluña'),             '26': ('La Rioja', 'La Rioja'),
    '27': ('Lugo', 'Galicia'),                '28': ('Madrid', 'Comunidad de Madrid'),
    '29': ('Málaga', 'Andalucía'),            '30': ('Murcia', 'Región de Murcia'),
    '31': ('Navarra', 'Navarra'),             '32': ('Ourense', 'Galicia'),
    '33': ('Asturias', 'Asturias'),           '34': ('Palencia', 'Castilla y León'),
    '35': ('Las Palmas', 'Canarias'),         '36': ('Pontevedra', 'Galicia'),
    '37': ('Salamanca', 'Castilla y León'),   '38': ('S. C. Tenerife', 'Canarias'),
    '39': ('Cantabria', 'Cantabria'),         '40': ('Segovia', 'Castilla y León'),
    '41': ('Sevilla', 'Andalucía'),           '42': ('Soria', 'Castilla y León'),
    '43': ('Tarragona', 'Cataluña'),          '44': ('Teruel', 'Aragón'),
    '45': ('Toledo', 'Castilla-La Mancha'),   '46': ('Valencia', 'Comunidad Valenciana'),
    '47': ('Valladolid', 'Castilla y León'),  '48': ('Bizkaia', 'País Vasco'),
    '49': ('Zamora', 'Castilla y León'),      '50': ('Zaragoza', 'Aragón'),
    '51': ('Ceuta', 'Ceuta'),                 '52': ('Melilla', 'Melilla'),
}

# Palabras que no distinguen a una entidad de otra: aparecen en casi todas y
# varían de forma (idioma, abreviatura) sin cambiar de quién se habla.
RUIDO = {
    'ASOCIACION', 'ASSOCIACIO', 'ASOC', 'ASSOC', 'ACAD',
    'PROTECTORA', 'PROTECTORAS', 'PROTECCIO', 'PROTECCION',
    'ANIMALES', 'ANIMALS', 'ANIMAL',
    'SOCIEDAD', 'SOCIETAT', 'FUNDACION', 'FUNDACIO',
    'AYUNTAMIENTO', 'AJUNTAMENT', 'CONCELLO', 'UDALA', 'AYTO',
    'DE', 'DEL', 'LA', 'EL', 'LOS', 'LAS', 'Y', 'I', 'E',
}


def clave_ccaa(nombre):
    """Reduce el nombre de una comunidad a algo comparable.

    Las fuentes usan tanto la forma corta como la oficial —«Asturias» y
    «Principado de Asturias», «Navarra» y «Comunidad Foral de Navarra»— y
    compararlas literalmente daba 53 avisos falsos de 53.
    """
    t = sin_tildes(nombre or '').upper()
    for sobra in ('PRINCIPADO DE', 'COMUNIDAD FORAL DE', 'CIUDAD AUTONOMA DE',
                  'COMUNIDAD DE', 'COMUNIDAD', 'REGION DE', 'ISLAS', 'ILLES',
                  'PAIS', 'LA ', 'EL '):
        t = t.replace(sobra, ' ')
    return ' '.join(t.split())


def sin_tildes(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto)
                   if unicodedata.category(c) != 'Mn')


def normalizar(nombre):
    """Reduce el nombre a lo que de verdad identifica a la entidad.

    Quita tildes, colapsa consonantes dobles —«Associació» y «Asociación» solo
    se distinguen en eso— y retira las palabras genéricas que aparecen en casi
    todos los nombres. Lo que queda es el núcleo comparable.
    """
    t = sin_tildes(nombre).upper()
    t = re.sub(r'[^A-Z0-9 ]', ' ', t)
    t = re.sub(r'([A-Z])\1+', r'\1', t)          # SS → S, LL → L, RR → R
    palabras = [p for p in t.split() if p and p not in RUIDO]
    return ' '.join(sorted(palabras))


def diferencia_cif(a, b):
    """Describe en qué se parecen dos CIF, si es que se parecen."""
    if not a or not b or len(a) != len(b):
        return None
    distintos = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    if len(distintos) == 1:
        return f"un solo carácter distinto (posición {distintos[0] + 1}: {a[distintos[0]]}/{b[distintos[0]]})"
    if len(distintos) == 2:
        i, j = distintos
        if a[i] == b[j] and a[j] == b[i]:
            return f"dos dígitos transpuestos ({a[i]} y {a[j]})"
        return "dos caracteres distintos"
    return None


def cargar_env():
    """Carga docker/.env en el entorno.

    Hace falta porque este script se ejecuta desde el anfitrión, no dentro del
    contenedor: `backend/app/db.py` ya apunta a 127.0.0.1:3307 por defecto,
    pero la contraseña real vive en el .env y no está en el entorno.
    """
    env = RAIZ / 'docker' / '.env'
    if not env.exists():
        sys.exit("ERROR: falta docker/.env — ejecuta 'bash install.sh'.")
    for linea in env.read_text(encoding='utf-8').splitlines():
        linea = linea.strip()
        if not linea or linea.startswith('#') or '=' not in linea:
            continue
        clave, valor = linea.split('=', 1)
        os.environ.setdefault(clave.strip(), valor.strip())


def cargar():
    """Lee entidades y sus años desde la base de datos."""
    cargar_env()
    sys.path.insert(0, str(RAIZ))
    from backend.app.db import SessionLocal
    from backend.app.models import Beneficiario, Solicitud, Convocatoria

    db = SessionLocal()
    try:
        filas = (
            db.query(
                Beneficiario.id_benef, Beneficiario.cif, Beneficiario.nombre,
                Beneficiario.tipo_benef, Convocatoria.anio_convocatoria,
                Convocatoria.tipo_convoc, Solicitud.ccaa,
            )
            .join(Solicitud, Solicitud.id_benef == Beneficiario.id_benef)
            .join(Convocatoria, Convocatoria.id_convoc == Solicitud.id_convoc)
            .all()
        )
    finally:
        db.close()

    entidades = {}
    for id_b, cif, nombre, tipo_b, anio, tipo_c, ccaa in filas:
        e = entidades.setdefault(id_b, {
            'cif': cif, 'nombre': nombre, 'tipo': tipo_b,
            'anios': set(), 'ccaas': set(), 'solicitudes': 0,
        })
        e['anios'].add(anio)
        if ccaa:
            e['ccaas'].add(ccaa)
        e['solicitudes'] += 1
    return entidades


def posibles_duplicados(entidades):
    """Entidades del MISMO tipo cuyo nombre normalizado coincide.

    Se agrupa por tipo a propósito: al retirar las palabras genéricas, «Asociación
    Protectora de Berja» y «Ayuntamiento de Berja» se reducen ambas a «BERJA» y
    parecerían la misma. Son entidades distintas del mismo pueblo, y sin esta
    separación la lista se llenaba de avisos falsos.

    También se descartan las claves demasiado cortas: un nombre que solo contiene
    palabras genéricas se queda casi vacío al normalizar y agruparía cosas sin
    relación.
    """
    grupos = defaultdict(list)
    for id_b, e in entidades.items():
        clave = normalizar(e['nombre'])
        if len(clave) < 5:
            continue
        grupos[(e['tipo'], clave)].append((id_b, e))
    return {k: v for k, v in grupos.items() if len(v) > 1}


def sin_cif(entidades):
    return [(i, e) for i, e in entidades.items() if not e['cif']]


def provincia_incoherente(entidades):
    """Ayuntamientos cuyo CIF apunta a una comunidad distinta de la declarada."""
    fuera = []
    for i, e in entidades.items():
        cif = e['cif'] or ''
        if not cif.upper().startswith('P') or len(cif) < 3:
            continue
        datos = PROVINCIAS.get(cif[1:3])
        if not datos:
            continue
        prov, ccaa_cif = datos
        for ccaa in e['ccaas']:
            if clave_ccaa(ccaa) != clave_ccaa(ccaa_cif):
                fuera.append((i, e, prov, ccaa_cif, ccaa))
                break
    return fuera


# Fichero del INE con los 8.132 municipios y su provincia. Es OPCIONAL: sin él
# el resto del informe funciona igual. Se descarga de www.ine.es (Relación de
# municipios y códigos por comunidades autónomas y provincias) y NO se versiona.
INE_MUNICIPIOS = Path(os.environ.get(
    "INE_MUNICIPIOS", RAIZ / "data/raw/ine/diccionario_municipios.xlsx"))


def municipios_por_provincia():
    """Nombre de municipio normalizado → provincias del INE donde existe.

    IMPORTANTE: no se usa para traducir el CIF a un nombre. Los tres dígitos de
    municipio del CIF los asigna Hacienda y NO son el código del INE —se
    comprobó con cuatro casos verificados y solo coincidían dos—. Lo que sí es
    fiable son los dos dígitos de provincia, así que la comprobación va al
    revés: se busca el nombre en el INE y se mira si alguna de sus provincias
    coincide con la del CIF.
    """
    if not INE_MUNICIPIOS.exists():
        return None
    try:
        import openpyxl
    except ImportError:
        return None
    wb = openpyxl.load_workbook(INE_MUNICIPIOS, read_only=True)
    idx = defaultdict(set)
    for f in wb.active.iter_rows(min_row=3, values_only=True):
        if not f or not f[1] or not f[4]:
            continue
        cpro, bruto = str(f[1]).zfill(2), str(f[4])
        variantes = [bruto]
        if ',' in bruto:                       # «Cuervo de Sevilla, El»
            base, art = [x.strip() for x in bruto.split(',', 1)]
            variantes += [f"{art} {base}", base]
        for v in variantes:
            for parte in v.split('/'):         # nombres bilingües
                idx[sin_tildes(parte).upper().strip()].add(cpro)
    wb.close()
    return idx


def un_cif_dos_entidades():
    """Un mismo CIF usado por DOS entidades distintas en el mismo documento.

    Es el control que faltaba, y el que habría cazado el caso de Carlet.

    No se puede mirar en la base de datos: ahí las solicitudes ya cuelgan de
    un único beneficiario por CIF, así que el segundo nombre se ha perdido
    antes de llegar. Hay que mirar los JSON intermedios, que conservan el
    nombre tal y como lo publicó cada resolución.

    Tampoco vale fijarse solo en que el CIF se repita: una entidad puede
    presentar dos solicitudes el mismo año —en EPA 2026 eso es la causa de
    exclusión nº 3— y eso es legítimo. Lo que delata el fallo es que el CIF
    se repita con DOS NOMBRES que no son el mismo.
    """
    procesados = RAIZ / 'data' / 'processed'
    if not procesados.exists():
        return None

    hallazgos = []
    for ruta in sorted(procesados.rglob('*.json')):
        try:
            datos = json.loads(ruta.read_text(encoding='utf-8'))
        except (ValueError, OSError):
            continue
        if not isinstance(datos, list):
            continue

        por_cif = defaultdict(list)
        for r in datos:
            if isinstance(r, dict) and r.get('cif') and r.get('entidad'):
                por_cif[r['cif']].append(
                    (r.get('num_expediente'), r['entidad'])
                )

        for cif, filas in por_cif.items():
            claves = {normalizar(nombre) for _, nombre in filas}
            if len(claves) > 1:
                hallazgos.append((ruta.relative_to(RAIZ), cif, sorted(filas)))
    return hallazgos


def cif_con_forma_rara():
    """Apartado 6: CIF que no tienen forma de CIF, o que no pasan el dígito de control.

    El control que faltaba, y el que habría cazado a la asociación de Daimiel
    sin que avisara nadie. Los apartados anteriores buscan **un CIF con dos
    entidades**; este busca lo contrario, **una entidad con dos CIF**, que es
    como se ve desde fuera un carácter de más: `G67946921s` frente a
    `G67946921` son dos valores distintos y nada los relacionaba, así que la
    asociación salía partida en dos fichas y nadie lo notaba.

    Va por orden de solidez, de lo más barato a lo más caro:

      a) ¿tiene FORMA de CIF?        letra + 7 dígitos + control
      b) ¿pasa el DÍGITO de control? aritmética, sin consultar nada

    Lo que este control NO puede decir es si un CIF bien formado pertenece a
    quien dice pertenecer. Para eso hay que ir a la BDNS, y eso no se
    automatiza aquí a propósito.
    """
    FORMA = re.compile(r"^[A-Z]\d{7}[0-9A-J]$")

    def digito_ok(cif):
        suma = 0
        for i, d in enumerate(cif[1:8]):
            n = int(d)
            if i % 2 == 0:            # posiciones impares: 1.ª, 3.ª, 5.ª, 7.ª
                n *= 2
                n = n // 10 + n % 10
            suma += n
        esperado = (10 - suma % 10) % 10
        return cif[8] in (str(esperado), "JABCDEFGHI"[esperado])

    # Los parsers de EPA 2024 y 2025 dejan en el JSON intermedio la fila de
    # TOTALES del pie de la tabla, con el importe metido donde va el nombre o
    # el expediente. El unificador ya las descarta y NO llegan al dataset, pero
    # aquí aparecían como «CIF mal formado» y parecían un fallo. Se separan
    # para que se vean sin dar la alarma.
    sin_forma, sin_digito, restos = [], [], []
    for ruta in sorted(Path("data/processed").rglob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        registros = datos if isinstance(datos, list) else datos.get("datos", [])
        if not isinstance(registros, list):
            continue
        for r in registros:
            if not isinstance(r, dict):
                continue
            cif = (r.get("cif") or "").strip()
            if not cif:
                continue
            # `or ""` y no `r.get("entidad", "")`: hay registros con la clave
            # presente y su valor a None, que no es lo mismo que ausente.
            quien = (cif, r.get("entidad") or "", ruta.name)
            if cif.strip(". ").upper() in ("TOTAL", "TOTALES"):
                restos.append(quien)
            elif not FORMA.match(cif):
                sin_forma.append(quien)
            elif not digito_ok(cif):
                sin_digito.append(quien)
    return sin_forma, sin_digito, restos


def _ya_reasignadas():
    """Expedientes a los que el pipeline ya les cambia el CIF.

    Sirve para no volver a avisar de lo que está resuelto: estos JSON son el
    origen y siguen trayendo el CIF equivocado para siempre, porque la
    corrección vive en el unificador y no se escribe sobre la fuente.
    """
    try:
        sys.path.insert(0, str(RAIZ))
        from scripts.data_processing.unificar_datasets import CIF_DE_OTRO
    except ImportError:
        return set()
    return {expediente for _, _, expediente in CIF_DE_OTRO}


def main():
    entidades = cargar()
    print(f"Entidades analizadas: {len(entidades)}\n")

    dups = posibles_duplicados(entidades)
    print("═" * 78)
    print(f"1. POSIBLES DUPLICADOS — mismo nombre, CIF distinto  ({len(dups)} grupos)")
    print("═" * 78)
    for clave in sorted(dups, key=lambda k: (k[0], k[1])):
        grupo = sorted(dups[clave], key=lambda x: (x[1]['cif'] or ''))
        print()
        for _, e in grupo:
            anios = ', '.join(str(a) for a in sorted(e['anios']))
            print(f"  {(e['cif'] or 'SIN CIF'):<12} {e['nombre'][:46]:<48} {anios}")
        cifs = [e['cif'] for _, e in grupo if e['cif']]
        for a, b in zip(cifs, cifs[1:]):
            d = diferencia_cif(a, b)
            if d:
                print(f"  {'':12} → {d}")

    faltan = sin_cif(entidades)
    print()
    print("═" * 78)
    print(f"2. ENTIDADES SIN CIF  ({len(faltan)})")
    print("═" * 78)
    for _, e in sorted(faltan, key=lambda x: x[1]['nombre']):
        print(f"  {e['nombre'][:52]:<54} {', '.join(str(a) for a in sorted(e['anios']))}")

    incoh = provincia_incoherente(entidades)
    print()
    print("═" * 78)
    print(f"3. AYUNTAMIENTOS: EL CIF NO CUADRA CON LA COMUNIDAD  ({len(incoh)})")
    print("═" * 78)
    print("  El CIF de un ayuntamiento lleva la provincia en sus dos primeros")
    print("  dígitos. Si no coincide con la comunidad declarada, uno de los dos")
    print("  campos está mal — o el nombre corresponde a otro municipio.\n")
    for _, e, prov, ccaa_cif, ccaa in sorted(incoh, key=lambda x: x[1]['nombre']):
        print(f"  {e['nombre'][:40]:<42} {e['cif']}")
        print(f"  {'':42} CIF dice {prov} ({ccaa_cif}) · el dato dice {ccaa}")

    ine = municipios_por_provincia()
    print()
    print("═" * 78)
    if ine is None:
        print("4. MUNICIPIOS MAL ETIQUETADOS — no comprobado")
        print("═" * 78)
        print(f"  Falta el fichero del INE en {INE_MUNICIPIOS}")
        print("  (o la librería openpyxl). Es opcional: sin él no se puede")
        print("  comprobar si el nombre de un municipio cuadra con la provincia")
        print("  de su CIF, que es lo que detecta los mal etiquetados.")
    else:
        PREFIJOS = ('AYUNTAMIENTO DE ', 'AJUNTAMENT DE ', 'CONCELLO DE ', 'AYUNTAMIENTO ',
                    'AJUNTAMENT ', 'CONCELLO ', 'AYTO DE ', 'AYTO ', 'AGRUPACION DEL ',
                    'AGRUPACION DE ', 'AGRUPACION ', 'MANCOMUNIDAD DE ', 'MANCOMUNIDAD ')
        sospechosos, sin_hallar = [], 0
        for _, e in entidades.items():
            cif = (e['cif'] or '').upper()
            if e['tipo'] != 'entidad_local' or not re.match(r'^P\d{7}', cif):
                continue
            nombre = sin_tildes(e['nombre']).upper()
            for pre in PREFIJOS:
                nombre = nombre.replace(pre, ' ')
            nombre = ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', nombre).split())
            provs = ine.get(nombre)
            if not provs:
                sin_hallar += 1
                continue
            if cif[1:3] not in provs:
                sospechosos.append((e, cif[1:3], sorted(provs)))

        print(f"4. MUNICIPIOS MAL ETIQUETADOS  ({len(sospechosos)} sospechosos)")
        print("═" * 78)
        print(f"  Nombre no encontrado en el INE (abreviado o agrupación): {sin_hallar}\n")
        for e, cpro, provs in sorted(sospechosos, key=lambda x: x[0]['nombre']):
            p_cif = PROVINCIAS.get(cpro, ('?', '?'))[0]
            otras = ', '.join(PROVINCIAS.get(x, ('?',))[0] for x in provs)
            print(f"  {e['cif']}  {e['nombre'][:38]:<40}")
            print(f"  {'':12}  CIF dice {p_cif} · el municipio está en {otras}")
        print()
        print("  Ojo: un nombre abreviado da falso positivo (p. ej. «Burguillos»")
        print("  por «Burguillos de Toledo»), y hay municipios que cambiaron de")
        print("  provincia conservando su CIF antiguo, como Gátova.")

    dos = un_cif_dos_entidades()
    print()
    print("═" * 78)
    if dos is None:
        print("5. UN CIF, DOS ENTIDADES — no comprobado")
        print("═" * 78)
        print("  Falta data/processed/. Esta comprobación lee los JSON")
        print("  intermedios, no la base de datos: en la base, las dos")
        print("  solicitudes ya cuelgan del mismo beneficiario y el segundo")
        print("  nombre se ha perdido antes de llegar.")
    else:
        print(f"5. UN CIF, DOS ENTIDADES EN EL MISMO AÑO  ({len(dos)})")
        print("═" * 78)
        print("  Dos nombres distintos compartiendo CIF dentro de una misma")
        print("  resolución. Que una entidad presente dos solicitudes es")
        print("  legítimo; que las presenten dos entidades DISTINTAS con el")
        print("  mismo CIF significa que una de las dos lo lleva mal.\n")
        resueltas = _ya_reasignadas()
        for ruta, cif, filas in dos:
            marca = "  ← ya corregido en el pipeline" if any(
                e in resueltas for e, _ in filas) else ""
            print(f"  {cif}  ({ruta}){marca}")
            for expediente, nombre in filas:
                senal = " ←" if expediente in resueltas else ""
                print(f"  {'':12}  {str(expediente):<18} {nombre[:48]}{senal}")
        print()
        print("  Ojo: salen también las variantes de grafía de una misma")
        print("  entidad (tildes, espacios duros). Las que importan son las")
        print("  que nombran a dos entidades de verdad distintas.")
        print()
        print("  Los JSON de data/processed/ son el origen y conservan el CIF")
        print("  equivocado siempre: la corrección vive en CIF_DE_OTRO, dentro")
        print("  de unificar_datasets.py. Por eso se marcan las ya resueltas.")

    # ── 6. CIF que no tienen forma de CIF ────────────────────────────────
    sin_forma, sin_digito, restos = cif_con_forma_rara()
    print()
    print("=" * 78)
    print("6. CIF MAL FORMADOS")
    print("=" * 78)
    if not sin_forma and not sin_digito:
        print("  Ninguno: todos los CIF tienen forma válida y pasan el dígito")
        print("  de control.")
    else:
        for titulo, lista in (("Sin forma de CIF", sin_forma),
                              ("Dígito de control incorrecto", sin_digito)):
            if not lista:
                continue
            print(f"\n  {titulo}: {len(lista)}")
            for cif, entidad, fichero in sorted(set(lista)):
                print(f"    {cif:14} {entidad[:46]:48} {fichero}")
        print()
        print("  Un carácter de más parte a la entidad en dos fichas y nadie lo")
        print("  nota: los dos valores son distintos y nada los relaciona. Antes")
        print("  de corregir, comprobar el CIF bueno en la BDNS:")
        print("    concesiones/busqueda?nifCif=<CIF>")
        print("  La corrección va en CIF_CORREGIDO, en unificar_datasets.py.")
        print()
        print("  Excepción conocida: los DNI de personas físicas salen del BOE")
        print("  censurados (7525****L). No tienen forma de CIF y está bien que")
        print("  no la tengan: eso no se corrige.")

    if restos:
        print()
        print(f"  Restos del pie de tabla del origen: {len(restos)} (NO son un fallo)")
        for cif, entidad, fichero in sorted(set(restos)):
            print(f"    {cif:14} {entidad[:46]:48} {fichero}")
        print("  Son las filas de TOTALES de la resolución, que el parser deja en")
        print("  el JSON intermedio. El unificador ya las descarta: no llegan al")
        print("  dataset. Se listan solo para que no se confundan con un fallo.")

    print()
    print("─" * 78)
    print("Nada de esto se corrige automáticamente: hay que comprobarlo contra")
    print("fuentes oficiales (INE para municipios, registro de asociaciones para")
    print("las protectoras) antes de tocar un solo dato.")


if __name__ == '__main__':
    main()
