"""
Los avisos de las propuestas provisionales de 2026 y su fecha de caducidad.

Por qué existe este test
------------------------
`estadisticas-eell.html` y `estadisticas-epas.html` llevan un aviso con las
cifras de la propuesta de resolución provisional de la convocatoria 2026 de su
línea. Es información útil justo ahora —las páginas solo llegan a 2025 y quien
busque 2026 se queda sin nada—, pero caduca sola y de dos maneras distintas:

1. **El aviso contradice a su página.** En cuanto los datos de 2026 entren en el
   análisis, el texto diría «las cifras llegan hasta 2025» mientras los gráficos
   muestran 2026.

2. **El enlace de EELL caduca.** Su propuesta provisional no va al BOE —el art.
   13.4 de la Orden DSA/1352/2022 solo obliga a publicarla en el portal del
   Ministerio— y desaparece de ahí al salir la definitiva. Por eso hay copia
   propia en `data/raw/eell/2026/`. El de EPA no tiene ese problema: su
   propuesta se publica en la BDNS y la ficha de la convocatoria acumula
   documentos.

Esa diferencia entre las dos líneas no es un detalle: son órdenes de bases
distintas, y de ahí sale también que el plazo de alegaciones de EPA sea
calculable (corre desde la publicación, que es pública) y el de EELL no (corre
desde la notificación a cada entidad, que no lo es).

El último test es el que convierte el recordatorio en algo que no se puede pasar
por alto: no mira el calendario, mira los datos.
"""
import json
import re
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent
HOME_JS = RAIZ / "frontend" / "js" / "home.js"
DATASET = RAIZ / "data" / "final" / "dataset_unificado.json"

URL_EELL = (
    "https://www.dsca.gob.es/sites/default/files/derechos-sociales/"
    "derechos-animales/docs/report_propuesta_provisional_concesi%C3%B3n_"
    "COLONIAS_FELINAS_26.pdf"
)
URL_EPA = "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/904714"

# tipo -> (página, ancla, clave en DOCS_PROVISIONALES, enlace que debe llevar)
AVISOS = {
    "eell": ("estadisticas-eell.html", "aviso-provisional-2026", "eell-2026", URL_EELL),
    "epa":  ("estadisticas-epas.html", "aviso-provisional-epa-2026", "epa-2026", URL_EPA),
}


# En qué fase está cada aviso. No es lo mismo anunciar una propuesta que puede
# cambiar que anunciar el reparto firme, y lo que hay que exigir al texto es
# distinto en cada caso. EPA pasó de «provisional» a «definitiva» el 21-12-2026.
FASE = {"eell": "provisional", "epa": "definitiva"}


def _pagina(tipo):
    return (RAIZ / "frontend" / AVISOS[tipo][0]).read_text(encoding="utf-8")


def _texto_visible(tipo):
    """El texto que lee una persona: sin comentarios HTML y sin etiquetas.

    Hace falta mirar esto y no el fichero crudo. Un test que busca palabras en
    el fichero entero se da por satisfecho con lo que ponga un comentario de
    mantenimiento, y entonces da verde aunque el banner diga otra cosa. Pasó:
    al reescribir el aviso de EPA, `test_el_aviso_deja_claro_que_es_provisional`
    seguía encontrando «alegaciones» en un comentario recién escrito.
    """
    bruto = _pagina(tipo)
    sin_comentarios = re.sub(r"<!--.*?-->", " ", bruto, flags=re.S)
    sin_etiquetas = re.sub(r"<[^>]*>", " ", sin_comentarios)
    return " ".join(sin_etiquetas.split())


def _home_js():
    return HOME_JS.read_text(encoding="utf-8")


def _registros_2026(tipo):
    if not DATASET.exists():
        pytest.skip("no hay dataset generado en este entorno")
    datos = json.loads(DATASET.read_text(encoding="utf-8"))
    registros = datos if isinstance(datos, list) else datos.get("registros", [])
    return [r for r in registros if r.get("tipo") == tipo and r.get("anio") == 2026]


