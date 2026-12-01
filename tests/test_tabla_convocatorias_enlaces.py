"""
Los enlaces de la tabla «Convocatorias y resoluciones» de la portada.

Por qué existe este test
------------------------
Los dos fallos que cubre no se ven mirando la página, y ese es justo el problema.

1. **La ruta de la BDNS va en plural.** `…/convocatorias/<num>`. La BDNS es una
   aplicación de una sola página: una ruta mal escrita **no devuelve 404**, carga
   la página en blanco. Así que un enlace roto aquí se ve igual que uno bueno
   hasta que alguien lo pulsa. `home.js` lo tenía en singular mientras el resto
   del sitio usaba el plural.

2. **No todas las resoluciones están en el BOE.** La de EELL de 2026 no lo está
   —se publica en la BDNS y en el portal del Ministerio—, así que su fecha se
   quedaba como texto suelto en una columna donde todas las demás son enlaces.
   Parecía un enlace que faltaba, cuando lo que falta es la publicación.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOME_JS = (RAIZ / "frontend/js/home.js").read_text(encoding="utf-8")
INDEX = (RAIZ / "frontend/index.html").read_text(encoding="utf-8")


def test_la_ruta_de_la_bdns_va_en_plural():
    """Un enlace mal formado a la BDNS no da error: abre una página vacía."""
    rutas = re.findall(r"bdnstrans/GE/es/(convocatorias?)/", HOME_JS)
    assert rutas, "ya no se construye ningún enlace a la BDNS en home.js"
    assert set(rutas) == {"convocatorias"}, (
        "hay un enlace a la BDNS en singular; la ruta canónica es "
        "«/convocatorias/» y la singular carga una página en blanco")


def test_todo_el_sitio_usa_la_misma_ruta_de_la_bdns():
    """Si conviven las dos formas, la mala acaba copiándose a sitios nuevos."""
    for fichero in (RAIZ / "frontend").rglob("*"):
        if fichero.suffix not in (".html", ".js") or not fichero.is_file():
            continue
        texto = fichero.read_text(encoding="utf-8")
        malas = re.findall(r"bdnstrans/GE/es/convocatoria/", texto)
        assert not malas, f"{fichero.name} enlaza la BDNS en singular"


def test_una_resolucion_sin_boe_enlaza_su_ficha_de_la_bdns():
    """El caso de EELL 2026, y el de cualquier año que siga ese camino.

    Se comprueba la rama del código, no el año: dentro de poco puede haber más
    resoluciones que no vayan al BOE, y entonces el enlace tiene que salir
    igualmente sin tocar nada.
    """
    i = HOME_JS.index("const boe = RESOL_BOE[")
    cuerpo = HOME_JS[i:i + 1400]
    assert "else if (c.num_convoc)" in cuerpo, (
        "si la resolución no está en el BOE ya no se enlaza la ficha de la "
        "BDNS: la fecha volvería a quedarse como texto suelto")
    assert "BDNS_CONVOC" in cuerpo


def test_la_tabla_no_promete_que_todo_esta_en_el_boe():
    """El subtítulo decía «la de resolución para el BOE». Desde 2026 no es
    cierto para todas, y prometer un destino que no se cumple es peor que no
    explicarlo."""
    i = INDEX.index("Por tipo de entidad y año")
    subtitulo = INDEX[i:i + 300]
    assert "para el BOE" not in subtitulo, (
        "el subtítulo vuelve a dar por hecho que toda resolución está en el BOE")


def test_se_explica_por_que_una_fecha_no_lleva_al_boe():
    """Sin la nota, el enlace a la BDNS parece una incoherencia de la tabla."""
    assert "no al BOE" in INDEX
    assert "EELL de 2026" in INDEX
