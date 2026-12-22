"""
test_check_bdns.py — Tests del helper de reintentos `_get_bdns_con_retry`.

Cubre el comportamiento del retry con backoff exponencial implementado en
`docker/cron/scripts/check_bdns.py`:
  · Primer intento OK → devuelve la respuesta sin sleeps.
  · Fallo y luego OK → reintenta con backoff inicial.
  · Todos los intentos fallan (error de red) → devuelve None.
  · Todos los intentos devuelven status != 200 → devuelve None.
  · Los tiempos de espera siguen el patrón 2s → 4s → 8s.

El módulo `check_bdns.py` se carga con importlib.util porque:
  · `docker/cron/scripts/` no es un paquete Python (sin __init__.py).
  · Ejecuta side effects al importarse (os.makedirs sobre /app/logs/cron
    y logging.basicConfig contra archivo), que mockeamos antes de cargar.
  · Importa `pymysql`, que no está instalado en el venv local, así que
    se sustituye por un módulo falso en sys.modules.
"""
import importlib.util
import sys
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

_CHECK_BDNS_PATH = (
    Path(__file__).resolve().parents[1]
    / "docker" / "cron" / "scripts" / "check_bdns.py"
)


def _cargar_modulo():
    """Carga check_bdns.py con todas las dependencias problemáticas mockeadas."""
    # pymysql no está en el venv local — sustituirlo por un mock en sys.modules
    sys.modules.setdefault("pymysql", MagicMock())

    with patch("os.makedirs"), patch("logging.basicConfig"):
        spec = importlib.util.spec_from_file_location("check_bdns", _CHECK_BDNS_PATH)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


check_bdns = _cargar_modulo()


def _resp(status):
    """Fabrica un objeto Response simulado con el código indicado."""
    r = MagicMock()
    r.status_code = status
    r.json.return_value = {"ok": True}
    return r


# ──────────────────────────────────────────────
# Camino feliz
# ──────────────────────────────────────────────

def test_get_bdns_devuelve_respuesta_si_primer_intento_ok():
    """Si BDNS responde 200 a la primera, no hay reintentos ni sleeps."""
    with patch.object(check_bdns.requests, "get", return_value=_resp(200)) as g, \
         patch.object(check_bdns.time, "sleep") as s:
        resp = check_bdns._get_bdns_con_retry("http://x/test")

    assert resp is not None
    assert resp.status_code == 200
    assert g.call_count == 1
    assert s.call_count == 0


# ──────────────────────────────────────────────
# Recuperación tras un fallo
# ──────────────────────────────────────────────

def test_get_bdns_reintenta_y_devuelve_si_segundo_intento_ok():
    """Un timeout puntual no debe rendirse: en el 2º intento BDNS responde 200."""
    respuestas = [requests.Timeout("blip"), _resp(200)]

    def lado_efecto(*args, **kwargs):
        valor = respuestas.pop(0)
        if isinstance(valor, Exception):
            raise valor
        return valor

    with patch.object(check_bdns.requests, "get", side_effect=lado_efecto) as g, \
         patch.object(check_bdns.time, "sleep") as s:
        resp = check_bdns._get_bdns_con_retry("http://x/test")

    assert resp is not None
    assert g.call_count == 2
    assert s.call_count == 1
    assert s.call_args_list[0].args[0] == 2  # backoff inicial de 2s


# ──────────────────────────────────────────────
# Todos los intentos fallan
# ──────────────────────────────────────────────

def test_get_bdns_devuelve_none_si_todos_intentos_fallan_red():
    """3 errores de red consecutivos → la función se rinde con None."""
    with patch.object(
        check_bdns.requests, "get",
        side_effect=requests.ConnectionError("BDNS caído")
    ) as g, patch.object(check_bdns.time, "sleep") as s:
        resp = check_bdns._get_bdns_con_retry("http://x/test")

    assert resp is None
    assert g.call_count == 3              # 3 intentos completos
    assert s.call_count == 2              # se duerme entre 1-2 y 2-3, no después del 3


