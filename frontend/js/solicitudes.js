/**
 * solicitudes.js — Lógica del buscador de solicitudes
 * ─────────────────────────────────────────────────────
 * Este archivo gestiona toda la interacción de buscador.html.
 *
 * RESPONSABILIDADES:
 *   1. Leer los valores del panel de filtros.
 *   2. Construir la URL con los parámetros correctos.
 *   3. Llamar al endpoint GET /solicitudes/ con fetch().
 *   4. Pintar los resultados en la tabla.
 *   5. Gestionar la paginación (botones Anterior / Siguiente).
 *   6. Mostrar / ocultar filtros condicionales (CCAA, Provincia, Línea).
 *   7. Enviar búsqueda por nombre al backend mediante el parámetro ?buscar=
 *      (filtrado server-side; el backend ignora stopwords comunes).
 *
 * ENDPOINT PRINCIPAL:
 *   GET /solicitudes/?anio=&tipo=&estado=&limite=&pagina=
 *
 * ESTRUCTURA DE CADA SOLICITUD (SolicitudOut del backend):
 *   {
 *     id_solic:       number,
 *     num_expediente: string | null,
 *     puntuacion:     number | null,
 *     estado:         "concedida" | "no_beneficiaria" | "excluida" | "desistida",
 *     convocatoria: {
 *       id_convoc, titulo_convoc, tipo_convoc,
 *       anio_convocatoria, periodo_meses,
 *       fecha_convocatoria, fecha_resolucion
 *     },
 *     beneficiario: {
 *       id_benef, nombre, cif, tipo_benef
 *     },
 *     importe:        number | null,  (null si la solicitud no fue concedida)
 *     es_agrupacion:  boolean          // true si pertenece a una agrupación EELL
 *   }
 */


// ─────────────────────────────────────────────────────────────
// CONFIGURACIÓN
// ─────────────────────────────────────────────────────────────

const API_URL   = '';
const LIMITE    = 50;   // Resultados por página. 50 es un buen equilibrio entre velocidad y usabilidad.

/**
 * Los años con datos, ya resueltos, para poder consultarlos sin esperar.
 * `actualizarFiltrosCondicionales()` corre dentro de un evento `change` y no
 * puede ser asíncrona, así que lee de aquí. Mientras esté vacío —al arrancar,
 * o si la petición falló— esa función no oculta ni borra nada.
 */
let _filasAnios = [];

/** Los años (como texto, que es lo que valen los <option>) de un tipo. */
function aniosDeTipo(tipo) {
    return [...new Set(_filasAnios
        .filter(f => f.tipo === tipo)
        .map(f => String(f.anio)))];
}

// ─────────────────────────────────────────────────────────────
// ESTADO GLOBAL DE LA PÁGINA
// ─────────────────────────────────────────────────────────────
/**
 * Usamos un objeto "estado" para guardar la página actual y los
 * filtros activos. Así, los botones de paginación pueden saber
 * en qué página están sin tener que leer el DOM.
 *
 * ¿Por qué un objeto y no variables sueltas?
 * Agrupar el estado en un objeto facilita su lectura y depuración
 * desde la consola del navegador (F12 → Console → estado).
 */
const estado = {
    paginaActual: 1,
    totalResultados: 0,
};

// Último array de solicitudes recibidas de la API.
// Se guarda para poder re-ordenar sin hacer una nueva petición.
let ultimasSolicitudes = [];


// ─────────────────────────────────────────────────────────────
// REFERENCIAS A ELEMENTOS DEL DOM
// ─────────────────────────────────────────────────────────────
/**
 * Guardamos las referencias en constantes para no tener que
 * llamar a document.getElementById() cada vez que las necesitemos.
 * Es más eficiente y el código queda más limpio.
 */
const formFiltros    = document.getElementById('form-filtros');
const btnBuscar      = document.getElementById('btn-buscar');
const btnLimpiar     = document.getElementById('btn-limpiar');
const btnPrimera     = document.getElementById('btn-primera');
const btnAnterior    = document.getElementById('btn-anterior');
const btnSiguiente   = document.getElementById('btn-siguiente');
const btnUltima      = document.getElementById('btn-ultima');

