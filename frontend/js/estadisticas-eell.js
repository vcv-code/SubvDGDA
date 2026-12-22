/**
 * estadisticas-eell.js — Lógica de la página de estadísticas EELL
 * ─────────────────────────────────────────────────────────────────
 * Gestiona la carga y presentación del análisis específico de
 * Entidades de la Administración Local (EELL / ayuntamientos):
 *   · % ayuntamientos con ayuda
 *   · Importe medio EELL
 *   · Ratio de exclusión
 *   · Entidades que repiten (KPI con asterisco → nota fija bajo los KPIs)
 *   · Quién se queda sin ayuda, por año (tres barras: inadmitidas,
 *     desistidas y admitidas sin presupuesto)
 *   · Top provincias por importe (barras horizontales)
 *   · Rangos de importe concedido (barras verticales)
 *   · Ranking CCAA por importe (lista HTML)
 *   · Mapa CCAA (pendiente de decisión técnica)
 *
 * ENDPOINT:
 *   GET /estadisticas/eell
 *   Respuesta esperada: {
 *     pct_ayuntamientos_con_ayuda: number,   // 0-100
 *     importe_medio:               number,
 *     ratio_exclusion:             number,   // 0-1
 *     ccaa_top:                    string,
 *     por_ccaa: [
 *       { ccaa: string, importe_total: number, num_concesiones: number },
 *       ...
 *     ],
 *     top_provincias: [
 *       { provincia: string, importe_total: number },
 *       ...
 *     ],
 *     concentracion: {
 *       top_10_pct:  number,   // % del importe acaparado por el top 10%
 *       resto_pct:   number    // % del importe del resto (100 - top_10_pct)
 *     },
 *     distribucion_importes: [
 *       { rango: string, cantidad: number },   // rangos de importe
 *       ...
 *     ],
 *     recurrencia_por_anio: [
 *       { anio: number, nuevas: number, recurrentes: number },
 *       ...
 *     ],
 *     entidades_repiten: number,   // beneficiarias con ayuda en >1 año
 *     total_entidades:   number    // beneficiarias únicas (concedidas)
 *   }
 *   Nota: ccaa_top y concentracion se siguen devolviendo pero ya no se
 *   pintan en esta página (el donut se sustituyó por los rangos de importe).
 */


// ─────────────────────────────────────────────────────────────
// CONFIGURACIÓN
// ─────────────────────────────────────────────────────────────

const API_URL = '';

const COLORES = {
    azul:        '#1A3429',
    azulClaro:   '#2DC26C',
    verdeOscuro: '#1A3429',
    verdeMedio:  '#2DC26C',
    grisTexto:   '#616161',
    grisMedio:   '#E0E0E0',
};

const OPCIONES_BASE = {
    responsive:          true,
    maintainAspectRatio: false,
    devicePixelRatio:    window.devicePixelRatio || 2,
    plugins: { legend: { display: false } },
};


// ─────────────────────────────────────────────────────────────
// REFERENCIAS AL DOM
// ─────────────────────────────────────────────────────────────

const spinner         = document.getElementById('spinner');
const errorBox        = document.getElementById('error-box');
const errorMensaje    = document.getElementById('error-mensaje');
const errorSugerencia = document.getElementById('error-sugerencia');

// KPIs
const kpiPctAyuntamientos = document.getElementById('kpi-pct-ayuntamientos');
const kpiImporteMedioEell = document.getElementById('kpi-importe-medio-eell');
const kpiRatioExclusion   = document.getElementById('kpi-ratio-exclusion');
const kpiRatioExclusionTag = document.getElementById('kpi-ratio-exclusion-tag');
const kpiImporteMedioTag   = document.getElementById('kpi-importe-medio-tag');
const kpiEellRepiten      = document.getElementById('kpi-eell-repiten');
const kpiEellRepitenTag   = document.getElementById('kpi-eell-repiten-tag');

// Canvas y placeholders
const provinciasPendiente    = document.getElementById('provincias-pendiente');
const graficoTopProvincias   = document.getElementById('grafico-top-provincias');

const tramosPendiente        = document.getElementById('tramos-pendiente');
const graficoTramos          = document.getElementById('grafico-tramos');

const exclusionesAnioPendiente  = document.getElementById('exclusiones-anio-pendiente');
const graficoExclusionesAnio    = document.getElementById('grafico-exclusiones-anio');
const causasFrecuentesPendiente = document.getElementById('causas-frecuentes-pendiente');
const graficoCausasFrecuentes   = document.getElementById('grafico-causas-frecuentes');
const causasFrecuentesSub       = document.getElementById('causas-frecuentes-sub');

// Los colores de los tres estados salen de las variables `--estado-*` del
// CSS, que es donde los definen los badges y los chips del buscador. Así un
// color significa lo mismo en toda la web y solo hay un sitio donde cambiarlo.
// Los literales son red de seguridad: si la variable faltara, `getPropertyValue`
// devuelve cadena vacía y Chart.js pintaría las barras transparentes.
const _raiz = getComputedStyle(document.documentElement);
function colorEstado(nombre, respaldo) {
    return _raiz.getPropertyValue(`--estado-${nombre}`).trim() || respaldo;
}
const COLOR_EXCLUIDA        = colorEstado('excluida',        '#C62828');  // rojo
const COLOR_DESISTIDA       = colorEstado('desistida',       '#6B7280');  // gris
const COLOR_NO_BENEFICIARIA = colorEstado('no-beneficiaria', '#B45309');  // ámbar

// ranking-ccaa movido a exclusivo.html — estos elementos ya no existen en esta página


// ─────────────────────────────────────────────────────────────
// FUNCIÓN PRINCIPAL: cargarEstadisticasEell
// ─────────────────────────────────────────────────────────────
/**
 * cargarEstadisticasEell()
 * Llama al endpoint GET /estadisticas/eell y pinta KPIs y gráficos.
 *
 * Patrón idéntico al del resto de páginas del proyecto:
 *   1. Mostrar spinner
 *   2. Fetch a /estadisticas/eell
 *   3. Si !ok → mostrar error-box con mensaje y sugerencia
 *   4. Si ok  → poblar KPIs y gráficos
 *   5. Ocultar spinner en finally (siempre)
 */