def test_get_bdns_devuelve_none_si_status_500_tres_veces():
    """BDNS responde 500 las 3 veces → la función se rinde con None."""
    with patch.object(check_bdns.requests, "get", return_value=_resp(500)) as g, \
         patch.object(check_bdns.time, "sleep") as s:
        resp = check_bdns._get_bdns_con_retry("http://x/test")

    assert resp is None
    assert g.call_count == 3
    assert s.call_count == 2


# ──────────────────────────────────────────────
# Backoff exponencial
# ──────────────────────────────────────────────

def test_get_bdns_backoff_exponencial_2_4_segundos():
    """
    Si fallan los 3 intentos, los sleeps deben ser exponenciales (2s y 4s).
    No se duerme tras el 3º intento porque no hay un 4º.
    """
    with patch.object(
        check_bdns.requests, "get",
        side_effect=requests.ConnectionError("BDNS caído")
    ), patch.object(check_bdns.time, "sleep") as s:
        check_bdns._get_bdns_con_retry("http://x/test")

    sleeps = [c.args[0] for c in s.call_args_list]
    assert sleeps == [2, 4]


# ──────────────────────────────────────────────
# Detección de la resolución de concesión
# ──────────────────────────────────────────────
#
# La API BDNS no expone ninguna fecha de resolución. El detalle
# `GET /convocatorias/{num}` que se consultaba antes devuelve 404 en todas las
# convocatorias, resueltas o no, así que la detección no funcionó nunca y el
# aviso de la portada no se cerró solo jamás. Lo que sí hay es la lista de
# `documentos` de la ficha, cada uno con su `datPublicacion`.
#
# Reconocer cuál de esos documentos es la resolución no es inmediato: la ficha
# lleva la resolución provisional de admitidos y excluidos, la definitiva, las
# correcciones de errores de ambas y la propuesta de resolución, y el título de
# la buena cambia cada año. Equivocarse hacia el lado fácil es peor que no
# detectar nada: el aviso desaparecería en agosto diciendo que ya hay
# resolución cuando el procedimiento va por la mitad.
#
# Estas son las diez convocatorias que recoge el proyecto, con los títulos y
# las fechas literales de la API, descargados el 22 de diciembre de 2026. Los
# tests van contra esta copia y no contra la red.
FICHAS = [
    ("EPA 2021", 591891, [
        ("2021-10-28", "Documento de la convocatoria en español"),
        ("2021-11-20", "Lista provisional de admitidos y excluidos"),
        ("2021-11-20", "Comisión de valoración"),
        ("2022-01-19", "Resolución de 21/12/2021"),
    ]),
    ("EPA 2022", 645245, [
        ("2022-08-30", "Documento de la convocatoria en español"),
        ("2022-09-22", "Comisión de valoración"),
        ("2022-09-30", "Relación provisional de admitidos y excluidos"),
        ("2022-12-15", "Resolución del procedimiento"),
        ("2022-12-15", "Anexo I Solicitudes Estimadas"),
        ("2022-12-15", "Anexo II Solicitudes desestimadas"),
        ("2022-12-15", "Anexo III Solicitudes desistidas"),
    ]),
    ("EPA 2023", 696633, [
        ("2023-05-23", "Anexo II Previsión de gastos y otras ayudas percibidas"),
        ("2023-05-23", "Anexo III Modelo declaración responsable"),
        ("2023-05-23", "Anexo V Formulario justificación de gastos"),
        ("2023-05-23", "Anexo I Modelo de solicitud"),
        ("2023-05-23", "Anexo VI Publicidad a insertar por entidades beneficiarias"),
        ("2023-05-23", "Anexo IV Modelo autorización consulta SS y AEAT"),
        ("2023-05-23", "Documento de la convocatoria en español"),
        ("2023-06-18", "Resolución ampliación plazo de presentación de solicitudes"),
        ("2023-08-16", "Lista provisional de admitidos y excluidos"),
        ("2023-11-06", "Resolución procedimiento"),
    ]),
    ("EPA 2024", 768855, [
        ("2024-06-23", "Anexo V Publicidad a insertar por entidades beneficiarias"),
        ("2024-06-23", "Anexo IV Memoria justificativa"),
        ("2024-06-23", "Anexo II Declaración responsable"),
        ("2024-06-23", "Documento de la convocatoria en español"),
        ("2024-06-23", "Anexo III Formulario Justificación de pagos"),
        ("2024-06-23", "Anexo I Línea de ayuda por la que opta"),
        ("2024-07-02", "Comisión de valoracion"),
        ("2024-07-24", "Resolución provisional admitidos y excluidos"),
        ("2024-08-09", "Resolución definitiva de admitidos y excluidos"),
        ("2024-10-31", "Resolución del procedimiento"),
    ]),
    ("EPA 2025", 830399, [
        ("2025-05-05", "Documento de la convocatoria en español"),
        ("2025-05-22", "Anexo_V_Publicidad"),
        ("2025-05-22", "Anexo_III_Memoria_de_actuación"),
        ("2025-05-22", "Corrección de errores"),
        ("2025-05-22", "Anexo_IV_Memoria_económica"),
        ("2025-08-07", "Resolución_provisional_admitidos_excluidos_a_tramite"),
        ("2025-08-07", "corrección_errores _resolución_provisional_listado_admitidos_excluidos"),
        ("2025-08-22", "corrección_error_2 _resolución_provisional_listado_admitidos_excluidos"),
        ("2025-09-10", "Resolución_definitiva_admitidos_excluidos_a_tramite"),
        ("2025-09-22", "corrección_errores _resolución_provisional_listado_admitidos_excluidos"),
        ("2025-10-30", "Propuesta de resolución provisional"),
        ("2025-12-03", "Resolución de concesión de subvenciones"),
    ]),
    ("EPA 2026", 904714, [
        ("2026-05-11", "Documento de la convocatoria en español"),
        ("2026-06-24", "Comisión de Valoración"),
        ("2026-08-06", "Resolucion provisional de admitidos y excluidos"),
        ("2026-08-21", "Resolución definitiva de admitidos y excluidos"),
        ("2026-09-02", "Modificacion Resolucion definitiva admitidos y excluidos"),
        ("2026-11-04", "Propuesta provisional de Resolución de concesión"),
        ("2026-12-21", "Resolución de concesión"),
    ]),
    ("EELL 2023", 696605, [
        ("2023-05-19", "Modelo memoria descriptiva del proyecto"),
        ("2023-05-19", "Documento de la convocatoria en español"),
        ("2023-05-19", "Modelo memoria técnica"),
        ("2023-07-25", "Designación Vocales Comisión Evaluación"),
        ("2023-09-07", "Anexo II Cronograma de actuaciones"),
        ("2023-09-14", "Lista provisional de admitidos y excluidos"),
        ("2023-10-05", "Lista definitiva admitidos y excluidos y propuesta de resolución"),
        ("2023-10-05", "Anexo V - DECLARACIÓN DE RENUNCIA A LA SUBVENCIÓN (editable)"),
        ("2023-12-04", "Propuesta definitiva de beneficiarios"),
        ("2023-12-18", "Anexos a la Resolución definitiva"),
        ("2023-12-18", "Resolución del procedimiento"),
        ("2024-04-10", "Resolución convalidación actos viciados"),
    ]),
    ("EELL 2024", 765190, [
        ("2024-05-31", "Anexo III Modelo de memoria técnica"),
        ("2024-05-31", "Documento de la convocatoria en español"),
        ("2024-05-31", "Anexo I Modelo de memoria descriptiva"),
        ("2024-05-31", "Anexo II Cronograma de actuaciones"),
        ("2024-07-05", "Nombramiento Comisión de Valoración"),
        ("2024-08-30", "Relacion provisional de admitidos y excluidos"),
        ("2024-09-19", "Relacion definitiva de admitidos y excluidos con propuesta de resolución"),
        ("2024-09-21", "Corrección errores Resolución definitiva de admitidos"),
        ("2024-10-09", "Propuesta provisional de concesión"),
        ("2024-10-17", "Propuesta Resolución Definitiva"),
        ("2024-11-20", "Resolución del procedimiento"),
    ]),
    ("EELL 2025", 823367, [
        ("2025-03-27", "Documento de la convocatoria en español"),
        ("2025-04-03", "Corrección de errores de la convoctoria"),
        ("2025-04-03", "Anexo I Memoria descriptiva"),
        ("2025-04-03", "Formulario de solicitud"),
        ("2025-04-03", "Anexo II Cronograma"),
        ("2025-04-03", "Anexo III Memoria técnica"),
        ("2025-04-11", "Corrección de errores 2"),
        ("2025-07-24", "Resolución provisional admitidos y excluidos"),
        ("2025-07-29", "Corrección de errores de la Resol provisional admitidos y excluidos"),
        ("2025-09-15", "Resolución_definitiva_admitidos_excluidos_a_tramite"),
        ("2025-09-25", "Corrección_errores_resolución_definitiva_admitidos_y_excluidos"),
        ("2025-10-15", "Correccion_errores_2_resolucion_definitiva_admitidos_y_excluidos"),
        ("2025-11-11", "Comision de valoracion"),
        ("2025-11-24", "Propuesta_de_Resolución_provisional_de_concesión"),
        ("2025-12-10", "Resolución de concesión"),
    ]),
    ("EELL 2026", 897468, [
        ("2026-04-08", "Documento de la convocatoria en español"),
        ("2026-06-24", "Comisión de Evaluación"),
        ("2026-11-24", "Resolucion de concesión"),
    ]),
]

