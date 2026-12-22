/**
 * estadisticas-epas.js — Lógica de la página de estadísticas EPAs
 * ─────────────────────────────────────────────────────────────────
 * Gestiona la carga y presentación del análisis específico de
 * Entidades Protectoras de Animales (EPAs):
 *   · Importe medio y mediana
 *   · Beneficiarios únicos y nuevas entidades
 *   · Distribución de importes por rangos
 *   · Nuevos vs recurrentes por año
 *   · Top beneficiarios por importe
 *
 * ENDPOINTS (dos, y no es un descuido):
 *   · GET /estadisticas/epas — lo propio de EPA. La forma de la respuesta no
 *     se copia aquí: está en backend/app/schemas.py (EstadisticasEpaOut), y
 *     una copia en comentario se queda vieja sin que nadie se entere. Lo que
 *     sí conviene recordar es que el top de beneficiarios se lee de
 *     `top_acumulado` (raíz) y no de `por_anio[].top_beneficiarios`.
 *   · GET /estadisticas/ — el general, en una segunda llamada que no bloquea.
 *     Los recuentos por estado de cada convocatoria y las notas de corte solo
 *     están ahí.
 */


// ─────────────────────────────────────────────────────────────
// CONFIGURACIÓN
// ─────────────────────────────────────────────────────────────

const API_URL = '';

const COLORES = {
    verdeOscuro:  '#1A3429',
    verdeMedio:   '#2DC26C',
    verdeClaro:   '#A5D6A7',
    azul:         '#1A3429',
    grisTexto:    '#616161',
    grisMedio:    '#E0E0E0',
};

const OPCIONES_BASE = {
    responsive:          true,
    maintainAspectRatio: false,
    devicePixelRatio:    window.devicePixelRatio || 2,
    plugins: { legend: { display: false } },
};


// ─────────────────────────────────────────────────────────────
// ETIQUETAS DE LAS BARRAS HORIZONTALES
// ─────────────────────────────────────────────────────────────
/**
 * Las dos gráficas de «top entidades» son barras horizontales y llevan el
 * nombre de la entidad en el eje Y. El ancho de ese eje estaba clavado:
 *
 *     afterFit: (axis) => { axis.width = 290; }
 *
 * En un portátil sobra sitio y no se nota. En un móvil de 385 px el lienzo
 * mide algo más de 300, así que el eje se quedaba con TODO y las barras
 * desaparecían; además los nombres largos no caben en una línea y se salían
 * por la izquierda, pisándose unos a otros.
 *
 * Ahora el eje nunca pasa del 42 % del lienzo y el nombre se parte por
 * palabras para caber en lo que le toque.
 *
 * No hay pescadilla que se muerda la cola: las dos funciones miden contra
 * `chart.width` —el ancho del LIENZO, que Chart.js ya conoce cuando ajusta
 * las escalas— y nunca contra el ancho del propio eje, que es justo lo que se
 * está calculando.
 */
const anchoEjeEtiquetas = (chart) =>
    Math.min(290, Math.max(104, Math.round((chart.width || 600) * 0.42)));

/**
 * Parte un texto por palabras para que quepa en `anchoPx`.
 *
 * El factor 5.6 es el ancho medio de carácter de Inter a 10 px, que es el
 * tamaño de estas etiquetas; los 14 px que se restan son el hueco que Chart.js
 * deja entre el texto y la barra. No hace falta más precisión: si una línea se
 * queda corta no pasa nada, y el nombre completo está siempre en el tooltip.
 *
 * Se corta a DOS líneas a propósito. Con la línea de «N convocatorias» debajo
 * son tres por barra, y diez barras de tres líneas ya no caben en ninguna
 * pantalla de móvil sin volver a pisarse.
 */
const partirTexto = (texto, anchoPx, maxLineas = 2) => {
    const max = Math.max(11, Math.floor((anchoPx - 14) / 5.6));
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
    if (lineas.length > maxLineas) {
        lineas.length = maxLineas;
        const ultima = lineas[maxLineas - 1];
        lineas[maxLineas - 1] = ultima.slice(0, Math.max(1, max - 1)).trimEnd() + '…';
    }
    return lineas;
};


// ─────────────────────────────────────────────────────────────
// REFERENCIAS AL DOM
// ─────────────────────────────────────────────────────────────

const spinner         = document.getElementById('spinner');
const errorBox        = document.getElementById('error-box');
const errorMensaje    = document.getElementById('error-mensaje');
const errorSugerencia = document.getElementById('error-sugerencia');

// KPIs
const kpiImporteMedio      = document.getElementById('kpi-importe-medio');
const kpiTasaConcesion     = document.getElementById('kpi-tasa-concesion');
const kpiTasaAnio          = document.getElementById('kpi-tasa-anio');
const tendenciaConcesion   = document.getElementById('tendencia-concesion');
const kpiBeneficiariosUnicos = document.getElementById('kpi-beneficiarios-unicos');
const kpiNuevasEntidades   = document.getElementById('kpi-nuevas-entidades');

// Canvas y placeholders
const distribucionPendiente = document.getElementById('distribucion-pendiente');
const graficoDistribucion   = document.getElementById('grafico-distribucion-importes');


const nuevosPendiente       = document.getElementById('nuevos-pendiente');
const graficoNuevos         = document.getElementById('grafico-nuevos-recurrentes');

