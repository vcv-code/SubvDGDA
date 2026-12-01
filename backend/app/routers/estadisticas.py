from collections import defaultdict
from statistics import median

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from sqlalchemy import func, case, distinct

from ..db import get_db
from ..models import (
    Solicitud, Convocatoria, Concesion, Beneficiario, CausaExclusion,
    Agrupacion, AgrupacionMiembro,
)
from ..schemas import (
    CausaFamilia,
    EstadisticasOut, EstadisticaAnio, UmbralAnio, UmbralLinea,
    EstadisticasEpaOut, EpaAnio, TopBeneficiarioEpa, RangoImporte,
    EstadisticasEellOut, CcaaItem, ProvinciaItem, ConcentracionItem, TramoPoblacion,
    EellAnioRecurrencia, ExclusionesStats, ExclusionAnio, CausaFrecuente,
    ResumenTablaOut, ResumenFilaTabla,
)

router = APIRouter(prefix="/estadisticas", tags=["estadisticas"])


# ──────────────────────────────────────────────
# RESUMEN POR CONVOCATORIA (tabla)
# Agregación pública por (tipo, año): recuento por estado + importe concedido.
# La usan la home (pública) y /privado/resumen-tabla (misma lógica, sin duplicar).
# ──────────────────────────────────────────────

def construir_resumen_tabla(db: Session) -> ResumenTablaOut:
    filas = []
    total_global = concedidas_total = 0
    importe_global = 0.0

    convocatorias = db.query(Convocatoria).order_by(
        Convocatoria.tipo_convoc, Convocatoria.anio_convocatoria
    ).all()

    for conv in convocatorias:
        solicitudes = db.query(Solicitud).filter(Solicitud.id_convoc == conv.id_convoc).all()
        total    = len(solicitudes)
        conced   = sum(1 for s in solicitudes if s.estado == "concedida")
        no_benef = sum(1 for s in solicitudes if s.estado == "no_beneficiaria")
        excl     = sum(1 for s in solicitudes if s.estado == "excluida")
        desist   = sum(1 for s in solicitudes if s.estado == "desistida")

        ids_conced = [s.id_solic for s in solicitudes if s.estado == "concedida"]
        importe = 0.0
        if ids_conced:
            concesiones = db.query(Concesion).filter(Concesion.id_solic.in_(ids_conced)).all()
            importe = float(sum(c.importe for c in concesiones if c.importe))

        filas.append(ResumenFilaTabla(
            tipo=conv.tipo_convoc,
            anio=conv.anio_convocatoria,
            total=total,
            concedidas=conced,
            no_beneficiarias=no_benef,
            excluidas=excl,
            desistidas=desist,
            importe_total=round(importe, 2),
        ))
        total_global     += total
        concedidas_total += conced
        importe_global   += importe

    return ResumenTablaOut(
        filas=filas,
        total_global=total_global,
        concedidas_total=concedidas_total,
        importe_global=round(importe_global, 2),
    )


@router.get("/resumen-convocatorias", response_model=ResumenTablaOut)
def resumen_convocatorias(response: Response, db: Session = Depends(get_db)):
    """Tabla resumen de solicitudes por tipo y año (recuento por estado + importe).
    Pública: se muestra al final de la home. Cache-Control 1 h."""
    response.headers["Cache-Control"] = "public, max-age=3600"
    return construir_resumen_tabla(db)


# ──────────────────────────────────────────────
# EXCLUSIONES (compartido por /epas y /eell)
# ──────────────────────────────────────────────