# Lo que debe sacar de cada ficha. EPA 2021 es la única que se le escapa: su
# resolución está colgada como «Resolución de 21/12/2021», sin más. Es
# historia, ya tiene su fecha en la base y el cron no la vuelve a consultar
# (solo pregunta por las del año en curso sin fecha_resolucion).
RESOLUCIONES_ESPERADAS = {
    "EPA 2021": None,
    "EPA 2022": date(2022, 12, 15),
    "EPA 2023": date(2023, 11, 6),
    "EPA 2024": date(2024, 10, 31),
    "EPA 2025": date(2025, 12, 3),
    "EPA 2026": date(2026, 12, 21),
    "EELL 2023": date(2023, 12, 18),
    "EELL 2024": date(2024, 11, 20),
    "EELL 2025": date(2025, 12, 10),
    "EELL 2026": date(2026, 11, 24),
}


def _ficha(documentos):
    """Respuesta simulada de `GET /convocatorias?vpd=GE&numConv=...`."""
    r = MagicMock()
    r.status_code = 200
    r.json.return_value = {"documentos": [
        {"datPublicacion": fecha, "descripcion": desc} for fecha, desc in documentos
    ]}
    return r


@pytest.mark.parametrize("nombre,num,documentos", FICHAS,
                         ids=[f[0] for f in FICHAS])
