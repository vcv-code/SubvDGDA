# Patrones JavaScript del frontend

Decisiones y patrones de implementación utilizados en el frontend vanilla del proyecto.

→ Ver también: [Especificaciones del frontend](especificaciones-frontend.md) · [Diseño](diseño.md)

---

## Arquitectura general

Un archivo JS por página, sin bundler ni framework. Cada archivo se carga solo en la página que lo necesita. No hay estado global compartido entre páginas — todo el estado vive en la URL (filtros) o en `localStorage` (tokens).

La excepción son unos pocos **módulos compartidos** que sí cargan varias páginas: `navbar.js` y `scroll-arriba.js` en todas, `utils.js` en los formularios con contraseña, y `causas.js` en el buscador y en la ficha de entidad. Se escriben dentro de una IIFE y exponen lo justo en `window`, por dos motivos:

- **No chocar con las constantes de los demás.** `solicitudes.js` declara `const API_URL` en el ámbito global. Un segundo fichero que la declarase otra vez no daría un error discreto: rompería la página entera con un `SyntaxError`.
- **No duplicar la lógica.** Si el mismo cálculo vive en dos ficheros, tarde o temprano uno de los dos se queda atrás y nadie lo nota.

El orden de las etiquetas `<script defer>` importa: se ejecutan en el orden del documento, así que un módulo compartido va **antes** de quien lo usa. Quien lo consume comprueba `typeof window.loQueSea === 'function'` antes de llamarlo, para que la página siga funcionando si algún día se carga sin él.

---

## URLSearchParams — filtros en la URL

`URLSearchParams` es el objeto nativo del navegador para leer y escribir los parámetros de la URL (la parte después del `?`).

**Leer parámetros al cargar la página:**

```javascript
const params = new URLSearchParams(window.location.search);
const tipo   = params.get('tipo')  ?? 'epa';   // null → 'epa'
const anio   = params.get('anio')  ?? '';
const pagina = parseInt(params.get('pagina') ?? '1', 10);
```

**Escribir parámetros al aplicar filtros:**

```javascript
const params = new URLSearchParams();
if (tipo)   params.set('tipo', tipo);
if (anio)   params.set('anio', anio);
if (pagina > 1) params.set('pagina', pagina);

const qs = params.toString(); // "tipo=epa&anio=2025&pagina=2"
```

Esto permite que la URL refleje siempre el estado de los filtros. Si el usuario copia la URL y la abre en otra pestaña, ve exactamente los mismos resultados.

---

## history.replaceState — URL sin recarga

`history.replaceState` actualiza la URL en la barra del navegador **sin recargar la página** y **sin añadir una entrada al historial**.

```javascript
const qs = params.toString();
history.replaceState({}, '', qs ? `?${qs}` : window.location.pathname);
```

**Por qué `replaceState` y no `pushState`:**

| | `pushState` | `replaceState` |
|---|---|---|
| Efecto | Añade entrada al historial | Reemplaza la entrada actual |
| Botón "Atrás" | Va a la URL anterior de la app | Va a la página anterior del navegador |
| Problema | Al aplicar filtros y pulsar "Atrás", el usuario tiene que pulsar varias veces para salir | Pulsar "Atrás" lleva directamente a la página anterior |

En el buscador, cada cambio de filtro actualiza la URL con `replaceState`. Si se usara `pushState`, aplicar 3 filtros crearía 3 entradas en el historial, y el usuario tendría que pulsar "Atrás" 4 veces para salir del buscador.

**Por qué no `window.location = "?params"`:**
`window.location` provoca recarga completa de la página, que perdería el estado del DOM, resetearía el formulario y haría una nueva petición de red. `history.replaceState` solo cambia la URL sin ningún efecto secundario.

---

## fetch con async/await

Todas las llamadas a la API usan `fetch` con `async/await`. El patrón estándar del proyecto:

```javascript
async function cargarDatos() {
    try {
        const r = await fetch(`${API_URL}/solicitudes/?tipo=epa`);
        if (!r.ok) throw new Error(`Error ${r.status}`);  // siempre comprobar r.ok
        const datos = await r.json();
        // usar datos...
    } catch (err) {
        console.error('Error cargando datos:', err);
        // mostrar mensaje de error al usuario
    }
}
```

**Por qué comprobar `r.ok` antes de `.json()`:** `fetch` solo lanza excepción en errores de red (sin conexión). Un 404 o 500 del servidor NO lanza excepción — devuelve una respuesta con `ok: false`. Si se llama a `.json()` sin comprobar `r.ok`, se parsea el JSON de error del backend como si fueran datos válidos, lo que produce bugs silenciosos.

---

## Optional chaining `?.` y nullish coalescing `??`

