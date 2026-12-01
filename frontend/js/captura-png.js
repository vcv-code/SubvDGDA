/**
 * captura-png.js — Fotografiar un trozo de página y descargarlo
 * ──────────────────────────────────────────────────────────────
 * Dos cosas, las dos usadas por más de un sitio:
 *
 *   · `cargarHtml2canvas()` — trae la librería una sola vez, al pedirla.
 *   · `descargarTarjetaPng(elemento, nombre)` — la fotografía y la descarga.
 *
 * POR QUÉ NO BASTA CON `chart.toBase64Image()`
 * Chart.js sabe exportar su lienzo, y durante mucho tiempo los botones «↓ PNG»
 * hacían eso. El resultado era una gráfica **sin título, sin leyenda y sin la
 * nota que dice de qué convocatoria es**: un rosco de colores que no se
 * entiende fuera de la página. Y una imagen se reenvía justo fuera de su
 * página. Ahora se fotografía la tarjeta entera.
 *
 * POR QUÉ LA LIBRERÍA SE PIDE AL PULSAR Y A NUESTRO SERVIDOR
 * html2canvas pesa casi 200 KB y la mayoría de visitas no descargan nada.
 * Y la petición la dispara una persona: mandarla a un CDN en ese momento es
 * contarle a un tercero que alguien está mirando esta página. El fichero ya
 * estaba en assets/vendor, verificado contra el SRI que publica cdnjs.
 */