const topPendiente          = document.getElementById('top-pendiente');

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
const graficoTop            = document.getElementById('grafico-top-beneficiarios');
const topUltimaPendiente    = document.getElementById('top-ultima-pendiente');
const graficoTopUltima      = document.getElementById('grafico-top-ultima');
const topUltimaTitulo       = document.getElementById('top-ultima-titulo');


// ─────────────────────────────────────────────────────────────
// FUNCIÓN PRINCIPAL: cargarEstadisticasEpas
// ─────────────────────────────────────────────────────────────
/**
 * cargarEstadisticasEpas()
 * Llama al endpoint GET /estadisticas/epas y pinta KPIs y gráficos.
 *
 * Patrón idéntico al del resto de páginas del proyecto:
 *   1. Mostrar spinner
 *   2. Fetch a /estadisticas/epas
 *   3. Si !ok → mostrar error-box con mensaje y sugerencia
 *   4. Si ok  → poblar KPIs y gráficos
 *   5. Ocultar spinner en finally (siempre)
 */
async function cargarEstadisticasEpas() {
    spinner.style.display = 'block';

    try {

        const respuesta = await fetch(`${API_URL}/estadisticas/epas`);

        if (!respuesta.ok) {
            let cuerpo = {};
            try { cuerpo = await respuesta.json(); } catch (_) {}
            errorMensaje.textContent    = cuerpo.mensaje    || `Error ${respuesta.status}`;
            errorSugerencia.textContent = cuerpo.sugerencia || '';
            errorBox.style.display      = 'block';
            throw new Error(`Error ${respuesta.status}`);
        }

        const datos = await respuesta.json();
        mostrarRangoAnios(datos.por_anio || []);
        poblarKpis(datos);
        poblarGraficoDistribucion(datos.distribucion_importes || []);
        poblarGraficoNuevosRecurrentes(datos.por_anio || []);
        poblarGraficoTopBeneficiarios(datos.top_acumulado || []);
        poblarGraficoTopUltima(datos.top_ultima_convocatoria || [],
                               datos.anio_ultima_convocatoria);
        poblarGraficoCausasFrecuentes(datos.exclusiones || {});

        // Segunda llamada, al endpoint general: los totales por estado de cada
        // año y las notas de corte NO están en /estadisticas/epas. Va aparte y
        // sin bloquear: si falla, el resto de la página se queda igual.
        cargarTotalesPorAnio();

    } catch (error) {
        console.error('Error al cargar estadísticas EPAs:', error);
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
// FUNCIÓN: poblarKpis
// ─────────────────────────────────────────────────────────────
/**
 * poblarKpis(datos)
 * Rellena las 4 tarjetas KPI con los datos del endpoint.
 *
 * @param {Object} datos - Objeto de respuesta de /estadisticas/epas
 */
function poblarKpis(datos) {
    if (kpiImporteMedio) {
        kpiImporteMedio.textContent =
            datos.importe_medio != null ? formatearEuros(datos.importe_medio) : '—';
    }
    mostrarTasaConcesion(datos.por_anio);
    if (kpiBeneficiariosUnicos) {
        kpiBeneficiariosUnicos.textContent =
            datos.beneficiarios_unicos != null
                ? datos.beneficiarios_unicos.toLocaleString('es-ES')
                : '—';
    }
    if (kpiNuevasEntidades) {
        kpiNuevasEntidades.textContent =
            datos.nuevas_entidades != null
                ? datos.nuevas_entidades.toLocaleString('es-ES')
                : '—';
        const tag = document.getElementById('kpi-nuevas-entidades-tag');
        if (tag && datos.por_anio?.length) {
            const ultimoAnio = Math.max(...datos.por_anio.map(d => d.anio));
            tag.textContent = `Primera vez concedida en ${ultimoAnio}`;
        }
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoDistribucion
// Barras verticales: nº concesiones por rango de importe.
// ─────────────────────────────────────────────────────────────
/**
 * @param {Array} distribucion - [{ rango: string, cantidad: number }, ...]
 */
function poblarGraficoDistribucion(distribucion) {
    if (!distribucion.length) return;
    if (distribucionPendiente) distribucionPendiente.style.display = 'none';
    if (graficoDistribucion)   graficoDistribucion.style.display   = 'block';

    const instancia = new Chart(graficoDistribucion, {
        type: 'bar',
        data: {
            labels: distribucion.map(d => d.rango),
            datasets: [{
                label:           'Nº de concesiones',
                data:            distribucion.map(d => d.cantidad),
                backgroundColor: COLORES.verdeOscuro,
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
    configurarDescarga(instancia, 'btn-dl-distribucion', 'distribucion-importes-epa.png');
    configurarModal(instancia, 'Distribución de importes EPA', `
<p>La mayoría de las protectoras reciben importes relativamente modestos, concentrados principalmente entre 2.000&nbsp;€ y 6.000&nbsp;€. Las ayudas superiores a 8.000&nbsp;€ son claramente minoritarias y muy pocas entidades llegaron a los 10.000&nbsp;€, algo que únicamente ocurrió en 2024.</p>
<p>En convocatorias anteriores los límites habituales eran menores (máximo 5.000&nbsp;€, aunque en 2023 y 2024 las convocatorias fueron semestrales en lugar de anuales). En 2025, aunque el máximo seguía fijado en 10.000&nbsp;€, las ayudas más altas apenas superaron los 8.000&nbsp;€, y en 2026 ninguna llegó a 7.300&nbsp;€.</p>
<p>Hay un año que se sale: <strong>2024</strong>. La mitad de las entidades cobró 2.412&nbsp;€ o menos mientras el importe medio quedaba en 3.133&nbsp;€, un 30&nbsp;% por encima — señal de que unas pocas concesiones altas tiraron del promedio. En 2021, 2022, 2023 y 2025 las dos cifras no se separan ni un 6&nbsp;%, así que el reparto fue bastante parejo. En 2026 vuelve a abrirse, aunque mucho menos que en 2024: la mediana es de 4.014&nbsp;€ y la media de 4.453&nbsp;€, un 10&nbsp;% de diferencia.</p>
<p>Los datos muestran un reparto relativamente equilibrado y sin grandes concentraciones de fondos. Sin embargo, también reflejan la escasa magnitud económica real de estas subvenciones frente al volumen de gasto que asumen muchas asociaciones. En numerosos casos, estas ayudas apenas cubren una cuarta parte —o menos— del coste total de los proyectos.</p>
<p>Además, como el trabajo necesario para sostener estas actividades se realiza de forma voluntaria y no remunerada, supone un importante ahorro indirecto para la administración que, de ser asumidas mediante personal contratado, implicarían costes salariales, cotizaciones e impuestos muy superiores.</p>
<p>Las protectoras deben además adelantar grandes cantidades de dinero para ejecutar y justificar proyectos completos, aunque finalmente la subvención cubra solo una parte reducida del coste total. Esto genera incertidumbre económica y dificulta especialmente la participación de entidades pequeñas sostenidas únicamente por voluntariado, hasta el punto de que muchas veces les resulta inviable presentarse a la convocatoria.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoNuevosRecurrentes
// Barras apiladas: nuevas entidades vs recurrentes por año.
// ─────────────────────────────────────────────────────────────
/**
 * @param {Array} porAnio - [{ anio, nuevos, recurrentes, ... }, ...]
 */
function poblarGraficoNuevosRecurrentes(porAnio) {
    if (!porAnio.length) return;
    if (nuevosPendiente) nuevosPendiente.style.display = 'none';
    if (graficoNuevos)   graficoNuevos.style.display   = 'block';

    const instancia = new Chart(graficoNuevos, {
        type: 'bar',
        data: {
            labels: porAnio.map(d => d.anio),
            datasets: [
                {
                    label:           'Nuevas',
                    data:            porAnio.map(d => d.nuevos),
                    backgroundColor: COLORES.verdeClaro,
                    borderRadius:    4,
                    borderSkipped:   false,
                    stack:           'entidades',
                },
                {
                    label:           'Recurrentes',
                    data:            porAnio.map(d => d.recurrentes),
                    backgroundColor: COLORES.verdeOscuro,
                    borderRadius:    4,
                    borderSkipped:   false,
                    stack:           'entidades',
                },
            ],
        },
        options: {
            ...OPCIONES_BASE,
            plugins: {
                legend: {
                    display:  true,
                    position: 'top',
                    labels: {
                        font:            { family: 'Inter', size: 11 },
                        color:           COLORES.grisTexto,
                        boxWidth:        12,
                        boxHeight:       12,
                        borderRadius:    3,
                        useBorderRadius: true,
                        padding:         16,
                    },
                },
                tooltip: {
                    callbacks: {
                        label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y.toLocaleString('es-ES')}`,
                    },
                },
            },
            scales: {
                x: {
                    grid:    { display: false },
                    ticks:   { font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto },
                    stacked: true,
                },
                y: {
                    beginAtZero: true,
                    stacked:     true,
                    grid:        { color: COLORES.grisMedio },
                    ticks:       { font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-nuevos', 'nuevos-recurrentes-epa.png');
    configurarModal(instancia, 'Entidades nuevas y recurrentes', `
<p>La mayor parte de las entidades beneficiarias ya habían participado en convocatorias anteriores. Las nuevas incorporaciones se mantienen relativamente estables, lo que indica la existencia de un núcleo consolidado de protectoras con experiencia previa en este tipo de subvenciones.</p>
<p>Esto puede interpretarse de dos formas: por un lado, demuestra continuidad y especialización; pero también refleja las dificultades de acceso para entidades pequeñas o con menos recursos administrativos, especialmente teniendo en cuenta la carga burocrática, la necesidad de adelantar gastos y la complejidad de las justificaciones económicas.</p>
<p>Muchas asociaciones funcionan únicamente con voluntariado y sin apoyo profesional externo, por lo que afrontar facturas, memorias, presupuestos y documentación técnica supone un esfuerzo añadido muy importante que no todas pueden permitirse.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoTopBeneficiarios
// Barras horizontales: top por importe SUMANDO TODAS las convocatorias.
// ─────────────────────────────────────────────────────────────
/**
 * @param {Array} topAcumulado - datos.top_acumulado del endpoint: ya viene
 *                               ordenado y con el nº de convocatorias de cada
 *                               entidad.
 *
 * POR QUÉ EL ACUMULADO Y NO EL DEL ÚLTIMO AÑO
 * ───────────────────────────────────────────
 * Antes pintaba `por_anio[último].top_beneficiarios` mientras el subtítulo de
 * la tarjeta prometía «mayor importe acumulado»: dos cosas distintas, y no es
 * un matiz: de los diez nombres del top de 2025 solo dos están en el top
 * acumulado. Además el top de un solo año no dice nada, porque el importe EPA
 * está topado (~8.200 €, salvo 2024, que llegó a 10.000) y salían tres empatadas
 * en 7.793 €. El acumulado sí responde a la pregunta que se hace quien mira:
 * quién ha conseguido la ayuda una y otra vez.
 *
 * El eje empieza en cero a propósito. La versión anterior lo arrancaba en
 * 7.000 con `max` 8.500, escrito a mano a la medida de los datos de 2025:
 * además de romperse con cualquier otro año, convertía 410 € de diferencia en
 * barras de longitud muy distinta.
 */
function poblarGraficoTopBeneficiarios(topAcumulado) {
    const top = (topAcumulado || []).slice(0, 10);
    if (!top.length) return;

    if (topPendiente) topPendiente.style.display = 'none';
    if (graficoTop)   graficoTop.style.display   = 'block';

    const abreviar = (s) => s
        .replace(/^ASOCIACI[ÓO]N\b/i, 'A.')
        .replace(/^ASSOCIACIÓ\b/i,     'A.')
        .replace(/^ASOC\b/i,           'A.')
        .replace(/PROTECTORA\b/gi,     'P.');

    // Última línea de la etiqueta: en cuántas convocatorias ha cobrado. Es lo
    // que explica el importe acumulado, así que va junto al nombre y no solo
    // en el tooltip.
    //
    // El nombre se parte en el `callback` del eje y no aquí, porque cuántas
    // líneas necesita depende del ancho que tenga el lienzo en ese momento, y
    // eso cambia al girar el móvil o al estrechar la ventana. Hecho aquí se
    // calcularía una vez y se quedaría mal para siempre.
    const lineaConvocatorias = (d) => !d.convocatorias
        ? null
        : (d.convocatorias === 1 ? '1 convocatoria' : `${d.convocatorias} convocatorias`);

    const instancia = new Chart(graficoTop, {
        type: 'bar',
        data: {
            labels: top.map((d, i) => `${i + 1}ª - ${abreviar(d.nombre)}`),
            datasets: [{
                label:           'Importe acumulado (€)',
                data:            top.map(d => d.importe),
                backgroundColor: COLORES.azul,
                borderRadius:    4,
                borderSkipped:   false,
            }],
        },
        options: {
            ...OPCIONES_BASE,
            indexAxis: 'y',
            layout: { padding: { left: 0 } },
            plugins: {
                ...OPCIONES_BASE.plugins,
                tooltip: {
                    callbacks: {
                        title: ctx => top[ctx[0].dataIndex].nombre,
                        label: ctx => {
                            const d = top[ctx.dataIndex];
                            const imp = ` ${formatearEuros(ctx.parsed.x)}`;
                            if (!d.convocatorias) return imp;
                            return [imp, ` en ${d.convocatorias} convocatoria${d.convocatorias === 1 ? '' : 's'}`];
                        },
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
                    ticks: {
                        font:       { family: 'Inter', size: 10, lineHeight: 1.25 },
                        color:      COLORES.grisTexto,
                        crossAlign: 'far',
                        autoSkip:   false,
                        callback(_valor, i) {
                            const d = top[i];
                            if (!d) return '';
                            const lineas = partirTexto(
                                this.chart.data.labels[i],
                                anchoEjeEtiquetas(this.chart));
                            const conv = lineaConvocatorias(d);
                            if (conv) lineas.push(conv);
                            return lineas;
                        },
                    },
                    afterFit: (axis) => { axis.width = anchoEjeEtiquetas(axis.chart); },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-top', 'top-beneficiarios-epa.png');

    // Cifras del propio top, no escritas a mano: cuántas repiten y cuántas
    // están en todas las convocatorias que hay.
    const repiten  = top.filter(d => d.convocatorias > 1).length;
    const maxConv  = Math.max(...top.map(d => d.convocatorias || 0));
    const enElMax  = top.filter(d => d.convocatorias === maxConv).length;
    configurarModal(instancia, 'Top beneficiarios EPA', `
<p>Suma lo recibido por cada entidad en todas las convocatorias, no en una sola. Hace falta mirarlo así porque el importe de cada año está topado y el tope es bajo: salvo en 2024 —el único año que llegó a pagar 10.000 €, y solo a ocho entidades— ninguna protectora ha pasado de unos 8.200 € en una convocatoria. En el reparto de un año concreto las primeras aparecen prácticamente empatadas.</p>
<p>Visto en acumulado se ve lo que de verdad distingue a estas entidades: ${repiten} de las ${top.length} han obtenido la ayuda en más de una convocatoria, y ${enElMax} la han obtenido en ${maxConv}. No reciben más dinero de golpe, lo reciben más veces, porque mantienen la puntuación alta convocatoria tras convocatoria.</p>
<p>Aun así, los importes siguen siendo reducidos frente a los costes reales que asumen: atención veterinaria, alimentación, esterilizaciones, rescates, transporte o mantenimiento de instalaciones. Y el modelo obliga a ejecutar y justificar el proyecto completo antes de saber con exactitud qué importe se recibirá, o incluso si se recibirá.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoTopUltima
// Barras horizontales: quién se llevó más en la última convocatoria
// resuelta. Contesta algo distinto del acumulado —quién manda este año, no
// quién lleva más desde 2021— y comparadas se ve si son las mismas.
// ─────────────────────────────────────────────────────────────
/**
 * @param {Array}  top  - [{ nombre, importe }, ...] ya ordenado por el backend
 * @param {number} anio - año de esa convocatoria, de los datos y no de una
 *                        constante: la de 2026 existe y está sin resolver, así
 *                        que «la última» cambia sola en cuanto se cargue.
 */
function poblarGraficoTopUltima(top, anio) {
    top = (top || []).slice(0, 10);
    if (!top.length) return;

    // El título lleva el año; si por lo que sea no viene, se queda el genérico
    // que ya trae el HTML en vez de escribir «de undefined».
    if (topUltimaTitulo && anio) topUltimaTitulo.textContent = `Top 10 de ${anio}`;
    if (topUltimaPendiente) topUltimaPendiente.style.display = 'none';
    if (graficoTopUltima)   graficoTopUltima.style.display   = 'block';

    const abreviar = (s) => s
        .replace(/^ASOCIACI[ÓO]N\b/i, 'A.')
        .replace(/^ASSOCIACIÓ\b/i,     'A.')
        .replace(/^ASOC\b/i,           'A.')
        .replace(/PROTECTORA\b/gi,     'P.');

    const instancia = new Chart(graficoTopUltima, {
        type: 'bar',
        data: {
            labels: top.map((d, i) => `${i + 1}ª - ${abreviar(d.nombre)}`),
            datasets: [{
                label:           `Importe en ${anio || 'la última convocatoria'} (€)`,
                // Verde medio, para que se distinga de un vistazo del acumulado
                // de al lado, que va en verde oscuro.
                data:            top.map(d => d.importe),
                backgroundColor: COLORES.verdeMedio,
                borderRadius:    4,
                borderSkipped:   false,
            }],
        },
        options: {
            ...OPCIONES_BASE,
            indexAxis: 'y',
            layout: { padding: { left: 0 } },
            plugins: {
                ...OPCIONES_BASE.plugins,
                tooltip: {
                    callbacks: {
                        title: ctx => top[ctx[0].dataIndex].nombre,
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
                    ticks: {
                        font:       { family: 'Inter', size: 10, lineHeight: 1.25 },
                        color:      COLORES.grisTexto,
                        crossAlign: 'far',
                        autoSkip:   false,
                        callback(_valor, i) {
                            // Aquí la etiqueta es solo el nombre: esta gráfica
                            // es de una convocatoria, así que no hay nada que
                            // contar debajo.
                            const nombre = this.chart.data.labels[i];
                            if (!nombre) return '';
                            return partirTexto(
                                nombre, anchoEjeEtiquetas(this.chart), 3);
                        },
                    },
                    afterFit: (axis) => { axis.width = anchoEjeEtiquetas(axis.chart); },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-top-ultima', `top-${anio || 'ultima'}-epa.png`);

    // Cifras del propio reparto, no escritas a mano.
    const maxImp  = top[0].importe;
    const minImp  = top[top.length - 1].importe;
    const horquilla = maxImp - minImp;
    const empatadas = top.filter(d => d.importe === top[2].importe).length;
    configurarModal(instancia, `Top beneficiarias de ${anio || 'la última convocatoria'}`, `
<p>Entre la primera y la décima hay ${formatearEuros(horquilla)} de diferencia: en una sola convocatoria las de arriba salen prácticamente empatadas. No es casualidad, es cómo funciona el reparto — el importe se calcula multiplicando la puntuación por una constante y está topado, así que nadie puede despegarse del resto.</p>
<p>De hecho ${empatadas > 1 ? `${empatadas} de estas diez comparten exactamente el mismo importe` : 'varias entidades repiten importe'}, que es lo que pasa cuando se saca la misma puntuación.</p>
<p>Por eso esta gráfica se lee junto a la del acumulado, no en su lugar: aquí se ve quién entró arriba este año, y al lado, quién lo consigue convocatoria tras convocatoria. Si los dos top se parecen, mandan siempre las mismas; si no, cada año es una historia.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: cargarTotalesPorAnio
// ─────────────────────────────────────────────────────────────
/**
 * cargarTotalesPorAnio()
 * Una sola petición para las dos cosas de la página que necesitan los
 * recuentos por estado de cada convocatoria EPA:
 *   · la gráfica de las tres barras por año (poblarGraficoFueraAnio);
 *   · el bloque «Admitidas, pero sin presupuesto» y sus notas de corte.
 *
 * Usa GET /estadisticas/ y no /estadisticas/epas porque los totales por estado
 * y los umbrales solo los sirve el general. Es una segunda llamada, pero el
 * endpoint va con Cache-Control de una hora y la portada ya lo pide, así que
 * normalmente sale de caché.
 *
 * Nada va escrito a mano: si un año cambia o se añade otro, el bloque y la
 * gráfica se actualizan solos.
 */
async function cargarTotalesPorAnio() {
    const lista  = document.getElementById('sin-credito-lista');
    const cierre = document.getElementById('sin-credito-cierre');

    try {
        const resp = await fetch(`${API_URL}/estadisticas/`);
        if (!resp.ok) throw new Error(`Error ${resp.status}`);
        const datos = await resp.json();

        const anios = (datos.por_anio || [])
            .filter(f => f.tipo === 'epa')
            .sort((a, b) => a.anio - b.anio);
        if (!anios.length) { if (lista) lista.innerHTML = ''; return; }

        poblarGraficoFueraAnio(anios);
        poblarSinCredito(anios, datos.umbrales || [], lista, cierre);

    } catch (error) {
        console.error('Error al cargar los totales por año:', error);
        if (lista)  lista.innerHTML = '';
        if (cierre) cierre.textContent = '';
        // Y la gráfica dice que no hay datos, en lugar de dejar un «Cargando…»
        // eterno que se lee como que la página sigue trabajando.
        if (exclusionesAnioPendiente) {
            exclusionesAnioPendiente.textContent = 'No se pudieron cargar los datos.';
        }
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarSinCredito
// Lista «Admitidas, pero sin presupuesto», año a año.
//
// DIFERENCIA CON EELL, Y NO ES MENOR: el corte de EPA va POR LÍNEA DE
// ACTUACIÓN. Animales abandonados y colonias felinas se puntúan y se
// cortan por separado, así que el umbral llega en `por_linea` y el campo
// `umbral` viene vacío. Dar una sola nota de corte para EPA sería
// inventarse un dato que la resolución no da.
//
// Y hasta 2023 no hubo corte ninguno: toda protectora admitida cobraba.
// Esos años se dicen con todas las letras en vez de dejarlos en blanco.
// ─────────────────────────────────────────────────────────────
const NOMBRE_LINEA = {
    animales_abandonados: 'animales abandonados',
    colonias_felinas:     'colonias felinas',
};

function poblarSinCredito(anios, umbrales, lista, cierre) {
    if (!lista) return;

    const porAnio = {};
    umbrales
        .filter(u => u.tipo === 'epa')
        .forEach(u => { porAnio[u.anio] = u; });

    const n = v => (v || 0).toLocaleString('es-ES');

    lista.innerHTML = anios.map(f => {
        const pct = f.total ? Math.round(100 * f.no_beneficiarias / f.total) : 0;
        const u = porAnio[f.anio];

        // Tres casos distintos y los tres se dicen, en vez de dejar un hueco:
        // sin corte, con corte por línea, y con corte sin detalle de líneas.
        let nota = '';
        if (u && !u.hubo_corte) {
            nota = ' <strong>No hubo corte:</strong> todas las admitidas recibieron ayuda.';
        } else if (u && (u.por_linea || []).length) {
            const partes = u.por_linea.map(l =>
                `${NOMBRE_LINEA[l.linea] || l.linea}: <strong>${l.umbral.toLocaleString('es-ES')}</strong>`);
            nota = ` Nota más baja que entró — ${partes.join('; ')}.`;
        } else if (u && u.umbral != null) {
            nota = ` Nota más baja que entró: <strong>${u.umbral.toLocaleString('es-ES')}</strong>.`;
        }

        // Los años sin corte se redactan aparte. Encadenar «ninguna se quedó
        // sin presupuesto» con «no hubo corte» decía dos veces lo mismo.
        if (!f.no_beneficiarias) {
            return `<li><strong>${f.anio}:</strong> de ${n(f.total)} solicitudes, `
                 + `las <strong>${n(f.concedidas)}</strong> que pasaron el filtro formal `
                 + 'recibieron ayuda. <strong>No hubo corte:</strong> el presupuesto '
                 + 'alcanzó para todas.</li>';
        }

        const cuerpo = `${n(f.concedidas)} recibieron ayuda y `
                     + `<strong>${n(f.no_beneficiarias)} (${pct}&nbsp;%)</strong> se quedaron `
                     + 'sin presupuesto.';
        return `<li><strong>${f.anio}:</strong> de ${n(f.total)} solicitudes, ${cuerpo}${nota}</li>`;
    }).join('');

    if (!cierre) return;

    // El cierre se construye a partir de lo que digan los datos. Si algún año
    // dejara de haber corte, la frase cambia sola en vez de seguir afirmando
    // que la situación empeora.
    const sinCorte = anios.filter(f => !f.no_beneficiarias).map(f => f.anio);
    const ultimo   = anios[anios.length - 1];
    const pctFin   = ultimo.total ? Math.round(100 * ultimo.no_beneficiarias / ultimo.total) : 0;

    if (sinCorte.length && ultimo.no_beneficiarias) {
        const desde = sinCorte[sinCorte.length - 1] + 1;
        cierre.innerHTML =
            `Hasta ${sinCorte[sinCorte.length - 1]} no sobraba nadie: toda protectora `
            + `admitida cobraba. Desde ${desde} el dinero se acaba antes de llegar a `
            + `todas, y en ${ultimo.anio} se quedó fuera por esa razón el `
            + `<strong>${pctFin}&nbsp;%</strong> de las solicitudes. No es que se presenten `
            + 'peores proyectos: es que el presupuesto no ha crecido al ritmo de las '
            + 'solicitudes, así que la nota de corte sube y quedarse fuera depende cada '
            + 'vez menos de hacerlo mal.';
    } else if (ultimo.no_beneficiarias) {
        cierre.innerHTML =
            `En ${ultimo.anio} se quedó sin presupuesto el <strong>${pctFin}&nbsp;%</strong> `
            + 'de las solicitudes pese a cumplir los requisitos.';
    } else {
        cierre.textContent =
            'En la última convocatoria todas las solicitudes admitidas recibieron ayuda.';
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: poblarGraficoFueraAnio
// Barras agrupadas: las tres maneras de quedarse sin ayuda, por
// convocatoria. Misma gráfica que en la página de EELL, y a propósito:
// son las mismas tres situaciones y conviene que se lean igual.
//
// En EPA cuenta además una historia que la página no tenía: la barra
// ámbar NO EXISTE hasta 2024. Las tres primeras convocatorias no
// dejaron a nadie fuera por falta de dinero.
//
// Datos: filas de `por_anio` de GET /estadisticas/ filtradas a EPA.
// ─────────────────────────────────────────────────────────────
function poblarGraficoFueraAnio(anios) {
    if (!anios || !anios.length || !graficoExclusionesAnio) return;
    if (exclusionesAnioPendiente) exclusionesAnioPendiente.style.display = 'none';
    graficoExclusionesAnio.style.display = 'block';

    const SERIES = [
        { clave: 'excluidas',        etiqueta: 'Excluidas (defecto formal)', color: COLOR_EXCLUIDA },
        { clave: 'desistidas',       etiqueta: 'Desistidas',                 color: COLOR_DESISTIDA },
        { clave: 'no_beneficiarias', etiqueta: 'Admitidas sin presupuesto',  color: COLOR_NO_BENEFICIARIA },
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
    configurarDescarga(instancia, 'btn-dl-exclusiones-anio', 'quien-se-queda-fuera-epa.png');
    // Texto a mano sobre una gráfica que crece sola: añadir el año nuevo al
    // enumerarlos y comprobar que el relato sigue coincidiendo con las barras.
    // Última actualización: EPA 2026.
    configurarModal(instancia, 'Quién se queda sin ayuda (EPA)', `
<p>Hay tres maneras distintas de no recibir la subvención, y la gráfica las separa con los mismos colores que los estados del buscador: <strong>excluidas</strong> (rojo) y <strong>desistidas</strong> (gris), que quedan fuera por un defecto del expediente, y <strong>admitidas sin presupuesto</strong> (ámbar), que lo hicieron todo bien y se quedaron sin dinero porque el crédito se agotó.</p>
<p><strong>Lo que primero llama la atención es lo que no hay: la barra ámbar no existe hasta 2024.</strong> En 2021, 2022 y 2023 toda protectora que superaba los requisitos recibió ayuda; no sobraba nadie. En 2024 aparecen 230 solicitudes admitidas sin dinero, en 2025 son 279 —un tercio de las presentadas— y en 2026, 189. Es, con diferencia, el cambio más importante que ha tenido esta convocatoria, y no tiene que ver con la calidad de los proyectos.</p>
<p>Las exclusiones han sido muy variables: 21 en 2021, 58 en 2022, solo 12 y 14 en 2023 y 2024, y un salto hasta 110 en 2025 y 122 en 2026. Ese repunte va con un control formal cada vez más minucioso, y se ve en el propio catálogo de motivos: la resolución de 2024 detallaba 7 causas distintas, la de 2025 subió a 27 y la de 2026 llega a 40. No es que se presenten muchas más —en 2026 hubo menos solicitudes que en 2025, 759 frente a 840—, es que se mira con más lupa.</p>
<p>La barra gris de 2023 es otra rareza que conviene mirar: <strong>137 desistimientos</strong>, muchísimos más que en cualquier otro año —en 2026 no hubo ninguno—. Un matiz de lectura relacionado: en 2021–2023 el BOE llama «desestimadas» a parte de estas solicitudes, pero todas llevan una causa formal, así que se contabilizan igual en toda la serie.</p>
<p>Quedar fuera no significa no necesitar la ayuda: son requisitos administrativos que muchas asociaciones pequeñas, gestionadas por voluntariado, no siempre pueden cubrir sin apoyo técnico.</p>
`);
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
// FUNCIÓN: poblarGraficoCausasFrecuentes
// Barras horizontales: top de causas del ÚLTIMO año con exclusiones.
// Solo un año porque cada convocatoria usa su propia numeración de
// causas (el "5" de 2022 no es el "5" de 2023).
// Datos: exclusiones.{ causas_anio, causas_frecuentes[{ codigo, motivo, total }] }
// ─────────────────────────────────────────────────────────────
function poblarGraficoCausasFrecuentes(exclusiones) {
    const causas = exclusiones.causas_frecuentes || [];
    if (!causas.length) return;
    if (causasFrecuentesPendiente) causasFrecuentesPendiente.style.display = 'none';
    if (graficoCausasFrecuentes)   graficoCausasFrecuentes.style.display   = 'block';

    if (causasFrecuentesSub && exclusiones.causas_anio) {
        causasFrecuentesSub.textContent =
            `Top de causas de la convocatoria ${exclusiones.causas_anio} (código oficial)`;
    }

    // Partir el motivo en líneas de ~55 caracteres para el tooltip
    const partirMotivo = (texto) => {
        const palabras = (texto || '').split(' ');
        const lineas = [];
        let linea = '';
        for (const p of palabras) {
            if ((linea + ' ' + p).trim().length > 55) {
                lineas.push(linea.trim());
                linea = p;
            } else {
                linea += ' ' + p;
            }
        }
        if (linea.trim()) lineas.push(linea.trim());
        return lineas;
    };

    const instancia = new Chart(graficoCausasFrecuentes, {
        type: 'bar',
        data: {
            labels: causas.map(c => c.codigo),
            datasets: [{
                label:           'Solicitudes con esta causa',
                data:            causas.map(c => c.total),
                backgroundColor: COLOR_EXCLUIDA,
                borderRadius:    4,
                borderSkipped:   false,
            }],
        },
        options: {
            ...OPCIONES_BASE,
            indexAxis: 'y',   // barras horizontales: los códigos caben mejor en el eje Y
            plugins: {
                ...OPCIONES_BASE.plugins,
                tooltip: {
                    callbacks: {
                        title: (items) => `Causa ${items[0].label}`,
                        label: ctx => ` ${ctx.parsed.x.toLocaleString('es-ES')} solicitudes`,
                        afterBody: (items) => partirMotivo(causas[items[0].dataIndex]?.motivo),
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
                    ticks: { font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-causas-frecuentes', 'causas-exclusion-epa.png');
    // El año y las cifras SE GENERAN. Estaban escritos («En 2025 casi todo el
    // top...») mientras la gráfica elige el año sola con `causas_anio`: en
    // cuanto entre la convocatoria siguiente, el texto explicaría un año y las
    // barras mostrarían otro, sin que nada falle. Ya pasó en la página de EELL.
    const anioCausas = exclusiones.causas_anio;
    const listaTop = causas.slice(0, 4).map(c => {
        // El motivo oficial suele venir con la forma «Concepto: estado.», y
        // para una frase corrida vale el concepto. Pero no todos lo traen: el
        // del artículo 13.2 de la Ley General de Subvenciones es una frase
        // entera, así que hay que recortar o la frase se va de madre. El
        // motivo completo sigue estando en el tooltip de la barra.
        let concepto = (c.motivo || '').split(':')[0].replace(/\.$/, '').trim();
        if (concepto.length > 80) {
            concepto = concepto.slice(0, 80).replace(/[\s,;]+\S*$/, '') + '…';
        }
        return `${concepto.charAt(0).toLowerCase()}${concepto.slice(1)} (${c.total})`;
    }).join('; ');

    configurarModal(instancia, 'Causas de exclusión más frecuentes (EPA)', `
<p>Causas que más se repiten en la convocatoria de ${anioCausas}, por orden: ${listaTop}. Una misma solicitud puede acumular varias, por eso la suma supera el total de excluidas.</p>
<p>El patrón apunta a asociaciones pequeñas, a menudo recién constituidas o gestionadas íntegramente por voluntariado, que se quedan fuera por papeles que no dependen del proyecto en sí sino de su situación administrativa. Un acompañamiento técnico previo (o una fase de subsanación más accesible) reduciría buena parte de estas exclusiones.</p>
<p>La gráfica muestra solo la última convocatoria porque cada año usa su propia numeración de causas y no son mezclables entre sí. Pasa el cursor por cada barra para ver el motivo oficial completo.</p>
`);
}


// ─────────────────────────────────────────────────────────────
// UTILIDADES
// ─────────────────────────────────────────────────────────────

/**
 * configurarDescarga(instanciaChart, btnId, nombreArchivo)
 * Muestra el botón de descarga y lo conecta al PNG del gráfico.
 * Idéntica a la de home.js — cada JS es independiente.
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
    cargarEstadisticasEpas();
});


/**
 * mostrarTasaConcesion()
 * Porcentaje de solicitudes concedidas en el último año con datos, con la
 * variación respecto al primero.
 *
 * La variación se expresa en PUNTOS PORCENTUALES, no en porcentaje: pasar del
 * 92 % al 53 % es una caída de 39 puntos, no del 42 %. Decir un porcentaje de
 * un porcentaje es un error frecuente y aquí confundiría de verdad, porque el
 * dato que se compara ya es un porcentaje.
 *
 * @param {Array} porAnio - Entradas con { anio, solicitudes, concedidas }.
 */
function mostrarTasaConcesion(porAnio) {
    if (!kpiTasaConcesion) return;

    const conDatos = (porAnio || []).filter(a => a.solicitudes > 0);
    if (!conDatos.length) {
        kpiTasaConcesion.textContent = '—';
        return;
    }

    const ultimo  = conDatos[conDatos.length - 1];
    const primero = conDatos[0];
    const tasa    = (ultimo.concedidas / ultimo.solicitudes) * 100;

    kpiTasaConcesion.textContent = `${tasa.toFixed(0)} %`;
    if (kpiTasaAnio) kpiTasaAnio.textContent = `En ${ultimo.anio}`;

    if (!tendenciaConcesion || conDatos.length < 2) return;

    const tasaPrimera = (primero.concedidas / primero.solicitudes) * 100;
    const puntos      = tasa - tasaPrimera;
    const sube        = puntos >= 0;

    tendenciaConcesion.className =
        `tendencia-badge ${sube ? 'tendencia-badge--sube' : 'tendencia-badge--baja'}`;
    tendenciaConcesion.textContent =
        `${sube ? '↑' : '↓'} ${Math.abs(puntos).toFixed(0)} puntos desde ${primero.anio}`;
    tendenciaConcesion.style.display = 'inline-flex';
}