**Optional chaining (`?.`):** accede a propiedades que podrían no existir sin lanzar `TypeError`.

```javascript
// Sin optional chaining — lanza TypeError si representante es null
const nombre = datos.representante.nombre;

// Con optional chaining — devuelve undefined si representante es null/undefined
const nombre = datos.representante?.nombre;

// Útil en cadenas largas
const ciudad = datos.entidad?.direccion?.municipio?.nombre;
```

**Nullish coalescing (`??`):** valor por defecto solo cuando el resultado es `null` o `undefined` (a diferencia de `||`, que también activa con `0`, `''` o `false`).

```javascript
const importe = datos.importe ?? 0;      // 0 si null/undefined
const nombre  = datos.nombre  ?? 'N/D';  // 'N/D' si null/undefined

// Diferencia con ||:
const pagina = params.get('pagina') || 1;   // malo: '0' → 1 (0 es falsy)
const pagina = params.get('pagina') ?? 1;   // bueno: solo null/undefined → 1
```

---

## Autenticación en el cliente

Las páginas protegidas (`privado.html`, `exclusivo.html`, `admin.html`) verifican el token al cargar con este patrón:

```javascript
async function verificarAcceso() {
    let token = localStorage.getItem('access_token');

    // Intentar renovar si no hay token o está caducado
    if (!token || tokenCaducado(token)) {
        const nuevoToken = await renovarToken();
        if (!nuevoToken) {
            window.location.href = 'login.html';
            return null;
        }
        token = nuevoToken;
    }

    // Verificar rol con el backend
    const perfil = await fetch(`${API_URL}/privado/perfil`, {
        headers: { 'Authorization': `Bearer ${token}` }
    });
    if (!perfil.ok) {
        window.location.href = 'login.html';
        return null;
    }
    return { token, perfil: await perfil.json() };
}
```

**Por qué verificar con el backend y no solo leer el JWT:** el JWT puede ser válido (firma correcta, no caducado) pero el usuario puede haber sido desactivado por un admin en ese tiempo. La verificación con `/privado/perfil` siempre refleja el estado actual de la BD. Si el usuario está desactivado, el backend devuelve 403.

**Navbar dinámico:** `navbar.js` detecta el token en `localStorage` y **añade** "Mi perfil", "Exclusivo" y "Cerrar sesión" al final del menú, sin hacer ninguna petición al servidor. Es solo lectura del `localStorage` — rápido y sin latencia.

Antes *sustituía* el botón "Acceder" del navbar. Al retirarse ese botón (el acceso vive ahora en el pie), no quedaba nada que sustituir y quien iniciaba sesión se quedaba sin controles. Las páginas que traen los suyos escritos en el HTML, como `admin.html`, se detectan por el `id="btn-cerrar-sesion"` y se dejan intactas para no duplicarlos.

**Botón "volver arriba":** `scroll-arriba.js` es el otro componente compartido entre páginas (excepción a la regla "un JS por página"). Inyecta un botón flotante fijo que solo se muestra al superar 600px de scroll, así que en las páginas cortas nunca aparece aunque el script esté cargado. El listener de scroll es `passive` y agrupa el cálculo en un `requestAnimationFrame` para no penalizar el desplazamiento.

---

## Nada de listas escritas a mano con datos que cambian

Los desplegables y las condiciones que dependen de qué hay en la base **se construyen desde la API**, nunca escribiendo los valores en el HTML o en el JS.

No es una preferencia de estilo: es que el fallo **no da la cara**. Al cargar la convocatoria de entidades locales de 2026, la base tenía sus 1.142 solicitudes y `GET /solicitudes/?anio=2026` respondía perfectamente, pero el desplegable de años iba escrito a mano hasta 2025. No hubo error, ni tabla vacía, ni aviso: simplemente no existía la opción, y desde la web era como si los datos no estuvieran.

Y había una segunda lista, peor, dentro de `actualizarFiltrosCondicionales()`:

```javascript
// MAL: al elegir «Entidades locales» esto ocultaba 2026, y si ya estaba
// elegido lo borraba solo. La combinación EELL + 2026 era imposible.
const aniosEell = ['2023', '2024', '2025'];

// BIEN: los años salen de los datos
const aniosEell = aniosDeTipo('eell');
```

Reglas que salieron de ahí:

- **La fuente son los años CON DATOS** (`por_anio` de `GET /estadisticas/`), no las convocatorias publicadas (`GET /convocatorias/`). La segunda incluye convocatorias aún sin resolver, y ofrecer ese año llevaría a una búsqueda vacía sin explicar por qué.
- **Rellenar antes de leer la URL.** Si alguien llega con `?anio=2026` y la opción todavía no existe, asignar ese valor al `select` no hace nada ni lanza: el filtro se pierde en silencio.
- **Sin datos, no se oculta ni se borra nada.** Si la petición falla, mejor un filtro de más que perderle a alguien el año que había elegido.
- **Cuando la regla es un umbral, se escribe como umbral.** La línea de subvención de EPA se desglosa «de 2024 en adelante» (`Number(anio) >= 2024`), no con una lista que haya que ampliar cada convocatoria.

Lo vigila `tests/test_filtros_anio_dinamicos.py`, que prohíbe listas literales de años tanto en el HTML como en el JS.

### El caso hermano: el texto que explica un dato dinámico

Lo mismo pasa, y es más difícil de ver, cuando **la cifra se pinta desde la API y su explicación va escrita a mano**. No hay lista literal que buscar: el código está bien y aun así la página se contradice.

Al cargar 2026, en la página de EELL se descuadraron **tres** textos a la vez, ninguno con el menor error en consola:

| Texto a mano | Widget que se actualiza solo | Cómo quedó |
|---|---|---|
| Nota del asterisco de entidades recurrentes | KPI `entidades_repiten` | KPI «14», frase «solo 5 de 150» |
| Modal «Exclusiones EELL por año» | Una barra más por convocatoria | «se han disparado» con 2026 bajando a la vista |
| Modal «Causas de exclusión más frecuentes» | **El año lo elige la API** (`causas_anio`) | Gráfica de 2026, texto de 2025 entero |
| Modal de causas de **EPA** | El mismo `causas_anio` | Cazado antes de que saliera la definitiva de 2026; el texto decía «En 2025…» |

El tercero es el peligroso, porque **nadie tiene que tocar nada** para que se desplace: la gráfica muestra siempre la última convocatoria con exclusiones, así que el texto envejece solo. Y un texto que explica cifras distintas de las dibujadas es peor que no tener texto.

Lo que se hace al respecto:

- **Un comentario de mantenimiento pegado al texto**, con «Última actualización: …», no en la cabecera del fichero. Donde se edita.
- **Nombrar el año en la primera frase.** Si el texto se queda atrasado, se ve a simple vista en vez de colar.
- **Un test que compare el texto con los datos**, no con el calendario: `tests/test_conclusiones_exclusiones_eell.py` exige que estén todos los años con su cifra, que el modal de causas nombre el año que pinta la gráfica, y que no se afirme crecimiento sostenido si el último año baja.
- Si el texto no aporta nada que no se deduzca del dato, **mejor generarlo** desde la API, como hace el bloque «Admitidas, pero sin presupuesto» (que además solo afirma que la proporción crece si de verdad crece).

### Un aviso con un plazo caduca dos veces, no una

El aviso de la propuesta provisional de EPA 2026 anunciaba el plazo de alegaciones en presente:

> …las entidades tienen **diez días hábiles** desde el día siguiente a su publicación para alegar. Se publicó el 4 de noviembre, así que el plazo vence el **miércoles 18 de noviembre de 2026**.

Siguió diciéndolo **nueve días después de vencer**, en producción. El comentario de mantenimiento que llevaba al lado avisaba de lo otro —retirar el aviso cuando salga la definitiva—, así que se cumplió lo que decía y aun así la página mintió.

La lección: un aviso con fecha tiene **dos** vencimientos, y el primero llega mucho antes. Lo que se hace:

- **Redactarlo en pasado en cuanto se pueda.** «El plazo terminó el 18 de noviembre» no hay que mantenerlo nunca más.
- Si tiene que ir en presente, **anotar en el comentario la fecha en la que hay que volver**, no solo el suceso.
- Y un test que **sí mira el calendario**, por una vez: `test_el_aviso_no_anuncia_un_plazo_que_ya_venció` busca «vence/termina el \<fecha\>» y falla si esa fecha ya pasó. Los demás tests de ese fichero miran los datos a propósito, y por eso ninguno lo vio: la convocatoria seguía sin resolver, los datos no habían cambiado.

Detalle de implementación que importa: el test **quita las etiquetas antes de buscar**. La primera versión no lo hacía y daba verde contra el texto que acababa de fallar, porque el `<strong>` empezaba justo entre «vence el» y el día de la semana. Un test de regresión hay que probarlo contra el fallo que dice cazar.

### Un identificador se escribe como se busca

Las listas de expedientes fuera de plazo reproducían el formato de cada fuente: los de 2024 con barra (`EXP2024/007231`) y los de 2023 sin ella (`EXP2023008825`), porque así venían en la respuesta de transparencia. Había incluso un test que fijaba esa diferencia como intencionada.