(function () {

    const RUTA_LIBRERIA = 'assets/vendor/html2canvas.min.js';

    let cargaEnCurso = null;

    /**
     * cargarHtml2canvas()
     * Trae la librería una sola vez y reparte la misma promesa a quien la pida.
     *
     * Si falla se olvida la promesa, igual que hace causas.js con la leyenda:
     * así un corte puntual de red no deja los botones inservibles el resto de
     * la visita.
     *
     * @returns {Promise<Function>}
     */
    function cargarHtml2canvas() {
        if (window.html2canvas) return Promise.resolve(window.html2canvas);
        if (!cargaEnCurso) {
            cargaEnCurso = new Promise((resolver, rechazar) => {
                const script = document.createElement('script');
                script.src = RUTA_LIBRERIA;
                script.onload = () => window.html2canvas
                    ? resolver(window.html2canvas)
                    : rechazar(new Error('la librería cargó pero no se registró'));
                script.onerror = () => {
                    cargaEnCurso = null;
                    rechazar(new Error('no se pudo cargar la librería de imagen'));
                };
                document.head.appendChild(script);
            });
        }
        return cargaEnCurso;
    }

    /**
     * guardarLienzo(lienzo, nombreArchivo)
     * Convierte el lienzo en un fichero y se lo da al navegador.
     */
    function guardarLienzo(lienzo, nombreArchivo) {
        return new Promise((resolver, rechazar) => {
            lienzo.toBlob((blob) => {
                if (!blob) { rechazar(new Error('el navegador no devolvió la imagen')); return; }
                const url = URL.createObjectURL(blob);
                const enlace = document.createElement('a');
                enlace.href = url;
                enlace.download = nombreArchivo;
                document.body.appendChild(enlace);
                enlace.click();
                enlace.remove();
                // Se libera en el siguiente ciclo: revocarla en el mismo deja a
                // algunos navegadores sin llegar a leerla y la descarga sale vacía.
                setTimeout(() => URL.revokeObjectURL(url), 0);
                resolver();
            }, 'image/png');
        });
    }

    /**
     * sustituirLienzos(doc, lienzos)
     * Cambia cada `<canvas>` de la copia por una `<img>` del tamaño que ocupa
     * en pantalla.
     *
     * POR QUÉ
     * Chart.js dibuja en un lienzo cuyo bitmap es el doble de grande que su
     * caja CSS en pantallas de alta densidad —así se ve nítido—, y
     * html2canvas lo copia por su tamaño de bitmap, no por el de la caja. El
     * resultado: el rosco salía al doble y se metía por encima del rótulo de
     * su línea. Y salía bien de todo lo demás, como siempre.
     *
     * Convertido en `<img>` con ancho y alto explícitos, deja de ser un caso
     * especial: es un elemento reemplazado normal y ocupa lo que se le dice.
     * La imagen se saca del lienzo ORIGINAL, no del clonado: un canvas
     * clonado por `cloneNode` viene en blanco, porque lo que se copia es la
     * etiqueta y no lo que hay pintado dentro.
     */
    function sustituirLienzos(doc, lienzos) {
        doc.querySelectorAll('[data-captura-png]').forEach((clon) => {
            const original = lienzos[Number(clon.getAttribute('data-captura-png'))];
            if (!original) return;
            const caja = original.getBoundingClientRect();
            const img = doc.createElement('img');
            img.src = original.toDataURL('image/png');
            img.style.width   = caja.width + 'px';
            img.style.height  = caja.height + 'px';
            img.style.display = 'block';
            clon.replaceWith(img);
        });
    }

    /**
     * descargarTarjetaPng(elemento, nombreArchivo)
     * Fotografía una tarjeta entera —título, gráfico, leyenda y notas— y la
     * descarga.
     *
     * La clase `captura-png--en-foto` se pone ANTES de medir y se quita
     * siempre: esconde los botones (un PNG con un «↓ PNG» dibujado dentro es
     * absurdo) y corrige lo que html2canvas no dibuja igual que el navegador.
     *
     * @param {HTMLElement} elemento      - La tarjeta a fotografiar.
     * @param {string}      nombreArchivo - Nombre del fichero descargado.
     * @returns {Promise<void>}
     */
    const ESCALA = 2;

    async function descargarTarjetaPng(elemento, nombreArchivo) {
        if (!elemento) return;
        const html2canvas = await cargarHtml2canvas();

        elemento.classList.add('captura-png--en-foto');

        // Los lienzos de Chart.js se marcan para poder encontrarlos dentro de
        // la copia: ver el porqué en `sustituirLienzos`.
        const lienzos = [...elemento.querySelectorAll('canvas')];
        lienzos.forEach((c, i) => c.setAttribute('data-captura-png', String(i)));

        // Los gráficos se redibujan al doble de resolución mientras dura la
        // foto.
        //
        // La imagen se compone a `ESCALA` (x2) para que el texto no salga
        // borroso al ampliarla. Pero el lienzo de un gráfico no es texto: es
        // un bitmap, y Chart.js lo dibuja a la resolución de LA PANTALLA de
        // quien mira. En un monitor normal eso es x1, así que al componerlo a
        // x2 se estiraba y las gráficas salían borrosas mientras todo lo
        // demás salía nítido — que es como se notó.
        const graficos = lienzos.map(
            c => (window.Chart && Chart.getChart) ? Chart.getChart(c) : null);
        const dprOriginal = graficos.map(g => g ? g.options.devicePixelRatio : null);
        graficos.forEach((g) => {
            if (!g) return;
            g.options.devicePixelRatio = ESCALA;
            g.resize();
        });
        // Un fotograma para que el navegador llegue a pintarlos antes de medir.
        await new Promise(r => requestAnimationFrame(() => r()));

        try {
            // Se mide con la clase puesta: `scrollHeight` y `offsetWidth`
            // incluyen el padding propio, así que el aire que añade la clase
            // entra en la cuenta sin tener que sumarlo aparte.
            const ancho = Math.ceil(elemento.offsetWidth);
            const alto  = Math.ceil(elemento.scrollHeight);

            const lienzo = await html2canvas(elemento, {
                width: ancho,
                height: alto,
                windowWidth: Math.max(document.documentElement.clientWidth, ancho),
                // x2 para que el texto no salga borroso al ampliar la imagen.
                scale: ESCALA,
                // Sin esto el fondo sale transparente, y un PNG transparente
                // con texto oscuro es ilegible en un chat con tema oscuro,
                // que es justo donde se va a reenviar.
                backgroundColor: '#FFFFFF',
                logging: false,
                useCORS: true,
                onclone: (doc) => sustituirLienzos(doc, lienzos),
            });
            await guardarLienzo(lienzo, nombreArchivo);
        } finally {
            lienzos.forEach(c => c.removeAttribute('data-captura-png'));
            // Se devuelven a la resolución de la pantalla: dejarlos al doble
            // gasta memoria y no se ve mejor.
            graficos.forEach((g, i) => {
                if (!g) return;
                g.options.devicePixelRatio = dprOriginal[i];
                g.resize();
            });
            // Pase lo que pase: si la clase sobreviviera a un error, la
            // tarjeta se quedaría sin sus botones en la página de verdad.
            elemento.classList.remove('captura-png--en-foto');
        }
    }

    window.cargarHtml2canvas    = cargarHtml2canvas;
    window.guardarLienzoPng     = guardarLienzo;
    window.descargarTarjetaPng  = descargarTarjetaPng;

})();