def test_encuentra_la_resolucion_de_cada_convocatoria(nombre, num, documentos):
    """De cada ficha real sale la fecha de su resolución de concesión."""
    with patch.object(check_bdns, "_get_bdns_con_retry",
                      return_value=_ficha(documentos)):
        assert check_bdns.consultar_resolucion_bdns(num) == RESOLUCIONES_ESPERADAS[nombre]


@pytest.mark.parametrize("nombre,num,documentos", FICHAS,
                         ids=[f[0] for f in FICHAS])
def test_ninguna_ficha_tiene_dos_documentos_que_parezcan_la_resolucion(
    nombre, num, documentos
):
    """
    Un solo documento por ficha, o ninguno.

    Si la regla empezara a reconocer dos, la fecha registrada dependería de
    cuál llegara antes. No pasa en ninguno de los diez años, y este test avisa
    si algún año deja de cumplirse.
    """
    aciertos = [d for d in documentos if check_bdns.es_resolucion_final(d[1])]
    esperados = 0 if RESOLUCIONES_ESPERADAS[nombre] is None else 1
    assert len(aciertos) == esperados, f"reconoce de más o de menos: {aciertos}"


# Los señuelos: todos los documentos de las diez fichas que hablan de
# resolución, de concesión o de propuesta y NO son la resolución de concesión.
SENUELOS = sorted({
    desc
    for _, _, documentos in FICHAS
    for _, desc in documentos
    if any(p in desc.lower() for p in ("resoluc", "concesi", "propuesta"))
} - {
    "Resolución del procedimiento", "Resolución procedimiento",
    "Resolución de concesión", "Resolucion de concesión",
    "Resolución de concesión de subvenciones",
})