El efecto no se vio hasta comprobarlo: **pegados en el buscador de esta misma web, los cinco de 2023 devolvían cero resultados.** En la base —y en la resolución— el formato lleva barra. Son los mismos cinco expedientes, uno a uno, con los mismos ayuntamientos.

Conclusión: la fidelidad a la fuente no gana a que el número lleve a algún sitio. Si en la página aparece un identificador que alguien puede copiar, va **en el formato que funciona en el buscador**, y la diferencia con el original se explica en el comentario, no en la pantalla.

### Un eje con límites a mano se rompe con los datos del año siguiente

La gráfica de top beneficiarios de EPA tenía el eje fijado así:

```js
x: { min: 7000, max: 8500, ticks: { stepSize: 500 } }
```

Medido a ojo para los datos de 2025. Dos problemas: con cualquier otro reparto las barras se salen del rango o se aplastan, y **un eje truncado exagera**: 410 € de diferencia entre la primera y la quinta se veían como barras de longitud muy distinta cuando el importe de EPA está topado y todas rondan el máximo.

Regla: `beginAtZero: true` y que Chart.js calcule la escala. Si hay que acotar, se acota **desde los datos**, nunca con un número escrito.

### Dos desplegables que filtran lo mismo tienen que ofrecer lo mismo

`buscador.html` tiene dos filtros de CCAA, el del buscador general y el del de exclusiones. Las dos listas están escritas en el HTML (pendiente de un endpoint que las dé) y **habían divergido**: al de exclusiones le faltaban Ceuta y Melilla, y hay una solicitud excluida en Ceuta que no se podía filtrar.

Mientras la lista siga a mano, el test no compara contra lo que hoy tiene datos, sino contra **las 19 comunidades y ciudades autónomas**: comparar contra los datos actuales dejaría pasar el caso real, que es el primer ayuntamiento de una comunidad que falte.

### Una cifra grande necesita una referencia, y la referencia también se calcula

«16,8 M€» puesto solo en un KPI no informa de nada: un importe de ocho cifras
se lee como un dineral, y en este caso son seis años, dos líneas de ayuda y
toda España. Debajo va ahora la escala que falta —«unos 6 céntimos por
habitante al año, el 0,0005 % del gasto del Estado»— y la tarjeta deja de
insinuar lo que no dicen los datos.

Tres decisiones que conviene no rehacer:

1. **La frase entera se genera** (`referenciaDeEscala` en `home.js`),
   cantidad y periodo. Escrita a mano envejecería al revés que el resto de la
   página: el número grande de al lado crece solo cada convocatoria y la
   referencia se quedaría quieta. Una referencia desfasada es peor que ninguna.
2. **Si la frase dice «al año», hay que dividir de verdad — y descartar el
   año que va a medias.** Son dos trampas en la misma línea y ninguna da
   error. La primera: 16,8 M€ entre la población dan 34 céntimos, pero eso es
   el total de seis años; al año son 6. Anunciado «al año» sin dividir, la
   página multiplica por seis el esfuerzo público y **no chirría nada**: la
   cifra es creíble y el orden de magnitud también. La segunda es más sutil y
   tiene dirección: 2026 solo trae entidades locales, así que repartir seis
   años de dinero entre seis años **rebaja** la media de 6,0 a 5,6 céntimos, y
   rebajarla es justo lo que le conviene a la frase. Por eso se usan solo los
   años cerrados, con el mismo `aniosIncompletos()` que evita que la gráfica de
   importes dibuje una caída que no ha ocurrido. Hoy las dos cuentas redondean
   igual; el día que no lo hagan, la buena es la de los años cerrados.

   El porcentaje se libra de todo esto: sale igual por año que sobre el
   periodo, porque los años están arriba y abajo de la división y se cancelan.
   Es lo que permite decir «al año» de las dos cifras en la misma frase.
3. **En céntimos por debajo de un euro.** «0,34 €» hay que traducirlo
   mentalmente; «34 céntimos» no.
4. **El porcentaje, a una cifra significativa.** «Los presupuestos del Estado»
   no es un número, son varios agregados, y el cuarto decimal cambia según
   cuál se tome: con 500.000 millones sale 0,0006 % y con 700.000, 0,0004 %.
   Escribir «0,00048 %» sería inventar una precisión que el dato no tiene.

Los dos números de fuera que entran en el cálculo —la población (INE) y el
gasto consolidado de los PGE— van con su fuente y su comentario de
mantenimiento en el código, como las cifras de sector de `metodo-cer.html`. Lo
traicionero de los dos es que una errata de un cero no se ve: con diez veces
menos población la web diría «3,38 € por habitante» con el mismo aplomo. Por
eso hay tests del **orden de magnitud**, no solo de que la constante exista.

