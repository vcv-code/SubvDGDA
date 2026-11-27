/**
 * ficha-png.js — Descargar la ficha de entidad como imagen
 * ─────────────────────────────────────────────────────────
 * Convierte lo que hay dentro de #ficha-captura en un PNG y se lo da al
 * navegador para que lo guarde.
 *
 * PARA QUÉ
 * El historial de una entidad es lo que la gente quiere enseñar: en un
 * mensaje, en un escrito, en una reunión. El CSV del buscador sirve para
 * trabajar con los datos; una imagen sirve para mostrarlos. Hasta ahora la
 * única manera era un pantallazo, que recorta mal y no dice de dónde sale.
 *
 * POR QUÉ LA LIBRERÍA SE CARGA AL PULSAR Y DESDE AQUÍ
 * html2canvas pesa casi 200 KB, y la inmensa mayoría de visitas a una ficha
 * no van a descargar nada. Cargarla en el `<head>` como Chart.js o Leaflet
 * —que sí son la página— castigaría a todo el mundo por una función que usan
 * unos pocos. Se pide al pulsar el botón, una sola vez por visita.
 *
 * Y se pide a NUESTRO servidor, no a un CDN, al revés que las otras dos
 * librerías del proyecto. La diferencia es que aquí la petición la dispara
 * una persona al pulsar: mandar su navegador a un tercero en ese momento es
 * contarle a ese tercero que alguien está mirando esta ficha concreta. El
 * fichero ya estaba en assets/vendor como copia de respaldo, así que no
 * cuesta nada servirlo nosotros. La copia se verificó contra el SRI que
 * publica cdnjs para html2canvas 1.4.1.
 *
 * QUÉ ENTRA EN LA IMAGEN
 * Lo que hay en #ficha-captura y, añadido solo en la copia que se fotografía,
 * un pie con la fuente y la fecha. Ese pie no es decoración: una imagen se
 * reenvía sin su página, y sin él nadie sabe de dónde salen esos datos ni de
 * cuándo son. Los botones quedan fuera del envoltorio a propósito.
 */
