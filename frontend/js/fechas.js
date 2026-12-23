/* ===================================================================
   fechas.js — las fechas que no deben escribirse a mano

   Dos huecos, el mismo problema: una fecha escrita en el HTML caduca
   sin que falle nada. No da error, no deja hueco, no sale en consola;
   simplemente, a partir de cierto día, la página dice algo que ya no
   es cierto. Es el fallo que da nombre a test_datos_sin_escribir_a_mano.

   1. El año del aviso de copyright, en el pie de las 21 páginas.
      Estaba clavado en «© 2026» y el 1 de enero habría quedado viejo
      de golpe en todo el sitio.

   2. El año y la fecha de consulta del modelo de cita del aviso legal.
      Una referencia bibliográfica necesita un año, y además la fecha
      de consulta correcta es la de QUIEN LEE, no la del servidor: por
      eso sale del navegador y no de la API.

   Si el script no llega a correr, ninguna de las dos cosas queda rota
   ni inventada. El footer conserva el año de respaldo del HTML —el de
   publicación, que es un dato cierto— y la cita dice «s. f.», que es
   lo que la norma APA pone cuando no consta el año.

   No pide nada a la API y no toca nada más de la página.
   =================================================================== */

(function () {
    'use strict';

    var MESES = [
        'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
        'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'
    ];

    /* El año del «©» del pie. Va con querySelectorAll porque alguna
       página podría llegar a tener dos pies (una de error dentro de un
       contenedor, por ejemplo) y uno solo quedaría sin actualizar. */
    function anioDelFooter(hoy) {
        var huecos = document.querySelectorAll('[data-fecha="anio-footer"]');
        for (var i = 0; i < huecos.length; i++) {
            huecos[i].textContent = String(hoy.getFullYear());
        }
    }

    /* El modelo de cita del aviso legal. En el resto de páginas no hay
       nada que rellenar y las dos búsquedas se quedan en nada. */
    function fechasDeLaCita(hoy) {
        var anio = document.querySelector('[data-cita="anio"]');
        if (anio) {
            anio.textContent = String(hoy.getFullYear());
        }

        var consulta = document.querySelector('[data-cita="consulta"]');
        if (consulta) {
            consulta.textContent = 'el ' + hoy.getDate() + ' de ' +
                MESES[hoy.getMonth()] + ' de ' + hoy.getFullYear();
        }
    }

    function ponerFechas() {
        var hoy = new Date();
        anioDelFooter(hoy);
        fechasDeLaCita(hoy);
    }

    /* Con `defer` el script corre antes de DOMContentLoaded, pero se
       comprueba el estado por si algún día se carga de otra manera. */
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', ponerFechas);
    } else {
        ponerFechas();
    }
})();