def _stats_exclusiones(db: Session, tipo: str, top_n: int = 8) -> ExclusionesStats:
    """Bloque de exclusiones para las páginas de estadísticas:

    - `por_anio`: nº de excluidas por año (comparable entre años).
    - `causas_frecuentes`: top de causas SOLO del último año con exclusiones.
      No se mezclan años porque cada convocatoria usa su propia numeración
      (el "5" de 2023 no es el "5" de 2025). El motivo sale del catálogo
      `causas_exclusion`; una solicitud con varias causas ("2;6.a") suma
      en cada una de ellas.
    """
    filas = (
        db.query(Convocatoria.anio_convocatoria, Solicitud.causa_exclusion)
        .join(Solicitud, Solicitud.id_convoc == Convocatoria.id_convoc)
        .filter(Convocatoria.tipo_convoc == tipo, Solicitud.estado == "excluida")
        .all()
    )
    if not filas:
        return ExclusionesStats()

    por_anio: dict[int, int] = defaultdict(int)
    for anio, _ in filas:
        por_anio[anio] += 1

    ultimo = max(por_anio)

    # Frecuencia de cada código en el último año
    conteo: dict[str, int] = defaultdict(int)
    for anio, causa in filas:
        if anio != ultimo or not causa:
            continue
        for codigo in causa.split(";"):
            if codigo:
                conteo[codigo] += 1

    # Resolver código → motivo con el catálogo de ese (tipo, año)
    leyenda = {
        c.codigo: c.motivo
        for c in db.query(CausaExclusion)
                   .filter(CausaExclusion.tipo_convoc == tipo, CausaExclusion.anio == ultimo)
    }

    frecuentes = sorted(conteo.items(), key=lambda kv: (-kv[1], kv[0]))[:top_n]

    familias, anios_familias = _familias_de_exclusion(db, tipo, filas)

    return ExclusionesStats(
        por_anio=[ExclusionAnio(anio=a, total=t) for a, t in sorted(por_anio.items())],
        causas_anio=ultimo,
        causas_frecuentes=[
            CausaFrecuente(codigo=cod, motivo=leyenda.get(cod, ""), total=tot)
            for cod, tot in frecuentes
        ],
        causas_familias=familias,
        familias_anios=anios_familias,
    )