@pytest.mark.parametrize("descripcion", SENUELOS)
def test_descarta_los_documentos_que_no_son_la_resolucion(descripcion):
    """Ninguno de los señuelos cuenta como resolución de concesión."""
    assert check_bdns.es_resolucion_final(descripcion) is False


def test_la_propuesta_provisional_no_cierra_el_aviso():
    """
    El caso concreto que habría roto la web este año.

    El 4 de noviembre de 2026 la BDNS colgó «Propuesta provisional de
    Resolución de concesión» de la EPA 2026. Lleva «Resolución de concesión»
    dentro del título, así que una regla que solo buscara eso habría dado la
    convocatoria por resuelta mes y medio antes de tiempo, borrando el aviso
    de la portada y poniendo el 4 de noviembre como fecha de resolución en la
    tabla pública de convocatorias.
    """
    assert check_bdns.es_resolucion_final(
        "Propuesta provisional de Resolución de concesión") is False
    assert check_bdns.es_resolucion_final("Resolución de concesión") is True


def test_la_definitiva_de_admitidos_no_es_la_resolucion():
    """
    «Resolución definitiva de admitidos y excluidos» es la lista de quién
    entra a valorarse, no la concesión. Sale en agosto; la resolución llega
    en noviembre o diciembre.
    """
    assert check_bdns.es_resolucion_final(
        "Resolución definitiva de admitidos y excluidos") is False
    assert check_bdns.es_resolucion_final(
        "Resolución_definitiva_admitidos_excluidos_a_tramite") is False


@pytest.mark.parametrize("descripcion", [
    "Resolución del procedimiento",     # 2022, 2023, 2024
    "Resolución procedimiento",         # 2023, sin «del»
    "Resolución de concesión",          # 2026 EPA, 2025 EELL
    "Resolucion de concesión",          # 2026 EELL, sin tilde en la primera
    "Resolución de concesión de subvenciones",   # 2025 EPA
    "RESOLUCIÓN DE CONCESIÓN",          # por si algún año grita
    "resolucion de concesion",          # ni tildes ni mayúsculas
])
def test_reconoce_el_titulo_escriba_como_escriba(descripcion):
    """
    Cada año lo titulan de una manera y no siempre con las tildes puestas,
    así que la comparación va en minúsculas y sin acentos.
    """
    assert check_bdns.es_resolucion_final(descripcion) is True


def test_consulta_la_ficha_y_no_el_detalle_que_devuelve_404():
    """
    La llamada tiene que ser al listado con `?numConv=`.

    El detalle `GET /convocatorias/{num}` devuelve 404 siempre, y era justo lo
    que se consultaba antes. Si alguien lo reescribe así otra vez, este test
    lo para.
    """
    with patch.object(check_bdns, "_get_bdns_con_retry",
                      return_value=_ficha([])) as g:
        check_bdns.consultar_resolucion_bdns(904714)

    url = g.call_args.args[0]
    assert url.endswith("/convocatorias"), f"consulta {url}"
    assert "904714" not in url, "el número no va en la ruta, va en los parámetros"
    assert g.call_args.kwargs["params"] == {"vpd": "GE", "numConv": 904714}


