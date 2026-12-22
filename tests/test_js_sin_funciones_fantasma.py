"""
Que no se llame a funciones de JavaScript que no existen.

Por qué existe este fichero
---------------------------
Al retirar los badges de tendencia de la portada se borró un bloque de
`home.js` tomando como límites dos cadenas de texto. Entre esas dos cadenas no
estaba solo lo que se quería quitar: se fueron por delante `mostrarErrores()`,
`configurarDescarga()`, `formatearMiles()` y `formatearMillones()`, que no
tenían nada que ver.

El resultado: **tres de las cuatro gráficas de la portada dejaron de
dibujarse**. No hubo error en pytest —esas funciones solo se usan al pintar
gráficos, que los tests no ejecutan— ni nada visible salvo tres tarjetas
vacías, que parecen tarjetas que aún no han cargado.

Es la segunda vez que un corte por índices se lleva más de lo que debía en
este proyecto. La primera la cazaron los tests por casualidad; esta no la cazó
nadie. De ahí este fichero: no comprueba una función concreta, comprueba la
regla general de que **todo lo que se llama tiene que existir**.

Lo que NO hace: ejecutar el JavaScript. Es un análisis de texto, así que puede
dejar pasar cosas más sutiles. Pero una función borrada entera sí la ve, y ese
es exactamente el accidente que se repite.
"""
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent
JS = sorted((RAIZ / "frontend" / "js").glob("*.js"))

# Palabras que van seguidas de paréntesis y no son llamadas a función.
PALABRAS_CLAVE = {
    "if", "for", "while", "switch", "catch", "return", "typeof", "function",
    "new", "delete", "void", "in", "of", "do", "else", "await", "yield",
    "instanceof", "case", "throw",
}

# Globales del navegador y librerías que el proyecto carga aparte.
GLOBALES = {
    # Librerías
    "Chart", "L", "html2canvas",
    # Constructores y utilidades del lenguaje
    "Array", "Object", "String", "Number", "Boolean", "Date", "Math", "JSON",
    "Promise", "Set", "Map", "WeakMap", "RegExp", "Error", "TypeError",
    "Symbol", "BigInt", "Proxy", "Reflect", "Intl", "structuredClone",
    "parseFloat", "parseInt", "isNaN", "isFinite", "encodeURIComponent",
    "decodeURIComponent", "encodeURI", "decodeURI", "eval",
    # Navegador
    "window", "document", "console", "fetch", "alert", "confirm", "prompt",
    "setTimeout", "clearTimeout", "setInterval", "clearInterval",
    "requestAnimationFrame", "cancelAnimationFrame", "queueMicrotask",
    "getComputedStyle", "matchMedia", "scrollTo", "open", "close",
    "URL", "URLSearchParams", "FormData", "Blob", "File", "FileReader",
    "Image", "Audio", "Event", "CustomEvent", "AbortController",
    "IntersectionObserver", "MutationObserver", "ResizeObserver",
    "localStorage", "sessionStorage", "navigator", "location", "history",
    "btoa", "atob", "crypto", "TextEncoder", "TextDecoder", "Headers",
    "Request", "Response", "DOMParser", "Node", "Element", "HTMLElement",
    "Option", "XMLHttpRequest", "WebSocket", "Worker", "Notification",
}


def _sin_comentarios_ni_cadenas(codigo):
    """Quita comentarios y cadenas con comillas.

    Las plantillas con acento grave se dejan a propósito: dentro de `${...}`
    hay código de verdad, y ahí también se llaman funciones. A cambio puede
    colarse prosa, y por eso el patrón exige que el paréntesis vaya PEGADO al
    nombre: «ayuda (EPA + EELL)» no cuenta como una llamada a `ayuda`.
    """
    codigo = re.sub(r"/\*[\s\S]*?\*/", " ", codigo)
    codigo = re.sub(r"//[^\n]*", " ", codigo)
    codigo = re.sub(r"'(?:\\.|[^'\\\n])*'", "''", codigo)
    codigo = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', codigo)
    return codigo