(function () {

    /**
     * cargarLibreria()
     * Delega en `captura-png.js`, que es quien tiene el cargador.
     *
     * Esta función tuvo aquí su propia copia hasta que los botones de las
     * gráficas pasaron a fotografiar también su tarjeta y hubo dos cargadores
     * idénticos. Una de las dos copias se habría quedado atrás algún día.
     */
    function cargarLibreria() {
        if (typeof window.cargarHtml2canvas !== 'function') {
            return Promise.reject(new Error('falta captura-png.js'));
        }
        return window.cargarHtml2canvas();
    }

    /** La fecha de hoy en palabras, para el pie de la imagen. */
    function fechaDeHoy() {
        return new Date().toLocaleDateString('es-ES', {
            day: 'numeric', month: 'long', year: 'numeric',
        });
    }

    /**
     * nombreDeArchivo(cif)
     * `ficha-G73912115-2026-11-27.png`.
     *
     * Lleva fecha porque estas fichas cambian: una entidad que hoy figura
     * excluida puede estar concedida tras la resolución definitiva, y dos
     * descargas de la misma entidad no deben pisarse en la carpeta.
     */
    function nombreDeArchivo(cif) {
        const d = new Date();
        const iso = [d.getFullYear(),
                     String(d.getMonth() + 1).padStart(2, '0'),
                     String(d.getDate()).padStart(2, '0')].join('-');
        const limpio = (cif || 'entidad').replace(/[^A-Za-z0-9]/g, '');
        return `ficha-${limpio}-${iso}.png`;
    }

    /**
     * ponerPie(zona)
     * Añade la procedencia al final de la ficha y devuelve el elemento, para
     * poder quitarlo después.
     *
     * POR QUÉ SE AÑADE A LA PÁGINA Y NO A LA COPIA
     * Antes se añadía en `onclone`, sobre el clon. Parecía más limpio y estaba
     * mal: html2canvas fija el alto del lienzo con las OPCIONES, antes de tocar
     * el clon, así que el pie se dibujaba fuera del papel y la imagen salía con
     * la última línea cortada por la mitad. Y perfecta en todo lo demás, que es
     * lo peor que puede pasar.
     *
     * Puesto en la página antes de medir, el alto ya lo incluye. Se ve un
     * instante al final de la ficha mientras el botón dice «Generando…», y se
     * quita siempre, también si la captura falla.
     */
    function ponerPie(zona) {
        const nombre = (document.getElementById('entidad-nombre') || {}).textContent || '';
        const pie = document.createElement('p');
        pie.className = 'ficha-captura__pie';
        pie.textContent =
            `${nombre.trim()} · Datos oficiales de la BDNS y del Ministerio de `
            + `Derechos Sociales · ${location.host} · consultado el ${fechaDeHoy()}`;
        zona.appendChild(pie);
        return pie;
    }

    /** Mensaje de error bajo los botones; se borra al volver a intentarlo. */
    function avisar(texto) {
        const aviso = document.getElementById('png-aviso');
        if (!aviso) return;
        aviso.textContent = texto;
        aviso.hidden = !texto;
    }

    async function descargar(boton) {
        const zona = document.getElementById('ficha-captura');
        if (!zona) return;

        const textoOriginal = boton.textContent;
        boton.disabled = true;
        boton.setAttribute('aria-busy', 'true');
        boton.textContent = 'Generando…';
        avisar('');

        let pie = null;
        try {
            const html2canvas = await cargarLibreria();

            // El orden importa: primero la clase de captura y el pie, y solo
            // DESPUÉS se mide. html2canvas fija el tamaño del lienzo con las
            // opciones, antes de tocar el clon, así que todo lo que vaya a
            // salir tiene que estar puesto —y medido— para entonces.
            zona.classList.add('ficha-captura--en-foto');
            pie = ponerPie(zona);

            // Las tablas de la ficha hacen scroll horizontal cuando no caben:
            // `.tabla-wrapper` y `.tabla-scroll` llevan `overflow-x: auto`.
            // html2canvas fotografía lo que se ve, así que en una ventana
            // estrecha el PNG sale con la última columna cortada —y sale bien,
            // sin aviso ninguno: solo falta una columna—. Se mide lo que de
            // verdad ocupan las tablas y se captura con ese ancho.
            //
            // Cuando todo cabe, `scrollWidth` es el ancho normal y esto no
            // cambia nada: el camino de siempre queda igual.
            const anchos = [...zona.querySelectorAll('.tabla-wrapper, .tabla-scroll')]
                .map(caja => caja.scrollWidth);
            const anchoNecesario = Math.ceil(Math.max(zona.offsetWidth, 0, ...anchos));
            const altoNecesario  = Math.ceil(zona.scrollHeight);

            const lienzo = await html2canvas(zona, {
                width:  anchoNecesario,
                height: altoNecesario,
                windowWidth: Math.max(document.documentElement.clientWidth, anchoNecesario),
                // x2 para que el texto no salga borroso al ampliar la imagen
                // o al verla en una pantalla de alta densidad.
                scale: 2,
                // Sin esto el fondo sale transparente, y un PNG transparente
                // con texto oscuro es ilegible en cualquier chat con tema
                // oscuro: justo donde se va a reenviar.
                backgroundColor: '#FFFFFF',
                logging: false,
                useCORS: true,
                onclone: (doc) => {
                    // El ancho va en línea porque es un número medido en
                    // tiempo de ejecución y no cabe en una hoja de estilos.
                    const copia = doc.getElementById('ficha-captura');
                    if (copia) copia.style.width = anchoNecesario + 'px';
                },
            });

            const blob = await new Promise(r => lienzo.toBlob(r, 'image/png'));
            if (!blob) throw new Error('el navegador no devolvió la imagen');

            const cif = (document.getElementById('entidad-cif') || {}).textContent || '';
            const url = URL.createObjectURL(blob);
            const enlace = document.createElement('a');
            enlace.href = url;
            enlace.download = nombreDeArchivo(cif.trim());
            document.body.appendChild(enlace);
            enlace.click();
            enlace.remove();
            // Se libera en el siguiente ciclo: revocarla en el mismo deja a
            // algunos navegadores sin llegar a leerla y la descarga sale vacía.
            setTimeout(() => URL.revokeObjectURL(url), 0);

        } catch (err) {
            console.error('No se pudo generar la imagen:', err);
            avisar('No se ha podido generar la imagen. Puedes volver a intentarlo '
                 + 'o hacer una captura de pantalla.');
        } finally {
            // La página tiene que quedar como estaba pase lo que pase: si el
            // pie o la clase sobrevivieran a un error, la ficha se quedaría
            // con un pie de imagen puesto y las tablas sin su scroll.
            if (pie) pie.remove();
            zona.classList.remove('ficha-captura--en-foto');
            boton.disabled = false;
            boton.removeAttribute('aria-busy');
            boton.textContent = textoOriginal;
        }
    }

    // El botón aparece cuando entidad.js avisa de que ya ha pintado algo. Se
    // hace con un evento y no mirando el DOM cada poco porque la ficha tarda
    // lo que tarde la API, y un botón que ofrece descargar una página todavía
    // vacía descarga una página vacía.
    document.addEventListener('ficha-lista', () => {
        const boton = document.getElementById('btn-descargar-png');
        if (!boton) return;
        boton.hidden = false;
        boton.addEventListener('click', () => descargar(boton));
    }, { once: true });

})();