const filtraNombre   = document.getElementById('filtro-nombre');
const filtroAnio     = document.getElementById('filtro-anio');
const filtroTipo     = document.getElementById('filtro-tipo');
const filtroEstado   = document.getElementById('filtro-estado');
const filtroCcaa     = document.getElementById('filtro-ccaa');
const filtroLinea    = document.getElementById('filtro-linea');

const grupoCcaa      = document.getElementById('grupo-ccaa');
const grupoProvincia  = document.getElementById('grupo-provincia');
const grupoLinea     = document.getElementById('grupo-linea');

const tablaCarga     = document.getElementById('tabla-carga');
const tablaError     = document.getElementById('tabla-error');
const tablaWrapper   = document.getElementById('tabla-wrapper');
const tablaVacia     = document.getElementById('tabla-vacia');
const tablaBody      = document.getElementById('tabla-body');

const paginacion     = document.getElementById('paginacion');
const paginaInfo     = document.getElementById('pagina-info');
const infoResultados = document.getElementById('info-resultados');
const tablaControles  = document.getElementById('tabla-controles');
const resultadosCard  = document.getElementById('resultados-card');
const ordenSelect    = document.getElementById('orden-select');
const btnDescargarCsv = document.getElementById('btn-descargar-csv');


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: leerFiltros
// Lee los valores actuales del formulario y los devuelve
// como un objeto limpio.
// ─────────────────────────────────────────────────────────────
function leerFiltros() {
    return {
        nombre:   filtraNombre.value.trim().toLowerCase(),
        anio:     filtroAnio.value,
        tipo:     filtroTipo.value,
        estado:   filtroEstado.value,
        ccaa:       filtroCcaa.value,
        provincia:  document.getElementById('filtro-provincia').value,
        linea:      filtroLinea.value,
    };
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: construirUrl
// Recibe los filtros y la página y devuelve la URL completa
// para llamar al endpoint.
// ─────────────────────────────────────────────────────────────
/**
 * URLSearchParams: clase nativa de JS para construir cadenas de
 * parámetros query de forma segura (escapa caracteres especiales).
 * Es más robusto que concatenar strings a mano.
 *
 * Ejemplo de resultado:
 *   /solicitudes/?tipo=epa&estado=concedida&limite=50&pagina=2
 */
function construirUrl(filtros, pagina) {
    const params = new URLSearchParams();

    if (filtros.anio)      params.set('anio',      filtros.anio);
    if (filtros.tipo)      params.set('tipo',       filtros.tipo);
    if (filtros.estado)    params.set('estado',     filtros.estado);
    if (filtros.nombre)    params.set('buscar',     filtros.nombre);
    if (filtros.ccaa)      params.set('ccaa',       filtros.ccaa);
    if (filtros.provincia) params.set('provincia',  filtros.provincia);
    if (filtros.linea)     params.set('linea',      filtros.linea);

    const orden = ordenSelect ? ordenSelect.value : 'entidad-az';
    params.set('orden',  orden);
    params.set('limite', LIMITE);
    params.set('pagina', pagina);

    return `${API_URL}/solicitudes/?${params.toString()}`;
}


// ─────────────────────────────────────────────────────────────
// PERSISTENCIA DE FILTROS EN LA URL
// Permite que al volver con el botón Atrás los filtros se
// restauren automáticamente sin perder la búsqueda anterior.
// ─────────────────────────────────────────────────────────────
function sincronizarUrl(filtros, pagina) {
    const params = new URLSearchParams();
    if (filtros.nombre)    params.set('nombre',    filtros.nombre);
    if (filtros.anio)      params.set('anio',      filtros.anio);
    if (filtros.tipo)      params.set('tipo',      filtros.tipo);
    if (filtros.estado)    params.set('estado',    filtros.estado);
    if (filtros.ccaa)      params.set('ccaa',      filtros.ccaa);
    if (filtros.provincia) params.set('provincia', filtros.provincia);
    if (filtros.linea)     params.set('linea',     filtros.linea);
    const orden = ordenSelect ? ordenSelect.value : '';
    if (orden && orden !== 'entidad-az') params.set('orden', orden);
    if (pagina > 1)        params.set('pagina',    pagina);
    const qs = params.toString();
    history.replaceState({}, '', qs ? `?${qs}` : window.location.pathname);
}

function cargarFiltrosDesdeUrl() {
    const params = new URLSearchParams(window.location.search);
    if (!params.toString()) return 0;
    if (params.get('nombre'))    filtraNombre.value    = params.get('nombre');
    if (params.get('anio'))      filtroAnio.value      = params.get('anio');
    if (params.get('tipo'))      filtroTipo.value      = params.get('tipo');
    if (params.get('estado'))    filtroEstado.value    = params.get('estado');
    if (params.get('ccaa'))      filtroCcaa.value      = params.get('ccaa');
    if (params.get('provincia'))
        document.getElementById('filtro-provincia').value = params.get('provincia');
    if (params.get('linea'))     filtroLinea.value     = params.get('linea');
    if (params.get('orden') && ordenSelect) ordenSelect.value = params.get('orden');
    actualizarFiltrosCondicionales();
    return parseInt(params.get('pagina')) || 1;
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN PRINCIPAL: buscarSolicitudes
// Orquesta la búsqueda completa: lee filtros → llama a la API
// → actualiza la tabla y la paginación.
// ─────────────────────────────────────────────────────────────
async function buscarSolicitudes(pagina = 1) {
    const filtros = leerFiltros();
    estado.paginaActual = pagina;
    sincronizarUrl(filtros, pagina);

    // Mostramos el estado de carga y ocultamos el resto
    mostrarEstadoCarga();
    document.getElementById('spinner').style.display = 'block';

    try {
        // ── Construir URL y hacer fetch ───────────────────────────────
        const url = construirUrl(filtros, pagina);
        const respuesta = await fetch(url);

        if (!respuesta.ok) {
            // Intentamos leer el JSON de error estructurado del backend
            let cuerpo = {};
            try { cuerpo = await respuesta.json(); } catch (_) {}
            const errorBox      = document.getElementById('error-box');
            const errorMensaje  = document.getElementById('error-mensaje');
            const errorSugerencia = document.getElementById('error-sugerencia');
            if (errorBox) {
                errorMensaje.textContent    = cuerpo.mensaje    || `Error ${respuesta.status}`;
                errorSugerencia.textContent = cuerpo.sugerencia || '';
                ocultarTodosEstados();
                errorBox.style.display = 'block';
            }
            throw new Error(`Error del servidor: ${respuesta.status}`);
        }

        // ── Parsear JSON ──────────────────────────────────────────────
        const { total, resultados: solicitudes } = await respuesta.json();
        estado.totalResultados = total;

        // ── Pintar resultados ─────────────────────────────────────────
        if (solicitudes.length === 0) {
            mostrarSinResultados();
        } else {
            pintarTabla(solicitudes);
            actualizarPaginacion(pagina);
            actualizarInfoResultados(solicitudes.length, pagina);
        }

    } catch (error) {
        console.error('Error al buscar solicitudes:', error);
        mostrarError('No se pudo conectar con el servidor. Comprueba que el backend está activo.');
    } finally {
        document.getElementById('spinner').style.display = 'none';
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: ordenarSolicitudes
// Ordena el array según el select de orden antes de pintarlo.
// ─────────────────────────────────────────────────────────────
function ordenarSolicitudes(solicitudes) {
    return solicitudes;
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: pintarTabla
// Borra las filas anteriores y pinta las nuevas.
// ─────────────────────────────────────────────────────────────
function pintarTabla(solicitudes) {
    // Guardamos la referencia para poder re-ordenar sin nueva petición
    ultimasSolicitudes = solicitudes;

    // Aplicamos el orden seleccionado antes de pintar
    const ordenadas = ordenarSolicitudes(solicitudes);

    // Limpiamos el <tbody> antes de añadir nuevas filas
    tablaBody.innerHTML = '';

    // Por cada solicitud creamos una <tr> y la añadimos al <tbody>
    ordenadas.forEach(s => {
        const fila = crearFila(s);
        tablaBody.appendChild(fila);
    });

    // Mostramos la tabla, controles y paginación
    ocultarTodosEstados();
    tablaWrapper.style.display   = '';
    paginacion.style.display     = '';
    if (tablaControles) tablaControles.style.display = '';
    if (resultadosCard)  resultadosCard.style.display  = '';
    if (infoResultados && infoResultados.textContent) infoResultados.style.display = '';

    // Leyenda de tramos: solo si algún resultado tiene tramo
    const leyenda = document.getElementById('leyenda-tramos');
    if (leyenda) {
        leyenda.style.display = ordenadas.some(s => s.tramo !== null && s.tramo !== undefined)
            ? '' : 'none';
    }
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: crearFila
// Recibe una solicitud y devuelve un elemento <tr> listo para
// insertar en la tabla.
// ─────────────────────────────────────────────────────────────
function crearFila(s) {
    const tr = document.createElement('tr');

    // El cursor pointer indica que la fila es clickable
    tr.style.cursor = 'pointer';

    /**
     * Al hacer clic abrimos el modal de entidad (Tarea 13.1).
     * Se llama a abrirModalEntidad() definida en modal-entidad.js,
     * pasando el CIF, el nombre y la propia fila como opener (para
     * devolver el foco al cerrar — WCAG 2.4.3).
     */
    tr.addEventListener('click', () => {
        const cif    = s.beneficiario.cif    || '';
        const nombre = s.beneficiario.nombre || '';
        if (cif && typeof window.abrirModalEntidad === 'function') {
            window.abrirModalEntidad(cif, nombre, tr);
        }
    });

    // ── Valores de cada celda (5 columnas según wireframe) ─────────
    const nombre      = s.beneficiario.nombre || '—';
    const anio        = s.convocatoria.anio_convocatoria;
    const tipo        = s.convocatoria.tipo_convoc.toUpperCase(); // "epa" → "EPA"
    const badgeEstado = crearBadge(s.estado);

    // Importe: null si la solicitud no fue concedida.
    // Se usa   (non-breaking space) entre cifra y € para evitar que el
    // navegador parta la línea por el espacio cuando la columna queda justa
    // (ej. "35.520,80" y "€" caían en líneas distintas).
    const importe = s.importe !== null
        ? new Intl.NumberFormat('es-ES', {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
              useGrouping: true
          }).format(Number(s.importe)) + ' €'
        : '—';

    // ── Construir HTML de la fila ──────────────────────────────────
    // data-label: atributo leído por el CSS en móvil (<600px)
    // para mostrar el nombre de columna como prefijo en la tarjeta.
    tr.innerHTML = `
        <td data-label="Entidad"></td>
        <td data-label="Año">${anio}</td>
        <td data-label="Tipo">${tipo}</td>
        <td data-label="Estado"></td>
        <td data-label="Importe">${importe}</td>
    `;

    // Celda 0: nombre de la entidad + badges si aplican
    const tdNombre = tr.cells[0];
    tdNombre.appendChild(document.createTextNode(nombre));
    if (s.es_agrupacion === true) {
        const badgeAgrupacion = document.createElement('span');
        badgeAgrupacion.className   = 'badge-agrupacion';
        badgeAgrupacion.textContent = 'Agrupación';
        tdNombre.appendChild(badgeAgrupacion);
    }
    if (s.tramo !== null && s.tramo !== undefined) {
        const badgeTramo = document.createElement('span');
        badgeTramo.className   = 'badge-tramo';
        badgeTramo.textContent = `T${s.tramo}`;
        tdNombre.appendChild(badgeTramo);
    }

    // Badge de estado: se inserta en la celda vacía (índice 3)
    // usando appendChild() para no mezclar HTML con innerHTML
    tr.cells[3].appendChild(badgeEstado);

    return tr;
}


// ─────────────────────────────────────────────────────────────
// FUNCIÓN: crearBadge
// Devuelve un <span> con la clase CSS correcta según el estado.
// ─────────────────────────────────────────────────────────────
/**
 * Los badges de estado están definidos en styles.css:
 *   .badge-concedida       → verde
 *   .badge-no-beneficiaria → rojo
 *   .badge-excluida        → naranja
 *   .badge-desistida       → morado
 */
function crearBadge(estado) {
    const span = document.createElement('span');
    span.classList.add('badge');

    // Mapeamos el valor de la API al texto y clase CSS correspondiente
    const mapaEstados = {
        'concedida':       { texto: 'Concedida',       clase: 'badge-concedida' },
        'no_beneficiaria': { texto: 'No beneficiaria', clase: 'badge-no-beneficiaria' },
        'excluida':        { texto: 'Excluida',         clase: 'badge-excluida' },
        'desistida':       { texto: 'Desistida',        clase: 'badge-desistida' },
    };

    const info = mapaEstados[estado] || { texto: estado, clase: '' };
    span.classList.add(info.clase);
    span.textContent = info.texto;

    return span;
}


// ─────────────────────────────────────────────────────────────
// FILTROS CONDICIONALES
// Muestra u oculta filtros según los valores de Tipo y Año.
// ─────────────────────────────────────────────────────────────
/**
 * actualizarFiltrosCondicionales()
 * Se llama cada vez que el usuario cambia el select de Tipo o Año.
 *
 * Reglas:
 *   · Si Tipo = "eell" → mostrar CCAA y Provincia
 *   · Si Tipo ≠ "eell" → ocultar CCAA y Provincia
 *   · Si Tipo = "epa" Y Año con línea (2024, 2025) → mostrar Línea
 *   · En cualquier otro caso → ocultar Línea
 */
function actualizarFiltrosCondicionales() {
    const tipo = filtroTipo.value;

    const esEell    = tipo === 'eell';
    const esEpa     = tipo === 'epa';
    const todosTipos = tipo === '';

    // Años disponibles según tipo, SACADOS DE LOS DATOS.
    //
    // Aquí había dos listas escritas a mano, y hacían más daño que la del
    // desplegable: al elegir «Entidades locales» ocultaban el año 2026 y, si
    // ya estaba elegido, lo borraban solo. La combinación EELL + 2026 era
    // imposible aunque los datos estuvieran cargados y la API los sirviera.
    const aniosEell = aniosDeTipo('eell');
    const aniosEpa  = aniosDeTipo('epa');
    const aniosPermitidos = esEell ? aniosEell : aniosEpa;
    // Si todavía no han llegado los años (o la petición falló), no se oculta
    // ni se borra nada: mejor un filtro de más que perderle a alguien el año
    // que había elegido.
    const hayDatos = aniosEell.length > 0 || aniosEpa.length > 0;

    // Actualizar visibilidad de cada <option> del selector de año
    Array.from(filtroAnio.options).forEach(opt => {
        if (opt.value === '') return; // "Todos" siempre visible
        opt.hidden = hayDatos && esEell && !aniosEell.includes(opt.value);
    });

    // Si el año seleccionado ya no está permitido, resetearlo
    if (hayDatos && filtroAnio.value && !todosTipos
        && !aniosPermitidos.includes(filtroAnio.value)) {
        filtroAnio.value = '';
    }

    // La línea de subvención se desglosa por entidad desde 2024 (EPA). Se
    // comprueba con «de 2024 en adelante» y no con una lista de años: una
    // lista hay que acordarse de ampliarla cada convocatoria, y cuando se
    // olvida el filtro desaparece sin que nadie lo note.
    const esEpaConLinea = esEpa && Number(filtroAnio.value) >= 2024;

    // CCAA y Provincia: visibles solo para EELL
    grupoCcaa.style.display     = esEell ? '' : 'none';
    grupoProvincia.style.display = esEell ? '' : 'none';

    // Línea de actuación: visible para EPA de los años con línea desglosada
    grupoLinea.style.display    = esEpaConLinea ? '' : 'none';

    if (!esEell) {
        filtroCcaa.value = '';
        document.getElementById('filtro-provincia').value = '';
    }
    if (!esEpaConLinea) {
        filtroLinea.value = '';
    }
}


// ─────────────────────────────────────────────────────────────
// PAGINACIÓN
// ─────────────────────────────────────────────────────────────
function actualizarPaginacion(pagina) {
    const totalPaginas = Math.ceil(estado.totalResultados / LIMITE);
    paginaInfo.textContent = `Página ${pagina} de ${totalPaginas}`;
    btnAnterior.disabled  = pagina === 1;
    btnSiguiente.disabled = pagina >= totalPaginas;
    // "Primera"/"Última" se ocultan cuando ya se está en esa página
    // (a diferencia de Anterior/Siguiente, que solo se deshabilitan).
    btnPrimera.hidden = pagina === 1;
    btnUltima.hidden  = pagina >= totalPaginas;
}

function actualizarInfoResultados(cantidad, pagina) {
    if (!infoResultados) return;
    const inicio = (pagina - 1) * LIMITE + 1;
    const fin    = inicio + cantidad - 1;
    infoResultados.style.display = '';
    // En dos <span> para que el CSS pueda apilarlos en móvil, donde la línea
    // entera no cabe y se partía por cualquier punto («… del 1 al» / «50»).
    // Los tres valores son números calculados aquí, no entran del usuario.
    infoResultados.innerHTML =
        `<span class="info-resultados__total">${estado.totalResultados} resultados</span>` +
        `<span class="info-resultados__rango">Mostrando del ${inicio} al ${fin}</span>`;
}


// ─────────────────────────────────────────────────────────────
// GESTIÓN DE ESTADOS VISUALES (carga, error, sin resultados)
// ─────────────────────────────────────────────────────────────
function ocultarTodosEstados() {
    tablaCarga.style.display   = 'none';
    tablaError.style.display   = 'none';
    tablaVacia.style.display   = 'none';
    tablaWrapper.style.display = 'none';
    paginacion.style.display   = 'none';
    if (tablaControles)  tablaControles.style.display  = 'none';
    if (resultadosCard)  resultadosCard.style.display   = 'none';
    if (infoResultados)  infoResultados.style.display  = 'none';
}

function mostrarEstadoCarga() {
    ocultarTodosEstados();
    tablaCarga.style.display = '';
    tablaCarga.textContent   = 'Buscando…';
}

function mostrarSinResultados() {
    ocultarTodosEstados();
    // El empty state vive dentro de #resultados-card; hay que reabrir la card
    // padre, si no el contenido queda oculto pese a tabla-vacia.display = '';
    if (resultadosCard) resultadosCard.style.display = '';
    tablaVacia.style.display = '';
}

function mostrarError(mensaje) {
    ocultarTodosEstados();
    tablaError.style.display = '';
    tablaError.textContent   = mensaje;
}


// ─────────────────────────────────────────────────────────────
// ─────────────────────────────────────────────────────────────
// FUNCIÓN: descargarCSV
// Descarga el CSV con un nombre de archivo que refleja los
// filtros activos (ej: solicitudes_epa_2024_concedida.csv).
// ─────────────────────────────────────────────────────────────

function _slugify(texto) {
    return texto
        .toLowerCase()
        .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
        .replace(/\s+/g, '_')
        .replace(/[^a-z0-9_]/g, '');
}

function _nombreCSV(filtros) {
    const partes = ['solicitudes'];
    if (filtros.tipo)   partes.push(filtros.tipo);
    if (filtros.anio)   partes.push(filtros.anio);
    if (filtros.estado) partes.push(filtros.estado);
    if (filtros.ccaa)   partes.push(_slugify(filtros.ccaa));
    return partes.join('_') + '.csv';
}

async function descargarCSV() {
    const filtros = leerFiltros();
    const params  = new URLSearchParams();

    if (filtros.nombre)    params.set('buscar',    filtros.nombre);
    if (filtros.tipo)      params.set('tipo',      filtros.tipo);
    if (filtros.anio)      params.set('anio',      filtros.anio);
    if (filtros.estado)    params.set('estado',    filtros.estado);
    if (filtros.ccaa)      params.set('ccaa',      filtros.ccaa);
    if (filtros.provincia) params.set('provincia', filtros.provincia);
    if (filtros.linea)     params.set('linea',     filtros.linea);

    const url = `${API_URL}/solicitudes/export?${params.toString()}`;

    try {
        const resp = await fetch(url);
        if (!resp.ok) {
            const cuerpo = await resp.json().catch(() => ({}));
            mostrarError(cuerpo.mensaje ?? 'No se pudo generar el CSV.');
            return;
        }
        const blob   = await resp.blob();
        const enlace = document.createElement('a');
        enlace.href     = URL.createObjectURL(blob);
        enlace.download = _nombreCSV(filtros);
        enlace.click();
        URL.revokeObjectURL(enlace.href);
    } catch {
        mostrarError('No se pudo conectar con el servidor. Comprueba que el backend está activo.');
    }
}


// ─────────────────────────────────────────────────────────────
// LIMPIAR FILTROS
// Resetea el formulario y vuelve al estado inicial.
// ─────────────────────────────────────────────────────────────
function limpiarFiltros() {
    // form.reset() devuelve todos los <input> y <select> a su valor inicial
    formFiltros.reset();

    // Actualizamos los filtros condicionales (que quedan ocultos)
    actualizarFiltrosCondicionales();

    // Volvemos al estado inicial de la tabla
    ocultarTodosEstados();
    tablaCarga.style.display = '';
    tablaCarga.textContent   = 'Usa los filtros y pulsa "Buscar" para ver resultados.';

    // Reseteamos la paginación y la URL
    estado.paginaActual = 1;
    history.pushState({}, '', window.location.pathname);
}


// ─────────────────────────────────────────────────────────────
// EVENTOS
// Conectamos las funciones con las acciones del usuario.
// ─────────────────────────────────────────────────────────────

// Buscar al enviar el formulario (botón Buscar o pulsar Enter)
formFiltros.addEventListener('submit', () => {
    estado.paginaActual = 1; // Resetear a página 1 en cada nueva búsqueda
    buscarSolicitudes(1);
});

// Limpiar filtros
btnLimpiar.addEventListener('click', limpiarFiltros);

// El botón "Limpiar filtros" duplicado dentro del empty state hace lo mismo
// que el de la barra de filtros. Se enlaza si existe (no romper si falta).
const btnLimpiarVacio = document.getElementById('btn-limpiar-vacio');
if (btnLimpiarVacio) {
    btnLimpiarVacio.addEventListener('click', limpiarFiltros);
}

// Paginación: página anterior
btnAnterior.addEventListener('click', () => {
    if (estado.paginaActual > 1) {
        buscarSolicitudes(estado.paginaActual - 1);
        // Hacemos scroll suave hacia arriba para que el usuario
        // vea la nueva tabla desde el principio
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
});

// Paginación: página siguiente
btnSiguiente.addEventListener('click', () => {
    if (estado.paginaActual < Math.ceil(estado.totalResultados / LIMITE)) {
        buscarSolicitudes(estado.paginaActual + 1);
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
});

// Paginación: primera página
btnPrimera.addEventListener('click', () => {
    if (estado.paginaActual > 1) {
        buscarSolicitudes(1);
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
});

// Paginación: última página
btnUltima.addEventListener('click', () => {
    const totalPaginas = Math.ceil(estado.totalResultados / LIMITE);
    if (estado.paginaActual < totalPaginas) {
        buscarSolicitudes(totalPaginas);
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }
});

/**
 * Filtros condicionales: se actualizan cada vez que cambia
 * el select de Tipo o el select de Año.
 * El evento "change" se dispara cuando el valor del <select>
 * cambia (el usuario elige una opción diferente).
 */
filtroTipo.addEventListener('change', actualizarFiltrosCondicionales);
filtroAnio.addEventListener('change', actualizarFiltrosCondicionales);

/**
 * Orden: cuando cambia el select de orden, re-pintamos la tabla
 * con los mismos resultados ya descargados (sin nueva petición).
 * Para ello guardamos el último array de solicitudes en una variable
 * de módulo que pintarTabla() actualiza.
 */
if (ordenSelect) {
    ordenSelect.addEventListener('change', () => {
        if (estado.totalResultados > 0) {
            buscarSolicitudes(1);
        }
    });
}

// Descargar CSV: redirige al endpoint de exportación del backend
if (btnDescargarCsv) {
    btnDescargarCsv.addEventListener('click', descargarCSV);
}


// ─────────────────────────────────────────────────────────────
// AÑOS DISPONIBLES
// Compartido con el buscador de exclusiones (exclusiones.js), que se carga
// después en buscador.html y usa window.rellenarSelectAnios.
// ─────────────────────────────────────────────────────────────

let _promesaAnios = null;

/**
 * aniosConDatos()
 * Las convocatorias que tienen solicitudes cargadas, con su año y su tipo.
 *
 * Se usa GET /estadisticas/ y no GET /convocatorias/ a propósito: la segunda
 * incluye convocatorias ya publicadas pero aún sin resolver —ahora mismo, la
 * de protectoras de 2026— y ofrecer ese año en el filtro llevaría a una
 * búsqueda vacía sin explicar por qué. `por_anio` solo trae años con datos.
 *
 * La promesa se guarda para que las dos tablas de la página no pidan lo mismo
 * dos veces. Si falla, se olvida, para que un fallo puntual de red no deje el
 * filtro vacío durante toda la sesión.
 */
function aniosConDatos() {
    if (!_promesaAnios) {
        _promesaAnios = fetch(`${API_URL}/estadisticas/`)
            .then(r => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
            .then(d => {
                _filasAnios = d.por_anio || [];
                return _filasAnios;
            })
            .catch(err => {
                console.error('No se pudieron leer los años disponibles:', err);
                _promesaAnios = null;
                return [];
            });
    }
    return _promesaAnios;
}

/**
 * rellenarSelectAnios(select, tipo)
 * Rellena un desplegable de años con los que de verdad tienen datos.
 *
 * Los años estaban escritos a mano en buscador.html. Al cargar la convocatoria
 * de entidades locales de 2026 el fallo no dio la cara: la API respondía con
 * sus 1.142 solicitudes, pero en el desplegable no había ninguna opción que
 * eligiera ese año, así que desde la web era como si no existieran.
 *
 * @param {HTMLSelectElement} select
 * @param {string} [tipo] - 'epa' o 'eell' para limitar la lista; vacío, todos.
 */
async function rellenarSelectAnios(select, tipo) {
    if (!select) return;
    const filas = await aniosConDatos();
    const anios = [...new Set(filas
        .filter(f => !tipo || f.tipo === tipo)
        .map(f => f.anio))].sort((a, b) => b - a);
    if (!anios.length) return;   // sin datos, se deja el "Todos" del HTML

    // El valor elegido se conserva: esta función corre antes de restaurar los
    // filtros de la URL, pero también podría llamarse con algo ya elegido.
    const elegido = select.value;
    // Se respeta la primera opción ("Todos"), que no filtra, y se rehace el resto.
    while (select.options.length > 1) select.remove(1);
    anios.forEach(anio => select.add(new Option(anio, anio)));
    if (elegido) select.value = elegido;
}

window.rellenarSelectAnios = rellenarSelectAnios;
// También lo usa el buscador de exclusiones, para saber cuántas desistidas
// hay en la convocatoria que se está mirando: esa tabla no las muestra y sin
// decirlo la cifra de «no subsanaron» se lee incompleta.
window.datosPorAnio = aniosConDatos;


// ─────────────────────────────────────────────────────────────
// INICIALIZACIÓN: restaurar filtros desde la URL al cargar
// ─────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
    // Los años van ANTES de leer la URL: si alguien llega con ?anio=2026 y la
    // opción todavía no existe, asignarla no hace nada y el filtro se pierde
    // sin dar ningún error.
    await rellenarSelectAnios(filtroAnio, '');
    const pagina = cargarFiltrosDesdeUrl();
    if (pagina) buscarSolicitudes(pagina);
});

// Botón Atrás / Adelante del navegador: restaurar filtros
window.addEventListener('popstate', () => {
    const pagina = cargarFiltrosDesdeUrl();
    if (pagina) {
        buscarSolicitudes(pagina);
    } else {
        limpiarFiltros();
    }
});