Un aviso que vale la pena dejar escrito: los ceros de un porcentaje así se
cuentan mal con una facilidad que asusta. Al proponer esta línea se escribió
«0,000005 %», cien veces menos que el 0,0005 % real, y ni quien lo escribió ni
quien lo leyó lo notó a simple vista. Si la cifra se toca alguna vez, se
recalcula; no se copia de un texto anterior.

### Una columna vacía no informa de nada, y ocupa igual

Las fichas de entidad —la rápida del modal y la completa— llevaban siempre
columna de importe. La mayoría de entidades del buscador **no ha recibido
nunca nada**: excluidas, desistidas o no beneficiarias año tras año. La
columna salía entera de guiones, y un guión repetido cinco veces no dice «no
hubo dinero», lo dice la etiqueta de estado de cada fila. Lo que hacía la
columna era ocupar sitio para mostrar la ausencia de un dato.

Ahora cada vista decide sus columnas a partir de lo que esa entidad tiene:

| Columna | Cuándo sale |
|---------|-------------|
| Importe | Si alguna solicitud de la entidad lleva importe |
| Motivo (solo ficha completa) | Si alguna lleva causa de exclusión |

No son excluyentes: una entidad con años concedidos y años excluidos —las
hay— saca las dos.

**El motivo se ve en la ficha completa y en ningún sitio estrecho.** Ha
costado tres intentos y los tres fallaron por lo mismo: es texto del catálogo
oficial, largo y en prosa —«Copia digitalizada de la tarjeta de identificación
fiscal definitiva: Presentada, pero no definitiva»— y en una columna estrecha
ocupa seis líneas y deja una fila midiendo lo que las otras tres juntas.

| Intento | Qué pasó |
|---------|----------|
| En la tabla de resultados del buscador | Filas de alturas distintas y una columna muy cargada |
| Colgado bajo el estado en el modal | Lo mismo, y además el modal es el vistazo previo, no el detalle |
| En columna propia en la ficha completa | Cabe. Esta se queda |

La regla que sale de ahí: **el vistazo previo enseña qué pasó, la ficha
completa enseña por qué**. El modal muestra el badge de estado y nada más, y
quien quiera el porqué tiene «Ver página completa» a un clic.

Al quedarse el motivo en un solo sitio, `causaHtml` —la variante envuelta en
`<p>`— se quedó sin usuarios y se retiró, junto con su clase CSS. `causas.js`
expone ahora `causaCelda`, y el escapado sigue viviendo ahí: el motivo es
texto de fuera, y repartir funciones de escapar es la manera de que un día una
se quede sin escapar y nadie lo note.

**Lo que hay que vigilar al tocar esto** es que la cabecera y las celdas
decidan a la vez. Una cabecera fija en el HTML con celdas condicionales en el
JS no da error en ninguna parte: solo deja cinco encabezados sobre cuatro
columnas y corre todos los datos una casilla. Por eso las dos cabeceras las
escribe el JS, y por eso hay tests que exigen que la condición aparezca al
menos dos veces en cada fichero.

Efecto colateral bueno: en móvil, donde `.tabla-wrapper` convierte la tabla en
tarjetas, desaparecen las líneas «Importe: —», que eran las más inútiles de la
tarjeta.

### Fotografiar un trozo de página: lo que sale mal sin avisar

La ficha de entidad se descarga como PNG (`ficha-png.js`, con html2canvas).
Una descarga rota se nota enseguida; lo peligroso de esto es que **sale bien y
está mal**. Los cuatro casos, por si vuelven:

| Qué pasa | Cómo se ve |
|----------|------------|
| Los botones dentro de la zona capturada | El PNG lleva dibujado un «← Volver al buscador» |
| La tabla hace scroll horizontal (`overflow-x: auto`) | La imagen sale perfecta, con una columna de menos |
| Fondo transparente | Ilegible en cualquier chat con tema oscuro, que es donde se reenvía |
| Sin pie de procedencia | La imagen circula sin decir de dónde salen los datos ni de cuándo son |
| El pie añadido en `onclone` | html2canvas fija el alto **antes** de tocar el clon: la última línea sale partida |
| Badges `inline-block` con `padding` vertical | El texto sale fuera de la pastilla, abajo y a la derecha |
| El margen entre un párrafo y la tabla siguiente | La tabla se dibuja encima y tapa media línea de texto |

Los tres últimos comparten causa —html2canvas no dibuja igual que el
navegador— y comparten remedio: un **modo foto** (`.ficha-captura--en-foto`)
que se pone justo antes de medir y se quita **siempre** en el `finally`. Dos
reglas de ese modo merecen recordarse porque no son evidentes:

