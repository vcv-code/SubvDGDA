"""
alias_busqueda.py
Calcula el «alias de búsqueda» de una entidad local: la otra forma oficial de
su municipio, cuando el INE lo publica en dos lenguas.

POR QUÉ EXISTE
--------------
El BOE publica cada ayuntamiento con UNA de sus formas oficiales, y no siempre
la misma: unas veces la castellana («AYUNTAMIENTO DE MOGENTE») y otras la
valenciana («AJUNTAMENT DE SAGUNT»). Quien busca por la otra no encuentra
nada, porque no es cuestión de acentos —eso ya lo resuelve la collation de la
columna— sino de palabras distintas. Medido sobre esta base: de 25
ayuntamientos con municipio de dos nombres oficiales, 18 no aparecían al
teclear la otra forma y 5 devolvían UNA ENTIDAD DISTINTA, que es peor porque
parece que ha encontrado algo: «Alacant» traía Sant Joan d'Alacant en vez del
Ayuntamiento de Alicante, «Montcada» traía Montcada i Reixac en vez del
Moncada valenciano, y «Xilxes», «Montroy» y «Llucena» traían una protectora
del mismo pueblo en vez de su ayuntamiento.

QUÉ NO HACE
-----------
No toca el nombre que se muestra. El nombre publicado sigue siendo
literalmente el de la fuente; el alias es un campo aparte que solo se usa para
*encontrar* la entidad, nunca para mostrarla. Así no hay que elegir lengua ni
corregir a la fuente: se amplía por dónde se llega al dato, no el dato.

DE DÓNDE SALE
-------------
De `data/raw/ine/diccionario_municipios.xlsx`, la relación de municipios del
INE, que ya está en el repo. De sus 8.132 municipios, 130 llevan las dos
lenguas separadas por barra («Campezo/Kanpezu», «Alsasua/Altsasu»). Se lee el
xlsx directamente, SIN volcado intermedio a propósito: el error de Mazarambroz
—un nombre mal copiado -- salió justamente de un volcado de apoyo que se
desincronizó de su fuente. Una copia menos es un sitio menos donde mentir.

CÓMO CRUZA (y por qué así)
--------------------------
Por provincia del NIF y por IGUALDAD del núcleo del nombre, nunca por
subcadena. Las dos trampas, aprendidas a base de intentos fallidos:

  1. El prefijo institucional hay que quitarlo entero antes de comparar,
     porque «AYUNTAMIENTO» contiene «YUNTA», que es un municipio real de
     Guadalajara: buscando por subcadena, todo casa por casualidad.
  2. Comparar por subcadena da falsos como «Burguillos»→Burgi,
     «Peralta de Alcofea»→Azkoien o «Muro de Alcoy»→Alcoi, que son municipios
     distintos en provincias distintas. Exigir igualdad del núcleo Y que la
     provincia del NIF coincida con la del INE los descarta todos.

El NIF municipal NO lleva el código del INE: solo los dos dígitos de provincia
(los tres siguientes los asigna Hacienda). Por eso la provincia sí se puede
comprobar y el municipio no, y hay que cruzar por nombre.

QUÉ PASA CON LOS NOMBRES NUEVOS
-------------------------------
Nada que recordar: el alias lo calcula `cargar_dataset.py` al insertar cada
beneficiario, así que un ayuntamiento que aparezca por primera vez el año que
viene lo recibe solo, sin tocar ninguna lista. Si el INE publica un xlsx
nuevo, basta con sustituir el fichero.

USO
---
    python -m scripts.data_processing.alias_busqueda              # informe
    python -m scripts.data_processing.alias_busqueda --migracion  # SQL
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
XLSX_INE = RAIZ / "data/raw/ine/diccionario_municipios.xlsx"
DATASET = RAIZ / "data/final/dataset_unificado.json"

#: Palabra con que la fuente nombra a la institución, en las cuatro lenguas.
#: Se quitan ENTERAS antes de comparar (ver trampa 1 de la cabecera).
PALABRAS_INSTITUCION = frozenset((
    "AYUNTAMIENTO", "AJUNTAMENT", "CONCELLO", "UDALERRIA", "UDALA",
    "MANCOMUNIDAD", "MANCOMUNITAT", "AGRUPACION",
))

#: Artículos y preposiciones, en las cuatro lenguas. Se descartan solo cuando
#: son PALABRA ENTERA. Recortarlos como prefijo de texto mutila topónimos:
#: «Lleida» empieza por L y «Duesaigües» por D, así que quitar «l'» y «d'» a
#: ciegas las deja en «leida» y «uesaigües». Este fichero cayó en esa trampa en
#: su primera versión y lo cazó test_el_nucleo_no_se_come_letras_del_toponimo.
ARTICULOS = frozenset((
    "DE", "DEL", "DA", "DO", "DOS", "DAS", "LA", "EL", "LO", "LOS", "LAS",
    "LES", "ELS", "SA", "SES", "ES", "L", "D", "A", "O", "I", "Y",
))

#: Longitud mínima del núcleo para fiarse de la comparación. Por debajo de
#: cuatro letras un topónimo coincide con demasiadas cosas por azar.
MIN_NUCLEO = 4

_cache_formas: dict[str, list[list[str]]] | None = None


def pelar(texto: str) -> str:
    """Mayúsculas, sin diacríticos y sin nada que no sea letra o dígito."""
    t = unicodedata.normalize("NFD", str(texto).upper())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]", "", t)


def mover_articulo(forma: str) -> str:
    """«Alqueries, les» → «les Alqueries».

    El INE pospone el artículo con una coma. Para comparar da igual —`pelar`
    quita la coma de todos modos—, pero el alias se guarda tal como se lee,
    así que conviene devolverlo a su sitio antes de escribirlo.
    """
    g = re.match(r"^(.*),\s*([A-Za-zÀ-ÿ'’\s]+)$", forma.strip())
    return f"{g.group(2).strip()} {g.group(1).strip()}" if g else forma.strip()


def cargar_formas_bilingues(ruta: Path | None = None) -> dict[str, list[list[str]]]:
    """{código de provincia → [[forma A, forma B], ...]} desde el xlsx del INE.

    Se cachea: el xlsx son 300 KB y al cargar se consulta una vez por
    beneficiario. Devuelve un dict vacío si el fichero no está, para que la
    carga no se caiga por no tener la relación del INE a mano.
    """
    global _cache_formas
    if ruta is None and _cache_formas is not None:
        return _cache_formas

    destino = ruta or XLSX_INE
    formas: dict[str, list[list[str]]] = {}
    if not destino.exists():                                   # pragma: no cover
        print(f"  AVISO: no está {destino}, no se calculan alias de búsqueda")
        if ruta is None:
            _cache_formas = formas
        return formas

    import openpyxl  # dependencia de scripts, no del backend

    hoja = openpyxl.load_workbook(destino, read_only=True).worksheets[0]
    cabecera = None
    for fila in hoja.iter_rows(values_only=True):
        if cabecera is None:
            celdas = [str(c).strip() if c else "" for c in fila]
            if "NOMBRE" in celdas:
                cabecera = celdas
            continue
        d = dict(zip(cabecera, fila))
        nombre = (d.get("NOMBRE") or "").strip()
        if "/" not in nombre:
            continue
        cpro = str(d.get("CPRO") or "").zfill(2)
        formas.setdefault(cpro, []).append([mover_articulo(m) for m in nombre.split("/")])

    if ruta is None:
        _cache_formas = formas
    return formas


def _palabras(nombre: str) -> list[str]:
    """Parte el nombre en palabras, peladas y en mayúsculas.

    Separa también por apóstrofo, barra y guion, porque en catalán el artículo
    va pegado al topónimo («l'Alcora», «d'Amer») y hay nombres que traen las dos
    lenguas unidas por barra o guion («Urduña-Orduña»).
    """
    trozos = re.split(r"[\s'’´`\u02bc/,\-]+", str(nombre))
    return [p for p in (pelar(t) for t in trozos) if p]


def nucleo_del_nombre(nombre: str) -> str:
    """El topónimo pelado: sin la palabra institucional ni los artículos.

    Trabaja por PALABRAS, nunca recortando la cadena: ver el comentario de
    ARTICULOS, que explica el estropicio que hace lo segundo. Se aplica también
    a las formas del INE, para que los dos lados se comparen igual.

    Limitación conocida: no deshace el genitivo vasco, así que «IRUNGO UDALA»
    da «IRUNGO» y no «IRUN». No afecta a ningún municipio bilingüe de hoy
    —los quince que la fuente publica en euskera ya traen las dos formas en el
    nombre— y deshacerlo sería morfología, no una lista que se pueda auditar.
    """
    return "".join(
        p for p in _palabras(nombre)
        if p not in PALABRAS_INSTITUCION and p not in ARTICULOS
    )


def alias_de(cif: str | None, nombre: str, formas: dict | None = None) -> str | None:
    """La(s) otra(s) forma(s) oficial(es) del municipio, o None si no procede.

    Devuelve None —que es el caso normal— cuando el CIF no es de entidad local,
    cuando el municipio tiene un solo nombre oficial, o cuando el nombre
    guardado ya trae las dos formas (como «Erriberagoitia/Ribera Alta»): ahí no
    hay nada que añadir, porque ya se encuentra por cualquiera de las dos.
    """
    if not cif or not re.match(r"^P\d{2}", cif):
        return None
    if formas is None:
        formas = cargar_formas_bilingues()

    nucleo = nucleo_del_nombre(nombre)
    if len(nucleo) < MIN_NUCLEO:
        return None

    for grupo in formas.get(cif[1:3], []):
        pelados = [nucleo_del_nombre(m) for m in grupo]
        if len(set(pelados)) < 2:                 # las dos formas se pelan igual
            continue
        casan = [i for i, p in enumerate(pelados) if p == nucleo]
        if len(casan) != 1:                       # ninguna, o ya están las dos
            continue
        otras = [grupo[i] for i in range(len(grupo)) if i != casan[0]]
        return " / ".join(otras) or None
    return None


# ──────────────────────────────────────────────
# Informe y migración
# ──────────────────────────────────────────────

def entidades_del_dataset(ruta: Path | None = None):
    """[(cif, nombre)] únicos del dataset, miembros de agrupación incluidos.

    Mismo recorrido que `cargar_dataset.cargar_beneficiarios`: hay municipios
    que solo existen dentro de `municipios_agrupacion` y también necesitan
    alias.
    """
    registros = json.loads((ruta or DATASET).read_text(encoding="utf-8"))
    vistos: dict[str, str] = {}
    for r in registros:
        cif = r.get("cif")
        if cif and cif not in vistos:
            vistos[cif] = r["entidad"]
        for mun in (r.get("municipios_agrupacion") or []):
            cif_mun = mun.get("cif")
            if cif_mun and mun.get("nombre") and cif_mun not in vistos:
                vistos[cif_mun] = mun["nombre"]
    return sorted(vistos.items())


def calcular_todos(ruta_dataset: Path | None = None):
    """[(cif, nombre, alias)] solo de las entidades que reciben alias."""
    formas = cargar_formas_bilingues()
    salida = []
    for cif, nombre in entidades_del_dataset(ruta_dataset):
        alias = alias_de(cif, nombre, formas)
        if alias:
            salida.append((cif, nombre, alias))
    return salida


def _informe():
    filas = calcular_todos()
    print(f"Municipios que el INE publica en dos lenguas: "
          f"{sum(len(v) for v in cargar_formas_bilingues().values())}")
    print(f"Entidades de esta base que reciben alias de búsqueda: {len(filas)}\n")
    print(f"  {'CIF':<11} {'nombre publicado':<46} alias (solo para buscar)")
    for cif, nombre, alias in filas:
        print(f"  {cif:<11} {nombre[:45]:<46} {alias}")


CABECERA_MIGRACION = """\
-- =============================================================================
-- 2026-12-23 (3) — Alias de búsqueda: los municipios con dos nombres oficiales
-- =============================================================================
--
-- GENERADO, NO ESCRITO A MANO
--
--   python -m scripts.data_processing.alias_busqueda --migracion
--
-- Sale del mismo cruce que usa el cargador, así que la migración y las cargas
-- futuras no pueden discrepar. Si cambia el cruce o el xlsx del INE, se vuelve
-- a generar; no se edita.
--
-- QUÉ PROBLEMA ARREGLA
--
-- El BOE publica cada ayuntamiento con UNA de sus formas oficiales, y no
-- siempre la misma: unas veces la castellana («AYUNTAMIENTO DE MOGENTE») y
-- otras la valenciana («AJUNTAMENT DE SAGUNT»). Quien buscaba por la otra no
-- lo encontraba, y no es cuestión de acentos —eso ya lo resuelve la collation
-- _ai_ci de la columna— sino de palabras distintas.
--
-- Medido antes de tocar nada, sobre los 2.067 nombres de entidad local: de los
-- {cuantos} ayuntamientos cuyo municipio tiene dos nombres oficiales, 18 no
-- aparecían al teclear la otra forma y 5 devolvían UNA ENTIDAD DISTINTA, que
-- es peor que no devolver nada porque parece que ha encontrado algo:
--
--   «Alacant»  → traía Sant Joan d'Alacant, no el Ayuntamiento de Alicante
--   «Montcada» → traía Montcada i Reixac (Barcelona), no el Moncada valenciano
--   «Xilxes»   → traía una protectora, no el Ayuntamiento de Chilches
--   «Montroy»  → traía una protectora, no el Ayuntamiento de Montroi
--   «Llucena»  → traía una protectora, no el Ayuntamiento de Lucena del Cid
--
-- Los otros dos acertaban de casualidad, porque la otra forma es subcadena de
-- la guardada: Sueras/Suera y Pinoso/el Pinós.
--
-- POR QUÉ UN CAMPO APARTE Y NO CORREGIR EL NOMBRE
--
-- Porque no hay nada que corregir: las dos formas son oficiales y la fuente no
-- se equivoca al elegir una. Reescribir el nombre obligaría a elegir lengua y
-- rompería el criterio de que lo que se publica es literalmente lo que publica
-- el BOE. El alias NO se muestra en ninguna parte —no sale en la API ni en el
-- CSV, solo entra en el WHERE de la búsqueda—, así que amplía por dónde se
-- llega al dato sin tocar el dato.
--
-- DE DÓNDE SALEN LAS FORMAS
--
-- De data/raw/ine/diccionario_municipios.xlsx, que ya estaba en el repo: de
-- sus 8.132 municipios, 130 llevan las dos lenguas separadas por barra
-- («Campezo/Kanpezu»). El cruce es por provincia del NIF y por igualdad del
-- núcleo del nombre, nunca por subcadena: así se descartan los falsos del
-- tipo «Burguillos»→Burgi o «Peralta de Alcofea»→Azkoien, que son municipios
-- distintos de provincias distintas.
--
-- QUÉ PASA CON LOS NOMBRES DEL AÑO QUE VIENE
--
-- Nada que recordar: el alias lo calcula cargar_dataset.py al insertar, así
-- que un ayuntamiento nuevo lo recibe solo. Esta migración existe solo para
-- las bases YA cargadas, que el cargador no reescribe.
--
-- ES IDEMPOTENTE: ADD COLUMN IF NOT EXISTS, y los UPDATE fijan un valor
-- constante por CIF, así que relanzarla no cambia nada.
--
-- CUATRO ayuntamientos ya traen las dos formas en el propio nombre
-- (Erriberagoitia/Ribera Alta, Urduña-Orduña, Campezo/Kanpezu, Labastida) y
-- por eso no reciben alias: ya se encuentran por cualquiera de las dos.
-- =============================================================================
"""


def _migracion():
    """Imprime el SQL para una base ya cargada.

    Se genera desde el mismo cruce que usa el cargador, para que la migración
    y las cargas futuras no puedan discrepar.
    """
    filas = calcular_todos()
    esc = lambda t: t.replace("'", "''")
    print(CABECERA_MIGRACION.format(cuantos=len(filas)))
    print("ALTER TABLE beneficiarios")
    print("    ADD COLUMN IF NOT EXISTS alias_busqueda VARCHAR(255) NULL")
    print("    COMMENT 'Otra forma oficial del municipio (INE). Solo para buscar, no se muestra'")
    print("    AFTER nombre;\n")
    print("SELECT COUNT(*) AS sin_alias_antes FROM beneficiarios WHERE alias_busqueda IS NULL;\n")
    for cif, nombre, alias in filas:
        print(f"-- {nombre}")
        print(f"UPDATE beneficiarios SET alias_busqueda = '{esc(alias)}' "
              f"WHERE cif = '{esc(cif)}';")
    print(f"\n-- Tienen que quedar {len(filas)} filas con alias:")
    print("SELECT COUNT(*) AS con_alias_despues FROM beneficiarios "
          "WHERE alias_busqueda IS NOT NULL;")
    print("SELECT cif, nombre, alias_busqueda FROM beneficiarios "
          "WHERE alias_busqueda IS NOT NULL ORDER BY nombre;")


if __name__ == "__main__":
    if "--migracion" in sys.argv:
        _migracion()
    else:
        _informe()
