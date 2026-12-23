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

#: Las convocatorias que hay de verdad, sacadas del dataset y no escritas aquí:
#: así, cuando entre una nueva, los tests que dependen de ellas la ven sola.
import json as _json

CONVOCATORIAS_CARGADAS = {
    f"{r['tipo']}-{r['anio']}"
    for r in _json.loads(
        (RAIZ / "data/final/dataset_unificado.json").read_text(encoding="utf-8")
    )
}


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
    """Sin la nota, el enlace a la BDNS parece una incoherencia de la tabla.

    La nota nació nombrando solo a EELL 2026, que entonces era la única fuera
    del BOE, y al cargar EPA 2026 se quedó corta sin que nada avisara: la tabla
    seguía enlazando bien —si no hay entrada en `RESOL_BOE` va a la BDNS— pero
    el texto solo explicaba una de las dos filas.

    Por eso aquí ya no se busca una frase concreta sino la condición: toda
    convocatoria que NO esté en `RESOL_BOE` tiene que estar nombrada en la
    nota. Así, cuando entre la siguiente, el test salta solo.
    """
    assert "no al BOE" in INDEX

    # Sobre el texto VISIBLE, no sobre el fichero crudo: la nota lleva encima un
    # comentario de mantenimiento que dice lo mismo, y buscando en el crudo el
    # test se daba por satisfecho con el comentario aunque el párrafo que lee la
    # gente dijera otra cosa. Es el mismo fallo que ya se corrigió en
    # `test_aviso_provisional_2026.py`.
    visible = re.sub(r"<!--.*?-->", " ", INDEX, flags=re.S)
    k = visible.index("no al BOE")
    nota = visible[max(0, k - 400):k + 400]

    # Las convocatorias que el mapa de home.js NO lleva al BOE.
    cuerpo = (RAIZ / "frontend" / "js" / "home.js").read_text(encoding="utf-8")
    j = cuerpo.index("RESOL_BOE")
    mapa = cuerpo[j:j + 1200]
    sin_boe = [
        f"{tipo}-{anio}"
        for tipo in ("epa", "eell")
        for anio in range(2021, 2031)
        if f"{tipo}-{anio}" in CONVOCATORIAS_CARGADAS and f"'{tipo}-{anio}'" not in mapa
    ]
    assert sin_boe, "si todas vuelven a estar en el BOE, la nota sobra y este test también"

    for clave in sin_boe:
        tipo, anio = clave.split("-")
        assert anio in nota, (
            f"{clave} no está en el BOE y la nota no nombra su año ({anio}): "
            "la tabla enlaza a la BDNS sin explicar por qué")
        assert tipo.upper() in nota.upper(), (
            f"{clave} no está en el BOE y la nota no nombra su tipo ({tipo.upper()})")
