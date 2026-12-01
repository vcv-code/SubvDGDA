/**
 * causas.js — La causa de exclusión, en palabras
 * ──────────────────────────────────────────────
 * Traduce el código que guarda cada solicitud al motivo que publicó la
 * resolución. Lo usan el buscador (ficha rápida de entidad) y la ficha
 * completa, así que vive aparte en vez de en uno de los dos.
 *
 * POR QUÉ HACE FALTA
 * El campo `causa_exclusion` llega en cada solicitud de GET /solicitudes/ y
 * durante mucho tiempo no se pintó en ninguna parte salvo en el buscador de
 * exclusiones, que solo muestra las excluidas. Las solicitudes desistidas de
 * 2026 —las primeras que traen motivo— no se veían en todo el sitio.
 *
 * POR QUÉ NO BASTA CON EL CÓDIGO
 * Cada convocatoria numera sus causas a su manera: el «6» de EELL 2026 no es
 * el «6» de 2024. El código solo significa algo junto a su tipo de entidad y
 * su año, y así es como lo sirve GET /solicitudes/causas.
 *
 * Va en una IIFE para no declarar nada en el ámbito global salvo las dos
 * funciones: `solicitudes.js` ya define su propia `API_URL` y declararla otra
 * vez rompería la página entera con un error de sintaxis.
 */
(function () {

    const API_URL = '';

    let leyenda = {};
    let promesa = null;

    /**
     * leyendaCausas()
     * Descarga la leyenda una sola vez y la reparte a quien la pida.
     *
     * Si falla, se olvida la promesa: así un corte puntual de red no deja los
     * motivos sin traducir durante el resto de la visita.
     *
     * @returns {Promise<Object>} { tipo: { año: { código: {motivo, articulo} } } }
     */
    function leyendaCausas() {
        if (!promesa) {
            promesa = fetch(`${API_URL}/solicitudes/causas`)
                .then(r => (r.ok ? r.json() : Promise.reject(new Error(`Error ${r.status}`))))
                .then(d => { leyenda = d || {}; return leyenda; })
                .catch(err => {
                    console.error('No se pudo leer la leyenda de causas:', err);
                    promesa = null;
                    return {};
                });
        }
        return promesa;
    }

    /**
     * textoCausa(solicitud)
     * El motivo en palabras, o null si esa solicitud no tiene causa.
     *
     * Una solicitud puede acumular varias: el campo trae los códigos separados
     * por «;». Un código que no esté en la leyenda se muestra tal cual en vez
     * de omitirse, porque callarlo escondería que falta un dato.
     *
     * @param {Object} s - Solicitud tal como la devuelve GET /solicitudes/
     * @returns {string|null}
     */
    function textoCausa(s) {
        const bruto = s && s.causa_exclusion;
        if (!bruto) return null;
        const tipo = s.convocatoria?.tipo_convoc;
        const anio = String(s.convocatoria?.anio_convocatoria);
        const porAnio = leyenda?.[tipo]?.[anio] || {};
        return bruto.split(';')
            .map(c => c.trim())
            .filter(Boolean)
            .map(c => porAnio[c]?.motivo || `Causa ${c}`)
            .join(' · ');
    }

    /* Aquí vivió `causaHtml`, que devolvía el motivo envuelto en un `<p>`
       para colgarlo bajo el badge de estado en la ficha rápida del modal. Se
       retira porque el modal ya no lo pinta: un motivo del catálogo ocupaba
       seis líneas en una columna estrecha y desfiguraba la fila. Se borra en
       vez de dejarlo por si acaso —una función que no usa nadie se acaba
       usando mal—; el formato de celda, que es el que usa la ficha completa,
       es `causaCelda`. */

    /**
     * causaCelda(solicitud)
     * El motivo escapado para una celda propia, o un guión si no hay.
     *
     * Devuelve texto pelado y no un `<p>`, porque el único sitio donde se
     * pinta el motivo es una celda de la tabla de la ficha completa, y una
     * celda no lleva párrafo dentro. El escapado se hace aquí, y no en quien
     * la llama, para que viva en un solo sitio: es texto de fuera.
     *
     * @param {Object} s - Solicitud tal como la devuelve GET /solicitudes/
     * @returns {string} HTML de celda ya escapado
     */
    function causaCelda(s) {
        const motivo = textoCausa(s);
        if (!motivo) return '—';
        const div = document.createElement('div');
        div.textContent = motivo;
        return div.innerHTML;
    }

    window.leyendaCausas = leyendaCausas;
    window.textoCausa    = textoCausa;
    window.causaCelda    = causaCelda;

})();