- Un `inline-block` con `padding` vertical y sin `line-height` propio tiene dos
  cajas distintas, la del elemento y la de línea. El navegador las concilia;
  html2canvas pinta el fondo con una y el texto con la otra. Se arregla dándole
  `height` y `line-height` iguales y dejando el padding solo horizontal.
- Los márgenes entre hermanos no sobreviven al dibujado; el mismo hueco puesto
  como `padding` sí, porque forma parte de la caja del propio elemento.

Y el orden importa: la clase y el pie se ponen **antes** de medir, porque
html2canvas fija el tamaño del lienzo con las opciones y `onclone` llega tarde.

**Un quinto, que no es de la imagen sino del orden de los `<script>`:**
`ficha-png.js` escucha el evento `ficha-lista` que dispara `entidad.js`. Va
cargado **antes**. Si fuera después y el aviso llegara primero, el botón no
aparecería nunca: ni error, ni consola, ni nada. Un oyente que llega tarde no
se queja.

La librería se pide **al pulsar y a nuestro servidor**, al revés que Chart.js
y Leaflet. Son 200 KB para algo que casi nadie usa, y esa petición la dispara
una persona: mandarla a un CDN en ese momento es contarle a un tercero que
alguien está mirando esta ficha concreta. La copia de `assets/vendor` ya
existía como respaldo, y se verificó contra el SRI que publica cdnjs.

### Un color significa lo mismo en toda la web

Los cuatro estados de una solicitud tienen color propio, y está definido **una sola vez**, en las variables `--estado-*` del CSS:

```css
--estado-concedida:       #2E7D32;   /* verde */
--estado-no-beneficiaria: #B45309;   /* ámbar */
--estado-excluida:        #C62828;   /* rojo  */
--estado-desistida:       #6B7280;   /* gris  */
```

De ahí los toman los badges del buscador, los chips y —desde noviembre de 2026— las gráficas. El JavaScript **no copia el hexadecimal**:

```javascript
const _raiz = getComputedStyle(document.documentElement);
function colorEstado(nombre, respaldo) {
    return _raiz.getPropertyValue(`--estado-${nombre}`).trim() || respaldo;
}
const COLOR_EXCLUIDA = colorEstado('excluida', '#C62828');
```

El respaldo no es decorativo: si la variable faltara, `getPropertyValue` devuelve cadena vacía y Chart.js pinta las barras **transparentes**, sin avisar de nada.

Antes había un `const COLOR_EXCLUIDA = '#C62828'` copiado en dos ficheros. Mientras el valor es uno, copiarlo parece inofensivo; en cuanto son tres estados en dos páginas son seis copias, y basta con que alguien retoque el rojo en el CSS para que la gráfica y el badge de la misma solicitud dejen de decir lo mismo.

### Abreviar un eje sin perder precisión

`formatearEjeY` pasa 200.000 a «200 K» y 1.800.000 a «1,8 M». Abreviaba con `toFixed`, y eso traía dos problemas:

| Marca | Con `toFixed` | Con `toLocaleString('es-ES')` |
|---|---|---|
| 1.500 | **2 K** | 1,5 K |
| 2.000 | **2 K** | 2 K |
| 1.200.000 | **1.2 M** | 1,2 M |

La primera fila es el fallo serio: con un paso de 500, el eje marca dos veces lo mismo y la escala deja de poder leerse. La tercera es más pequeña pero igual de evidente: punto decimal inglés en una web donde el punto separa millares.

Pasó primero en la portada, donde la función se retiró entera al cambiar las gráficas de métrica. Las dos páginas de estadísticas se quedaron con la versión vieja, esperando a que alguna gráfica cayera en un paso de 500. Arreglado en las dos con `toLocaleString('es-ES', { maximumFractionDigits: 1 })`, y con un test que prohíbe el `toFixed`.

La moraleja no es sobre formato: **al arreglar algo en un fichero, buscar la misma función en los demás.** Copiar utilidades entre páginas es una decisión consciente de este proyecto —cada JS es independiente— y el precio es que un arreglo hay que aplicarlo tantas veces como copias haya.

### El mismo bloque en dos páginas, con una diferencia que no se ve

El bloque «Admitidas, pero sin presupuesto» existe en las dos páginas de estadísticas y es casi el mismo código. Casi:

| | EELL | EPA |
|---|---|---|
| Nota de corte | una, en `umbral` | **una por línea de actuación**, en `por_linea`; `umbral` viene siempre vacío |
| Años sin corte | ninguno | 2021, 2022 y 2023: toda admitida cobraba |