def test_sin_documentos_la_convocatoria_sigue_pendiente():
    """Ficha sin lista de documentos: no se inventa una fecha."""
    for respuesta in ({}, {"documentos": None}, {"documentos": []}):
        r = MagicMock()
        r.status_code = 200
        r.json.return_value = respuesta
        with patch.object(check_bdns, "_get_bdns_con_retry", return_value=r):
            assert check_bdns.consultar_resolucion_bdns(904714) is None


def test_si_la_bdns_no_responde_la_convocatoria_sigue_pendiente():
    """Con la API caída se deja pendiente y se reintenta al siguiente ciclo."""
    with patch.object(check_bdns, "_get_bdns_con_retry", return_value=None):
        assert check_bdns.consultar_resolucion_bdns(904714) is None


def test_si_la_respuesta_no_es_json_la_convocatoria_sigue_pendiente():
    """
    Si la BDNS devuelve 200 con una página de error en vez de JSON, se deja
    pendiente en vez de reventar: este script corre solo y sin nadie mirando.
    """
    r = MagicMock()
    r.status_code = 200
    r.json.side_effect = ValueError("no es JSON")
    with patch.object(check_bdns, "_get_bdns_con_retry", return_value=r):
        assert check_bdns.consultar_resolucion_bdns(904714) is None


def test_si_hay_resolucion_y_correccion_se_queda_la_primera():
    """
    Si algún año cuelgan la resolución y después una corrección de errores de
    la propia resolución, la fecha que vale es la de la resolución.
    """
    documentos = [
        ("2026-12-21", "Resolución de concesión"),
        ("2027-01-15", "Corrección de errores de la Resolución de concesión"),
    ]
    with patch.object(check_bdns, "_get_bdns_con_retry",
                      return_value=_ficha(documentos)):
        assert check_bdns.consultar_resolucion_bdns(904714) == date(2026, 12, 21)


def test_una_fecha_ilegible_no_tumba_la_deteccion():
    """
    Si la fecha del documento viene en un formato que no se entiende, ese
    documento no cuenta, pero los demás sí.
    """
    documentos = [
        ("21 de diciembre de 2026", "Resolución de concesión"),
        ("2026-12-21", "Resolución del procedimiento"),
    ]
    with patch.object(check_bdns, "_get_bdns_con_retry",
                      return_value=_ficha(documentos)):
        assert check_bdns.consultar_resolucion_bdns(904714) == date(2026, 12, 21)


def test_la_fecha_encontrada_se_escribe_en_la_base():
    """
    Lo que cierra el aviso de la portada es el UPDATE, no la detección: este
    test comprueba que `comprobar_resoluciones` llega hasta el final y guarda
    la fecha de la convocatoria pendiente.
    """
    conn = MagicMock()
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [(7, 904714, "epa")]

    with patch.object(check_bdns, "consultar_resolucion_bdns",
                      return_value=date(2026, 12, 21)), \
         patch.object(check_bdns, "actualizar_fecha_resolucion") as upd:
        check_bdns.comprobar_resoluciones(conn)

    upd.assert_called_once_with(conn, 7, date(2026, 12, 21))


def test_sin_convocatorias_pendientes_no_se_llama_a_la_api():
    """
    Cuando las dos convocatorias del año ya tienen fecha, el script no
    molesta a la BDNS.
    """
    conn = MagicMock()
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []

    with patch.object(check_bdns, "consultar_resolucion_bdns") as consulta:
        check_bdns.comprobar_resoluciones(conn)

    consulta.assert_not_called()
