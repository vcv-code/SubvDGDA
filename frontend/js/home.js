/**
 * home.js — Lógica de la página de inicio (index.html)
 * ──────────────────────────────────────────────────────
 * Gestiona las métricas y los gráficos generales de index.html.
 * Una única petición a GET /estadisticas/ alimenta todos los bloques.
 *
 * PETICIONES A LA API:
 *   · GET /estadisticas/   → Métricas generales + datos por año
 *
 * BLOQUES QUE SE ACTUALIZAN:
 *   1. Tarjetas de métricas (Sección 2) — Registros, Importe, Entidades
 *   2. Gráfico de línea    → Evolución del importe total por año
 *   3. Gráfico de donut    → Distribución por estado
 *   4. Gráfico de barras   → EPA vs EELL por año
 *   5. KPI tasa de éxito   → % concedido global
 *
 * CONCEPTOS CLAVE USADOS:
 *   · fetch()           → Petición HTTP asíncrona al servidor
 *   · async / await     → Forma moderna de manejar código asíncrono
 *   · try / catch       → Manejo de errores de red o del servidor
 *   · Chart.js v4       → Librería de gráficos (cargada en el HTML)
 *   · Intl.NumberFormat → Formatea números según el idioma (1234 → 1.234)
 */


// ─────────────────────────────────────────────────────────────
// CONFIGURACIÓN
// ─────────────────────────────────────────────────────────────

const API_URL = '';

/**
 * aniosDe(porAnio)
 * Los años presentes en los datos, ordenados de menor a mayor.
 *
 * Aquí había una constante escrita a mano, `[2021 … 2025]`. El problema no era
 * que estuviera desfasada, sino que fallaba EN SILENCIO: al cargar EELL 2026
 * los KPIs y la tasa de éxito pasaron a incluirlo, pero las dos gráficas que
 * usaban esta lista siguieron dibujando hasta 2025 sin dar ningún aviso. Una
 * gráfica a la que le falta el último año no parece rota, parece una gráfica.
 */
function aniosDe(porAnio) {
    return [...new Set((porAnio || []).map(d => d.anio))].sort((a, b) => a - b);
}

/**
 * Paleta de colores para los gráficos.
 *
 * Chart.js no entiende var(--loquesea), así que hay que darle un hex ya
 * resuelto. Los cuatro colores de estado se leen de las variables CSS, igual
 * que en las páginas de estadísticas: así el donut, la leyenda de debajo y los
 * badges de las fichas no pueden separarse. (Pasó: el ámbar de la portada se
 * quedó en #D97706 cuando la variable ya era #B45309.) El hex que va detrás es
 * solo un respaldo por si la hoja de estilos no ha cargado.
 */
const _raiz = getComputedStyle(document.documentElement);
function colorEstado(nombre, respaldo) {
    return _raiz.getPropertyValue(`--estado-${nombre}`).trim() || respaldo;
}

const COLORES = {
    verdeOscuro:    '#1A3429',
    verdeMedio:     '#2DC26C',
    verdeClaro:     '#A5D6A7',
    verdeFondo:     'rgba(26, 52, 41, 0.10)',
    azul:           '#1565C0',
    concedida:      colorEstado('concedida',       '#2E7D32'),
    noBeneficiaria: colorEstado('no-beneficiaria', '#B45309'),
    excluida:       colorEstado('excluida',        '#C62828'),
    desistida:      colorEstado('desistida',       '#6B7280'),
    grisTexto:      '#616161',
    grisMedio:      '#E0E0E0',
};

const OPCIONES_BASE = {
    responsive:          true,
    maintainAspectRatio: false,
    devicePixelRatio:    window.devicePixelRatio || 2,
    plugins: { legend: { display: false } },
};


// ─────────────────────────────────────────────────────────────
// UTILIDADES DE FORMATO
// ─────────────────────────────────────────────────────────────

/**
 * formatearNumero(numero)
 * Convierte un número a formato español con puntos de millar.
 * Ejemplo: 6398 → "6.398"
 *
 * Usamos Intl.NumberFormat en lugar de regex porque es la forma
 * estándar de JS para internacionalización (i18n).
 */
function formatearNumero(numero) {
    return new Intl.NumberFormat('es-ES', {
        maximumFractionDigits: 0
    }).format(numero);
}

/**
 * formatearImporte(numero)
 * Convierte un importe grande a formato legible con sufijo M€.
 * Ejemplo: 14800000 → "14,8 M€"
 *
 * ¿Por qué dividir entre 1.000.000?
 * Los importes en la BBDD están en euros. Para mostrarlos en la
 * sección de transparencia usamos millones para que sean más
 * comprensibles a primera vista.
 */
function formatearImporte(numero) {
    const millones = numero / 1_000_000;
    return new Intl.NumberFormat('es-ES', {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1
    }).format(millones) + ' M€';
}


/**
 * Población de España a 1 de enero de 2026: 49.596.499 habitantes.
 * Fuente: INE, Estadística Continua de Población (serie revisada en la nota
 * del tercer trimestre de 2026, publicada el 12-11-2026).
 *
 * MANTENIMIENTO: es un dato externo y por eso está escrito a mano, como las
 * cifras de sector de metodo-cer.html. No hace falta corregirlo cada año: la
 * población crece en torno al 0,5 % anual y la referencia que calcula —unos
 * 34 céntimos por habitante— no se mueve mientras España siga entre 49 y 50
 * millones. Revisarlo solo si cambia de orden de magnitud.
 */
const POBLACION_ESPANA = 49_596_499;

/**
 * Gasto consolidado de los Presupuestos Generales del Estado: 583.543 millones
 * de euros. Son los de 2023, los últimos aprobados, y siguen prorrogados en
 * 2024, 2025 y 2026, así que son también los vigentes.
 * Fuente: Ministerio de Hacienda, presentación del proyecto de PGE 2023.
 *
 * MANTENIMIENTO: el porcentaje que sale de aquí se redondea a UNA cifra
 * significativa a propósito. No es pudor: con 500.000 millones daría 0,0006 %
 * y con 700.000 daría 0,0004 %, o sea que el cuarto decimal depende de qué
 * agregado presupuestario se elija, y hay varios. Una cifra significativa es
 * lo que el dato aguanta. No añadir decimales.
 */
const GASTO_ESTADO_ANUAL = 583_543_000_000;

/* Aquí vivió `MUNICIPIOS_ESPANA`, para poner debajo de la tarjeta de entidades
   únicas un «España tiene más de 8.000 municipios». Se retiró, y conviene saber
   por qué antes de que la idea vuelva, porque es buena idea y vuelve.

   NO HAY UN DENOMINADOR, HAY VARIOS.

   · Para las ~2.000 entidades locales: si se divide entre los 8.132 municipios
     sale una de cada cuatro, pero ahí dentro hay mancomunidades,
     diputaciones, comarcas, cabildos y entidades locales menores, que no son
     municipios. Si el denominador se toma en serio —municipios más las ~1.000
     mancomunidades, 41 diputaciones, 11 cabildos, ~81 comarcas y ~3.670
     EATIM— pasa de 12.900 y sale una de cada seis. Las dos cuentas son
     defendibles y dan cosas distintas, y la línea no decía cuál era.

   · Para las ~1.300 protectoras es peor: no hay censo oficial. Las
     estimaciones publicadas van de 1.350 a 2.000, un margen del 48 %, y
     nuestra propia cifra cae dentro de ese margen. Cualquier porcentaje que
     saliera de ahí sería ruido con aspecto de dato.

   La tarjeta se queda con las dos cifras exactas, que suman el número grande
   de arriba, y sin proporción. */

/* Aquí vivió `NUMERO_EN_LETRA`, para escribir «en los seis años» en vez de
   «en los 6 años». Sobra desde que la referencia es anual y no nombra el
   periodo. Se retira en vez de dejarlo por si acaso: una constante que no usa
   nadie se acaba usando mal. */

/**
 * referenciaDeEscala(porAnio)
 * Pone el importe total en escala, de las dos únicas formas que significan
 * algo: entre la gente que lo paga y dentro de lo que gasta el Estado.
 *
 * Por qué existe
 * --------------
 * «16,8 M€» sin nada al lado se lee como un dineral, y esa lectura no es la
 * que permiten los datos: son seis años, dos líneas de ayuda y toda España.
 * La tarjeta no opina, solo da la referencia que falta para leer el número.
 *
 * Por qué descarta los años incompletos
 * -------------------------------------
 * Decir «al año» obliga a dividir, y dividir mal aquí tiene una dirección
 * concreta: 2026 todavía solo trae entidades locales, así que repartir seis
 * años de dinero entre seis años cuando uno va a medias rebaja la cifra
 * (5,6 céntimos en vez de 6,0). Rebajarla es justo lo que le conviene a la
 * frase, y por eso no se hace: se usan solo los años cerrados, con el mismo
 * `aniosIncompletos` que ya evita que la gráfica de importes dibuje una caída
 * que no ha ocurrido. Hoy las dos cuentas redondean igual; el día que no lo
 * hagan, esta es la buena.
 *
 * Por eso el importe se suma de `porAnio` y no se recibe ya sumado: hay que
 * poder dejar fuera el año que no está cerrado.
 *
 * El porcentaje sale igual se mire por año o sobre todo el periodo: los años
 * están arriba y abajo de la división y se cancelan.
 *
 * @param   {Array}  porAnio - datos.por_anio (año, tipo, importe_total).
 * @returns {string} Frase lista para pintar, o '' si no hay con qué calcularla.
 */
