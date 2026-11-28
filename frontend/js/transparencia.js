/**
 * transparencia.js — La cifra de lo que nunca llegó a la BDNS
 * ────────────────────────────────────────────────────────────
 * Lo único dinámico de transparencia.html: cuántas concesiones —y cuánto
 * dinero— no se comunicaron nunca a la Base de Datos Nacional de Subvenciones.
 *
 * POR QUÉ VIVE AQUÍ Y NO EN home.js
 * Este bloque estaba al final de la portada y se lo llevó transparencia.html.
 * La cifra la calculaba `home.js` de paso, aprovechando que ya pedía
 * `/estadisticas/resumen-convocatorias` para la tabla de resumen. Esa tabla se
 * quedó en la portada y el bloque se fue, así que cada página pide lo suyo.
 *
 * Es la misma petición dos veces en dos páginas distintas, no dos veces en la
 * misma: aquí no hay tabla que pintar y en la portada no hay cifra.
 *
 * POR QUÉ NO SE ESCRIBE A MANO
 * Para que se actualice sola cuando entren las resoluciones de 2026. Una cifra
 * de esta gravedad escrita a mano envejece sin avisar, y además crece: cada
 * convocatoria que la DGDA no comunica la engorda.
 */
(function () {

    const API_URL = '';

    /**
     * La ÚNICA convocatoria de la DGDA cuyas concesiones están comunicadas a la
     * Base de Datos Nacional de Subvenciones: la de 2022, dadas de alta el 14 de
     * febrero de 2023 (592 concesiones, convocatoria nº 645245).
     *
     * Es un hecho sobre la BDNS, no sobre nuestra base de datos, así que no puede
     * salir de la API: va aquí declarado en un solo sitio. Comprobado el 13 de
     * septiembre de 2026 preguntando a la API de la BDNS por las 19 convocatorias
     * de la Dirección General una a una, y descartado que estén registradas en
     * otro sitio (`/minimis/busqueda` y `/ayudasestado/busqueda` devuelven 0).
     * Vuelto a comprobar el 27 de noviembre de 2026, con el mismo resultado.
     *
     * Para rehacer la comprobación:
     *   curl "https://www.infosubvenciones.es/bdnstrans/api/concesiones/busqueda\
     *         ?vpd=GE&pageSize=1&numeroConvocatoria=<nº>"
     * y mirar `totalElements`. OJO: el parámetro es `numeroConvocatoria`; los
     * nombres parecidos no dan error, se ignoran y devuelven toda España.
     *
     * Si algún día la DGDA comunica otro año, hay que añadirlo a esta lista.
     */
    const CONVOCATORIAS_EN_BDNS = [
        { tipo: 'epa', anio: 2022 }
    ];

    /**
     * pintarCifraBdns(datos)
     * Cuántas concesiones —y cuánto dinero— nunca llegaron a la BDNS.
     *
     * El bloque nace oculto y solo aparece si el cálculo sale: un dato de esta
     * gravedad en blanco o a medias sería peor que no mostrarlo.
     *
     * @param {Object} datos - Respuesta de /estadisticas/resumen-convocatorias
     */
    function pintarCifraBdns(datos) {
        const caja = document.getElementById('bdns-cifra');
        const hueco = document.getElementById('bdns-cifra-num');
        if (!caja || !hueco || !datos || !Array.isArray(datos.filas)) return;

        const comunicada = (fila) => CONVOCATORIAS_EN_BDNS.some(
            (c) => c.tipo === fila.tipo && c.anio === fila.anio
        );

        let concesiones = 0;
        let importe = 0;
        for (const fila of datos.filas) {
            if (comunicada(fila)) continue;
            concesiones += fila.concedidas || 0;
            importe += fila.importe_total || 0;
        }
        if (concesiones === 0) return;

        const euros = new Intl.NumberFormat('es-ES', {
            style: 'currency', currency: 'EUR', maximumFractionDigits: 0
        }).format(importe);

        // `useGrouping: 'always'`: en español los números de cuatro cifras van
        // sin punto de millar, así que saldría «2030 concesiones» y, rodeado de
        // años (2022, 2023…), se lee un instante como si fuera uno más. Aquí se
        // fuerza el punto solo en este dato.
        const numero = new Intl.NumberFormat('es-ES', {
            useGrouping: 'always', maximumFractionDigits: 0
        }).format(concesiones);

        hueco.textContent = `${numero} concesiones y ${euros}`;
        caja.hidden = false;
    }

    /**
     * Si la petición falla, el bloque se queda oculto y la página sigue
     * entera: todo lo demás de transparencia.html es texto fijo. No se pinta
     * ningún mensaje de error porque no hay nada que reintentar y un aviso
     * rojo en medio de un texto legal despista más de lo que informa.
     */
    async function cargar() {
        if (!document.getElementById('bdns-cifra')) return;
        try {
            const respuesta = await fetch(`${API_URL}/estadisticas/resumen-convocatorias`);
            if (!respuesta.ok) throw new Error(`Error ${respuesta.status}`);
            pintarCifraBdns(await respuesta.json());
        } catch (error) {
            console.error('No se pudo calcular la cifra de la BDNS:', error);
        }
    }

    document.addEventListener('DOMContentLoaded', cargar);

})();
