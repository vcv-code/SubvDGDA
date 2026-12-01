"""
Bloque «Qué ha pasado después: la justificación de las ayudas».

Estos datos NO salen de la BDNS ni de la API: proceden de una respuesta de
transparencia de la Secretaría de Estado de Derechos Sociales (9-9-2026). Por
eso van escritos en el HTML, que es la excepción, y por eso se vigilan aquí:
cuando llegue información nueva hay que tocar la página a mano y es fácil
dejarse algo a medias —la fecha vieja, un recuento que ya no cuadra—.

LO MÁS IMPORTANTE que comprueba este fichero es que la página NO diga que
alguien devolvió dinero. La respuesta dice literalmente que no hay renuncias,
ni pérdidas del derecho al cobro, ni expedientes de reintegro: lo único que
consta son justificaciones presentadas fuera de plazo. Son cosas distintas, y
confundirlas sería afirmar algo falso sobre ayuntamientos a los que se nombra.

DÓNDE VIVE EL BLOQUE. En `transparencia.html`, desde el 30-11-2026. Estaba en
la página de EELL y de los mismos datos había DOS versiones, una en cada
página, que no decían lo mismo: allí el relato y las entidades una a una, aquí
los porcentajes y los importes. Se fusionaron, porque al llegar información
nueva habría habido que tocar las dos y la corta es la que se olvida.
"""
import re
from pathlib import Path

HTML = Path("frontend/transparencia.html").read_text(encoding="utf-8")
EELL = Path("frontend/estadisticas-eell.html").read_text(encoding="utf-8")
CSS = Path("frontend/css/styles.css").read_text(encoding="utf-8")


def _bloque():
    # Se ancla en el COMIENZO del bloque y no en lo que haya antes: con un
    # ancla anterior, cualquier bloque intercalado entraba en esta porción y
    # hacía fallar tests que no tenían nada que ver. Pasó ya una vez, al
    # añadir el del mínimo de 10.000 € en la página de EELL.
    ini = HTML.index('id="justificacion"')
    return HTML[ini:HTML.index('<!-- /justificación -->')]


def _texto_plano():
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _bloque()))


def test_el_bloque_existe():
    assert "la justificación de las ayudas" in HTML
    assert '<!-- /justificación -->' in HTML


def test_la_pagina_de_eell_remite_al_bloque_y_no_lo_repite():
    """La mitad del arreglo que no se ve.

    De estos datos había dos versiones, una en cada página. Quien mira las
    cifras de EELL sigue queriendo saber qué pasó después con ese dinero, así
    que allí queda un enlace; lo que no puede volver es una segunda copia de
    las cifras, porque entonces vuelve el problema: al actualizar habría que
    tocar dos páginas y una se queda vieja sin que nadie lo note.
    """
    assert 'transparencia.html#justificacion' in EELL, (
        "la página de EELL ya no remite al bloque"
    )
    assert 'id="justificacion"' in HTML, "el ancla a la que remite no existe"
    for cifra in ("5 de 60", "21 de 55", "188.000", "625.000"):
        assert cifra not in EELL, (
            f"«{cifra}» ha vuelto a la página de EELL: son las cifras que "
            f"ahora viven solo en transparencia.html"
        )


def test_no_se_afirma_que_nadie_devolviera_dinero():
    """El error que este bloque NO puede cometer.

    La respuesta administrativa distingue cuatro supuestos y solo uno tiene
    nombres detrás. Decir que estos ayuntamientos «devolvieron» o «perdieron»
    la subvención sería falso: lo que consta es que no justificaron en plazo.
    """
    texto = _texto_plano()
    assert "no hay dinero devuelto ni recuperado" in texto
    assert "no presentaron la justificación en plazo" in texto
    for prohibido in ("han devuelto la subvención", "perdieron la ayuda",
                      "se les ha retirado"):
        assert prohibido not in texto, f"afirmación no sostenida: {prohibido}"


def test_estan_los_tres_hallazgos_negativos():
    """Son el titular: que no se haya recuperado nada es el dato."""
    texto = _texto_plano()
    assert "Ninguna entidad local ha renunciado" in texto
    assert "Ninguna ha perdido el derecho al cobro" in texto
    assert "No consta ningún expediente de reintegro" in texto


def test_el_recuento_coincide_con_las_listas():
    """Si se añade o quita una entidad, el rótulo del desplegable miente.

    El rótulo es lo ÚNICO que se ve sin desplegar, y además el buscador del
    navegador no entra en un `<details>` cerrado: si ahí dice una cifra que no
    es, no hay forma de que nadie lo note.

    La cifra se saca del propio rótulo en vez de compararla con un literal.
    Así el test sigue valiendo si se reescribe la frase —pasó al fusionar los
    dos bloques, cuando el rótulo pasó de «5 entidades fuera de plazo» a
    «5 de 60 fuera de plazo, el 8 %»— y sigue cazando lo que importa, que es
    que el número y la lista dejen de coincidir.
    """
    bloque = _bloque()
    det = bloque.split('<details')
    assert len(det) == 3, "deberían ser dos desplegables, 2023 y 2024"

    for trozo, anio, esperado in ((det[1], 2023, 5), (det[2], 2024, 21)):
        entidades = trozo.count("<li>")
        rotulo = re.search(r"<summary[^>]*>(.*?)</summary>", trozo, re.S).group(1)
        rotulo = " ".join(re.sub(r"<[^>]+>", " ", rotulo).split())
        dice = int(re.search(rf"{anio}\s*—\s*(\d+)", rotulo).group(1))
        assert entidades == esperado, (
            f"{anio}: la lista tiene {entidades} entidades, se esperaban {esperado}"
        )
        assert dice == entidades, (
            f"{anio}: el rótulo dice {dice} y la lista tiene {entidades} — «{rotulo}»"
        )