Copiar el de EELL tal cual deja la página de EPAs **sin ninguna nota de corte**, y sin error: la frase simplemente no sale. Y un año sin corte pintado con el molde genérico queda como «0 (0 %) se quedaron sin presupuesto», que se lee como un dato que falta cuando es justo al revés: el hallazgo es que no hubo corte.

La regla que sale de ahí: **cuando un bloque se reutiliza entre convocatorias, lo primero es buscar en qué se diferencian los datos**, no en qué se parece el marcado. Y cada caso particular —sin corte, con corte por línea, con corte único— se redacta aparte en vez de forzarlo en una plantilla común. Lo vigila `tests/test_sin_credito_epa.py`.

---

## Inserción segura de HTML con DOM API

Para insertar contenido con posibles caracteres especiales, se usa la DOM API en lugar de `innerHTML`:

```javascript
// Peligroso: vulnerable a XSS si titulo viene del servidor
elemento.innerHTML = `<h2>${titulo}</h2>`;

// Seguro: textContent escapa automáticamente < > & "
elemento.textContent = titulo;

// Para estructuras mixtas (texto + etiquetas controladas):
const h2 = document.createElement('h2');
h2.textContent = titulo;        // texto escapado
const span = document.createElement('span');
span.className = 'tag';
span.textContent = ' — Extra';  // texto escapado
h2.appendChild(span);
contenedor.appendChild(h2);
```

`innerHTML` solo se usa cuando el HTML viene de cadenas plantilla controladas (no de datos de usuario o del servidor), como `elemento.innerHTML = datos.map(d => `<li>${d.nombre}</li>`).join('')` — donde `d.nombre` viene de una fuente conocida y controlada.

Cuando hay que mezclar texto largo de fuera con etiquetas, **el escapado y el marcado se ponen juntos en una sola función**, no en cada sitio que los use. El motivo de exclusión se pinta en dos vistas distintas (la ficha rápida del buscador y la ficha completa) y cada una llegó a tener su propia función de escapar, con distinto nombre; así es como un día una de las dos se queda sin escapar y nadie lo nota. Ahora `causas.js` expone `causaHtml(solicitud)`, que devuelve el `<p>` ya escapado o cadena vacía, y las dos vistas solo lo interpolan.

---

## Delegación de eventos

En lugar de añadir un `addEventListener` a cada botón generado dinámicamente, se usa un único listener en el contenedor padre:

```javascript
// Malo: añade N listeners (uno por botón), y si se regenera el HTML los pierdes
document.querySelectorAll('.btn-accion').forEach(btn => {
    btn.addEventListener('click', manejarAccion);
});

// Bueno: un solo listener en el contenedor, funciona aunque el HTML se regenere
tabla.addEventListener('click', function(e) {
    const btn = e.target.closest('[data-accion]');
    if (!btn) return;
    const accion = btn.dataset.accion;   // 'desactivar', 'activar', 'hacer-admin'
    const id     = btn.dataset.id;
    manejarAccion(accion, id);
});
```

Los botones del panel de administración usan atributos `data-*` para transportar la información de cada acción sin variables globales:

```html
<button data-accion="desactivar" data-id="42" data-valor="prueba@test.com">
    Desactivar
</button>
```

---

## Persistencia de filtros entre página y ficha

**Avisos con fecha de caducidad:** cuando se añade a la web un aviso atado a una fecha concreta —una movilización, una jornada, un plazo—, no se deja fijo en el HTML esperando que alguien lo retire. Se le pone una constante con la fecha de fin y el JS decide si mostrarlo (`FIN_CAMPANA` en `home.js`, para `.banner-campana`).

El motivo es práctico: un cartel de una convocatoria que ya pasó desluce más que no haber puesto nada, y quien lo retira suele ser quien lo puso, que para entonces está en otra cosa. Reutilizarlo en otra ocasión es cambiar el texto y esa fecha.

**Gestión del foco en los modales (WCAG 2.4.3):** los cuatro modales del proyecto —entidad, conclusiones de gráficas, top municipios del mapa y causas de exclusión— siguen el mismo patrón: al abrirse llevan el foco al botón de cerrar, y al cerrarse lo **devuelven al elemento que los abrió**. Sin lo segundo, quien navega con teclado acaba al principio del documento y tiene que tabular otra vez hasta donde estaba; sin lo primero, con lector de pantalla no te enteras de que se ha abierto un diálogo.

El elemento que abrió el modal se guarda al abrirlo: en una propiedad del propio modal (`_openerEl`) cuando hay un botón identificable, o desde `document.activeElement` cuando el disparador es una región del mapa de Leaflet y no un control propio.

Al implementarlo (julio de 2026) faltaba en dos: `modal-grafica` llevaba el foco al abrir pero no lo devolvía, y `modal-ccaa` no hacía ninguna de las dos cosas. La referencia era `modal-entidad`, que ya lo tenía resuelto junto con la trampa de tabulación.