# ── Lo que vale para los dos avisos ──────────────────────────────────────
def _solo_mientras_el_aviso_siga_puesto(tipo):
    """Los tests que describen el CONTENIDO del aviso solo valen mientras el
    aviso deba existir, o sea mientras su convocatoria no esté en el análisis.

    Cuando la línea ya tiene datos de 2026 el aviso se retira a mano, y
    entonces estos tests dejan de aplicar: lo que hay que exigir es justo lo
    contrario, y de eso se encarga
    `test_el_aviso_desaparece_cuando_2026_entra_en_el_analisis`, que es el que
    vigila la transición en los dos sentidos.

    Se usa skip y no un borrado del test porque las dos líneas no van a la vez:
    EELL 2026 se cargó el 26-11-2026 y EPA 2026 sigue pendiente, así que estas
    comprobaciones siguen protegiendo el aviso que queda en pie.
    """
    if _registros_2026(tipo):
        pytest.skip(
            f"el aviso de {tipo.upper()} ya se retiró porque 2026 está cargado; "
            "lo que se comprueba ahora es que NO esté")


@pytest.mark.parametrize("tipo", sorted(AVISOS))
def test_el_aviso_enlaza_el_documento_oficial(tipo):
    """Nunca a la copia de `data/raw/`: no se sirve por web, y conviene que la
    gente llegue a la fuente original."""
    _solo_mientras_el_aviso_siga_puesto(tipo)
    _, _, _, url = AVISOS[tipo]
    assert url in _pagina(tipo), f"El aviso de {tipo.upper()} ha perdido su enlace oficial."


@pytest.mark.parametrize("tipo", sorted(AVISOS))
def test_el_aviso_dice_en_que_fase_esta_la_convocatoria(tipo):
    """Una propuesta provisional y una resolución definitiva no se leen igual, y
    el aviso tiene que dejar claro cuál de las dos está dando.

    Mientras es provisional hay que advertir de que las cifras pueden cambiar
    por alegaciones. Cuando ya es definitiva hay que decirlo —si no, quien la
    lea seguirá creyendo que son números en el aire— y NO puede quedar ningún
    resto del plazo de alegaciones, que ya no existe.
    """
    _solo_mientras_el_aviso_siga_puesto(tipo)
    texto = _texto_visible(tipo).lower()
    alegaciones = any(p in texto for p in ("alegar", "alegacion", "alegación"))

    if FASE[tipo] == "provisional":
        assert "provisional" in texto
        assert alegaciones, (
            f"El aviso de {tipo.upper()} no advierte de que las cifras pueden "
            "cambiar por alegaciones; tal como queda, se lee como firme."
        )
    else:
        assert "definitiva" in texto, (
            f"El aviso de {tipo.upper()} ya no es una propuesta: tiene que decir "
            "que la resolución es definitiva."
        )
        assert not alegaciones, (
            f"El aviso de {tipo.upper()} sigue hablando de alegaciones, y ese "
            "trámite se cerró al publicarse la definitiva."
        )