def _nombres_definidos(codigo):
    """Todo lo que en este fichero puede ser una función invocable."""
    nombres = set()
    nombres |= set(re.findall(r"\bfunction\s+([A-Za-z_$][\w$]*)", codigo))
    nombres |= set(re.findall(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)", codigo))
    nombres |= set(re.findall(r"\bwindow\.([A-Za-z_$][\w$]*)\s*=", codigo))
    nombres |= set(re.findall(r"\bclass\s+([A-Za-z_$][\w$]*)", codigo))
    # Parámetros: cualquier identificador dentro de unos paréntesis de
    # declaración. Es generoso a propósito — este test busca funciones
    # borradas enteras, no un análisis de ámbitos.
    for params in re.findall(r"\bfunction\s*[A-Za-z_$\w]*\s*\(([^)]*)\)", codigo):
        nombres |= set(re.findall(r"[A-Za-z_$][\w$]*", params))
    for params in re.findall(r"\(([^()]*)\)\s*=>", codigo):
        nombres |= set(re.findall(r"[A-Za-z_$][\w$]*", params))
    nombres |= set(re.findall(r"\b([A-Za-z_$][\w$]*)\s*=>", codigo))
    nombres |= set(re.findall(r"\.then\(\s*([A-Za-z_$][\w$]*)\s*=>", codigo))

    # Métodos abreviados dentro de un objeto: `callback(valor, i) { ... }`.
    #
    # Se escriben EXACTAMENTE igual que una llamada, así que `_llamadas` los
    # da por llamadas y el test fallaba acusando de fantasma a una función que
    # en realidad se estaba definiendo ahí mismo. Salió al pasar los ticks de
    # Chart.js a esta forma, que es la que hace falta para que `this` sea la
    # escala.
    #
    # Lo que los distingue de una llamada es la llave de apertura justo
    # después del paréntesis. `if (…) {`, `for (…) {` y compañía encajarían
    # también, pero son palabras clave y ya están excluidas antes.
    for nombre, params in re.findall(
        r"\b([A-Za-z_$][\w$]*)\s*\(([^()]*)\)\s*\{", codigo
    ):
        if nombre in PALABRAS_CLAVE:
            continue
        nombres.add(nombre)
        nombres |= set(re.findall(r"[A-Za-z_$][\w$]*", params))
    return nombres


def _llamadas(codigo):
    """Identificadores invocados: `nombre(`, sin punto delante y sin espacio."""
    # Se excluye también la barra invertida: `\B(` dentro de una expresión
    # regular no es una llamada a una función llamada `B`.
    return set(re.findall(r"(?<![.\w$\\])([A-Za-z_$][\w$]*)\(", codigo))


@pytest.fixture(scope="module")
def compartidas():
    """Lo que un fichero puede usar de otro.

    Dos vías, las dos en uso: `window.loQueSea = ...` (lo hace `causas.js`,
    que vive en una IIFE) y las funciones declaradas en el ámbito global de un
    script suelto (`utils.js`, `mapa-ccaa.js`), que quedan disponibles para los
    que se carguen después.

    Esto tiene un límite conocido: si una función se borra de un fichero pero
    existe con el mismo nombre en otro, el test no lo ve. Pasó justamente con
    `configurarDescarga`, que está en tres ficheros. Es una red de seguridad,
    no una demostración — de las cuatro funciones que se perdieron en el
    accidente que originó este fichero, habría cazado tres.
    """
    nombres = set()
    for ruta in JS:
        codigo = _sin_comentarios_ni_cadenas(ruta.read_text(encoding="utf-8"))
        nombres |= set(re.findall(r"\bwindow\.([A-Za-z_$][\w$]*)\s*=", codigo))
        nombres |= set(re.findall(r"\bfunction\s+([A-Za-z_$][\w$]*)", codigo))
    return nombres


@pytest.mark.parametrize("ruta", JS, ids=lambda r: r.name)
def test_todas_las_funciones_que_se_llaman_existen(ruta, compartidas):
    """Si algo se llama y no está definido, el navegador lanza un
    ReferenceError y **lo que estuviera pintando esa función se queda vacío**.

    Es lo que pasó con tres gráficas de la portada: la tarjeta sin su gráfico
    no parece rota, parece que todavía está cargando.
    """
    codigo = _sin_comentarios_ni_cadenas(ruta.read_text(encoding="utf-8"))
    conocidos = _nombres_definidos(codigo) | compartidas | GLOBALES | PALABRAS_CLAVE

    fantasmas = sorted(n for n in _llamadas(codigo) if n not in conocidos)

    assert not fantasmas, (
        f"{ruta.name} llama a {fantasmas} y no están definidas en ninguna "
        "parte. Si acabas de borrar un bloque, mira si se llevó por delante "
        "algo que no tocaba."
    )