function referenciaDeEscala(porAnio) {
    const incompletos = aniosIncompletos(porAnio);
    const completos   = aniosDe(porAnio).filter(a => !incompletos.has(a));
    if (!completos.length) return '';

    const importe = (porAnio || [])
        .filter(d => completos.includes(d.anio))
        .reduce((total, d) => total + (d.importe_total || 0), 0);
    if (!importe) return '';

    const eurosAnio = importe / completos.length / POBLACION_ESPANA;

    // Por debajo de un euro se dice en céntimos: «0,06 €» es una cantidad que
    // hay que traducir mentalmente, «6 céntimos» no.
    const cantidad = eurosAnio < 1
        ? `${Math.round(eurosAnio * 100)} céntimos`
        : `${new Intl.NumberFormat('es-ES', {
              minimumFractionDigits: 2, maximumFractionDigits: 2,
          }).format(eurosAnio)} €`;

    // Una sola cifra significativa: ver el comentario de GASTO_ESTADO_ANUAL.
    const pct = new Intl.NumberFormat('es-ES', { maximumSignificantDigits: 1 })
        .format(importe / (completos.length * GASTO_ESTADO_ANUAL) * 100);

    return `Unos ${cantidad} por habitante al año, `
         + `el ${pct} % del gasto del Estado`;
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN PRINCIPAL: cargarDatos
// Hace una única petición a /estadisticas/ y con esa respuesta
// actualiza TODOS los bloques de la página.
// ─────────────────────────────────────────────────────────────

/**
 * cargarDatos()
 * Función asíncrona principal que se llama cuando el DOM está listo.
 *
 * ¿Por qué una sola petición para todo?
 * El endpoint /estadisticas/ ya devuelve todos los datos que
 * necesitamos: totales globales (total_registros, importe_global,
 * total_concedidas) y el desglose por año y tipo (por_anio).
 * Hacer una sola petición es más eficiente que hacer tres.
 */
async function cargarDatos() {
    document.getElementById('spinner').style.display = 'block';
    try {
        // ── Paso 1: Petición al servidor ──────────────────────────────
        const respuesta = await fetch(`${API_URL}/estadisticas/`);

        // Si el servidor responde con un error (4xx o 5xx), lo lanzamos
        // manualmente para que lo capture el catch.
        if (!respuesta.ok) {
            let cuerpo = {};
            try { cuerpo = await respuesta.json(); } catch (_) {}
            const errorBox        = document.getElementById('error-box');
            const errorMensaje    = document.getElementById('error-mensaje');
            const errorSugerencia = document.getElementById('error-sugerencia');
            if (errorBox) {
                errorMensaje.textContent    = cuerpo.mensaje    || `Error ${respuesta.status}`;
                errorSugerencia.textContent = cuerpo.sugerencia || '';
                errorBox.style.display      = 'block';
            }
            throw new Error(`El servidor devolvió el código: ${respuesta.status}`);
        }

        // ── Paso 2: Parsear el JSON ────────────────────────────────────
        /**
         * El endpoint devuelve un objeto con esta forma:
         * {
         *   total_registros:  number,
         *   total_concedidas: number,
         *   importe_global:   number,
         *   por_anio: [
         *     { anio, tipo, total, concedidas, no_beneficiarias,
         *       excluidas, desistidas, importe_total },
         *     ...
         *   ]
         * }
         */
        const datos = await respuesta.json();

        // ── Paso 3: Actualizar métricas y gráficos ────────────────────
        mostrarMetricas(datos);
        crearGraficoLinea(datos.por_anio);
        crearGraficoDonut(datos);
        crearGraficoBarras(datos.por_anio);
        mostrarTasaExito(datos);
        poblarUmbrales(datos.umbrales);
        crearGraficoUmbral(datos.umbrales);

    } catch (error) {
        // Si hay cualquier fallo (sin conexión, backend caído, JSON inválido...)
        // mostramos mensajes de error en cada bloque afectado.
        console.error('Error al cargar datos de la API:', error);
        mostrarErrores();
    } finally {
        document.getElementById('spinner').style.display = 'none';
    }
}


// ─────────────────────────────────────────────────────────────
// BLOQUE 1: MÉTRICAS (Sección 2 de index.html)
// ─────────────────────────────────────────────────────────────

/**
 * mostrarMetricas(datos)
 * Rellena las tres tarjetas verdes con los totales globales.
 *
 * Tarjeta 1 → Solicitudes presentadas (datos.total_registros)
 * Tarjeta 2 → Importe concedido      (datos.importe_global)
 * Tarjeta 3 → Entidades únicas       (datos.entidades_unicas — pendiente backend)
 *
 * @param {Object} datos - Objeto completo de /estadisticas/
 */
function mostrarMetricas(datos) {
    // Ocultamos el spinner de carga
    document.getElementById('metricas-carga').style.display = 'none';

    // Tarjeta 1: solicitudes presentadas (una fila por solicitud)
    document.getElementById('total-solicitudes').textContent =
        formatearNumero(datos.total_registros);

    // Desglose por línea de ayuda. Aquí SÍ vale sumar `por_anio`, al revés que
    // en la tarjeta de entidades: se cuentan solicitudes, no entidades, y que
    // una entidad repita año no estorba — son solicitudes distintas.
    const porAnioSol = datos.por_anio || [];
    const sumaTipo = tipo => porAnioSol
        .filter(d => d.tipo === tipo)
        .reduce((total, d) => total + (d.total || 0), 0);
    const solEpa  = sumaTipo('epa');
    const solEell = sumaTipo('eell');

    const desgloseSol = document.getElementById('solicitudes-desglose');
    if (desgloseSol && solEpa && solEell) {
        desgloseSol.textContent = `${formatearNumero(solEpa)} de protectoras y `
                                + `${formatearNumero(solEell)} de entidades locales`;
    }

    // Cuántas de esas solicitudes acabaron en dinero. Es el dato que da sentido
    // al número grande: siete mil y pico solicitudes no dicen nada hasta que se
    // sabe cuántas llegan a algo.
    //
    // EL PERIODO NO ES ADORNO. Sin «desde 2021», quien divida 3107 entre 8297
    // se lleva un 37 % y lo lee como la tasa de hoy. No lo es: en los primeros
    // años las protectoras cobraban casi todas porque no había corte por
    // presupuesto —empieza en 2024—, y eso tira la media hacia arriba. Las
    // tasas de hoy, 59 % y 3,2 %, están en la tarjeta de los roscos, que dice
    // «en la última convocatoria resuelta».
    //
    // El año sale de los datos: el día que entre una convocatoria anterior,
    // la frase se corrige sola.
    const refSol = document.getElementById('solicitudes-referencia');
    const aniosSol = aniosDe(porAnioSol);
    if (refSol && datos.total_concedidas && aniosSol.length) {
        refSol.textContent = `${formatearNumero(datos.total_concedidas)} `
                           + `acabaron en concesión desde ${aniosSol[0]}`;
        refSol.hidden = false;
    }

    // Tarjeta 2: Importe total concedido, con su referencia de escala debajo.
    document.getElementById('importe-total').textContent =
        formatearImporte(datos.importe_global);

    const refImporte = document.getElementById('importe-por-habitante');
    if (refImporte) {
        const texto = referenciaDeEscala(datos.por_anio);
        refImporte.textContent = texto;
        // `hidden` y no un style en línea: los estilos viven en styles.css.
        refImporte.hidden = !texto;
    }

    // Tarjeta 3: Entidades únicas
    // El campo 'entidades_unicas' está disponible en GET /estadisticas/
    // (campo añadido en el schema EstadisticasOut del backend).
    document.getElementById('total-entidades').textContent =
        datos.entidades_unicas !== undefined
            ? formatearNumero(datos.entidades_unicas)
            : '—';

    // Desglose por tipo de entidad, debajo del número.
    //
    // No se puede sacar de `por_anio`: ahí una entidad que haya pedido tres
    // años seguidos aparece tres veces, y lo que cuenta la tarjeta es cuántas
    // distintas han pasado por aquí. Lo manda el backend ya resuelto.
    //
    // Si faltan los dos campos se deja el texto de respaldo del HTML, que no
    // lleva cifras: una tarjeta que se queda sin dato no debe inventarse uno.
    const desglose = document.getElementById('entidades-desglose');
    const nEpa  = datos.entidades_unicas_epa;
    const nEell = datos.entidades_unicas_eell;
    if (desglose && nEpa && nEell) {
        desglose.textContent = `${formatearNumero(nEpa)} protectoras y `
                             + `${formatearNumero(nEell)} entidades locales`;
    }

    // Cuántas han llegado a cobrar. Es el dato que faltaba para leer el
    // número grande: «entidades solicitantes» se entiende sin esfuerzo como
    // «entidades que reciben», y son menos de la mitad.
    //
    // No se calcula aquí una proporción a propósito: 1.333 sobre 3.502 es el
    // 38,1 %, que no es «una de cada tres» ni «dos de cada cinco». Puestas las
    // dos cifras, el lector compara sin que la página redondee por él.
    const refEntidades = document.getElementById('entidades-referencia');
    const nConAyuda = datos.entidades_con_ayuda;
    if (refEntidades && nConAyuda) {
        refEntidades.textContent =
            `${formatearNumero(nConAyuda)} han recibido ayuda alguna vez`;
        refEntidades.hidden = false;
    }


    // Mostramos las tarjetas (estaban en display:none)
    document.getElementById('card-total').style.display     = '';
    document.getElementById('card-importe').style.display   = '';
    document.getElementById('card-entidades').style.display = '';

}


/* AQUÍ VIVIERON LOS BADGES DE TENDENCIA DE LA PORTADA

   Dos pastillas bajo los KPIs con la variación respecto al año anterior:
   «↓ 13,2 % vs 2025 (solo EELL)» en registros y otra igual en el importe. Se
   retiraron las dos, y conviene saber por qué antes de volver a ponerlas.

   El problema no era el cálculo —llegó a estar bien afinado: comparaba solo
   los tipos de convocatoria presentes en ambos años, avisaba con una coletilla
   cuando la comparación era parcial y trataba aparte el 0 % para que no saliera
   en verde con flecha de subida—. El problema es que la cifra no significa lo
   que el lector entiende:

   · El importe de un año lo marca el crédito de la convocatoria, no la
     demanda. Que baje no dice nada sobre las ayudas.
   · Los registros de un año dependen de cuándo se resuelve cada línea. Y
     mientras falte por resolver una de las dos, la comparación es entre una
     línea y dos —de ahí la coletilla «(solo EELL)», que era la propia pastilla
     admitiendo que no comparaba lo mismo—.

   Encima era el único elemento rojo de la portada, de modo que lo primero que
   transmitía la página era una alarma por algo que no es un hallazgo.

   Lo que sí tiene sentido está debajo, en «Convocatorias y resoluciones» y en
   las gráficas por año, donde cada año se ve con lo que tiene.

   La maquinaria no se ha perdido: `estadisticas-epas.js` conserva la suya para
   la tasa de concesión, que sí es comparable de un año a otro. Aquí se borra en
   vez de dejarla apagada porque una función que no usa nadie se acaba usando
   mal. */



// ─────────────────────────────────────────────────────────────
// MANEJO DE ERRORES
// ─────────────────────────────────────────────────────────────

/**
 * mostrarErrores()
 * Reemplaza los spinners de carga por mensajes de error en cada
 * bloque de la página. Se llama desde el catch de cargarDatos().
 */
function mostrarErrores() {
    const mensajeError = `
        <div class="estado-error">
            No se pudieron cargar los datos.<br>
            Comprueba que el backend está activo (Docker o uvicorn)
        </div>
    `;

    // Sección de métricas
    const cargaMetricas = document.getElementById('metricas-carga');
    if (cargaMetricas) cargaMetricas.innerHTML = mensajeError;
}


// ─────────────────────────────────────────────────────────────
// UTILIDAD: descarga de gráfico como PNG
// ─────────────────────────────────────────────────────────────

/**
 * configurarDescarga(instanciaChart, btnId, nombreArchivo)
 * Muestra el botón de descarga de una tarjeta de gráfico y le
 * añade el listener que fotografía la TARJETA entera con html2canvas
 * (ver captura-png.js) y la descarga.
 *
 * @param {Chart}  instanciaChart  - Instancia de Chart.js ya creada.
 * @param {string} btnId           - ID del <button> en el HTML.
 * @param {string} nombreArchivo   - Nombre del archivo descargado (.png).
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


// ─────────────────────────────────────────────────────────────
// UTILIDADES DE FORMATO (gráficos)
// ─────────────────────────────────────────────────────────────

function formatearMiles(n) {
    return new Intl.NumberFormat('es-ES', { maximumFractionDigits: 0 }).format(n);
}

function formatearMillones(n) {
    const m = n / 1_000_000;
    return new Intl.NumberFormat('es-ES', {
        minimumFractionDigits: 1, maximumFractionDigits: 1,
    }).format(m) + ' M€';
}

/* Aquí vivía `formatearEjeY`, que abreviaba los ejes a «2 K» y «4,0 M».
   Se retiró al cambiar las dos gráficas de métrica: ninguna lo usaba ya.
   Conviene recordar POR QUÉ, porque la tentación de reescribirlo volverá —
   abreviaba con `toFixed(0)` y el eje acababa marcando «2 K» en 1.500 y otra
   vez en 2.000. Una escala con dos marcas iguales no se puede leer. Los ejes
   de recuentos usan ahora `formatearNumero`, que no redondea. */


/**
 * aniosIncompletos(porAnio)
 * Años a los que les falta alguna convocatoria que el año anterior sí tenía.
 *
 * EPA y EELL no se resuelven a la vez, así que el último año suele traer solo
 * una de las dos. Cualquier gráfica que las sume dibuja entonces una caída que
 * no ha ocurrido: al cargar EELL 2026, la evolución del importe se desplomaba
 * de 4,0 a 1,95 M€ porque la convocatoria de protectoras seguía sin resolver.
 * Se detecta comparando con el año anterior en vez de con una lista fija, para
 * que siga funcionando cuando aparezca una línea nueva.
 */
function aniosIncompletos(porAnio) {
    const anios = aniosDe(porAnio);
    const tiposDe = a => new Set((porAnio || []).filter(d => d.anio === a).map(d => d.tipo));
    const incompletos = new Set();
    anios.forEach((anio, i) => {
        if (i === 0) return;
        const actual = tiposDe(anio);
        // Solo cuenta como incompleto si FALTA algo que antes estaba; que
        // aparezca una línea nueva (EELL en 2023) no es un hueco.
        if ([...tiposDe(anios[i - 1])].some(tipo => !actual.has(tipo))) incompletos.add(anio);
    });
    return incompletos;
}

const ETIQUETA_TIPO = { epa: 'protectoras', eell: 'entidades locales' };

/**
 * avisoIncompletos(porAnio)
 * Frase para debajo de la gráfica. Marcar el año con un trazo distinto no
 * basta: hay que decir qué falta, o el lector supone lo que quiera.
 */
function avisoIncompletos(porAnio) {
    const anios = aniosDe(porAnio);
    const tiposDe = a => new Set((porAnio || []).filter(d => d.anio === a).map(d => d.tipo));
    const nombre = t => ETIQUETA_TIPO[t] || t.toUpperCase();
    return [...aniosIncompletos(porAnio)].map(anio => {
        const actual = tiposDe(anio);
        const faltan = [...tiposDe(anios[anios.indexOf(anio) - 1])].filter(x => !actual.has(x));
        return `${anio} solo incluye ${[...actual].map(nombre).join(' y ')}: `
             + `la convocatoria de ${faltan.map(nombre).join(' y ')} todavía no está resuelta.`;
    }).join(' ');
}

/** Escribe el aviso bajo una gráfica, o lo oculta si no hay nada que avisar. */
function pintarAvisoIncompletos(id, porAnio) {
    const el = document.getElementById(id);
    if (!el) return;
    const texto = avisoIncompletos(porAnio);
    el.textContent = texto;
    // Se usa el atributo `hidden` y no un style en línea: la regla del
    // proyecto es que los estilos vivan en styles.css.
    el.hidden = !texto;
}


// ─────────────────────────────────────────────────────────────
// GRÁFICO 1: BARRAS — Lo que se pide y lo que se concede
// Datos: GET /estadisticas/ → por_anio[].total y .importe_total
//
// Antes esto era la evolución del importe a secas. Se cambió porque el importe
// apenas se mueve —unos 2 millones por línea y año— y una curva plana no dice
// nada por sí sola. Enfrentada al número de solicitudes sí lo dice: el dinero
// sigue igual mientras la demanda sube, y de ahí salen las tasas de concesión
// que se desploman en la gráfica de al lado.
// ─────────────────────────────────────────────────────────────

function crearGraficoLinea(porAnio) {
    const ANIOS = aniosDe(porAnio);
    const incompletos = aniosIncompletos(porAnio);
    const sumaDe = (anio, campo) =>
        porAnio.filter(d => d.anio === anio).reduce((s, d) => s + (d[campo] || 0), 0);

    const presentadas = ANIOS.map(a => sumaDe(a, 'total'));
    const concedidas  = ANIOS.map(a => sumaDe(a, 'concedidas'));
    const parcial     = i => incompletos.has(ANIOS[i]);

    // Las dos series van en la MISMA escala a propósito. Una versión anterior
    // enfrentaba solicitudes contra euros en dos ejes distintos: las alturas no
    // eran comparables, las dos curvas subían a la vez y parecían ir de la
    // mano, que es lo contrario de lo que pasa. Con presentadas y concedidas en
    // el mismo eje, lo que se ve es el hueco entre ambas, y ese hueco es el
    // dato. El dinero, que apenas se mueve, se cuenta en los KPI y en el texto.
    const instancia = new Chart(document.getElementById('home-grafico-linea'), {
        type: 'bar',
        data: {
            labels: ANIOS,
            datasets: [
                {
                    label: 'Solicitudes presentadas',
                    data:  presentadas,
                    backgroundColor: ANIOS.map((a, i) => parcial(i) ? 'rgba(45, 194, 108, 0.35)' : COLORES.verdeMedio),
                    borderRadius: 4, borderSkipped: false,
                },
                {
                    label: 'Concedidas',
                    data:  concedidas,
                    backgroundColor: ANIOS.map((a, i) => parcial(i) ? 'rgba(26, 52, 41, 0.35)' : COLORES.verdeOscuro),
                    borderRadius: 4, borderSkipped: false,
                },
            ],
        },
        options: {
            ...OPCIONES_BASE,
            plugins: {
                legend: {
                    display: true, position: 'top',
                    labels: {
                        font: { family: 'Inter', size: 11 },
                        color: COLORES.grisTexto,
                        boxWidth: 12, boxHeight: 12,
                        borderRadius: 3, useBorderRadius: true, padding: 16,
                    },
                },
                tooltip: {
                    callbacks: {
                        label: (ctx) => ` ${ctx.dataset.label}: ${formatearNumero(ctx.raw)}`,
                        afterBody: (items) => {
                            const i = items[0].dataIndex;
                            const lineas = [];
                            if (presentadas[i]) {
                                lineas.push('', ` Importe concedido: ${formatearMillones(sumaDe(ANIOS[i], 'importe_total'))}`);
                            }
                            if (parcial(i)) lineas.push(' Año incompleto: falta una convocatoria por resolver.');
                            return lineas;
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
                    ticks: {
                        font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto,
                        precision: 0,
                        callback: (v) => formatearNumero(v),
                    },
                },
            },
        },
    });
    pintarAvisoIncompletos('nota-grafico-linea', porAnio);
    configurarDescarga(instancia, 'btn-dl-linea', 'solicitudes-presentadas-y-concedidas.png');
    configurarModal(instancia, 'Lo que se pide y lo que se concede', `
<p>La barra clara son las solicitudes que se presentan cada año y la oscura, las que acaban recibiendo ayuda. Lo que cuenta la gráfica es el hueco entre las dos: en 2021 se presentaron 328 y se concedieron 301; en 2025 se presentaron 2.155 y se concedieron 486. En 2026 el hueco se estrecha un poco por primera vez —1.901 solicitudes y 484 concesiones—, pero no porque haya más dinero: hay menos solicitantes. Las concesiones siguen siendo las mismas 484.</p>
<p>El dinero explica el hueco, precisamente porque no se mueve: unos 2 millones para protectoras y otros 1,95 para administraciones, año tras año. Con el presupuesto clavado y el número de solicitantes subiendo, la proporción que recibe ayuda solo puede bajar.</p>
<p>4 millones para protección animal en toda España pueden parecer mucho… hasta que los comparas.</p>
<p>El gasto público estatal supera actualmente los 200.000 millones de euros anuales. Eso significa que esta partida representa aprox. un 0,0019&nbsp;% del gasto: unos 0,08&nbsp;€ por habitante al año.</p>
<p>Solo la Comunidad de Madrid ha destinado 7,2 millones de dinero público a tauromaquia en 2026. En 2025 aprobó además 1,7 millones para la «Fiesta del Toro». Un tribunal anuló posteriormente un convenio previo de 1,4 millones al considerarlo una subvención concedida «a dedo».</p>
<p>4 millones es:</p>
<ul>
<li>menos que el caché anual de algunos futbolistas de primera,</li>
<li>menos que muchas campañas institucionales de publicidad,</li>
<li>menos que el coste de algunas rotondas o reformas urbanas concretas,</li>
<li>menos que el presupuesto anual de fiestas de bastantes ciudades medianas,</li>
<li>menos que algunos rescates a empresas privadas o sobrecostes públicos aislados.</li>
</ul>
<p>Mientras tanto, protectoras saturadas, colonias felinas sin recursos y miles de animales abandonados dependen de donaciones y de voluntariado agotado física, psicológica y económicamente.</p>
<p>Es positivo que exista financiación estatal. Pero sigue siendo insuficiente para un problema estructural que afecta al bienestar animal, la salud pública y la convivencia.</p>
<p>Invertir en protección animal no es gasto simbólico: es prevención social, sanitaria y administrativa.</p>
<p class="modal-grafica__fuentes"><strong>Fuentes:</strong> <a href="https://www.lamoncloa.gob.es/consejodeministros/resumenes/paginas/2025/181125-rueda-de-prensa-ministros.aspx" target="_blank" rel="noopener noreferrer">Consejo de Ministros (nov. 2025)</a> · <a href="https://www.animanaturalis.org/n/47065/andalucia-aumenta-al-80-las-subvenciones-publicas-a-municipios-taurinos-y-el-dinero-publico-a-la-tauromaquia-bate-records-en-toda-espana" target="_blank" rel="noopener noreferrer">Animanaturalis: subvenciones a tauromaquia</a> · <a href="https://www.comunidad.madrid/noticias/2025/03/26/comunidad-madrid-aprueba-17-millones-euros-fiesta-toro-2025" target="_blank" rel="noopener noreferrer">Comunidad de Madrid: 1,7&nbsp;M€ Fiesta del Toro (2025)</a></p>
`);
}


// ─────────────────────────────────────────────────────────────
// GRÁFICO 2: DONUT — Distribución por estado
// Datos: GET /estadisticas/ → totales de por_anio sumados
// ─────────────────────────────────────────────────────────────

function crearGraficoDonut(datos) {
    const porAnio = datos.por_anio || [];

    // Un rosco por línea. Juntas, las protectoras —más registros y casi todas
    // concedidas— pintaban de verde el conjunto y escondían que en los
    // ayuntamientos el trozo dominante es el naranja de quien cumple y se queda
    // sin presupuesto. Son dos repartos casi opuestos: el promedio no es
    // ninguno de los dos.
    // La ÚLTIMA convocatoria resuelta de cada línea, no la suma de todos los
    // años. Acumulando, el rosco de protectoras salía verde al 71 %, porque
    // hasta 2023 esa convocatoria no tenía corte por presupuesto: cobraban
    // todas las que cumplían. Los tres primeros años compensaban a los dos
    // últimos y escondían el cambio de régimen. En 2026 el trozo verde es del
    // 59 % y una cuarta parte del rosco son entidades que se quedaron sin
    // dinero.
    const ultimaDe = (tipo) => porAnio
        .filter(d => d.tipo === tipo && d.total)
        .reduce((mejor, d) => (!mejor || d.anio > mejor.anio) ? d : mejor, null);

    const pintar = (canvasId, tipo, anioId) => {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        const fila = ultimaDe(tipo);
        if (!fila) return null;

        // Frase entera y no el año pelado: ahora el rótulo va solo encima del
        // rosco, sin el título «Protectoras (EPA)» al lado que le daba contexto.
        const etAnio = document.getElementById(anioId);
        if (etAnio) etAnio.textContent = `Convocatoria de ${fila.anio}`;

        const datosRosco = [fila.concedidas, fila.no_beneficiarias,
                            fila.excluidas, fila.desistidas];
        if (!datosRosco.some(v => v > 0)) return null;

        return new Chart(canvas, {
            type: 'doughnut',
            data: {
                labels: ['Concedida', 'No beneficiaria', 'Excluida', 'Desistida'],
                datasets: [{
                    data: datosRosco,
                    backgroundColor: [
                        COLORES.concedida,
                        COLORES.noBeneficiaria,
                        COLORES.excluida,
                        COLORES.desistida,
                    ],
                    borderWidth: 2,
                    borderColor: '#ffffff',
                    hoverOffset: 8,
                }],
            },
            options: {
                ...OPCIONES_BASE,
                cutout: '62%',
                plugins: {
                    ...OPCIONES_BASE.plugins,
                    tooltip: {
                        callbacks: {
                            label: (ctx) => {
                                const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                                const bruto = (ctx.raw / total) * 100;
                                // Un decimal por debajo del 10 %: redondear el
                                // 4,6 % de concesión de las EELL a «5 %» se come
                                // justo lo que hay que ver.
                                const pct = bruto < 10 ? bruto.toFixed(1).replace('.', ',') : Math.round(bruto);
                                return ` ${ctx.label}: ${formatearMiles(ctx.raw)} (${pct} %)`;
                            },
                        },
                    },
                },
            },
        });
    };

    // Las dos líneas comparten tarjeta otra vez, así que las conclusiones
    // vuelven a ser una sola: con los dos roscos a la vista, el texto puede
    // compararlos, que es justo lo que explica cada uno. Las descargas SÍ son
    // dos, porque son dos gráficos distintos.
    pintar('home-grafico-donut-eell', 'eell', 'donut-eell-anio');
    const instEpa  = pintar('home-grafico-donut', 'epa', 'donut-epa-anio');

    if (!instEpa) return;
    // Un solo botón: lo que se descarga es la tarjeta entera, con los dos
    // roscos, la leyenda y las notas. Dos botones bajarían la misma imagen.
    configurarDescarga(instEpa, 'btn-dl-roscos', 'distribucion-y-tasa-de-concesion.png');

    // El botón de conclusiones lo cuelga `configurarModal` de la tarjeta
    // entera, así que solo puede llamarse UNA vez o salen dos botones iguales.
    configurarModal(instEpa, 'Distribución por estado y tasa de concesión', `
<p>Cada rosco es la <strong>última convocatoria resuelta</strong> de su línea, no la suma de todos los años. Acumulando se mezclan regímenes distintos: en protectoras, hasta 2023 no había corte por presupuesto —cobraban todas las que cumplían— y el corte no empieza hasta 2024, así que las primeras convocatorias compensan a las últimas y esconden el cambio.</p>
<p>Los dos repartos son casi opuestos. En las <strong>protectoras</strong> el trozo verde sigue siendo el mayor, pero no llega a tres quintos, y una cuarta parte del rosco son entidades que cumplían y se quedaron sin dinero. En las <strong>entidades locales</strong> el trozo grande es directamente el naranja: ayuntamientos con puntuación válida que quedan fuera porque el crédito se agota antes de llegar a ellos.</p>
<p>El porcentaje que hay junto a cada rosco es ese mismo trozo verde dicho en números. La distancia entre los dos es la razón de que las líneas no se promedien nunca: un único dato conjunto no le pasa a ninguna de las dos, y la evolución año a año está en la gráfica de arriba.</p>
<p>Esto refleja que la demanda real de recursos para protección animal es estructuralmente muy superior a los fondos disponibles cada año.</p>
<p>La gráfica también muestra otro problema importante: una parte de las solicitudes queda excluida o desistida por cuestiones burocráticas, documentación o plazos. Muchas protectoras y pequeños ayuntamientos funcionan con voluntariado, escasos recursos administrativos y una carga de trabajo enorme, por lo que afrontar procedimientos complejos y cambiantes resulta especialmente difícil.</p>
<p>Aunque desde la administración se ofrecen charlas y apoyo técnico —algo positivo y necesario—, los requisitos y criterios suelen modificarse con frecuencia y no siempre simplifican el proceso.</p>
<p>En la práctica, la protección animal sigue dependiendo en gran medida del esfuerzo económico y humano de asociaciones, ayuntamientos y voluntariado que sostienen servicios de interés público con recursos muy limitados.</p>
`);

}


// ─────────────────────────────────────────────────────────────
// GRÁFICO 3: LÍNEAS — Qué porcentaje consigue ayuda, año a año
// Datos: GET /estadisticas/ → por_anio[].concedidas / .total
//
// Antes aquí se comparaban los importes de EPA y EELL. Eran dos barras casi
// idénticas y casi iguales todos los años, porque las dos partidas rondan los
// 2 millones: la gráfica no distinguía nada. El porcentaje de concesión sí,
// y enseña lo que de verdad separa a las dos líneas — una concede a la mitad
// de quien pide y la otra a una de cada veinte.
//
// Cada línea es de un tipo, así que un año al que le falte una convocatoria no
// distorsiona nada: esa línea simplemente no llega hasta ahí.
// ─────────────────────────────────────────────────────────────

function crearGraficoBarras(porAnio) {
    const ANIOS = aniosDe(porAnio);
    const serie = (tipo) => ANIOS.map(anio => {
        const d = porAnio.find(x => x.anio === anio && x.tipo === tipo);
        // null y no 0: un año sin convocatoria es un hueco, no un 0 %.
        if (!d || !d.total) return null;
        return 100 * d.concedidas / d.total;
    });

    const comun = {
        borderWidth: 2.5, tension: 0.3,
        pointRadius: 4, pointHoverRadius: 7, fill: false, spanGaps: false,
    };

    const instancia = new Chart(document.getElementById('home-grafico-barras'), {
        type: 'line',
        data: {
            labels: ANIOS,
            datasets: [
                {
                    ...comun,
                    label: 'Protectoras (EPA)',
                    data: serie('epa'),
                    borderColor: COLORES.verdeOscuro,
                    pointBackgroundColor: COLORES.verdeOscuro,
                },
                {
                    ...comun,
                    label: 'Entidades locales (EELL)',
                    data: serie('eell'),
                    borderColor: COLORES.verdeMedio,
                    pointBackgroundColor: COLORES.verdeMedio,
                },
            ],
        },
        options: {
            ...OPCIONES_BASE,
            plugins: {
                legend: {
                    display: true, position: 'top',
                    labels: {
                        font: { family: 'Inter', size: 11 },
                        color: COLORES.grisTexto,
                        boxWidth: 12, boxHeight: 12,
                        borderRadius: 3, useBorderRadius: true, padding: 16,
                    },
                },
                tooltip: {
                    callbacks: {
                        label: (ctx) => {
                            const d = porAnio.find(x => x.anio === ANIOS[ctx.dataIndex]
                                                     && x.tipo === (ctx.datasetIndex === 0 ? 'epa' : 'eell'));
                            const pct = ctx.raw < 10 ? ctx.raw.toFixed(1).replace('.', ',') : Math.round(ctx.raw);
                            return d
                                ? ` ${ctx.dataset.label}: ${pct} % (${formatearNumero(d.concedidas)} de ${formatearNumero(d.total)})`
                                : ` ${ctx.dataset.label}: ${pct} %`;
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
                    beginAtZero: true, max: 100,
                    grid:  { color: COLORES.grisMedio },
                    ticks: {
                        font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto,
                        callback: (v) => v + ' %',
                    },
                },
            },
        },
    });
    configurarDescarga(instancia, 'btn-dl-barras', 'porcentaje-concesion.png');
    configurarModal(instancia, 'Qué porcentaje consigue ayuda, año a año', `
<p>Las dos líneas caen a lo largo de la serie, y no por el mismo motivo ni desde el mismo sitio. En las <strong>protectoras</strong> casi todas las solicitudes recibían ayuda al principio; hoy la reciben algo más de la mitad. En las <strong>entidades locales</strong> nunca hubo para todas: se empezó concediendo a una de cada diez y hoy es cerca de una de cada treinta. En 2026 las dos repuntan levemente (del 53&nbsp;% al 59&nbsp;% en protectoras, del 3,0&nbsp;% al 3,2&nbsp;% en entidades locales), y conviene leerlo por lo que es: se presentaron menos, no se repartió más.</p>
<p>Lo que baja no es la calidad de las solicitudes, es la proporción. El presupuesto lleva años congelado en torno a 2 millones por convocatoria mientras el número de solicitantes crece, así que la nota de corte sube y quedarse fuera depende cada vez menos de hacerlo mal y cada vez más de cuántos lo hagan bien.</p>
<p>Las protectoras continúan sosteniendo una parte esencial del sistema mediante rescates, acogidas, atención veterinaria y trabajo voluntario. Al mismo tiempo, muchas administraciones pequeñas y medianas se encuentran sobrepasadas por el volumen de trabajo y las exigencias burocráticas asociadas a la normativa estatal.</p>
<p>No obstante, parte del problema no parece deberse únicamente a falta de medios. En muchos casos también existe escasa implicación institucional y poco interés real en aplicar las obligaciones de bienestar animal vigentes desde hace más de 3 años y medio, lo que provoca grandes diferencias entre territorios: mientras algunos ayuntamientos intentan adaptarse, otros continúan incumpliendo o retrasando medidas básicas sin apenas consecuencias ni mecanismos efectivos de control.</p>
<p>En cualquier caso, el principal problema de estas subvenciones sigue siendo su escasa magnitud. Aunque el presupuesto actual supone un avance, continúa siendo insuficiente para cubrir de forma estructural las necesidades existentes de protección animal en todo el territorio.</p>
`);
}


// ─────────────────────────────────────────────────────────────

function mostrarTasaExito(datos) {
    const porAnio = datos.por_anio || [];

    // Se muestra la ÚLTIMA convocatoria resuelta de cada línea, no el acumulado
    // de todos los años. El acumulado daba un 71 % de concesión en protectoras
    // que ya no describe nada: hasta 2023 esa convocatoria no tenía corte por
    // presupuesto —cobraban todas las que cumplían— y el corte no empieza hasta
    // 2024. Mezclar un régimen sin corte con el actual produce un número que no
    // le pasa a ninguna convocatoria real. En 2026 se concedió el 59 %.
    //
    // La evolución completa está en la gráfica de al lado, que es su sitio.
    const ultimaDe = (tipo) => porAnio
        .filter(d => d.tipo === tipo && d.total)
        .reduce((mejor, d) => (!mejor || d.anio > mejor.anio) ? d : mejor, null);

    // Por debajo del 10 % se da un decimal: redondear el 3,2 % de las entidades
    // locales a «3 %» se come justo la parte que impresiona.
    const fmt = (p) => (p < 10 ? p.toFixed(1).replace('.', ',') : Math.round(p)) + ' %';

    [['epa', 'tasa-epa'], ['eell', 'tasa-eell']].forEach(([tipo, prefijo]) => {
        const elExito   = document.getElementById(`${prefijo}-exito`);
        const elFracaso = document.getElementById(`${prefijo}-fracaso`);
        const elAnio    = document.getElementById(`${prefijo}-anio`);
        if (!elExito) return;

        const fila = ultimaDe(tipo);
        if (!fila) {
            elExito.textContent = '—';
            if (elFracaso) elFracaso.textContent = '—';
            return;
        }
        const pct = 100 * fila.concedidas / fila.total;
        elExito.textContent = fmt(pct);
        if (elFracaso) elFracaso.textContent = fmt(100 - pct);
        if (elAnio) elAnio.textContent = `convocatoria de ${fila.anio}`;

        // Una nota por tarjeta. Antes era una sola con las dos líneas separadas
        // por un punto, porque las cuatro cifras compartían tarjeta.
        const pie = document.getElementById(`${prefijo}-pie`);
        if (pie) {
            pie.textContent =
                `${formatearNumero(fila.concedidas)} concedidas de `
                + `${formatearNumero(fila.total)} solicitudes. «No concedidas» incluye `
                + 'las que se quedaron sin presupuesto, las excluidas y las desistidas.';
        }
    });
}



// ─────────────────────────────────────────────────────────────
// UMBRAL DE PUNTUACIÓN (corte de concesión por año)
// Datos: GET /estadisticas/ → datos.umbrales
// ─────────────────────────────────────────────────────────────

const _ORDEN_LINEA    = ['colonias_felinas', 'animales_abandonados'];
const _ETIQUETA_LINEA = { colonias_felinas: 'Colonias', animales_abandonados: 'Abandonados' };

/** Formatea una puntuación: entero sin decimales, coma decimal, sin ceros sobrantes. */
function formatearUmbral(n) {
    const txt = Number.isInteger(n) ? String(n) : n.toFixed(2).replace(/0+$/, '');
    return txt.replace('.', ',');
}

/** Construye el contenido de una celda (EPA o EELL) para un año. */
function celdaUmbral(item) {
    if (!item) return '—';
    if (!item.hubo_corte) return '<span class="umbral-sin-corte">Sin corte</span>';

    if (item.por_linea && item.por_linea.length) {
        const iguales = item.por_linea.every(v => v.umbral === item.por_linea[0].umbral);
        if (iguales) {
            return `${formatearUmbral(item.por_linea[0].umbral)} <span class="umbral-detalle">(ambas líneas)</span>`;
        }
        return [...item.por_linea]
            .sort((a, b) => _ORDEN_LINEA.indexOf(a.linea) - _ORDEN_LINEA.indexOf(b.linea))
            .map(v => `${_ETIQUETA_LINEA[v.linea]} ${formatearUmbral(v.umbral)}`)
            .join(' · ');
    }
    return formatearUmbral(item.umbral);
}

/** Rellena la tabla de umbrales en horizontal: una fila por tipo de entidad
 *  (EPA / EELL) y una columna por año (más recientes a la izquierda). */
// ─────────────────────────────────────────────────────────────
// GRÁFICO 4: LÍNEAS — Cómo ha subido el punto de corte
// Datos: GET /estadisticas/ → umbrales[]  (los MISMOS que la tabla de al lado)
//
// Va junto a la tabla y no en su lugar: la tabla da el número exacto y la
// gráfica da la forma, que es lo que una tabla de siete columnas no enseña.
//
// TRES líneas y no dos, aunque sean dos tipos de entidad: desde 2025 las
// protectoras tienen UN CORTE DISTINTO POR LÍNEA DE AYUDA (colonias felinas y
// animales abandonados), y en 2025 se separaron veinte puntos —35 y 55—. Meter
// las dos en una sola media habría escondido justo eso. En 2024 coincidían en
// 30, así que la de animales abandonados va discontinua: si no, al solaparse
// parecería que solo hay una línea.
//
// CUIDADO AL LEERLA, y por eso se avisa en el subtítulo y en las conclusiones:
// los dos baremos NO son comparables. Las protectoras puntúan sobre 100 y lo
// alcanzan todos los años; en entidades locales la máxima observada no pasa de
// 80 en 2023 ni de 90 en 2026. Comparten eje porque comparten unidad (puntos),
// no porque un 45 de una valga lo mismo que un 45 de la otra.
//
// Los años sin corte quedan SIN PUNTO (null, no 0): en 2021, 2022 y 2023 las
// protectoras no tenían corte —cobraba toda solicitud válida—, y un 0 ahí
// diría lo contrario de lo que pasó. `spanGaps: false` deja el hueco a la
// vista en vez de unir los extremos con una recta inventada.
// ─────────────────────────────────────────────────────────────

// Rótulo pegado a la línea, para las dos series de protectoras.
//
// Van del MISMO verde a propósito: son la misma convocatoria, solo que con un
// corte por línea de ayuda. Distinguirlas por color obligaba a dos verdes
// parecidos —medidos: el más claro quedaba a 1,36 de contraste del verde de
// entidades locales, que es confundirse— o a una discontinua que desentonaba.
// Rotulando cada línea, la leyenda baja a dos entradas y se lee sin ir y
// volver a mirarla.
//
// El rótulo se pone en el año en que las dos líneas están MÁS SEPARADAS, no al
// final: en 2026 van a 41 y 45,55, a nueve píxeles una de otra, y ahí los dos
// textos se pisarían. Se calcula, así que el año que viene se recoloca solo.
const etiquetasDeLinea = {
    id: 'etiquetasDeLinea',
    afterDatasetsDraw(chart) {
        const ctx = chart.ctx;
        chart.data.datasets.forEach((ds, i) => {
            if (!ds.rotulo) return;
            const punto = chart.getDatasetMeta(i).data[ds.rotuloIndice];
            if (!punto) return;
            ctx.save();
            ctx.font = '600 11px Inter, system-ui, sans-serif';
            ctx.fillStyle = ds.borderColor;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            // Un trazo blanco por debajo para que el texto se lea aunque caiga
            // encima de una línea de rejilla o de la otra serie.
            ctx.lineWidth = 3;
            ctx.strokeStyle = '#FFFFFF';
            ctx.strokeText(ds.rotulo, punto.x, punto.y + ds.rotuloDesplazamiento);
            ctx.fillText(ds.rotulo, punto.x, punto.y + ds.rotuloDesplazamiento);
            ctx.restore();
        });
    },
};


function crearGraficoUmbral(umbrales) {
    const canvas = document.getElementById('home-grafico-umbral');
    if (!canvas || !umbrales || !umbrales.length) return;

    const buscar = (tipo, anio) => umbrales.find(u => u.tipo === tipo && u.anio === anio);

    // Ascendente, al revés que la tabla: una serie temporal se lee de
    // izquierda a derecha. La tabla pone el año más reciente primero porque
    // ahí lo que se consulta es el último dato.
    //
    // Y SOLO los años en que alguna de las dos convocatorias tuvo corte. En
    // 2021 y 2022 no lo tuvo ninguna —las protectoras concedían a todas y la
    // de entidades locales aún no existía—, así que eran dos columnas vacías
    // que solo servían para estirar la gráfica. Se calcula, no se recorta a
    // mano: el día que un año nuevo entre sin corte, desaparece solo. La
    // tabla SÍ los conserva, porque ahí «Sin corte» es un dato que se lee.
    const ANIOS = [...new Set(umbrales.map(u => u.anio))]
        .sort((a, b) => a - b)
        .filter(anio => ['eell', 'epa'].some(t => {
            const u = buscar(t, anio);
            return u && u.hubo_corte;
        }));

    const serieEell = ANIOS.map(anio => {
        const u = buscar('eell', anio);
        return (u && u.hubo_corte) ? u.umbral : null;
    });
    const serieEpa = (linea) => ANIOS.map(anio => {
        const u = buscar('epa', anio);
        if (!u || !u.hubo_corte) return null;
        const l = (u.por_linea || []).find(x => x.linea === linea);
        // `umbral` suelto cubre el caso de que una convocatoria futura vuelva
        // a tener un corte único para las dos líneas.
        return l ? l.umbral : (u.umbral !== null ? u.umbral : null);
    });

    const colonias    = serieEpa('colonias_felinas');
    const abandonados = serieEpa('animales_abandonados');

    // Un solo punto donde las dos valen lo mismo (2024: las dos a 30). Con dos
    // marcadores exactamente encima el dibujo engorda y parece un dato raro,
    // cuando lo que pasa es que ese año el corte fue único. Lo oculta SOLO UNA
    // de las dos series —si lo hicieran las dos no quedaría ningún punto, que
    // es el fallo de la primera versión—: manda colonias, que siempre lo pinta.
    // Se calcula comparando valores y no fijando el año, así que si vuelve a
    // repetirse funciona igual.
    const radiosOcultandoRepetido = (propia, otra) =>
        propia.map((v, i) => (v !== null && otra[i] === v) ? 0 : 4);

    // Y el tramo que sale de ese punto va DISCONTINUO. Un año en que las dos
    // líneas cortaron a la misma puntuación no es el arranque de dos
    // trayectorias con el mismo valor de partida: es un corte único que al año
    // siguiente se desdobla. Trazarlo continuo dibuja una bifurcación con la
    // misma firmeza que el resto; no trazarlo deja el punto suelto y parece que
    // no tiene nada que ver con lo que viene después. La línea de puntos dice
    // las dos cosas a la vez: hay continuidad, y ese tramo no une dos datos de
    // la misma serie. Se calcula comparando valores, igual que el punto: si un
    // año vuelve a coincidir, se marca solo.
    const esPuntoCompartido = (i) =>
        colonias[i] !== null && colonias[i] === abandonados[i];
    const discontinuoDesdeElPuntoCompartido = {
        borderDash: (ctx) => (
            esPuntoCompartido(ctx.p0DataIndex) || esPuntoCompartido(ctx.p1DataIndex)
        ) ? [5, 4] : undefined,
    };

    // Año en que las dos líneas están más separadas: ahí caben los rótulos.
    let iRotulo = 0, mayorHueco = -1;
    ANIOS.forEach((_, i) => {
        if (colonias[i] === null || abandonados[i] === null) return;
        const hueco = Math.abs(colonias[i] - abandonados[i]);
        if (hueco > mayorHueco) { mayorHueco = hueco; iRotulo = i; }
    });

    const comun = {
        borderWidth: 2.5, tension: 0.3,
        pointRadius: 4, pointHoverRadius: 7, fill: false, spanGaps: false,
    };

    const instancia = new Chart(canvas, {
        type: 'line',
        plugins: [etiquetasDeLinea],
        data: {
            labels: ANIOS,
            datasets: [
                {
                    ...comun,
                    label: 'Entidades locales (EELL)',
                    data: serieEell,
                    borderColor: COLORES.verdeMedio,
                    pointBackgroundColor: COLORES.verdeMedio,
                },
                {
                    ...comun,
                    label: 'Protectoras (EPA)',
                    data: colonias,
                    borderColor: COLORES.verdeOscuro,
                    pointBackgroundColor: COLORES.verdeOscuro,
                    segment: discontinuoDesdeElPuntoCompartido,
                    pointRadius: 4,   // colonias siempre pinta el punto
                    rotulo: 'Colonias',
                    rotuloIndice: iRotulo,
                    rotuloDesplazamiento: colonias[iRotulo] > abandonados[iRotulo] ? -14 : 16,
                },
                {
                    ...comun,
                    label: 'Protectoras (EPA)',
                    data: abandonados,
                    borderColor: COLORES.verdeOscuro,
                    pointBackgroundColor: COLORES.verdeOscuro,
                    segment: discontinuoDesdeElPuntoCompartido,
                    pointRadius: radiosOcultandoRepetido(abandonados, colonias),
                    rotulo: 'Abandonados',
                    rotuloIndice: iRotulo,
                    rotuloDesplazamiento: abandonados[iRotulo] > colonias[iRotulo] ? -14 : 16,
                    // Fuera de la leyenda: las dos series son la misma
                    // convocatoria y ya van rotuladas en la propia línea.
                    hiddenInLegend: true,
                },
            ],
        },
        options: {
            ...OPCIONES_BASE,
            plugins: {
                legend: {
                    display: true, position: 'top',
                    labels: {
                        font: { family: 'Inter', size: 11 },
                        color: COLORES.grisTexto,
                        boxWidth: 12, boxHeight: 12,
                        borderRadius: 3, useBorderRadius: true, padding: 12,
                        // Dos entradas y no tres: las dos series de protectoras
                        // comparten color y van rotuladas sobre la propia línea.
                        filter: (item, data) => !data.datasets[item.datasetIndex].hiddenInLegend,
                    },
                },
                tooltip: {
                    callbacks: {
                        // El tooltip SÍ las distingue: ahí es donde se consulta
                        // el valor exacto, y «Protectoras (EPA)» dos veces con
                        // números distintos no diría de cuál es cada uno.
                        label: (ctx) => {
                            const v = ctx.raw;
                            if (v === null || v === undefined) return null;
                            const n = Number(v).toLocaleString('es-ES', {
                                minimumFractionDigits: 0, maximumFractionDigits: 2,
                            });
                            const quien = ctx.dataset.rotulo
                                ? `Protectoras · ${ctx.dataset.rotulo.toLowerCase()}`
                                : ctx.dataset.label;
                            return ` ${quien}: ${n} puntos`;
                        },
                        // Un año sin corte no debe quedar mudo: si se dijera solo
                        // "sin datos" parecería que falta el dato, y lo que pasa es
                        // que no hubo corte porque llegó el dinero para todas.
                        afterBody: (items) => {
                            const anio = ANIOS[items[0].dataIndex];
                            const epa = buscar('epa', anio);
                            return (epa && !epa.hubo_corte)
                                ? 'Protectoras: sin corte, se concedió a todas las válidas'
                                : '';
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
                    beginAtZero: true, max: 100,
                    grid:  { color: COLORES.grisMedio },
                    ticks: {
                        font: { family: 'Inter', size: 11 }, color: COLORES.grisTexto,
                        callback: (v) => v + ' p',
                    },
                },
            },
        },
    });

    // Sin modal de conclusiones, a diferencia de las otras gráficas de la
    // portada: lo que hay que advertir —que los dos baremos no son
    // comparables— ya está en el subtítulo, y encima de la tabla hay dos
    // párrafos que explican los cortes de las dos convocatorias. Un botón más
    // para repetirlo sobraba.
    configurarDescarga(instancia, 'btn-dl-umbral', 'punto-de-corte.png');
}


function poblarUmbrales(umbrales) {
    const thead = document.getElementById('umbral-thead');
    const tbody = document.getElementById('umbral-tbody');
    if (!tbody || !umbrales || !umbrales.length) return;

    // Años como columnas, más recientes a la izquierda
    const anios = [...new Set(umbrales.map(u => u.anio))].sort((a, b) => b - a);
    const porClave = {};
    umbrales.forEach(u => { porClave[`${u.tipo}-${u.anio}`] = u; });

    if (thead) {
        thead.innerHTML = `<tr>
            <th scope="col">Tipo de entidad</th>
            ${anios.map(a => `<th scope="col">${a}</th>`).join('')}
        </tr>`;
    }

    const fila = (tipo, etiqueta) => `
        <tr>
            <th scope="row">${etiqueta}</th>
            ${anios.map(a => `<td>${celdaUmbral(porClave[`${tipo}-${a}`])}</td>`).join('')}
        </tr>`;

    tbody.innerHTML = fila('epa', 'EPA (protectoras)')
                    + fila('eell', 'EELL (entidades locales)');

    const seccion = document.getElementById('seccion-umbral');
    if (seccion) seccion.style.display = '';
}


// ─────────────────────────────────────────────────────────────
// PUNTO DE ENTRADA
// ─────────────────────────────────────────────────────────────

/**
 * DOMContentLoaded
 * Este evento se dispara cuando el navegador ha terminado de
 * construir el árbol DOM (todos los elementos HTML están en
 * memoria), pero antes de que se carguen imágenes u otros
 * recursos externos.
 *
 * ¿Por qué esperar a este evento?
 * Si llamáramos a cargarDatos() directamente al cargar el script,
 * podría ejecutarse antes de que los elementos del HTML estuvieran
 * listos, y document.getElementById() devolvería null.
 */
// ─────────────────────────────────────────────────────────────
// AVISOS: convocatorias del año en curso sin resolución
// ─────────────────────────────────────────────────────────────

/**
 * Documentos intermedios de una convocatoria que sigue en trámite.
 *
 * Clave `tipo-año`, el mismo par que identifica cada aviso. Cuando hay entrada,
 * el banner añade la frase; cuando no, se queda como estaba.
 *
 * Por qué está escrito aquí y no viene de la API: no es un dato de la base de
 * datos. La alternativa era una columna en `convocatorias` editable desde el
 * panel de administración, descartada por rapidez (decisión de oct 2026). Si
 * esto se repite cada año —y se repite: provisional en octubre, definitiva en
 * diciembre o enero, para EELL y para EPA—, merece la pena hacerlo bien.
 *
 * El enlace apunta a la página de EELL, NO al PDF del Ministerio: así la URL
 * del Ministerio vive en un solo sitio (`estadisticas-eell.html`) y no hay que
 * corregirla en dos ficheros cuando caduque.
 *
 * SE RETIRA al cargar los datos de 2026. No hace falta acordarse:
 * `tests/test_aviso_provisional_2026.py` falla si sigue aquí.
 */
// Solo hace falta una entrada mientras la convocatoria siga sin resolución
// definitiva: en cuanto tiene fecha de resolución desaparece de GET /avisos/ y
// su banner no se pinta.
//
// VACÍO A PROPÓSITO desde el 22-12-2026. La de EELL 2026 se retiró el
// 26-11-2026 y la de EPA 2026 hoy, las dos al cargar sus datos definitivos.
// No se borra la constante: la siguiente convocatoria sin resolver vuelve a
// necesitarla, y el mecanismo que la pinta sigue montado alrededor.
//
// Ojo al redactar aquí: hay un test que busca la clave entre comillas en este
// fichero para comprobar que la entrada se ha retirado de verdad. Escribir la
// clave en un comentario, aunque sea para decir que ya no está, lo hace fallar.
const DOCS_PROVISIONALES = {};

/**
 * cargarAvisos()
 * Consulta GET /avisos/ y muestra un banner por cada convocatoria
 * detectada por el cron que aún no tiene resolución publicada.
 * Si no hay avisos activos, el contenedor permanece oculto.
 */
async function cargarAvisos() {
    const contenedor = document.getElementById('avisos-banner');
    if (!contenedor) return;

    try {
        const resp = await fetch(`${API_URL}/avisos/`);
        if (!resp.ok) return;

        const avisos = await resp.json();
        if (!avisos.length) return;

        const etiquetas = { eell: 'Entidades Locales', epa: 'Entidades Privadas' };
        // Etiqueta del estado del plazo de solicitud (lo calcula el backend en estado_plazo).
        const etiquetasPlazo = { abierto: ' (plazo abierto)', cerrado: ' (plazo cerrado)', sin_fecha: '' };

        contenedor.innerHTML = avisos.map(aviso => {
            const tipo  = etiquetas[aviso.tipo_convoc] || aviso.tipo_convoc.toUpperCase();
            const plazo = etiquetasPlazo[aviso.estado_plazo] ?? '';
            // Sin fecha se cambia la frase entera, no solo el valor: "publicada el
            // fecha pendiente" no se sostiene al leerlo.
            const publicacion = aviso.fecha_convocatoria
                ? `, publicada el ${new Date(aviso.fecha_convocatoria).toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' })}.`
                : ' (fecha de publicación pendiente).';
            const provisional = DOCS_PROVISIONALES[`${aviso.tipo_convoc}-${aviso.anio_convocatoria}`];
            return `
                <div class="aviso-banner">
                    <span class="aviso-banner__icono" aria-hidden="true">📢</span>
                    <div class="aviso-banner__texto">
                        <strong>${tipo} — Convocatoria ${aviso.anio_convocatoria}${publicacion}${plazo}</strong>
                        <!-- «cuando podamos obtenerlos», no «cuando se publique la
                             resolución»: la frase anterior daba por hecho que la resolución
                             trae los listados completos, y no siempre es así. Se temía que
                             en 2026 solo se publicaran las concedidas, obligando a pedir el
                             resto por transparencia; al final la definitiva de EELL 2026 sí
                             trajo los cuatro anexos completos (1.142 solicitudes). Aun así
                             la frase se queda: no depende de nosotras y el año que viene
                             puede volver a cambiar. -->
                        <p>${provisional ? provisional + ' ' : ''}Los datos estarán disponibles cuando podamos obtenerlos tras la resolución.</p>
                    </div>
                </div>`;
        }).join('');

        contenedor.style.display = 'block';

    } catch (_) {
        // El banner es informativo; si falla, no interrumpimos la página
    }
}


async function cargarConvocatorias() {
    const bloque = document.getElementById('convocatorias-bloque');
    if (!bloque) return;

    try {
        const resp = await fetch(`${API_URL}/convocatorias/`);
        if (!resp.ok) return;

        const convocatorias = await resp.json();
        if (!convocatorias.length) return;

        const porTipo = { eell: [], epa: [] };
        convocatorias.forEach(c => {
            if (porTipo[c.tipo_convoc]) porTipo[c.tipo_convoc].push(c);
        });

        const meses = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
        // Si la fecha es del mismo año que la fila, se omite el año (redundante con
        // la columna Año). Se conserva si difiere (p. ej. resolución en enero del año siguiente).
        const fmtFecha = (iso, anioFila) => {
            if (!iso) return '—';
            const [y, m, d] = iso.split('-');
            const base = `${parseInt(d)} ${meses[parseInt(m) - 1]}`;
            return (anioFila && parseInt(y) === anioFila) ? base : `${base} ${y}`;
        };

        // URLs del BOE de las resoluciones (no las da la API; se mantienen aquí).
        const RESOL_BOE = {
            'epa-2025':  'https://www.boe.es/buscar/doc.php?id=BOE-A-2025-27109',
            'epa-2024':  'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2024-23749',
            'epa-2023':  'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2023-23529',
            'epa-2022':  'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2022-22122',
            'epa-2021':  'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2022-602',
            'eell-2025': 'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2025-27204',
            'eell-2024': 'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2024-24205',
            'eell-2023': 'https://www.boe.es/diario_boe/txt.php?id=BOE-A-2024-662',
        };
        // Ojo con la ruta: va en PLURAL. La BDNS es una SPA y una ruta mal
        // escrita no da 404, carga la página en blanco — así que un enlace
        // roto aquí no se nota salvo pulsándolo. Aquí estaba en singular,
        // frente al resto del sitio, que usa la plural.
        const BDNS_CONVOC = 'https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/';

        // Una fila por convocatoria con todo: la fecha de convocatoria enlaza a la
        // ficha BDNS (PDFs + BOE), la de resolución al BOE, y el botón "Ver solicitudes"
        // (búsqueda filtrada) solo aparece cuando ya hay resolución (antes no hay datos).
        const renderFila = (lista) =>
            [...lista]
                .sort((a, b) => b.anio_convocatoria - a.anio_convocatoria)
                .map(c => {
                    // Periodo subvencionable: el año de GASTO que financia la
                    // convocatoria, que no es el suyo. Se destaca ese año, que es
                    // el dato que la gente busca, y el matiz («1.er semestre») va
                    // debajo en pequeño. Si el BOE no lo declara, no se inventa.
                    const periodoCell = c.periodo_anio
                        ? `<span class="convoc-periodo__anio">${c.periodo_anio}</span>` +
                          (c.periodo_matiz
                              ? `<span class="convoc-periodo__matiz">${c.periodo_matiz}</span>`
                              : '')
                        : '<span class="convoc-pendiente">—</span>';

                    const convocTxt  = fmtFecha(c.fecha_convocatoria, c.anio_convocatoria);
                    const convocCell = c.num_convoc
                        ? `<a href="${BDNS_CONVOC}${c.num_convoc}" target="_blank" rel="noopener noreferrer" title="Ver la convocatoria ${c.anio_convocatoria} en BDNS (se abre en una pestaña nueva)">${convocTxt}</a>`
                        : convocTxt;

                    let resolCell, accesoCell;
                    if (c.fecha_resolucion === null) {
                        resolCell  = '<span class="convoc-pendiente">Pendiente</span>';
                        accesoCell = '<span class="convoc-pendiente">—</span>';
                    } else {
                        const boe = RESOL_BOE[`${c.tipo_convoc}-${c.anio_convocatoria}`];
                        const resolTxt = fmtFecha(c.fecha_resolucion, c.anio_convocatoria);
                        // Si la resolución no fue al BOE se enlaza su ficha de
                        // la BDNS, que es donde está el PDF. Antes la fecha se
                        // quedaba como texto suelto y parecía un enlace que
                        // faltaba, cuando lo que falta es la publicación.
                        if (boe) {
                            resolCell = `<a href="${boe}" target="_blank" rel="noopener noreferrer" title="Resolución ${c.anio_convocatoria} en el BOE (se abre en una pestaña nueva)">${resolTxt}</a>`;
                        } else if (c.num_convoc) {
                            resolCell = `<a href="${BDNS_CONVOC}${c.num_convoc}" target="_blank" rel="noopener noreferrer" title="Resolución ${c.anio_convocatoria} en la BDNS: no se publicó en el BOE (se abre en una pestaña nueva)">${resolTxt}</a>`;
                        } else {
                            resolCell = resolTxt;
                        }
                        accesoCell = `<a href="buscador.html?tipo=${c.tipo_convoc}&anio=${c.anio_convocatoria}" class="btn btn-secundario btn--sm" title="Ver las solicitudes y concesiones de esta convocatoria">Ver →</a>`;
                    }

                    return `<tr>
                        <td>${c.anio_convocatoria}</td>
                        <td>${convocCell}</td>
                        <td>${resolCell}</td>
                        <td class="convoc-periodo col-periodo">${periodoCell}</td>
                        <td>${accesoCell}</td>
                    </tr>`;
                }).join('');

        const tbodyEell = document.getElementById('convocatorias-eell');
        const tbodyEpa  = document.getElementById('convocatorias-epa');
        if (tbodyEell) tbodyEell.innerHTML = renderFila(porTipo.eell);
        if (tbodyEpa)  tbodyEpa.innerHTML  = renderFila(porTipo.epa);

        bloque.style.display = '';
        const seccion = document.getElementById('seccion-convocatorias');
        if (seccion) seccion.style.display = '';

    } catch (_) {
        // Si falla, el bloque permanece oculto
    }
}


// ─────────────────────────────────────────────────────────────
// RESUMEN POR CONVOCATORIA (tabla al final, banda crema)
// Endpoint público propio; render compartido con exclusivo.html
// (js/resumen-tabla.js → window.renderResumenTabla).
// ─────────────────────────────────────────────────────────────
async function cargarResumenTabla() {
    const contenedor = document.getElementById('resumen-tabla-contenedor');
    if (!contenedor) return;
    try {
        const respuesta = await fetch(`${API_URL}/estadisticas/resumen-convocatorias`);
        if (!respuesta.ok) throw new Error(`Error ${respuesta.status}`);
        const datos = await respuesta.json();
        window.renderResumenTabla(datos, contenedor);
    } catch (error) {
        console.error('Error al cargar el resumen por convocatoria:', error);
        contenedor.innerHTML = '<p class="tabla-error-msg">No se pudo cargar el resumen por convocatoria.</p>';
    }
}


/* Aquí vivieron `CONVOCATORIAS_EN_BDNS` y `pintarCifraBdns`, que calculaban
   cuántas concesiones nunca llegaron a la Base de Datos Nacional de
   Subvenciones. Se fueron con su bloque a transparencia.html —ver
   js/transparencia.js—, que ahora pide por su cuenta el mismo
   `/estadisticas/resumen-convocatorias`. La tabla de resumen se queda aquí:
   es la cifra la que se mudó, no la tabla. */



/**
 * mostrarBannerCampana()
 * Muestra la franja de campaña solo mientras el aviso siga vigente.
 *
 * Nace con fecha de caducidad a propósito: un aviso de una fecha concreta
 * escrito a pelo en el HTML depende de que alguien se acuerde de quitarlo, y
 * un cartel de una movilización pasada desluce más que no haber puesto nada.
 * Así desaparece solo al día siguiente.
 *
 * Para retirarla antes de tiempo basta con borrar el bloque de index.html;
 * para reutilizarla en otra convocatoria, cambiar el texto y esta fecha.
 */
const FIN_CAMPANA = new Date('2026-09-07T00:00:00');   // primer día en que ya NO se muestra

function mostrarBannerCampana() {
    const banner = document.getElementById('banner-campana');
    if (!banner) return;
    if (new Date() < FIN_CAMPANA) banner.classList.add('visible');
}

document.addEventListener('DOMContentLoaded', () => {
    mostrarBannerCampana();
    cargarDatos();
    cargarAvisos();
    cargarConvocatorias();
    cargarResumenTabla();
});
