"""Los recuentos de `docs/tests.md` tienen que cuadrar con los tests reales.

Por qué existe este fichero
---------------------------
`docs/tests.md` dice cuántos tests hay: un total en la cabecera, otro en el
texto, otro en el comentario de un comando de ejemplo, y una tabla con una
fila por fichero. **Todos esos números están escritos a mano.**

Es exactamente el fallo que persigue `test_datos_sin_escribir_a_mano.py`, pero
en la documentación en vez de en la web: nadie se entera de que un número ha
quedado viejo, porque no falla nada. Pasó el 23-12-2026 — se añadieron dos
funciones de test y la suite subió **tres** ejecuciones, porque
`test_js_sin_funciones_fantasma` está parametrizado por fichero JS y el
fichero nuevo le sumó un caso solo con existir. El número correcto se puso
tras contar de verdad; sumar dos habría dejado la documentación mintiendo.

Qué NO hace este fichero: ejecutar la suite. Las ejecuciones se cuentan
recolectando (`--collect-only`), que importa los módulos pero no corre ni un
test. Lo que la doc dice sobre cuántas *pasan* y cuántas *se saltan* solo se
comprueba por coherencia: pasan + saltadas tiene que dar el total.
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
TESTS = RAIZ / "tests"
DOC = RAIZ / "docs" / "tests.md"

# Una fila de la tabla: | `test_algo.py` | funciones | ejecuciones | …
FILA = re.compile(r"^\| `(test_\w+\.py)` \| (\d+) \| (\d+) \|", re.M)

# «923 funciones / 1.333 ejecuciones», con o sin asteriscos de negrita.
PAR_DE_TOTALES = re.compile(r"([\d.]+) funciones de test automáticas|([\d.]+) funciones / ([\d.]+) ejecuciones")


def _numero(texto):
    """«1.333» → 1333. El punto es separador de millar, no decimal."""
    return int(texto.replace(".", ""))


def _ficheros_de_test():
    return sorted(TESTS.glob("test_*.py"))


def _funciones_de(ruta):
    """Las funciones `test_*` del fichero, a cualquier profundidad.

    Con AST y no con un grep de `^def test_`: hoy no hay tests dentro de
    clases, pero el día que los haya un grep de principio de línea no los
    vería y este fichero empezaría a mentir él mismo.
    """
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    return [
        nodo.name
        for nodo in ast.walk(arbol)
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef))
        and nodo.name.startswith("test_")
    ]


def _filas_de_la_doc():
    return {
        m.group(1): (int(m.group(2)), int(m.group(3)))
        for m in FILA.finditer(DOC.read_text(encoding="utf-8"))
    }


def test_la_tabla_lista_todos_los_ficheros_de_test():
    """Un fichero de test nuevo que no entra en la tabla pasa inadvertido.

    Es el caso más silencioso de todos: la suite crece, la documentación
    sigue describiendo la suite de antes y los totales siguen cuadrando
    entre sí porque también están a mano.
    """
    reales = {p.name for p in _ficheros_de_test()}
    enlatados = set(_filas_de_la_doc())

    sin_fila = sorted(reales - enlatados)
    assert not sin_fila, (
        f"estos ficheros de test no tienen fila en docs/tests.md: {sin_fila}"
    )

    fantasmas = sorted(enlatados - reales)
    assert not fantasmas, (
        f"docs/tests.md describe ficheros que ya no existen: {fantasmas}"
    )


def test_cada_fila_dice_las_funciones_que_el_fichero_tiene_de_verdad():
    """La columna de funciones, fichero por fichero."""
    filas = _filas_de_la_doc()
    descuadres = []

    for ruta in _ficheros_de_test():
        if ruta.name not in filas:
            continue  # lo cubre el test de arriba
        dice = filas[ruta.name][0]
        hay = len(_funciones_de(ruta))
        if dice != hay:
            descuadres.append(f"{ruta.name}: la doc dice {dice}, hay {hay}")

    assert not descuadres, "filas desactualizadas en docs/tests.md:\n  " + "\n  ".join(
        descuadres
    )


def test_el_total_de_funciones_es_el_mismo_en_todas_partes():
    """El total aparece repetido en varios sitios del documento.

    Cinco veces, de hecho: la tabla resumen, la línea de totales, el párrafo
    que explica los tests parametrizados, el texto de presentación y el
    comentario de un comando de ejemplo. Actualizar unos y olvidar otros deja
    el documento contradiciéndose a sí mismo.
    """
    texto = DOC.read_text(encoding="utf-8")
    reales = sum(len(_funciones_de(p)) for p in _ficheros_de_test())

    citados = {
        _numero(m.group(1) or m.group(2))
        for m in PAR_DE_TOTALES.finditer(texto)
    }
    assert citados, "docs/tests.md no dice en ningún sitio cuántas funciones hay"
    assert citados == {reales}, (
        f"la doc cita estos totales de funciones: {sorted(citados)}; "
        f"las que hay son {reales}"
    )

    # Y el número de archivos, que va suelto en otra frase.
    archivos = {int(m) for m in re.findall(r"distribuidas en (\d+) archivos", texto)}
    assert archivos == {len(_ficheros_de_test())}, (
        f"la doc dice {sorted(archivos)} archivos de test y hay "
        f"{len(_ficheros_de_test())}"
    )


def test_las_ejecuciones_citadas_son_las_que_pytest_recoge():
    """Las ejecuciones no son las funciones: los tests parametrizados suman.

    Este es el número que más fácil se pone mal, porque no se puede deducir
    leyendo el diff: un fichero JS nuevo, un caso más en una lista de
    `parametrize` o una fixture parametrizada cambian el total sin que se
    toque ninguna función de test.
    """
    recoleccion = subprocess.run(
        [sys.executable, "-m", "pytest", str(TESTS), "--collect-only", "-q"],
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
    )
    if recoleccion.returncode != 0:
        pytest.skip(
            "pytest no ha podido recolectar los tests en este entorno; "
            "el recuento de ejecuciones no se puede comprobar aquí"
        )

    recogidas = sum(1 for linea in recoleccion.stdout.splitlines() if "::" in linea)
    assert recogidas, "la recolección no ha devuelto ningún test"

    texto = DOC.read_text(encoding="utf-8")
    citadas = {
        _numero(m.group(3))
        for m in PAR_DE_TOTALES.finditer(texto)
        if m.group(3)
    }
    citadas |= {_numero(m) for m in re.findall(r"total de ejecuciones \(([\d.]+)\)", texto)}

    assert citadas == {recogidas}, (
        f"la doc cita estas cifras de ejecuciones: {sorted(citadas)}; "
        f"pytest recoge {recogidas}"
    )

    # La suma de la propia doc: las que pasan más las que se saltan.
    reparto = re.search(r"— ([\d.]+) pasan y (\d+) se saltan", texto)
    assert reparto, "la doc ya no dice cuántas pasan y cuántas se saltan"
    pasan, saltadas = _numero(reparto.group(1)), int(reparto.group(2))
    assert pasan + saltadas == recogidas, (
        f"la doc dice {pasan} que pasan y {saltadas} saltadas, que suman "
        f"{pasan + saltadas}, pero se recogen {recogidas}"
    )
