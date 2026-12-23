"""
Los cuatro colores de estado tienen una sola fuente: las variables CSS.

Por qué existe este test
------------------------
El estado «no beneficiaria» llegó a pintarse de dos colores a la vez. La
variable `--estado-no-beneficiaria` valía #B45309 y las dos páginas de
estadísticas la leían bien, pero la portada tenía el ámbar escrito a mano:
la leyenda en el HTML y el donut en home.js decían #D97706, que es el color
de acento. Resultado: la misma palabra, «no beneficiaria», salía de un ámbar
en la portada y de otro en las estadísticas, y el badge de la ficha de una
entidad no coincidía con el trozo de rosco que la representaba.

Nadie lo vio en meses porque los dos ámbares se parecen y nunca aparecen
juntos en la misma pantalla. Es el tipo de fallo que solo caza una
comprobación: no rompe nada, no sale en consola, solo desafina.

Qué se comprueba
----------------
1. Que ningún archivo de JS ni de HTML escriba a mano un color de estado
   distinto del que dice su variable.
2. Que la leyenda de la portada use clases y no colores en línea.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).parent.parent
CSS = RAIZ / "frontend/css/styles.css"

ESTADOS = ("concedida", "no-beneficiaria", "excluida", "desistida")

# Cómo se escribe cada estado fuera del CSS: la variable va con guion
# (--estado-no-beneficiaria), pero en JavaScript es una clave camelCase
# (noBeneficiaria) y en el texto visible va con espacio.
_ALIAS = {
    "concedida":       ("concedida", "concedidas"),
    "no-beneficiaria": ("no-beneficiaria", "nobeneficiaria", "no beneficiaria",
                        "no_beneficiaria"),
    "excluida":        ("excluida", "excluidas"),
    "desistida":       ("desistida", "desistidas"),
}

_HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def _variables_de_estado():
    """Lee del CSS el valor de cada --estado-*."""
    css = CSS.read_text(encoding="utf-8")
    valores = {}
    for estado in ESTADOS:
        m = re.search(rf"--estado-{estado}:\s*(#[0-9A-Fa-f]{{6}})", css)
        assert m, f"falta la variable --estado-{estado} en styles.css"
        valores[estado] = m.group(1).upper()
    return valores


def _sin_comentarios(texto, html):
    """
    Quita los comentarios para no delatar a quien los escribió bien.

    Este mismo test obligó a escribirlo: el comentario de home.js que explica
    el fallo cita los dos hexes a propósito, y sin esto el test se quejaría
    de la explicación de por qué existe el test.

    Los comentarios se sustituyen por sus propios saltos de línea en vez de
    por un espacio: si no, el archivo encoge y el número de línea que sale en
    el aviso apunta a otro sitio, que es justo lo que uno va a mirar.
    """
    def vacio(m):
        return "\n" * m.group(0).count("\n")

    if html:
        return re.sub(r"<!--.*?-->", vacio, texto, flags=re.S)
    texto = re.sub(r"/\*.*?\*/", vacio, texto, flags=re.S)
    # [ \t] y no \s: \s incluye el salto de línea, así que "\s*//" se comía
    # las líneas en blanco de delante y descuadraba la cuenta.
    return re.sub(r"^[ \t]*//.*$", "", texto, flags=re.M)


def test_nadie_escribe_a_mano_un_color_de_estado_equivocado():
    variables = _variables_de_estado()
    problemas = []
    archivos = sorted(RAIZ.glob("frontend/js/*.js")) + \
        sorted(RAIZ.glob("frontend/*.html"))

    for ruta in archivos:
        cuerpo = _sin_comentarios(
            ruta.read_text(encoding="utf-8"), ruta.suffix == ".html")
        for n, linea in enumerate(cuerpo.split("\n"), 1):
            hexes = {h.upper() for h in _HEX.findall(linea)}
            bajo = linea.lower()
            nombrados = [e for e in ESTADOS
                         if any(a in bajo for a in _ALIAS[e])]
            # Solo se juzga el caso inequívoco: una línea que nombra un estado
            # y lleva un color. Si nombra dos estados o lleva dos colores no
            # se puede saber cuál va con cuál, y adivinar daría falsos avisos
            # (un degradado, una paleta entera en una línea).
            if len(nombrados) != 1 or len(hexes) != 1:
                continue
            estado = nombrados[0]
            bueno = variables[estado]
            malo = next(iter(hexes))
            if malo != bueno:
                problemas.append(
                    f"  {ruta.relative_to(RAIZ)}:{n} — «{estado}» debería "
                    f"ser {bueno} y ahí pone {malo}\n"
                    f"      {linea.strip()[:110]}"
                )

    assert not problemas, (
        "hay colores de estado escritos a mano que no coinciden con su "
        "variable CSS.\n"
        "Usa colorEstado('<estado>', '<hex de respaldo>') en JavaScript o la "
        "clase correspondiente en el HTML:\n" + "\n".join(problemas)
    )


def test_la_leyenda_de_la_portada_usa_clases_y_no_colores_en_linea():
    index = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")

    for estado in ESTADOS:
        clase = f"leyenda-item__color--{estado}"
        assert clase in index, (
            f"la bolita de «{estado}» no usa la clase .{clase}"
        )
        assert re.search(rf"\.{re.escape(clase)}\s*{{[^}}]*var\(--estado-{estado}\)",
                         css), (
            f".{clase} debe leer var(--estado-{estado}) y no un hex a mano"
        )

    sospechosas = [l.strip() for l in index.split("\n")
                   if "leyenda-item__color" in l and "background-color" in l]
    assert not sospechosas, (
        "la leyenda ha vuelto a llevar el color en línea; va en styles.css:\n"
        + "\n".join(sospechosas)
    )