async function cargarEstadisticasEell() {
    spinner.style.display = 'block';

    try {

        const respuesta = await fetch(`${API_URL}/estadisticas/eell`);

        if (!respuesta.ok) {
            let cuerpo = {};
            try { cuerpo = await respuesta.json(); } catch (_) {}
            errorMensaje.textContent    = cuerpo.mensaje    || `Error ${respuesta.status}`;
            errorSugerencia.textContent = cuerpo.sugerencia || '';
            errorBox.style.display      = 'block';
            throw new Error(`Error ${respuesta.status}`);
        }

        const datos = await respuesta.json();
        poblarKpis(datos);
        poblarGraficoTopProvincias(datos.top_provincias   || []);
        poblarGraficoTramos(datos.distribucion_importes   || []);
        poblarRankingCcaa(datos.por_ccaa                  || []);
        poblarGraficoTramosPoblacion(datos.por_tramo      || [], datos.tramos_anios || []);
        poblarRecurrencia(datos);
        poblarGraficoFamiliasCausas(datos.exclusiones     || {});

        // Segunda llamada, al endpoint general: los totales por estado de cada
        // año y los umbrales de corte NO están en /estadisticas/eell. Va aparte
        // y sin bloquear: si falla, el resto de la página se queda igual.
        // De ahí salen el bloque «Admitidas, pero sin presupuesto» y la gráfica
        // de quién se queda fuera, que necesitan los tres estados.
        cargarTotalesPorAnio();

        // Mapa CCAA (Leaflet). El modal de top municipios al hacer
        // clic vive en js/modal-ccaa.js (window.abrirModalCCAA). Se retrasa un
        // pelín para asegurar que Leaflet (defer) ya ha cargado.
        if (typeof pintarMapaCCAA === 'function') {
            setTimeout(() => pintarMapaCCAA(datos.por_ccaa || [], window.abrirModalCCAA), 150);
        }

    } catch (error) {
        console.error('Error al cargar estadísticas EELL:', error);
        if (!errorMensaje.textContent) {
            errorMensaje.textContent    = 'No se pudo conectar con el servidor.';
            errorSugerencia.textContent = 'Comprueba que el backend está activo.';
        }
        errorBox.style.display = 'block';
    } finally {
        spinner.style.display = 'none';
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: cargarTotalesPorAnio
// ─────────────────────────────────────────────────────────────
/**
 * cargarTotalesPorAnio()
 * Una sola petición para las dos cosas de la página que necesitan los
 * recuentos por estado de cada convocatoria EELL:
 *   · el bloque «Admitidas, pero sin presupuesto» y su nota de corte;
 *   · la gráfica de las tres barras por año (poblarGraficoFueraAnio).
 *
 * Usa GET /estadisticas/ y no /estadisticas/eell porque los totales por estado
 * y los umbrales solo los sirve el general. Es una segunda llamada, pero el
 * endpoint va con Cache-Control de una hora y la portada ya lo pide, así que
 * normalmente sale de caché.
 *
 * Nada va escrito a mano: si un año cambia o se añade otro, el bloque y la
 * gráfica se actualizan solos. Era justo lo que le faltaba a la página — las
 * entidades admitidas que se quedan sin dinero son el grupo mayoritario y no
 * aparecían en ningún sitio.
 */
async function cargarTotalesPorAnio() {
    const lista  = document.getElementById('sin-credito-lista');
    const cierre = document.getElementById('sin-credito-cierre');
    if (!lista) return;

    try {
        const resp = await fetch(`${API_URL}/estadisticas/`);
        if (!resp.ok) throw new Error(`Error ${resp.status}`);
        const datos = await resp.json();

        const anios = (datos.por_anio || [])
            .filter(f => f.tipo === 'eell')
            .sort((a, b) => a.anio - b.anio);
        if (!anios.length) { lista.innerHTML = ''; return; }

        // Las tres barras por año salen de estas mismas filas: una petición,
        // dos cosas pintadas. Y de paso el rango de la cabecera, que es la
        // lista completa de convocatorias EELL con solicitudes.
        poblarGraficoFueraAnio(anios);
        mostrarRangoAnios(anios);

        // Y el tag del KPI «Fuera por un defecto formal», con las cifras
        // absolutas. Es lo que impide volver a leer ese 22 % como «los que se
        // quedan sin ayuda»: esos son el 95 %, y la diferencia la explica el
        // bloque de admitidas sin presupuesto.
        if (kpiRatioExclusionTag) {
            const fuera = anios.reduce((s, f) => s + (f.excluidas || 0) + (f.desistidas || 0), 0);
            const total = anios.reduce((s, f) => s + (f.total || 0), 0);
            if (total) {
                kpiRatioExclusionTag.textContent =
                    `${fuera.toLocaleString('es-ES')} de `
                    + `${total.toLocaleString('es-ES')} solicitudes`;
            }
        }

        // Umbral = puntuación más baja con la que se consiguió ayuda ese año.
        const umbralPorAnio = {};
        (datos.umbrales || [])
            .filter(u => u.tipo === 'eell' && u.hubo_corte && u.umbral != null)
            .forEach(u => { umbralPorAnio[u.anio] = u.umbral; });

        const n = v => v.toLocaleString('es-ES');
        lista.innerHTML = anios.map(f => {
            const pct = f.total ? Math.round(100 * f.no_beneficiarias / f.total) : 0;
            const umbral = umbralPorAnio[f.anio];
            // La nota se omite si ese año no hubo corte, en vez de poner un
            // guion: una celda vacía se lee como dato que falta.
            const nota = umbral != null
                ? ` Nota más baja que entró: <strong>${umbral.toLocaleString('es-ES')}</strong>.`
                : '';
            return `<li><strong>${f.anio}:</strong> de ${n(f.total)} solicitudes, `
                 + `${n(f.concedidas)} recibieron ayuda y `
                 + `<strong>${n(f.no_beneficiarias)} (${pct}&nbsp;%)</strong> se quedaron `
                 + `sin presupuesto.${nota}</li>`;
        }).join('');

        if (cierre) {
            const primero = anios[0];
            const ultimo  = anios[anios.length - 1];
            const pctIni = Math.round(100 * primero.no_beneficiarias / primero.total);
            const pctFin = Math.round(100 * ultimo.no_beneficiarias / ultimo.total);
            // Solo se afirma que crece si de verdad crece: si algún año cambia
            // la tendencia, la frase se queda en la descripción y no miente.
            // «No deja de crecer» solo si de verdad sube todos los años. En
            // EELL hay un año que baja (75 % → 74 %), así que la afirmación
            // fuerte sería falsa aunque el principio y el final cuadren.
            const sube = pctFin > pctIni;
            const siempreSube = anios.every((f, i) =>
                i === 0 || (f.no_beneficiarias / f.total) >= (anios[i - 1].no_beneficiarias / anios[i - 1].total));
            cierre.innerHTML = sube
                ? `La proporción ${siempreSube ? 'no deja de crecer' : 'ha crecido con claridad'}: del <strong>${pctIni}&nbsp;%</strong> en `
                + `${primero.anio} al <strong>${pctFin}&nbsp;%</strong> en ${ultimo.anio}. `
                + 'Cada vez se presentan más entidades locales al mismo dinero, así que la '
                + 'nota de corte sube y quedarse fuera depende menos de hacerlo mal que de '
                + 'cuántas lo hagan bien. Ampliar el crédito es lo único que cambia esto.'
                : `En ${ultimo.anio} se quedó sin presupuesto el <strong>${pctFin}&nbsp;%</strong> `
                + `de las solicitudes, frente al <strong>${pctIni}&nbsp;%</strong> de ${primero.anio}.`;
        }
    } catch (error) {
        console.error('Error al cargar los totales por año:', error);
        // El bloque se vacía en vez de quedarse en «Cargando…» para siempre.
        lista.innerHTML = '';
        if (cierre) cierre.textContent = '';
        // Y la gráfica dice que no hay datos, en lugar de dejar un «Cargando…»
        // eterno que se lee como que la página sigue trabajando.
        if (exclusionesAnioPendiente) {
            exclusionesAnioPendiente.textContent = 'No se pudieron cargar los datos.';
        }
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarKpis
// ─────────────────────────────────────────────────────────────
/**
 * poblarKpis(datos)
 * Rellena las 4 tarjetas KPI con los datos del endpoint.
 *
 * @param {Object} datos - Objeto de respuesta de /estadisticas/eell
 */
function poblarKpis(datos) {
    if (kpiPctAyuntamientos) {
        kpiPctAyuntamientos.textContent =
            datos.pct_ayuntamientos_con_ayuda != null
                ? Math.round(datos.pct_ayuntamientos_con_ayuda) + ' %'
                : '—';
    }
    if (kpiImporteMedioEell) {
        kpiImporteMedioEell.textContent =
            datos.importe_medio_municipio != null
                ? formatearEuros(datos.importe_medio_municipio)
                : '—';
    }
    // El tag dice sobre cuántos municipios se calcula. Sin ese número, una
    // media es un dato suelto: 24.894 € entre 312 municipios se entiende,
    // «24.894 €» a secas no dice si son diez ayuntamientos o mil.
    if (kpiImporteMedioTag && datos.municipios_beneficiados) {
        kpiImporteMedioTag.textContent =
            `${datos.municipios_beneficiados.toLocaleString('es-ES')} municipios, `
            + 'agrupaciones desglosadas';
    }
    if (kpiRatioExclusion) {
        kpiRatioExclusion.textContent =
            datos.ratio_exclusion != null
                ? Math.round(datos.ratio_exclusion * 100) + ' %'
                : '—';
    }
    // El KPI de recurrencia (entidades que repiten) se rellena en
    // poblarRecurrencia, junto a su tabla por año.
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoTopProvincias
// Barras horizontales: top provincias por importe.
// ─────────────────────────────────────────────────────────────
/**
 * @param {Array} topProvincias - [{ provincia: string, importe_total: number }, ...]
 */
function poblarGraficoTopProvincias(topProvincias) {
    if (!topProvincias.length) return;

    const top = topProvincias.slice(0, 15);
    if (provinciasPendiente)  provinciasPendiente.style.display  = 'none';
    if (graficoTopProvincias) graficoTopProvincias.style.display = 'block';

    const abreviarProv = (s) => s.replace('Santa Cruz de Tenerife', 'S.C. Tenerife');

    const instancia = new Chart(graficoTopProvincias, {
        type: 'bar',
        data: {
            labels: top.map(d => abreviarProv(d.provincia)),
            datasets: [{
                label:           'Importe (€)',
                data:            top.map(d => d.importe_total),
                backgroundColor: COLORES.azul,
                borderRadius:    4,
                borderSkipped:   false,
            }],
        },
        options: {
            ...OPCIONES_BASE,
            indexAxis: 'y',
            plugins: {
                ...OPCIONES_BASE.plugins,
                tooltip: {
                    callbacks: {
                        label: ctx => ` ${formatearEuros(ctx.parsed.x)}`,
                    },
                },
            },
            scales: {
                x: {
                    beginAtZero: true,
                    grid:  { color: COLORES.grisMedio },
                    ticks: {
                        font:     { family: 'Inter', size: 11 },
                        color:    COLORES.grisTexto,
                        callback: v => formatearEjeY(v),
                    },
                },
                y: {
                    grid:  { display: false },
                    ticks: { font: { family: 'Inter', size: 10 }, color: COLORES.grisTexto },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-provincias', 'top-provincias-eell.png');
    configurarModal(instancia, 'Top provincias por importe EELL', `
<p>Las provincias y comunidades con mayor importe concedido concentran una parte importante de las ayudas, aunque esto no parece deberse únicamente al tamaño poblacional o a la existencia de grandes ciudades.</p>
<p>Castilla-La Mancha encabeza el importe total concedido, mientras Andalucía lidera en número de ayuntamientos beneficiados. Sin embargo, los datos muestran que muchas ayudas relevantes recaen en municipios pequeños y medianos —especialmente mediante agrupaciones— y no únicamente en grandes capitales.</p>
<p>De hecho, entre las entidades con mayores importes aparecen numerosos municipios de Tramo 1 y Tramo 2, así como agrupaciones municipales creadas para poder afrontar conjuntamente costes de gestión, esterilización o control de colonias felinas.</p>
<p>Esto sugiere que factores como la capacidad técnica para presentar proyectos, el grado de implicación institucional o la voluntad política local influyen tanto o más que la población total a la hora de acceder a estas subvenciones.</p>
<p><strong>Evolución 2023–2026.</strong> El reparto territorial ha cambiado mucho entre convocatorias. En 2023 las ayudas estaban muy repartidas (15 comunidades, con Castilla-La Mancha, Comunidad Valenciana, Región de Murcia y Canarias entre el 12&nbsp;% y el 18&nbsp;% cada una). En 2024 se concentraron drásticamente: solo 8 comunidades recibieron ayuda y dos —Castilla-La Mancha (41&nbsp;%) y Andalucía (32&nbsp;%)— acapararon casi tres cuartas partes del importe. En 2025 el reparto se reabre un poco (10 comunidades), con Castilla-La Mancha (39&nbsp;%) y Andalucía (23&nbsp;%) consolidadas como líderes. <strong>En 2026 el liderazgo cambia de manos:</strong> la Comunidad Valenciana concentra el 35&nbsp;% del importe —más del doble que la siguiente— y Castilla-La Mancha baja al 16&nbsp;%, con Andalucía en el 15&nbsp;%; reciben ayuda 13 comunidades. Comparando la primera convocatoria con la última, quien más peso gana es la Comunidad Valenciana (+20 puntos), seguida de Andalucía (+5), mientras que Región de Murcia (−10) y Canarias (−9), protagonistas en 2023, casi desaparecen. En el acumulado de las cuatro convocatorias Castilla-La Mancha sigue encabezando el importe (28&nbsp;%), por delante de Andalucía (20&nbsp;%) y la Comunidad Valenciana (17&nbsp;%).</p>
<p>Puedes explorar esta distribución en el <strong>mapa por comunidad autónoma</strong> de esta misma página (con el top de municipios de cada una al hacer clic) y filtrar las ayudas por comunidad, provincia y municipio en el buscador.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoTramos
// Barras verticales: nº de concesiones por rango de importe.
// ─────────────────────────────────────────────────────────────
/**
 * @param {Array} distribucion - [{ rango: string, cantidad: number }, ...]
 */
function poblarGraficoTramos(distribucion) {
    if (!distribucion.length) return;
    if (tramosPendiente) tramosPendiente.style.display = 'none';
    if (graficoTramos)   graficoTramos.style.display   = 'block';

    const instancia = new Chart(graficoTramos, {
        type: 'bar',
        data: {
            labels: distribucion.map(d => d.rango),
            datasets: [{
                label:           'Nº de concesiones',
                data:            distribucion.map(d => d.cantidad),
                backgroundColor: COLORES.azul,
                borderRadius:    4,
                borderSkipped:   false,
            }],
        },
        options: {
            ...OPCIONES_BASE,
            plugins: {
                ...OPCIONES_BASE.plugins,
                tooltip: {
                    callbacks: {
                        label: ctx => ` ${ctx.parsed.y.toLocaleString('es-ES')} concesiones`,
                    },
                },
            },
            scales: {
                x: {
                    grid:  { display: false },
                    ticks: { font: { family: 'Inter', size: 10 }, color: COLORES.grisTexto },
                },
                y: {
                    beginAtZero: true,
                    grid:  { color: COLORES.grisMedio },
                    ticks: { font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-tramos', 'tramos-importe-eell.png');
    configurarModal(instancia, 'Rangos de importe concedido EELL', `
<p>Las EELL manejan importes mucho mayores y más dispersos que las protectoras: van desde poco más de 3.000&nbsp;€ hasta cerca de 100.000&nbsp;€, con una media en torno a los 40.700&nbsp;€. La mayoría de las concesiones se concentra en los rangos intermedios (10.000–50.000&nbsp;€), mientras que los importes muy bajos y los muy altos son minoritarios.</p>
<p>Esa dispersión no responde únicamente al tamaño de los municipios: buena parte de los importes más altos corresponde a municipios pequeños o medianos que se presentan en agrupación para asumir de forma conjunta costes veterinarios, campañas de esterilización o la gestión de colonias felinas.</p>
<p>Aun así, un grupo reducido de entidades concentra una parte muy significativa del importe total concedido, lo que refleja desigualdades territoriales: mientras algunas comunidades y ayuntamientos participan activamente y tienen capacidad para acceder a las ayudas, otros territorios apenas aparecen, ya sea por falta de medios técnicos, escasa prioridad política o dificultades administrativas.</p>
<p><strong>Evolución 2023–2026.</strong> El importe medio por concesión ha crecido de forma sostenida: unos 32.200&nbsp;€ en 2023, 35.200&nbsp;€ en 2024, 48.800&nbsp;€ en 2025 y 54.200&nbsp;€ en 2026. A la vez baja el número de concesiones (60&nbsp;→&nbsp;55&nbsp;→&nbsp;40&nbsp;→&nbsp;36): cada año hay menos beneficiarias pero de mayor cuantía. El grueso, que en 2023–2024 estaba entre los 10.000 y los 50.000&nbsp;€, se desplaza desde 2025 hacia importes más altos (el rango de 50.000–75.000&nbsp;€ pasa a ser el más frecuente), en buena parte por el peso creciente de las agrupaciones de municipios, que concentran ayudas más grandes. En 2026 esa tendencia se afianza: no hay ninguna concesión por debajo de 10.000&nbsp;€ —la convocatoria fijó ese importe como mínimo— y las de 75.000&nbsp;€ o más suben a 8 de 36.</p>
<p>El buscador público permite filtrar las ayudas por importe, comunidad, provincia y municipio, y el <strong>mapa por comunidad</strong> de esta página muestra cómo se reparten los fondos por territorio.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoFueraAnio
// Barras agrupadas: las tres maneras de quedarse sin ayuda, por
// convocatoria. Tres series y no una porque no significan lo mismo
// —dos son defectos del expediente y la tercera es falta de dinero—
// y porque así se ve el cambio de criterio de 2026, que con una sola
// barra roja parecía una mejora.
//
// Los colores son los de los estados en el CSS, los mismos que llevan
// los badges del buscador: rojo inadmitidas, gris desistidas, ámbar
// admitidas sin presupuesto.
//
// Datos: filas de `por_anio` de GET /estadisticas/ ya filtradas a EELL
// y ordenadas por año — las mismas que alimentan el bloque «Admitidas,
// pero sin presupuesto», de una sola petición.
// ─────────────────────────────────────────────────────────────
function poblarGraficoFueraAnio(anios) {
    if (!anios || !anios.length || !graficoExclusionesAnio) return;
    if (exclusionesAnioPendiente) exclusionesAnioPendiente.style.display = 'none';
    graficoExclusionesAnio.style.display = 'block';

    // Primero los dos motivos formales y después el de falta de crédito:
    // así las barras se leen en el orden en que la resolución descarta.
    const SERIES = [
        { clave: 'excluidas',        etiqueta: 'Inadmitidas (defecto formal)', color: COLOR_EXCLUIDA },
        { clave: 'desistidas',       etiqueta: 'Desistidas',                   color: COLOR_DESISTIDA },
        { clave: 'no_beneficiarias', etiqueta: 'Admitidas sin presupuesto',    color: COLOR_NO_BENEFICIARIA },
    ];

    const totalPorAnio = {};
    anios.forEach(f => { totalPorAnio[f.anio] = f.total; });

    const instancia = new Chart(graficoExclusionesAnio, {
        type: 'bar',
        data: {
            labels: anios.map(f => f.anio),
            datasets: SERIES.map(s => ({
                label:           s.etiqueta,
                data:            anios.map(f => f[s.clave] || 0),
                backgroundColor: s.color,
                borderRadius:    4,
                borderSkipped:   false,
            })),
        },
        options: {
            ...OPCIONES_BASE,
            plugins: {
                ...OPCIONES_BASE.plugins,
                // Con tres series la leyenda deja de ser opcional: sin ella
                // los colores no dicen nada.
                legend: {
                    display:  true,
                    position: 'bottom',
                    labels: {
                        usePointStyle: true,
                        pointStyle:    'rect',
                        boxWidth:      12,
                        boxHeight:     12,
                        padding:       14,
                        font:  { family: 'Inter', size: 11 },
                        color: COLORES.grisTexto,
                    },
                },
                tooltip: {
                    callbacks: {
                        // El porcentaje va sobre las solicitudes presentadas ese
                        // año, no sobre las que se quedaron fuera: es el dato que
                        // permite comparar convocatorias de tamaño distinto.
                        label: (ctx) => {
                            const n = ctx.parsed.y;
                            const total = totalPorAnio[ctx.label] || 0;
                            const pct = total ? Math.round(100 * n / total) : 0;
                            return ` ${ctx.dataset.label}: ${n.toLocaleString('es-ES')}`
                                 + ` (${pct} % de las ${total.toLocaleString('es-ES')} presentadas)`;
                        },
                    },
                },
            },
            scales: {
                x: {
                    grid:  { display: false },
                    ticks: { font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto },
                },
                y: {
                    beginAtZero: true,
                    grid:  { color: COLORES.grisMedio },
                    ticks: { font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-exclusiones-anio', 'quien-se-queda-fuera-eell.png');
    // Texto a mano sobre una gráfica que crece sola: añadir el año nuevo al
    // enumerarlos. Y comprobar que el relato sigue coincidiendo con la forma
    // de las barras —decía «se han disparado» cuando 2026 ya bajaba—.
    // Última actualización: EELL 2026.
    configurarModal(instancia, 'Quién se queda sin ayuda (EELL)', `
<p>Hay tres maneras distintas de no recibir la subvención, y la gráfica las separa con los mismos colores que los estados del buscador: <strong>inadmitidas</strong> (rojo) y <strong>desistidas</strong> (gris), que quedan fuera por un defecto del expediente, y <strong>admitidas sin presupuesto</strong> (ámbar), que lo hicieron todo bien y se quedaron sin dinero porque el crédito se agotó.</p>
<p>Lo primero que salta es la escala: <strong>la barra ámbar es con diferencia la más alta todos los años</strong> —297 en 2023, 850 en 2024, 971 en 2025 y 949 en 2026—. El grueso de los ayuntamientos que no reciben nada no cometió ningún error; simplemente no había dinero para ellos.</p>
<p>Las exclusiones se dispararon hasta 2025: 39 en 2023, 84 en 2024 y 303 en 2025. Ese salto va de la mano del crecimiento de la propia convocatoria (se presentaron muchos más ayuntamientos que nunca), pero también de un control documental más estricto: la resolución de 2025 detalla 41 causas distintas de exclusión, frente a las 18 de 2023.</p>
<p><strong>Ojo al par rojo-gris de 2025 y 2026: ahí cambia el criterio, no la conducta.</strong> En 2025 casi todo el que no completó la documentación acabó contado como excluido —303 excluidas y una sola desistida, por eso la barra gris prácticamente desaparece—. En 2026 esos expedientes se resuelven como desistidos (45) y las 112 inadmitidas las domina un único defecto: 77 ayuntamientos pidieron menos de 10.000&nbsp;€, el importe mínimo de la convocatoria. Para comparar convocatorias hay que sumar las dos barras —quien queda fuera por un motivo formal, sea con un nombre o con el otro—: 236 en 2023, 232 en 2024, 304 en 2025 y 157 en 2026; sobre el total de solicitudes presentadas, del 40&nbsp;% al 14&nbsp;%.</p>
<p>Conviene leer el dato con perspectiva: quedar excluido no significa no necesitar la ayuda, sino no haber superado los requisitos formales (documentación incompleta, fuera de plazo, sin firmar…). Buena parte de los ayuntamientos excluidos son municipios pequeños con poca capacidad administrativa, lo que apunta a que el procedimiento resulta exigente precisamente para quienes menos medios tienen.</p>
<p>En el buscador de exclusiones (bajo el buscador general) puede consultarse cada entidad excluida con su causa oficial completa.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoFamiliasCausas
// Barras horizontales: el requisito que falla, sumando las CUATRO
// convocatorias.
//
// POR QUÉ POR FAMILIAS Y NO POR CÓDIGO. Antes esta gráfica mostraba los
// códigos de un solo año, y en el eje salían «2, 5, 6…», que sin pasar el
// cursor no dicen nada. No se podían sumar años porque cada convocatoria
// numera a su manera —2024 usa letras (A-M)— y el «5» de 2023 no es el «5»
// de 2025. El catálogo agrupa por eso cada código en una familia: el
// requisito que falla, que sí es el mismo entre convocatorias.
//
// Se cuentan SOLICITUDES, no marcas: quien incumple tres declaraciones
// responsables lleva tres códigos de la misma familia y cuenta una vez.
//
// Datos: exclusiones.{ causas_familias[{ familia, solicitudes }], familias_anios }
// ─────────────────────────────────────────────────────────────
const TOP_FAMILIAS = 10;

function poblarGraficoFamiliasCausas(exclusiones) {
    const todas = exclusiones.causas_familias || [];
    if (!todas.length || !graficoCausasFrecuentes) return;
    const familias = todas.slice(0, TOP_FAMILIAS);

    if (causasFrecuentesPendiente) causasFrecuentesPendiente.style.display = 'none';
    graficoCausasFrecuentes.style.display = 'block';

    const anios = exclusiones.familias_anios || [];
    const rango = anios.length
        ? (anios.length > 1 ? `${anios[0]}–${anios[anios.length - 1]}` : `${anios[0]}`)
        : '';
    if (causasFrecuentesSub && rango) {
        causasFrecuentesSub.textContent =
            `Solicitudes que tumba cada requisito, sumando las convocatorias de ${rango}`;
    }

    // Total de excluidas de todos los años, para el porcentaje del tooltip.
    const totalExcluidas = (exclusiones.por_anio || [])
        .reduce((suma, f) => suma + (f.total || 0), 0);

    // Las etiquetas son frases, no códigos. Chart.js parte en varias líneas
    // cualquier etiqueta que llegue como array, así que se corta por palabras
    // en vez de truncar: «Declaraciones responsables y certificados» entero en
    // dos líneas se lee; cortado en «Declaraciones respon…» no.
    //
    // El corte estaba fijo en 30 caracteres, que es lo que cabe en un
    // portátil. En un móvil no cabe ni de lejos: las frases se salían del
    // lienzo por la izquierda y se pisaban unas con otras. Ahora el corte sale
    // del ancho real del lienzo, se recalcula en cada render —así que girar el
    // móvil también lo arregla— y el eje no se queda con más de la mitad.
    //
    // Se mide contra `chart.width`, el ancho del LIENZO, y nunca contra el del
    // propio eje: ese es el que se está calculando, y usarlo aquí sería un
    // bucle.
    const anchoEjeCausas = (chart) =>
        Math.min(230, Math.max(96, Math.round((chart.width || 600) * 0.45)));

    // ~5,4 px por carácter a 10 px de Inter, menos el hueco hasta la barra.
    // Tres líneas como mucho: con diez barras, una cuarta línea ya no cabe.
    const partirEtiqueta = (texto, anchoPx) => {
        const max = Math.max(14, Math.floor((anchoPx - 12) / 5.4));
        const lineas = [];
        let linea = '';
        for (const palabra of String(texto).split(' ')) {
            if (linea && (linea + ' ' + palabra).length > max) {
                lineas.push(linea);
                linea = palabra;
            } else {
                linea = linea ? linea + ' ' + palabra : palabra;
            }
        }
        if (linea) lineas.push(linea);
        if (lineas.length > 3) {
            lineas.length = 3;
            lineas[2] = lineas[2].slice(0, Math.max(1, max - 1)).trimEnd() + '…';
        }
        return lineas;
    };

    const instancia = new Chart(graficoCausasFrecuentes, {
        type: 'bar',
        data: {
            labels: familias.map(f => f.familia),
            datasets: [{
                label:           'Solicitudes excluidas por este motivo',
                data:            familias.map(f => f.solicitudes),
                backgroundColor: COLOR_EXCLUIDA,
                borderRadius:    4,
                borderSkipped:   false,
            }],
        },
        options: {
            ...OPCIONES_BASE,
            indexAxis: 'y',   // horizontales: las frases no caben en el eje X
            plugins: {
                ...OPCIONES_BASE.plugins,
                tooltip: {
                    callbacks: {
                        // El título vuelve a juntar la etiqueta partida, que
                        // si no sale con comas entre las líneas.
                        title: (items) => familias[items[0].dataIndex]?.familia || '',
                        label: (ctx) => {
                            const n = ctx.parsed.x;
                            const pct = totalExcluidas
                                ? Math.round(100 * n / totalExcluidas) : 0;
                            return ` ${n.toLocaleString('es-ES')} solicitudes`
                                 + ` (${pct} % de las excluidas)`;
                        },
                    },
                },
            },
            scales: {
                x: {
                    beginAtZero: true,
                    grid:  { color: COLORES.grisMedio },
                    ticks: { font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto },
                },
                y: {
                    grid:  { display: false },
                    ticks: {
                        // lineHeight explícito: las frases largas van en varias
                        // líneas, y con el 1.2 por defecto de Chart.js quedaban
                        // tan juntas que no se distinguía si dos líneas eran un
                        // motivo o dos.
                        font:  { family: 'Inter', size: 10, lineHeight: 1.25 },
                        color: COLORES.grisTexto,
                        autoSkip: false,   // sin esto Chart.js esconde etiquetas
                        callback(_valor, i) {
                            return partirEtiqueta(
                                this.chart.data.labels[i],
                                anchoEjeCausas(this.chart));
                        },
                    },
                    afterFit: (axis) => { axis.width = anchoEjeCausas(axis.chart); },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-causas-frecuentes', 'causas-exclusion-eell.png');
    // Texto a mano sobre una gráfica que crece sola: al entrar una convocatoria
    // nueva, sus códigos necesitan familia en causas_exclusion.json y este
    // texto hay que repasarlo, porque el orden de las barras puede cambiar.
    // Última actualización: EELL 2026.
    configurarModal(instancia, 'Causas de exclusión más frecuentes (EELL)', `
<p>La gráfica suma <strong>las cuatro convocatorias, de 2023 a 2026</strong>, agrupando los motivos por el requisito que falla y no por el número de causa. Hay que hacerlo así porque los códigos no son comparables entre años: <strong>2024 numera con letras (A–M)</strong> y las demás con números, y el «5» de 2023 no es el «5» de 2025. Por eso antes solo podía mostrarse un año.</p>
<p>Cuenta <strong>solicitudes, no marcas</strong>: una misma solicitud puede incumplir tres declaraciones responsables a la vez y aquí cuenta una. En el total son 226 marcas y 105 solicitudes, así que contarlas por separado hincharía esa barra frente a las demás.</p>
<p>El resultado es claro: el <strong>Programa municipal de gestión ética de colonias felinas</strong> encabeza con diferencia, con <strong>227 solicitudes</strong> tumbadas de las 538 excluidas en total —el 42&nbsp;%—. Es el requisito estrella de la convocatoria, lo exige la Ley 7/2023 de bienestar animal, y es donde más ayuntamientos tropiezan. Le siguen el <strong>cronograma de actuaciones del Anexo II</strong> (187) y las <strong>declaraciones responsables y certificados</strong> (105).</p>
<p>Casi todo lo que hay en esta lista es <strong>documentación</strong>, no el proyecto en sí: de las quince familias, solo una —la cuantía fuera de la horquilla de 10.000 a 80.000&nbsp;€, 83 solicitudes y todas de 2026— tiene que ver con lo que se pide, y ninguna con la calidad de lo que se propone hacer. Un ayuntamiento pequeño sin personal administrativo tropieza aquí antes de que nadie valore su proyecto.</p>
<p>Se muestran las diez familias con más solicitudes. Pasa el cursor por cada barra para ver el total y su peso sobre el conjunto de excluidas, o consulta cualquier entidad concreta, con su causa oficial completa y su código del año, en el buscador de exclusiones.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarRecurrencia
// KPI "entidades que repiten" con asterisco → nota fija bajo los KPIs.
// ─────────────────────────────────────────────────────────────
/**
 * @param {Object} datos - respuesta de /estadisticas/eell:
 *   { entidades_repiten, total_entidades, ... }
 */
function poblarRecurrencia(datos) {
    const repiten = datos.entidades_repiten || 0;
    const total   = datos.total_entidades   || 0;

    // KPI "Entidades que repiten": el número lleva un asterisco (superíndice)
    // que remite a la nota fija bajo los KPIs, con los ayuntamientos concretos.
    if (kpiEellRepiten) {
        kpiEellRepiten.innerHTML = repiten.toLocaleString('es-ES') + '<sup>*</sup>';
    }
    if (kpiEellRepitenTag && total) {
        kpiEellRepitenTag.textContent = `de ${total} beneficiarias`;
    }

    poblarNotaRecurrencia(datos);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarNotaRecurrencia
// La nota del asterisco, bajo los KPIs.
// ─────────────────────────────────────────────────────────────
/**
 * Las cifras de esta nota estaban escritas en el HTML y se descuadraron del
 * KPI al cargar 2026 (el KPI pasó a 14 y la nota seguía diciendo 5). Ahora
 * salen del mismo sitio que el KPI, así que no pueden discrepar.
 *
 * Los NOMBRES de las entidades siguen a mano en el HTML a propósito: en la
 * base están en mayúsculas y sin acentos, y generarlos daría «Diputacion de
 * Cuenca» y «Ayto. de el Carpio de Tajo».
 *
 * La frase de «rompe la tendencia» solo se escribe si de verdad la rompe. Se
 * compara el último año con los anteriores, saltándose el primero: en la
 * primera convocatoria nadie puede repetir, así que contarlo como un 0 %
 * haría parecer excepcional cualquier año normal.
 */
function poblarNotaRecurrencia(datos) {
    const destino = document.getElementById('nota-recurrencia');
    if (!destino) return;

    const repiten = datos.entidades_repiten || 0;
    const total   = datos.total_entidades   || 0;
    const rec     = datos.recurrencia_por_anio || [];
    // El total de concesiones no viene como campo suelto; el reparto por
    // comunidad las contiene todas.
    const concesiones = (datos.por_ccaa || []).reduce((n, c) => n + (c.num_concesiones || 0), 0);
    if (!total || !rec.length) return;

    const anios   = rec.map(r => r.anio);
    const rango   = anios.length > 1 ? `${anios[0]}–${anios[anios.length - 1]}` : `${anios[0]}`;
    const pct     = Math.round((repiten / total) * 100);

    let texto = `De las ${total} entidades locales que han recibido ayuda `
              + `(${concesiones} concesiones en total, ${rango}), `
              + `${repiten} (${pct}&nbsp;%) lo han conseguido en más de una `
              + `convocatoria: cada año consiguen subvención mayoritariamente `
              + `entidades nuevas.`;

    const ultimo     = rec[rec.length - 1];
    const anteriores = rec.slice(1, -1).filter(r => (r.nuevas + r.recurrentes) > 0);
    const benefUlt   = (ultimo.nuevas || 0) + (ultimo.recurrentes || 0);

    if (anteriores.length && benefUlt) {
        const pctUlt  = (ultimo.recurrentes / benefUlt) * 100;
        const pctsAnt = anteriores.map(r => (r.recurrentes / (r.nuevas + r.recurrentes)) * 100);
        const numsAnt = anteriores.map(r => r.recurrentes);

        // «Rompe la tendencia» solo si se separa con holgura del año anterior
        // más alto. Sin el margen, una décima de diferencia justificaría la
        // frase y dejaría de significar nada.
        if (pctUlt > Math.max(...pctsAnt) * 1.5) {
            const minA = Math.min(...numsAnt);
            const maxA = Math.max(...numsAnt);
            const antes = minA === maxA
                ? `repetían ${minA} entidades por convocatoria`
                : `repetían entre ${minA} y ${maxA} entidades por convocatoria`;
            texto += ` <strong>${ultimo.anio} rompe esa tendencia:</strong> hasta `
                   + `entonces ${antes}, y en ${ultimo.anio} lo hacen `
                   + `${ultimo.recurrentes} de las ${benefUlt} beneficiarias `
                   + `(${Math.round(pctUlt)}&nbsp;%).`;
        }
    }

    destino.innerHTML = texto;
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarRankingCcaa
// Una sola lista con las dos magnitudes: importe concedido y número de
// ayuntamientos beneficiados.
//
// Antes eran dos listas separadas, una por cada cosa. El dato interesante
// es que NO coinciden —una comunidad puede llevarse más dinero y otra
// repartirlo entre más ayuntamientos—, y con dos listas había que mirarlas
// alternativamente para darse cuenta. Juntas está en la misma fila.
//
// Se ordena por importe y se incluyen también las comunidades que entran en
// el top por número aunque no estén en el de importe: si no, la lista
// escondería justo el caso que la hace interesante.
// ─────────────────────────────────────────────────────────────
const TOP_CCAA = 5;

function poblarRankingCcaa(porCcaa) {
    const lista     = document.getElementById('ranking-ccaa-lista');
    const pendiente = document.getElementById('ranking-ccaa-pendiente');
    const nota      = document.getElementById('ranking-ccaa-nota');
    if (!porCcaa.length || !lista) return;

    const porImporte = [...porCcaa].sort((a, b) => b.importe_total - a.importe_total);
    const porNumero  = [...porCcaa].sort((a, b) => b.num_concesiones - a.num_concesiones);

    const nombres = new Set([
        ...porImporte.slice(0, TOP_CCAA).map(d => d.ccaa),
        ...porNumero.slice(0, TOP_CCAA).map(d => d.ccaa),
    ]);
    const filas = porImporte.filter(d => nombres.has(d.ccaa));
    if (!filas.length) return;

    if (pendiente) pendiente.style.display = 'none';
    lista.style.display = 'flex';

    const maxImporte = filas[0].importe_total;   // el #1 marca el 100 % de la barra

    lista.innerHTML = filas.map((d, i) => {
        const pct = maxImporte > 0 ? Math.round((d.importe_total / maxImporte) * 100) : 0;
        const ayto = d.num_concesiones === 1 ? '1 ayuntamiento'
                                             : `${d.num_concesiones.toLocaleString('es-ES')} ayuntamientos`;
        return `
            <li class="top5-lista__item">
                <span class="top5-lista__pos">${i + 1}</span>
                <span class="top5-lista__nombre-barra">
                    <span class="top5-lista__nombre" title="${d.ccaa}">${d.ccaa}</span>
                    <span class="top5-lista__pista">
                        <span class="top5-lista__fill" style="width:${pct}%;"></span>
                    </span>
                </span>
                <span class="top5-lista__valor-doble">
                    <span class="top5-lista__valor">${formatearEuros(d.importe_total)}</span>
                    <span class="top5-lista__secundario">${ayto}</span>
                </span>
            </li>`;
    }).join('');

    // La nota sale de los datos: solo afirma que los líderes no coinciden
    // cuando de verdad no coinciden. Si algún año pasaran a ser el mismo, la
    // frase cambia sola en vez de quedarse diciendo lo contrario.
    if (nota) {
        const lider  = porImporte[0];
        const mayor  = porNumero[0];
        nota.textContent = lider.ccaa === mayor.ccaa
            ? `${lider.ccaa} encabeza las dos cosas: el importe concedido y el número `
            + 'de ayuntamientos beneficiados.'
            : `Los dos primeros puestos no coinciden: ${lider.ccaa} se lleva más dinero `
            + `(${formatearEuros(lider.importe_total)} en ${lider.num_concesiones} ayuntamientos) `
            + `y ${mayor.ccaa} lo reparte entre más (${mayor.num_concesiones}, `
            + `con ${formatearEuros(mayor.importe_total)}). Las ayudas más grandes se `
            + 'concentran, pero no siempre donde más municipios las consiguen.';
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: mostrarRangoAnios
// Escribe el rango de convocatorias en el subtítulo de la cabecera.
// ─────────────────────────────────────────────────────────────
/**
 * El rango estaba escrito a mano en el HTML y envejece sin avisar: en cuanto
 * entra una convocatoria nueva, la página sigue anunciando el año anterior y
 * nada falla. Ya ocurrió en la portada.
 *
 * @param {Array} porAnio - objetos con campo `anio`.
 */
function mostrarRangoAnios(porAnio) {
    const destino = document.getElementById('rango-anios');
    if (!destino) return;

    const anios = [...new Set((porAnio || []).map(d => d.anio))].sort((a, b) => a - b);
    if (!anios.length) return;

    const primero = anios[0];
    const ultimo  = anios[anios.length - 1];
    destino.textContent = primero === ultimo ? ` (${primero})` : ` (${primero}–${ultimo})`;
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoTramosPoblacion
// Dos barras por tramo de población: qué parte de las concesiones y qué
// parte del dinero se lleva cada tamaño de municipio.
//
// POR QUÉ ESTA GRÁFICA. Es la pregunta que más se repite sobre estas
// ayudas: si el dinero acaba siempre en las ciudades grandes. Los datos
// dicen que no, y hasta ahora la página no lo contaba en ninguna parte.
//
// POR QUÉ EN PORCENTAJE. Las dos series tienen unidades distintas
// (concesiones y euros) y en un eje compartido no se podrían comparar. En
// porcentaje sí, y la comparación ES el dato: un tramo que se lleva más
// porcentaje de dinero que de concesiones recibe ayudas más grandes.
//
// Datos: por_tramo[{ tramo, concesiones, importe_total }] y tramos_anios.
// ─────────────────────────────────────────────────────────────
// La población de cada tramo la fija la resolución. Es la misma leyenda que
// la de los badges T1/T2/T3 del buscador y de la ficha de entidad.
const ETIQUETA_TRAMO = {
    1: ['T1 · hasta', '10.000 hab.'],
    2: ['T2 · de 10.001', 'a 50.000 hab.'],
    3: ['T3 · más de', '50.000 hab.'],
};

function poblarGraficoTramosPoblacion(porTramo, aniosTramos) {
    const canvas    = document.getElementById('grafico-tramos-poblacion');
    const pendiente = document.getElementById('tramos-poblacion-pendiente');
    const sub       = document.getElementById('tramos-poblacion-sub');
    if (!canvas || !porTramo || !porTramo.length) return;

    const totalConces  = porTramo.reduce((s, t) => s + t.concesiones, 0);
    const totalImporte = porTramo.reduce((s, t) => s + t.importe_total, 0);
    if (!totalConces || !totalImporte) return;

    if (pendiente) pendiente.style.display = 'none';
    canvas.style.display = 'block';

    // El tramo solo existe desde 2025: decir de qué años habla no es un
    // detalle, es la diferencia entre un dato y un dato mal entendido.
    const anios = aniosTramos || [];
    const rango = anios.length
        ? (anios.length > 1 ? `${anios[0]}–${anios[anios.length - 1]}` : `${anios[0]}`)
        : '';
    if (sub && rango) {
        sub.textContent = 'Reparto de concesiones e importe según la población del '
                        + `municipio (convocatorias de ${rango}, las únicas que usan tramos)`;
    }

    const pctConces  = porTramo.map(t => Math.round(1000 * t.concesiones / totalConces) / 10);
    const pctImporte = porTramo.map(t => Math.round(1000 * t.importe_total / totalImporte) / 10);

    const instancia = new Chart(canvas, {
        type: 'bar',
        data: {
            labels: porTramo.map(t => ETIQUETA_TRAMO[t.tramo] || `T${t.tramo}`),
            datasets: [
                {
                    label: '% de las concesiones',
                    data: pctConces,
                    backgroundColor: COLORES.verdeOscuro,
                    borderRadius: 4, borderSkipped: false,
                },
                {
                    label: '% del importe',
                    data: pctImporte,
                    backgroundColor: COLORES.verdeMedio,
                    borderRadius: 4, borderSkipped: false,
                },
            ],
        },
        options: {
            ...OPCIONES_BASE,
            plugins: {
                ...OPCIONES_BASE.plugins,
                legend: {
                    display: true, position: 'bottom',
                    labels: {
                        usePointStyle: true, pointStyle: 'rect',
                        boxWidth: 12, boxHeight: 12, padding: 14,
                        font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto,
                    },
                },
                tooltip: {
                    callbacks: {
                        title: (items) => {
                            const e = ETIQUETA_TRAMO[porTramo[items[0].dataIndex]?.tramo];
                            return Array.isArray(e) ? e.join(' ') : items[0].label;
                        },
                        // Junto al porcentaje, el número absoluto: sin él no se
                        // sabe si un 17 % son 13 concesiones o 130.
                        label: (ctx) => {
                            const t = porTramo[ctx.dataIndex];
                            return ctx.datasetIndex === 0
                                ? ` ${ctx.parsed.y} % de las concesiones (${t.concesiones})`
                                : ` ${ctx.parsed.y} % del importe (${formatearEuros(t.importe_total)})`;
                        },
                    },
                },
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { font: { family: 'Inter', size: 10 }, color: COLORES.grisTexto },
                },
                y: {
                    beginAtZero: true,
                    grid: { color: COLORES.grisMedio },
                    ticks: {
                        font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto,
                        callback: (v) => `${v} %`,
                    },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-tramos-poblacion', 'tamano-municipio-eell.png');
    // Texto a mano sobre cifras que cambian con cada convocatoria nueva con
    // tramos. Repasar los porcentajes y las dos medias al cargar una.
    // Última actualización: EELL 2026.
    configurarModal(instancia, 'A qué tamaño de municipio va el dinero (EELL)', `
<p>Es la pregunta que más se repite sobre estas ayudas: si acaban siempre en las ciudades grandes. <strong>Los datos dicen que no.</strong> Los municipios de hasta 10.000 habitantes se llevan <strong>el 51&nbsp;% de las concesiones y el 47&nbsp;% del importe</strong>; los de más de 50.000, el 17&nbsp;% y el 19&nbsp;%.</p>
<p>La diferencia entre las dos barras de cada tramo es el matiz: donde el porcentaje de importe supera al de concesiones, las ayudas son de media más grandes. Pasa en los municipios grandes, pero por poco —unos 57.300&nbsp;€ de media frente a 46.600&nbsp;€ en los pequeños—. Nada parecido a la diferencia que la gente suele suponer.</p>
<p><strong>Una advertencia importante:</strong> el tramo lo asigna la resolución y <strong>solo existe desde la convocatoria de 2025</strong>. Las de 2023 y 2024 no repartían por tramos, así que esta gráfica habla de 76 de las 191 concesiones. No se mezclan con las anteriores porque para aquellas no hay dato de población, y asignárselo nosotros sería inventarlo.</p>
<p>Hay otro motivo por el que los municipios pequeños aguantan bien la comparación: <strong>las agrupaciones</strong>. Varios ayuntamientos pequeños se presentan juntos para asumir en común los costes veterinarios, y reciben una sola ayuda más grande. De las 191 concesiones, 34 son agrupaciones que reúnen 155 municipios, con una media de <strong>56.867&nbsp;€</strong> frente a los <strong>37.157&nbsp;€</strong> de un ayuntamiento que va solo. Por eso el KPI de la cabecera da <strong>24.894&nbsp;€</strong> y no 40.665&nbsp;€: la primera cifra reparte el dinero entre los 312 municipios beneficiados —cada agrupación desglosada con el importe que la resolución asigna a cada uno de sus miembros, que no es una estimación nuestra— y la segunda es la media por concesión, donde una agrupación entera cuenta como una.</p>
<p>En el buscador puedes filtrar por comunidad, provincia y municipio, y en la ficha de cada entidad se ve su tramo y, si fue en agrupación, el desglose de municipios.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// UTILIDADES
// ─────────────────────────────────────────────────────────────

/**
 * configurarDescarga(instanciaChart, btnId, nombreArchivo)
 * Muestra el botón de descarga y lo conecta al PNG del gráfico.
 * Idéntica a la de home.js y estadisticas-epas.js — cada JS es independiente.
 */
function configurarDescarga(instanciaChart, btnId, nombreArchivo) {
    const btn = document.getElementById(btnId);
    if (!btn) return;
    btn.style.display = 'inline-flex';
    btn.addEventListener('click', async () => {
        // Se fotografía la TARJETA, no el lienzo. `toBase64Image()` exportaba
        // solo el gráfico: un rosco de colores sin título, sin leyenda y sin
        // la nota que dice de qué convocatoria es. Y una imagen se reenvía
        // justo fuera de la página que la explicaba.
        const tarjeta = instanciaChart.canvas.closest('.card-grafico');
        if (!tarjeta || typeof window.descargarTarjetaPng !== 'function') return;

        const texto = btn.textContent;
        btn.disabled = true;
        btn.textContent = '…';
        try {
            await window.descargarTarjetaPng(tarjeta, nombreArchivo);
        } catch (err) {
            console.error('No se pudo generar la imagen:', err);
        } finally {
            btn.disabled = false;
            btn.textContent = texto;
        }
    });
}

function formatearEuros(valor) {
    const num = Math.round(Number(valor));
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ' €';
}

/**
 * formatearEjeY(n)
 * Abrevia una marca del eje: 200.000 → «200 K», 1.800.000 → «1,8 M».
 *
 * Dos arreglos sobre la versión anterior, que redondeaba con `toFixed`:
 *
 * 1. `toFixed(0)` dejaba el eje con DOS MARCAS IGUALES cuando el paso era de
 *    500: 1.500 y 2.000 salían las dos como «2 K». Una escala con dos marcas
 *    iguales no se puede leer. Ya pasó en la portada y allí se retiró la
 *    función por eso; aquí seguía viva y a la espera de que alguna gráfica
 *    cayera en un paso de 500.
 * 2. `toFixed(1)` escribía «1.2 M», con punto decimal inglés, en una web
 *    que escribe el punto como separador de millares.
 *
 * `toLocaleString` con `maximumFractionDigits: 1` resuelve las dos: da
 * «1,5 K» cuando hace falta el decimal y «2 K» cuando no.
 */
function formatearEjeY(n) {
    if (n >= 1_000_000) {
        return (n / 1_000_000).toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' M';
    }
    if (n >= 1_000) {
        return (n / 1_000).toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' K';
    }
    return n;
}


// ─────────────────────────────────────────────────────────────
// PUNTO DE ENTRADA
// ─────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    cargarEstadisticasEell();
});