Al hacer clic en una fila del buscador se abre un **modal inline** sin abandonar `buscador.html` — la URL del buscador no cambia, los filtros siguen visibles y el usuario puede cerrar el modal y seguir navegando sin perder nada.

Desde el pie del modal, el enlace **"Ver página completa →"** abre `entidad.html?cif=...` en una **pestaña nueva**. El CIF va en la URL, lo que permite guardar o compartir el enlace a una entidad concreta.

Los filtros del buscador se guardan en la URL del buscador (no en `localStorage`):

```text
/buscador.html?tipo=epa&anio=2025&estado=concedida
```

Ventajas:
- La URL con filtros es compartible y marcable como favorito
- Si el usuario navega fuera y vuelve, el botón "Atrás" restaura exactamente los mismos filtros
- Sin código extra de serialización/deserialización

---

## Formateo de importes

Los importes monetarios se formatean con `Intl.NumberFormat`:

```javascript
function formatearImporte(euros) {
    return new Intl.NumberFormat('es-ES', {
        style: 'currency',
        currency: 'EUR',
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
    }).format(euros);
    // → "1.968.611 €"
}
```

`Intl.NumberFormat` usa los separadores de miles correctos para el locale español (punto) y el símbolo de moneda en su posición habitual.

---

## Optimización de carga

### `defer` en todos los scripts

Todos los `<script src="...">` del proyecto usan el atributo `defer`:

```html
<!-- Scripts al final del body con defer -->
<script src="js/navbar.js" defer></script>
<script src="js/scroll-arriba.js" defer></script>
<script src="https://cdn.jsdelivr.net/.../chart.js" defer></script>
<script src="js/home.js" defer></script>
```

Sin `defer`, el navegador detiene el parsing del HTML en cuanto encuentra un `<script>`, lo descarga y ejecuta. Con `defer`:

1. El script se descarga **en paralelo** mientras el HTML sigue parseándose.
2. Se ejecuta **en orden de aparición** después de que el HTML esté completamente parseado.
3. Es compatible con `DOMContentLoaded` — los scripts diferidos ejecutan justo antes de que ese evento dispare, así que los listeners `document.addEventListener('DOMContentLoaded', ...)` funcionan correctamente.

El orden se preserva: si `chart.js` aparece antes que `home.js`, siempre ejecuta primero aunque ambos estén diferidos. Esto garantiza que las dependencias (Chart.js debe estar disponible cuando `home.js` lo usa) se respetan.

**Por qué funciona en bottom-of-body aunque el HTML ya esté parseado:** con `defer`, el navegador inicia la descarga del script al encontrar la etiqueta, incluso si está al final del body. Sin `defer`, la descarga también empieza al encontrar la etiqueta, pero bloquea el parser. La diferencia es que `defer` empieza la descarga antes si el script está en el `<head>`, y en cualquier caso nunca bloquea el parser.

### `fetchpriority` en imagen hero

```html
<img src="assets/img/home/handcat.webp"
     fetchpriority="high"
     class="portada-split__imagen-real">
```

El navegador asigna prioridades de descarga a los recursos: alta para CSS, media para imágenes visibles, baja para las que están fuera de pantalla. Por defecto, no sabe que la imagen hero es el elemento más importante de la página.

`fetchpriority="high"` sube la prioridad de esa imagen al máximo, lo que mejora el **LCP** (Largest Contentful Paint): el tiempo que tarda en aparecer el contenido principal visible. Es especialmente efectivo para imágenes grandes above-the-fold como un hero.

No usarlo en imágenes de footer, sidebar o fuera de pantalla — de hecho las imágenes que no son visibles en el primer scroll llevan `loading="lazy"` (prioridad opuesta).

### Estados de carga visibles

Las páginas que hacen peticiones asíncronas muestran feedback mientras esperan:

| Página | Indicador |
|--------|-----------|
| `index.html`, estadísticas, buscador, `entidad.html` | Spinner giratorio (`.spinner`, azul) |
| `exclusivo.html` (tabla de convocatorias) | Skeleton loader verde — dos bloques con cabecera oscura y filas animadas que simulan la forma de la tabla real |

El skeleton de `exclusivo.html` usa una animación CSS de shimmer (gradiente que se desplaza horizontalmente). El color verde oscuro de la cabecera coincide con `--nav-oscuro`, el mismo que usan los `<th>` de la tabla real, dando continuidad visual entre el estado de carga y el contenido final.

El skeleton desaparece automáticamente cuando el JS inyecta la tabla con `contenedor.innerHTML = ...` — no requiere lógica adicional de show/hide.