def _familias_de_exclusion(db: Session, tipo: str, filas) -> tuple[list[CausaFamilia], list[int]]:
    """Los códigos de TODAS las convocatorias agrupados por requisito que falla.

    Es la única manera de sumar años en una misma gráfica: los códigos no son
    comparables entre convocatorias —2024 numera con letras (A-M) y las demás
    con números— y el catálogo lleva por eso una `familia` por código.

    Se cuentan SOLICITUDES DISTINTAS, no marcas. Una solicitud que incumple
    tres declaraciones responsables lleva tres códigos de la misma familia y
    tiene que contar una vez, o esa barra se dispara frente a las demás (en
    EELL son 226 marcas y 105 solicitudes).

    Devuelve lista vacía si ningún código de ese tipo tiene familia asignada,
    que es hoy el caso de EPA. Así el bloque es opcional y añadir las familias
    de EPA no exige tocar nada más.
    """
    familia_de = {
        (c.anio, c.codigo): c.familia
        for c in db.query(CausaExclusion).filter(CausaExclusion.tipo_convoc == tipo)
        if c.familia
    }
    if not familia_de:
        return [], []

    # {familia: {ids de solicitud}} — el id lo hace el par (año, posición), que
    # aquí no tenemos; se usa el índice de la fila, que es único por solicitud.
    solicitudes: dict[str, set[int]] = defaultdict(set)
    anios: set[int] = set()
    for i, (anio, causa) in enumerate(filas):
        if not causa:
            continue
        for codigo in causa.split(";"):
            codigo = codigo.strip()
            familia = familia_de.get((anio, codigo))
            if familia:
                solicitudes[familia].add(i)
                anios.add(anio)

    orden = sorted(solicitudes.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    return (
        [CausaFamilia(familia=f, solicitudes=len(ids)) for f, ids in orden],
        sorted(anios),
    )


@router.get("/", response_model=EstadisticasOut)
def get_estadisticas(response: Response, db: Session = Depends(get_db)):
    """
    Totales por año y tipo (EPA/EELL): conteo por estado e importe concedido.
    Usado por los gráficos de home.js y por las páginas de estadísticas.
    Cache-Control: 1 hora — los datos cambian como mucho 1-2 veces al año.
    """
    response.headers["Cache-Control"] = "public, max-age=3600"
    filas = (
        db.query(
            Convocatoria.anio_convocatoria,
            Convocatoria.tipo_convoc,
            func.count(Solicitud.id_solic).label("total"),
            func.sum(case((Solicitud.estado == "concedida",       1), else_=0)).label("concedidas"),
            func.sum(case((Solicitud.estado == "no_beneficiaria", 1), else_=0)).label("no_beneficiarias"),
            func.sum(case((Solicitud.estado == "excluida",        1), else_=0)).label("excluidas"),
            func.sum(case((Solicitud.estado == "desistida",       1), else_=0)).label("desistidas"),
            func.coalesce(func.sum(Concesion.importe), 0).label("importe_total"),
        )
        .join(Solicitud, Solicitud.id_convoc == Convocatoria.id_convoc)
        .outerjoin(Concesion, Concesion.id_solic == Solicitud.id_solic)
        .group_by(Convocatoria.anio_convocatoria, Convocatoria.tipo_convoc)
        .order_by(Convocatoria.tipo_convoc, Convocatoria.anio_convocatoria)
        .all()
    )

    por_anio = [
        EstadisticaAnio(
            anio             = f.anio_convocatoria,
            tipo             = f.tipo_convoc,
            total            = f.total,
            concedidas       = f.concedidas,
            no_beneficiarias = f.no_beneficiarias,
            excluidas        = f.excluidas,
            desistidas       = f.desistidas,
            importe_total    = float(f.importe_total),
        )
        for f in filas
    ]

    entidades_unicas = db.query(func.count(distinct(Solicitud.id_benef))).scalar()

    # El mismo recuento repartido por tipo de entidad, para la portada.
    #
    # Se cuenta por `tipo_benef` y no por el tipo de convocatoria porque es la
    # entidad lo que se quiere contar, no la convocatoria a la que fue. Y se
    # consulta aparte en vez de deducirlo de `por_anio`: ahí una entidad que
    # haya pedido tres años seguidos aparece tres veces, y lo que se busca es
    # cuántas distintas han pasado por aquí, sin importar el año.
    por_tipo = dict(
        db.query(Beneficiario.tipo_benef, func.count(distinct(Solicitud.id_benef)))
          .join(Solicitud, Solicitud.id_benef == Beneficiario.id_benef)
          .group_by(Beneficiario.tipo_benef)
          .all()
    )
    entidades_unicas_epa  = por_tipo.get("asociacion", 0)
    entidades_unicas_eell = por_tipo.get("entidad_local", 0)

    # Las que han cobrado alguna vez, en cualquier año. La diferencia con el
    # total no es un matiz: han pedido 3.361 y han cobrado 1.263, así que una
    # portada que no lo diga triplica el alcance real de estas ayudas.
    entidades_con_ayuda = (
        db.query(func.count(distinct(Solicitud.id_benef)))
          .filter(Solicitud.estado == "concedida")
          .scalar()
    )

    # ── Umbrales de puntuación (corte de concesión por año) ──
    # "Hubo corte" cuando existen no_beneficiarias: entidades admitidas que se
    # quedaron sin subvención por puntuación (presupuesto agotado). Si no las
    # hay, todas las admitidas obtuvieron ayuda (sin corte). El umbral es la
    # puntuación mínima entre las concedidas; para EPA con línea (2024+) se da
    # por línea, porque cada línea tiene su propio presupuesto y su propio corte.
    con_corte = {
        (t, a) for (t, a) in db.query(
            Convocatoria.tipo_convoc, Convocatoria.anio_convocatoria
        ).join(Solicitud, Solicitud.id_convoc == Convocatoria.id_convoc)
         .filter(Solicitud.estado == "no_beneficiaria").distinct().all()
    }

    punt_rows = (
        db.query(
            Convocatoria.tipo_convoc, Convocatoria.anio_convocatoria,
            Concesion.linea, Solicitud.puntuacion,
        )
        .join(Solicitud, Solicitud.id_convoc == Convocatoria.id_convoc)
        .join(Concesion, Concesion.id_solic == Solicitud.id_solic)
        .filter(Solicitud.estado == "concedida", Solicitud.puntuacion.isnot(None))
        .all()
    )

    glob: dict[tuple, list] = defaultdict(list)
    por_linea: dict[tuple, dict] = defaultdict(lambda: defaultdict(list))
    for r in punt_rows:
        clave = (r.tipo_convoc, r.anio_convocatoria)
        glob[clave].append(float(r.puntuacion))
        if r.linea:
            por_linea[clave][r.linea].append(float(r.puntuacion))

    umbrales = []
    for (tipo, anio) in sorted(glob.keys()):
        if (tipo, anio) not in con_corte:
            umbrales.append(UmbralAnio(tipo=tipo, anio=anio, hubo_corte=False))
        elif tipo == "epa" and por_linea[(tipo, anio)]:
            umbrales.append(UmbralAnio(
                tipo=tipo, anio=anio, hubo_corte=True,
                por_linea=[
                    UmbralLinea(linea=l, umbral=round(min(v), 2))
                    for l, v in sorted(por_linea[(tipo, anio)].items())
                ],
            ))
        else:
            umbrales.append(UmbralAnio(
                tipo=tipo, anio=anio, hubo_corte=True,
                umbral=round(min(glob[(tipo, anio)]), 2),
            ))

    return EstadisticasOut(
        por_anio         = por_anio,
        total_registros  = sum(f.total for f in filas),
        total_concedidas = sum(f.concedidas for f in filas),
        importe_global   = sum(float(f.importe_total) for f in filas),
        entidades_unicas = entidades_unicas,
        entidades_unicas_epa  = entidades_unicas_epa,
        entidades_unicas_eell = entidades_unicas_eell,
        entidades_con_ayuda   = entidades_con_ayuda,
        umbrales         = umbrales,
    )


@router.get("/epas", response_model=EstadisticasEpaOut)
def get_estadisticas_epas(response: Response, db: Session = Depends(get_db)):
    """
    Estadísticas detalladas de EPAs: distribución de importes, media/mediana,
    beneficiarios nuevos vs recurrentes y top beneficiarios por año.
    """
    response.headers["Cache-Control"] = "public, max-age=3600"

    # Todas las concesiones EPA con beneficiario y año
    rows = (
        db.query(
            Convocatoria.anio_convocatoria,
            Beneficiario.id_benef,
            Beneficiario.nombre,
            Concesion.importe,
        )
        .join(Solicitud, Solicitud.id_convoc == Convocatoria.id_convoc)
        .join(Concesion, Concesion.id_solic == Solicitud.id_solic)
        .join(Beneficiario, Beneficiario.id_benef == Solicitud.id_benef)
        .filter(Convocatoria.tipo_convoc == "epa", Solicitud.estado == "concedida")
        .all()
    )

    # Beneficiarios únicos en todas las solicitudes EPA (no solo concedidas)
    benef_unicos = (
        db.query(func.count(distinct(Solicitud.id_benef)))
        .join(Convocatoria, Convocatoria.id_convoc == Solicitud.id_convoc)
        .filter(Convocatoria.tipo_convoc == "epa")
        .scalar()
    ) or 0

    if not rows:
        return EstadisticasEpaOut(
            importe_medio=0.0, mediana=0.0,
            beneficiarios_unicos=benef_unicos, nuevas_entidades=0,
            distribucion_importes=[], por_anio=[],
        )

    # Agrupar por año
    por_anio_raw: dict[int, list] = defaultdict(list)
    for r in rows:
        por_anio_raw[r.anio_convocatoria].append(r)

    # Primer año de concesión de cada beneficiario (para clasificar nuevos/recurrentes)
    primer_anio: dict[int, int] = {}
    for r in rows:
        if r.id_benef not in primer_anio or r.anio_convocatoria < primer_anio[r.id_benef]:
            primer_anio[r.id_benef] = r.anio_convocatoria

    # Estadísticas globales
    todos_importes = [float(r.importe) for r in rows]
    importe_medio_global = sum(todos_importes) / len(todos_importes)
    mediana_global       = median(todos_importes)

    # nuevas_entidades = beneficiarios cuya primera concesión es el año más reciente con datos
    anio_max = max(por_anio_raw.keys())
    nuevas_entidades = sum(1 for benef_id, anio in primer_anio.items() if anio == anio_max)

    # Distribución de importes en rangos
    RANGOS = [
        ("< 2.000 €",      0,      2_000),
        ("2.000–4.000 €",  2_000,  4_000),
        ("4.000–6.000 €",  4_000,  6_000),
        ("6.000–8.000 €",  6_000,  8_000),
        ("8.000–10.000 €", 8_000, 10_001),
    ]
    distribucion = [
        RangoImporte(
            rango=label,
            cantidad=sum(1 for imp in todos_importes if low <= imp < high),
        )
        for label, low, high in RANGOS
    ]

    # Top por importe acumulado en todas las convocatorias. Se calcula sobre
    # `rows` (todas las concesiones), no sumando los tops anuales: una entidad
    # que cobra los cinco años sin destacar en ninguno no aparecería en ningún
    # top 10 anual y es justo la que interesa ver aquí.
    acum_total: dict[int, dict] = {}
    for r in rows:
        ficha = acum_total.setdefault(
            r.id_benef, {"nombre": r.nombre, "importe": 0.0, "anios": set()}
        )
        ficha["importe"] += float(r.importe)
        ficha["anios"].add(r.anio_convocatoria)

    top_acumulado = [
        TopBeneficiarioEpa(
            nombre        = f["nombre"],
            importe       = round(f["importe"], 2),
            convocatorias = len(f["anios"]),
        )
        # Desempate por NOMBRE, y no es un detalle: el importe sale de
        # multiplicar la puntuación por una constante, así que los empates al
        # céntimo son lo normal, no la excepción. En la última convocatoria hay
        # once entidades para diez puestos, dos de ellas empatadas justo en el
        # corte. Sin un criterio fijo, cuál aparece depende del orden en que la
        # base devuelva las filas —que no está garantizado— y la gráfica podría
        # nombrar a una organización distinta entre recargas.
        for f in sorted(acum_total.values(), key=lambda x: (-x["importe"], x["nombre"]))[:10]
    ]

    # Top de la última convocatoria RESUELTA. Sale del mismo `rows`, que ya
    # trae todas las concesiones: el año es el mayor que tenga concesiones, no
    # el mayor que exista. La convocatoria de 2026 está publicada y sin
    # resolver, así que no aparece aquí hasta que tenga concesiones cargadas.
    anio_ultima = max((r.anio_convocatoria for r in rows), default=None)
    acum_ultima: dict[int, dict] = {}
    for r in rows:
        if r.anio_convocatoria != anio_ultima:
            continue
        ficha = acum_ultima.setdefault(r.id_benef, {"nombre": r.nombre, "importe": 0.0})
        ficha["importe"] += float(r.importe)

    top_ultima = [
        TopBeneficiarioEpa(nombre=f["nombre"], importe=round(f["importe"], 2))
        # Mismo desempate por nombre que en el acumulado, y aquí hace falta de
        # verdad: hay dos entidades con exactamente 7.546,98 € peleando por el
        # décimo puesto.
        for f in sorted(acum_ultima.values(), key=lambda x: (-x["importe"], x["nombre"]))[:10]
    ]

    # Solicitudes presentadas y concedidas por año. Va aparte de la consulta
    # principal porque aquella parte de `concesiones` y aquí hacen falta TODAS
    # las solicitudes, concedidas o no: sin el denominador no hay tasa.
    conteos = dict()
    for anio, total, concedidas in (
        db.query(
            Convocatoria.anio_convocatoria,
            func.count(Solicitud.id_solic),
            func.sum(case((Solicitud.estado == "concedida", 1), else_=0)),
        )
        .join(Solicitud, Solicitud.id_convoc == Convocatoria.id_convoc)
        .filter(Convocatoria.tipo_convoc == "epa")
        .group_by(Convocatoria.anio_convocatoria)
        .all()
    ):
        conteos[anio] = (int(total or 0), int(concedidas or 0))

    # Estadísticas por año
    anios_out: list[EpaAnio] = []
    for anio in sorted(por_anio_raw.keys()):
        filas_anio  = por_anio_raw[anio]
        imp_anio    = [float(r.importe) for r in filas_anio]
        benef_anio  = set(r.id_benef for r in filas_anio)

        nuevos_anio      = {bid for bid in benef_anio if primer_anio.get(bid) == anio}
        recurrentes_anio = benef_anio - nuevos_anio

        # Importe acumulado por beneficiario este año (para top 10)
        acum: dict[int, dict] = {}
        for r in filas_anio:
            if r.id_benef not in acum:
                acum[r.id_benef] = {"nombre": r.nombre, "importe": 0.0}
            acum[r.id_benef]["importe"] += float(r.importe)

        top10 = sorted(acum.values(), key=lambda x: x["importe"], reverse=True)[:10]

        total_anio, concedidas_anio = conteos.get(anio, (0, 0))

        anios_out.append(EpaAnio(
            anio        = anio,
            media       = round(sum(imp_anio) / len(imp_anio), 2),
            mediana     = round(median(imp_anio), 2),
            nuevos      = len(nuevos_anio),
            recurrentes = len(recurrentes_anio),
            solicitudes = total_anio,
            concedidas  = concedidas_anio,
            top_beneficiarios=[
                TopBeneficiarioEpa(nombre=b["nombre"], importe=round(b["importe"], 2))
                for b in top10
            ],
        ))

    return EstadisticasEpaOut(
        importe_medio        = round(importe_medio_global, 2),
        mediana              = round(mediana_global, 2),
        beneficiarios_unicos = benef_unicos,
        nuevas_entidades     = nuevas_entidades,
        distribucion_importes= distribucion,
        por_anio             = anios_out,
        top_acumulado        = top_acumulado,
        anio_ultima_convocatoria = anio_ultima,
        top_ultima_convocatoria  = top_ultima,
        exclusiones          = _stats_exclusiones(db, "epa"),
    )


@router.get("/eell", response_model=EstadisticasEellOut)
def get_estadisticas_eell(response: Response, db: Session = Depends(get_db)):
    """
    Estadísticas detalladas de EELL: cobertura territorial, concentración
    del importe por CCAA y provincia, ratio de exclusión, distribución por
    tramos de importe y recurrencia de entidades (nuevas vs recurrentes).
    """
    response.headers["Cache-Control"] = "public, max-age=3600"

    # Todas las solicitudes EELL
    solicitudes = (
        db.query(
            Solicitud.id_benef,
            Solicitud.estado,
            Solicitud.ccaa,
            Solicitud.provincia,
        )
        .join(Convocatoria, Convocatoria.id_convoc == Solicitud.id_convoc)
        .filter(Convocatoria.tipo_convoc == "eell")
        .all()
    )

    # Todas las concesiones EELL con datos geográficos, año y nombre
    concesiones = (
        db.query(
            Solicitud.id_benef,
            Solicitud.ccaa,
            Solicitud.provincia,
            Concesion.importe,
            Concesion.tramo,
            Concesion.id_conces,
            Convocatoria.anio_convocatoria,
            Beneficiario.nombre,
        )
        .join(Solicitud, Solicitud.id_solic == Concesion.id_solic)
        .join(Convocatoria, Convocatoria.id_convoc == Solicitud.id_convoc)
        .join(Beneficiario, Beneficiario.id_benef == Solicitud.id_benef)
        .filter(Convocatoria.tipo_convoc == "eell", Solicitud.estado == "concedida")
        .all()
    )

    if not solicitudes:
        return EstadisticasEellOut(
            pct_ayuntamientos_con_ayuda=0.0, importe_medio=0.0,
            ratio_exclusion=0.0, ccaa_top="",
            por_ccaa=[], top_provincias=[],
            concentracion=ConcentracionItem(top_10_pct=0.0, resto_pct=100.0),
        )

    # % ayuntamientos con ayuda (de los que solicitaron, cuántos obtuvieron al menos una)
    total_solicitantes = len(set(s.id_benef for s in solicitudes))
    benef_con_ayuda    = len(set(c.id_benef for c in concesiones))
    pct_con_ayuda = (benef_con_ayuda / total_solicitantes * 100) if total_solicitantes else 0.0

    # Ratio de exclusión (excluidas + desistidas / total)
    excluidas = sum(1 for s in solicitudes if s.estado in ("excluida", "desistida"))
    ratio_exclusion = excluidas / len(solicitudes)

    # Importe medio de concesiones EELL
    importes = [float(c.importe) for c in concesiones]
    importe_medio = sum(importes) / len(importes) if importes else 0.0

    # La misma media, separada. Una agrupación de municipios recibe UNA
    # concesión por todos sus miembros, de importe bastante mayor, así que la
    # media conjunta no contesta a «cuánto recibe un ayuntamiento».
    # Acotado a las concesiones de ESTA consulta. Hoy las agrupaciones solo
    # existen en EELL, así que da igual, pero el día que EPA tenga alguna este
    # conjunto se llevaría por delante el cálculo sin que nada lo indicara.
    ids_eell = {c.id_conces for c in concesiones}
    en_agrupacion = {
        id_conces for (id_conces,) in db.query(Agrupacion.id_conces).all()
        if id_conces in ids_eell
    }
    imp_individual = [float(c.importe) for c in concesiones if c.id_conces not in en_agrupacion]
    imp_agrupacion = [float(c.importe) for c in concesiones if c.id_conces in en_agrupacion]
    media_individual = sum(imp_individual) / len(imp_individual) if imp_individual else 0.0
    media_agrupacion = sum(imp_agrupacion) / len(imp_agrupacion) if imp_agrupacion else 0.0

    # Y la media POR MUNICIPIO, que es lo que la gente quiere saber: cada
    # agrupación se desglosa en sus miembros con el importe que la resolución
    # asigna a cada uno. No se reparte a partes iguales ni se estima: los
    # importes de los miembros vienen en la resolución y suman exactamente el
    # de la concesión de su agrupación.
    #
    # Si alguna agrupación no trajera el desglose, cuenta como un municipio y
    # no como cero, que es lo prudente: inflaría la media en vez de inventar
    # un reparto. Hoy están los 155 miembros de las 34 agrupaciones.
    miembros = (
        db.query(AgrupacionMiembro.id_agrup)
        .join(Agrupacion, Agrupacion.id_agrup == AgrupacionMiembro.id_agrup)
        .filter(Agrupacion.id_conces.in_(sorted(en_agrupacion)))
        .all()
        if en_agrupacion else []
    )
    agrupaciones_con_desglose = {m.id_agrup for m in miembros}
    sin_desglose = max(0, len(imp_agrupacion) - len(agrupaciones_con_desglose))
    municipios = len(imp_individual) + len(miembros) + sin_desglose
    media_municipio = (sum(importes) / municipios) if municipios else 0.0

    # Reparto por tramo de población del municipio (T1 hasta 10.000 hab., T2
    # de 10.001 a 50.000, T3 más de 50.000). Solo lo traen las convocatorias
    # de 2025 en adelante; en las anteriores el campo es NULL y esas
    # concesiones se quedan fuera del bloque, no en un tramo «sin asignar»:
    # mezclarlas inventaría un cuarto grupo que no existe.
    tramo_data: dict[int, dict] = defaultdict(lambda: {"concesiones": 0, "importe_total": 0.0})
    tramos_anios: set[int] = set()
    for c in concesiones:
        if c.tramo is None:
            continue
        tramo_data[c.tramo]["concesiones"]   += 1
        tramo_data[c.tramo]["importe_total"] += float(c.importe)
        tramos_anios.add(c.anio_convocatoria)

    por_tramo = [
        TramoPoblacion(tramo=k, concesiones=v["concesiones"],
                       importe_total=round(v["importe_total"], 2))
        for k, v in sorted(tramo_data.items())
    ]

    # Agregado por CCAA
    ccaa_data: dict[str, dict] = defaultdict(lambda: {"importe_total": 0.0, "num_concesiones": 0})
    for c in concesiones:
        clave = c.ccaa or "Desconocida"
        ccaa_data[clave]["importe_total"]   += float(c.importe)
        ccaa_data[clave]["num_concesiones"] += 1

    por_ccaa = sorted(
        [CcaaItem(ccaa=k, importe_total=round(v["importe_total"], 2), num_concesiones=v["num_concesiones"])
         for k, v in ccaa_data.items()],
        key=lambda x: x.importe_total, reverse=True,
    )
    ccaa_top = por_ccaa[0].ccaa if por_ccaa else ""

    # Top provincias
    prov_data: dict[str, float] = defaultdict(float)
    for c in concesiones:
        prov_data[c.provincia or "Desconocida"] += float(c.importe)

    top_provincias = sorted(
        [ProvinciaItem(provincia=k, importe_total=round(v, 2)) for k, v in prov_data.items()],
        key=lambda x: x.importe_total, reverse=True,
    )[:20]

    # Concentración: top 10% de beneficiarios vs resto del importe
    benef_importes: dict[int, float] = defaultdict(float)
    for c in concesiones:
        benef_importes[c.id_benef] += float(c.importe)

    importes_ordenados = sorted(benef_importes.values(), reverse=True)
    total_global = sum(importes_ordenados)
    n_top        = max(1, len(importes_ordenados) // 10)
    top_10_pct   = (sum(importes_ordenados[:n_top]) / total_global * 100) if total_global else 0.0

    # Distribución de importes en tramos. Las EELL manejan importes mucho
    # mayores y más dispersos que las EPA (de ~3.000 € a ~100.000 €), así
    # que los tramos son más anchos que los de /estadisticas/epas.
    RANGOS = [
        ("< 10.000 €",       0,      10_000),
        ("10.000–25.000 €",  10_000, 25_000),
        ("25.000–50.000 €",  25_000, 50_000),
        ("50.000–75.000 €",  50_000, 75_000),
        ("≥ 75.000 €",       75_000, float("inf")),
    ]
    distribucion = [
        RangoImporte(
            rango=label,
            cantidad=sum(1 for imp in importes if low <= imp < high),
        )
        for label, low, high in RANGOS
    ]

    # Recurrencia: cuántas entidades son nuevas (primera concesión ese año)
    # frente a recurrentes (ya concedidas en un año anterior). Las EELL
    # apenas repiten entre convocatorias, y ese propio hecho es el hallazgo.
    primer_anio: dict[int, int] = {}
    anios_por_benef: dict[int, set] = defaultdict(set)
    anio_benef: dict[int, set] = defaultdict(set)
    nombre_por_benef: dict[int, str] = {}
    for c in concesiones:
        anios_por_benef[c.id_benef].add(c.anio_convocatoria)
        anio_benef[c.anio_convocatoria].add(c.id_benef)
        nombre_por_benef[c.id_benef] = c.nombre
        if c.id_benef not in primer_anio or c.anio_convocatoria < primer_anio[c.id_benef]:
            primer_anio[c.id_benef] = c.anio_convocatoria

    recurrencia = []
    for anio, benefs in sorted(anio_benef.items()):
        recurrentes_ids = [b for b in benefs if primer_anio[b] != anio]
        recurrencia.append(EellAnioRecurrencia(
            anio                = anio,
            nuevas              = sum(1 for b in benefs if primer_anio[b] == anio),
            recurrentes         = len(recurrentes_ids),
            recurrentes_nombres = sorted(nombre_por_benef[b] for b in recurrentes_ids),
        ))
    entidades_repiten = sum(1 for anios in anios_por_benef.values() if len(anios) > 1)

    return EstadisticasEellOut(
        pct_ayuntamientos_con_ayuda = round(pct_con_ayuda, 1),
        importe_medio               = round(importe_medio, 2),
        ratio_exclusion             = round(ratio_exclusion, 4),
        ccaa_top                    = ccaa_top,
        por_ccaa                    = por_ccaa,
        top_provincias              = top_provincias,
        concentracion               = ConcentracionItem(
            top_10_pct = round(top_10_pct, 1),
            resto_pct  = round(100 - top_10_pct, 1),
        ),
        distribucion_importes       = distribucion,
        recurrencia_por_anio        = recurrencia,
        entidades_repiten           = entidades_repiten,
        por_tramo                   = por_tramo,
        tramos_anios                = sorted(tramos_anios),
        importe_medio_individual    = round(media_individual, 2),
        importe_medio_agrupacion    = round(media_agrupacion, 2),
        importe_medio_municipio     = round(media_municipio, 2),
        municipios_beneficiados     = municipios,
        total_entidades             = len(anios_por_benef),
        exclusiones                 = _stats_exclusiones(db, "eell"),
    )