def test_los_expedientes_estan_bien_formados_y_no_se_repiten():
    """Un número de expediente mal copiado señala a quien no es.

    Los dos años van con barra, `EXP2023/008825`, que es el formato de la
    resolución y el de la base. Antes los de 2023 se transcribían sin barra
    porque así venían en la respuesta de transparencia, y eso tenía un efecto
    que no se vio: pegados en el buscador de esta misma web devolvían CERO
    resultados. Son los mismos cinco expedientes —se comprobó que los nombres
    coinciden uno a uno con los de la base—, así que reproducir la errata de
    la fuente solo conseguía que el número no llevara a ninguna parte.
    """
    exps = re.findall(r'class="justif__exp">([^<]+)</span>', _bloque())
    assert len(exps) == 26, f"{len(exps)} expedientes, deberían ser 26"
    assert len(set(exps)) == len(exps), "hay expedientes repetidos"
    for e in exps:
        assert re.fullmatch(r"EXP20\d{2}/\d{6}", e), (
            f"formato raro: {e}. Debe ser EXPaaaa/nnnnnn, como en la base: si no, "
            "el número no se encuentra en el buscador."
        )


def test_granada_aparece_en_los_dos_anios():
    """Es el hallazgo que destaca el texto; si deja de ser cierto al
    actualizar los datos, hay que quitar la frase."""
    det = _bloque().split('<details')
    assert "Granada" in det[1] and "Granada" in det[2]
    assert "Granada aparece en las dos listas" in _texto_plano()


def test_se_cita_la_fuente_y_la_fecha():
    """Sin fecha el dato no vale: la revisión sigue abierta."""
    texto = _texto_plano()
    assert "Secretaría de Estado de Derechos Sociales" in texto
    assert "9 de septiembre de 2026" in texto


def test_se_avisa_de_que_los_datos_son_provisionales():
    """Los tres «ninguna» se leen como un cierre y no lo son.

    Cuando se respondió, la revisión de las cuentas justificativas seguía
    abierta y de 2025 solo se contestaron dos de las cuatro preguntas. Sin
    este aviso, la página estaría dando por cerrado algo que sigue en curso.
    """
    texto = _texto_plano()
    assert "provisionales" in texto
    assert "2025" in texto and "en ejecución" in texto
    assert "Seguimos pidiendo la información actualizada" in texto


def test_se_explica_que_no_justificar_lleva_a_reintegro():
    """Es lo que convierte la lista en relevante y no en una anécdota: el
    siguiente paso de quien no arregla los papeles está en la ley."""
    texto = _texto_plano()
    assert "causa de\n reintegro" in texto or "causa de reintegro" in texto
    assert "Ley 38/2003" in texto and "37.1.c" in texto


def test_las_dos_entidades_que_regularizaron_se_marcan():
    """Granada y Puigverd de Lérida sí justificaron tras el requerimiento.
    Dejarlas en la lista a secas las trataría igual que a las demás."""
    det = _bloque().split('<details')[1]
    assert det.count('justif__ok') == 2
    assert "Puigverd de Lérida" in det


def test_no_hay_estilos_en_linea():
    """Regla del proyecto: las clases van en styles.css."""
    assert 'style="' not in _bloque()


def test_las_clases_tienen_estilo_definido():
    for clase in set(re.findall(r"justif__[a-z]+", _bloque())):
        assert f".{clase}" in CSS, f"falta .{clase} en styles.css"


def test_el_texto_es_legible():
    """Suelo de 0.875rem para texto corrido, que es criterio del sitio.
    Se permite menos solo en el número de expediente y la etiqueta verde,
    que son apoyos y no texto que haya que leer seguido.
    """
    bloque_css = CSS[CSS.index("JUSTIFICACIÓN DE LAS AYUDAS"):]
    medidas = 0
    for selector, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", bloque_css):
        selector = selector.strip()
        if "justif__" not in selector:
            continue
        # Los pseudoelementos (el triángulo ▶ del desplegable) no son texto.
        if "::" in selector:
            continue
        # El expediente y la etiqueta verde son apoyos, no texto corrido.
        if "justif__exp" in selector or "justif__ok" in selector:
            continue
        tam = re.search(r"font-size:\s*([\d.]+)rem", cuerpo)
        if not tam:
            continue
        medidas += 1
        assert float(tam.group(1)) >= 0.875, \
            f"{selector} va a {tam.group(1)}rem, por debajo del suelo"
    assert medidas >= 3, "no se ha medido casi nada: ¿cambió el nombre del bloque?"


def test_se_cuenta_que_hubo_que_reclamar_las_dos_veces():
    """No es una queja decorativa: es la parte práctica del bloque.

    Quien lea esto y quiera pedir sus propios datos necesita saber que la
    primera respuesta puede ser un «está en revisión» y que reclamar funciona.
    Sin esto, el bloque es un dato; con esto, es algo que otra persona puede
    repetir.
    """
    texto = _texto_plano()
    assert "Consejo de Transparencia y Buen Gobierno" in texto
    assert "no es un caso aislado" in texto.lower()
    assert "las dos veces la reclamación prosperó" in texto
    # A Herramientas y no a Recursos: «cómo se reclama» es un trámite y vive
    # con las guías, no con el directorio de organizaciones.
    assert 'href="herramientas.html"' in _bloque(), "falta el enlace al cómo"