@pytest.mark.parametrize("tipo", sorted(AVISOS))
def test_el_aviso_no_anuncia_un_plazo_que_ya_venció(tipo):
    """Este sí mira el calendario, y a propósito.

    El aviso de EPA anunciaba el plazo de alegaciones en presente —«el plazo
    vence el miércoles 18 de noviembre de 2026»— y siguió diciéndolo en
    producción nueve días después de vencer. Ningún otro test lo cazó porque
    todos los de este fichero miran los datos, no la fecha, y los datos no
    habían cambiado: la convocatoria seguía sin resolver.

    La regla es la que falla sola: si el texto da una fecha de vencimiento y
    esa fecha ya pasó, no puede estar en presente. Redactado en pasado («el
    plazo terminó el…») no hay nada que mantener.
    """
    _solo_mientras_el_aviso_siga_puesto(tipo)

    # Hay que quitar las etiquetas ANTES de buscar. En el original la fecha iba
    # dentro de un <strong> que empezaba entre «vence el» y el día de la
    # semana, y un patrón pensado para texto corrido no la veía: la primera
    # versión de este test daba verde contra el texto que había fallado.
    # Primero los COMENTARIOS y luego las etiquetas, en ese orden.
    #
    # El comentario de mantenimiento de la página cita el texto antiguo
    # —«vence el 18 de noviembre»— para explicar por qué hubo que cambiarlo.
    # Hoy no molesta porque ese comentario no lleva ningún «>» dentro y el
    # patrón de etiquetas se lo lleva entero por casualidad. En cuanto alguien
    # escriba ahí un «>», el comentario dejaría de desaparecer y este test
    # fallaría con la página perfectamente bien.
    html = re.sub(r"<!--[\s\S]*?-->", " ", _pagina(tipo))
    texto = re.sub(r"<[^>]+>", " ", html)
    texto = re.sub(r"\s+", " ", texto)

    MESES = {m: i for i, m in enumerate(
        ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"], 1)}

    patron = re.compile(
        r"(?:vence|termina|finaliza|acaba) el "
        r"(?:lunes |martes |miércoles |jueves |viernes |sábado |domingo )?"
        r"(\d{1,2}) de (" + "|".join(MESES) + r") de (\d{4})",
        re.IGNORECASE)

    for dia, mes, anio in patron.findall(texto):
        fecha = date(int(anio), MESES[mes.lower()], int(dia))
        assert fecha >= date.today(), (
            f"El aviso de {tipo.upper()} anuncia en presente un plazo que venció "
            f"el {fecha.isoformat()}. Hay que pasarlo a pasado."
        )


@pytest.mark.parametrize("tipo", sorted(AVISOS))
def test_el_aviso_avisa_de_que_hay_que_retirarlo_a_mano(tipo):
    _solo_mientras_el_aviso_siga_puesto(tipo)
    assert "MANTENIMIENTO" in _pagina(tipo)


@pytest.mark.parametrize("tipo", sorted(AVISOS))
def test_la_portada_menciona_el_aviso_y_el_ancla_cuadra(tipo):
    """Un ancla mal escrita lleva al principio de la página sin dar error."""
    _solo_mientras_el_aviso_siga_puesto(tipo)
    _, ancla, clave, _ = AVISOS[tipo]
    js = _home_js()
    assert f"'{clave}'" in js, f"El banner de la portada ha perdido la mención de {tipo.upper()}."
    assert ancla in js, f"La mención de {tipo.upper()} no enlaza el aviso de su página."
    assert f'id="{ancla}"' in _pagina(tipo), (
        f"La portada enlaza #{ancla} pero ese id no existe en {AVISOS[tipo][0]}."
    )


@pytest.mark.parametrize("tipo", sorted(AVISOS))
def test_el_aviso_desaparece_cuando_2026_entra_en_el_analisis(tipo):
    """La caducidad, comprobada contra los datos y no contra el calendario."""
    _, _, clave, url = AVISOS[tipo]
    hay_datos = bool(_registros_2026(tipo))
    aviso_puesto = url in _pagina(tipo)
    mencion_puesta = f"'{clave}'" in _home_js()

    if hay_datos:
        assert not aviso_puesto, (
            f"Ya hay datos {tipo.upper()} de 2026 cargados, así que el aviso de la "
            "propuesta provisional sobra y contradice a la página: dice que las "
            f"cifras llegan hasta 2025. Hay que retirar el bloque `aviso-banner` de "
            f"frontend/{AVISOS[tipo][0]} y revisar el subtítulo y el rango de años."
        )
        assert not mencion_puesta, (
            f"Ya hay datos {tipo.upper()} de 2026, pero el banner de la portada sigue "
            f"anunciando la propuesta provisional: quitar '{clave}' de "
            "DOCS_PROVISIONALES en frontend/js/home.js."
        )
    else:
        assert aviso_puesto, (
            f"No hay datos {tipo.upper()} de 2026 y tampoco está el aviso: quien busque "
            "la convocatoria de 2026 no encuentra nada en esa página."
        )


# ── Lo propio de cada línea ──────────────────────────────────────────────

def test_el_plazo_de_eell_no_se_da_como_fecha_cerrada():
    """El documento de EELL no fija fecha: concede «diez días hábiles contado a
    partir del día siguiente al de la notificación», y la notificación es
    individual y no pública. Según el día sale el 23 o el 26 de octubre, y los
    festivos autonómicos pueden moverlo. Si alguien lo "limpia" a una fecha
    cerrada, la web afirma algo que el documento no dice."""
    _solo_mientras_el_aviso_siga_puesto("eell")
    plano = " ".join(_pagina("eell").split())
    assert "diez días" in plano and "hábiles" in plano
    assert "en torno al" in plano, (
        "El plazo de alegaciones de EELL está dado como fecha cerrada. No lo es: "
        "depende de la notificación a cada entidad."
    )
    assert "no es un dato público" in plano, (
        "Falta la advertencia de que la fecha de notificación no es pública, que "
        "es la razón de que no demos una fecha exacta."
    )


def test_el_aviso_de_epa_da_las_cifras_de_la_definitiva_y_no_las_de_la_propuesta():
    """El banner de EPA se quedó obsoleto en producción, otra vez.

    La definitiva salió el 21-12-2026 y durante un día entero el aviso siguió
    diciendo que la convocatoria «sigue en trámite», con las cifras de la
    propuesta: 444 beneficiarias, 196 sin fondos, 119 excluidas. Las buenas son
    448, 189 y 122. Ningún test lo cazó porque todos miraban si el aviso debía
    existir, y debía: lo que había cambiado era su contenido.

    Las cifras salen del parser de la resolución definitiva, así que si algún
    día se reparsea y cambian, este test lo dice.
    """
    _solo_mientras_el_aviso_siga_puesto("epa")
    plano = _texto_visible("epa")

    for cifra in ("448", "189", "122", "759"):
        assert cifra in plano, (
            f"El aviso de EPA ha perdido la cifra {cifra} de la resolución definitiva."
        )
    for vieja in ("444", "196", "119"):
        assert vieja not in plano, (
            f"El aviso de EPA sigue dando {vieja}, que es de la propuesta "
            "provisional y ya no vale."
        )
    assert "21 de diciembre de 2026" in plano, (
        "El aviso de EPA ha perdido la fecha de publicación de la definitiva."
    )
    assert "sigue en trámite" not in plano, (
        "El aviso de EPA sigue diciendo que la convocatoria está en trámite."
    )


def test_las_cifras_del_aviso_de_epa_son_las_que_dice_el_parser():
    """Que el banner no se escriba a ojo: tiene que cuadrar con los datos
    extraídos de la resolución, no con lo que recordemos al redactarlo."""
    _solo_mientras_el_aviso_siga_puesto("epa")
    procesado = RAIZ / "data" / "processed" / "epas" / "2026" / "epas_2026.json"
    if not procesado.exists():
        pytest.skip("EPA 2026 aún no está parseado en este entorno")

    datos = json.loads(procesado.read_text(encoding="utf-8"))
    registros = datos if isinstance(datos, list) else datos.get("datos", datos)
    recuento = {}
    for r in registros:
        recuento[r["estado"]] = recuento.get(r["estado"], 0) + 1

    plano = _texto_visible("epa")
    assert str(len(registros)) in plano, "el total de solicitudes no cuadra con el parser"
    for estado in ("concedida", "excluida", "no_beneficiaria"):
        assert str(recuento[estado]) in plano, (
            f"el aviso no da la cifra de {estado} que sale del parser "
            f"({recuento[estado]})"
        )


def test_la_portada_no_duplica_las_urls_de_los_documentos():
    """A propósito: la de EELL caduca, y tenerla en dos ficheros es garantía de
    corregir solo uno. La portada enlaza nuestras páginas."""
    js = _home_js()
    for url in (URL_EELL, URL_EPA):
        assert url not in js, (
            "Una URL de documento se ha copiado a home.js. Deben vivir solo en su "
            "página; la portada enlaza al aviso de cada una."
        )
