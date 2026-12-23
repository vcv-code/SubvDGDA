# Tests — estrategia y resultados

El proyecto tiene dos niveles de pruebas:

| Nivel | Cantidad | Herramienta |
|-------|----------|-------------|
| Tests automáticos | 930 funciones / 1.341 ejecuciones | pytest (sin Docker) |
| Pruebas manuales | 52 | Navegador + DevTools con Docker levantado |
| **Total** | **930 funciones / 1.341 ejecuciones**, más 52 pruebas manuales | |

Las pruebas manuales se distribuyen en seis bloques: 6 de HTTPS/infraestructura, 13 de flujos del frontend, 10 de endpoints de la API vía `/docs`, 2 de caché y rate limiting, 14 de las funcionalidades nuevas de rama 10 (agrupaciones, tramos, URL persistence y bloque convocatorias en Home) y 6 de recuperación de contraseña (rama 11b).

Nota sobre ejecución: **las 1.341 se recogen y corren sin Docker** — 1.328 pasan y 13 se saltan solas, las que piden un entorno que no está levantado. `test_https_config.py` y `test_rate_limiting.py` llegaron a necesitarlo, pero se reescribieron para comprobar los ficheros de configuración directamente, que es más rápido y no depende de tener el entorno levantado.

---

## Sobre el conteo de tests

A partir del archivo `test_scheduler.py` (verificación del calendario del cron) el proyecto incluye tests parametrizados. Pytest cuenta cada caso parametrizado como una ejecución independiente, por lo que el número de **ejecuciones** (1.341) es mayor que el número de **funciones de test** escritas (930). Ejemplo:

```python
@pytest.mark.parametrize("day", [1, 5, 9, 13, 17, 21, 25, 29])
def test_check_bdns_corre_en_marzo_cada_4_dias(day):
    assert "check_bdns.py" in _jobs_for(_dt(2026, 3, day, 8, 0))
```

Esa es **una función**, pero pytest la ejecuta 8 veces (una por cada día) y reporta 8 PASSED. `@pytest.mark.parametrize` es una técnica estándar de pytest para evitar duplicar código de test cuando solo cambian los datos de entrada.

**Once** archivos usan `parametrize`. Los que más separan las dos cifras son `test_scheduler.py`, que recorre días y meses del calendario del cron (24 funciones → 169 ejecuciones), `test_check_bdns.py`, que repite sus comprobaciones sobre las diez convocatorias reales (19 → 65), y `test_parser_epa_2026.py` (28 → 57). Los otros 55 archivos tienen correspondencia 1:1 entre funciones de test y ejecuciones.

---

## Qué no se testea y por qué

### `cargar_dataset.py`

No tiene tests por dos razones:

1. **Es lógica de inserción, no de transformación.** Su única responsabilidad es hacer INSERTs e IGNOREs correctamente. Los datos que inserta ya han sido validados por los tests del parser y del unificador.
2. **Requeriría una MariaDB real.** A diferencia del backend (que usa SQLite en memoria como sustituto), `cargar_dataset` usa características específicas de MariaDB (`ON DUPLICATE KEY`, tipos `ENUM`, `DECIMAL`) que SQLite no reproduce fielmente.

### Parsers de años anteriores y EELL

Los parsers EPA 2021–2024 y EELL (PDF base y BOE) no tienen tests unitarios. Sus funciones de extracción son más simples o dependen de `pdfplumber` (difícil de mockear). La validación de sus datos se hace comparando los totales con los publicados en el BOE.

Los dos parsers de PDF de 2026 —`parser_eell_PDF_2026.py` y `parser_EPAs_PDF_2026.py`— sí los tienen, y por una razón distinta: **no se prueba la extracción, se prueba el resultado**. Los dos validan sus propios recuentos contra lo que declara la resolución y revientan si no cuadran, así que si la extracción fallara no habría JSON que leer. Lo que sus tests vigilan es lo que esa validación no puede ver: un nombre cortado no cambia ningún total.

---

## SQLite vs MariaDB: diferencias conocidas

Los tests de endpoints usan SQLite en memoria como sustituto de MariaDB. Funciona bien para probar lógica de aplicación, pero no replica el comportamiento de MariaDB en tres puntos:

| Característica | MariaDB (producción) | SQLite (tests) |
|---|---|---|
| `ENUM` en columnas | Rechaza valores fuera del enum a nivel de BD | Lo acepta como texto cualquiera |
| `DECIMAL(12,2)` | Precisión fija, redondea al guardar | Se trata como float de Python |
| `ON DUPLICATE KEY UPDATE` | Sintaxis nativa para upserts | No existe |

Los tests actuales prueban **lógica de la aplicación** (filtros, respuestas HTTP, autenticación), no **integridad de la BD**, por lo que SQLite es suficiente. Si en el futuro se quisiera testear algo que dependa de estas diferencias, habría que añadir un contenedor MariaDB al entorno de CI con `@pytest.mark.integration`.

---

## Tests automáticos (pytest)

El proyecto incluye **930 funciones de test automáticas** (1.341 ejecuciones con pytest) distribuidas en 71 archivos que cubren la API REST, el sistema de autenticación, el panel de administración, la verificación de email, los refresh tokens, el formulario de contacto, el modo mantenimiento, el estado del plazo de las convocatorias, el pipeline de datos, los parsers, el sistema de logging, la configuración HTTPS, el endpoint de avisos, las cabeceras de caché, la configuración de rate limiting, el scheduler del cron, el helper de reintentos a la API BDNS, **el correo saliente** (STARTTLS, credenciales y enlaces de los correos) y **el despliegue con secretos propios** (credenciales fuera de los ficheros versionados y puertos de administración atados a la interfaz local).

### Cómo funcionan

En vez de conectarse a la base de datos real (MariaDB en Docker), los tests de endpoints usan una base de datos **SQLite en memoria** que se crea antes de cada test y desaparece al terminar. Esto permite ejecutarlos en cualquier momento sin depender de Docker.

La configuración compartida está en `tests/conftest.py`:

- Crea un motor SQLite con `StaticPool` (todas las conexiones comparten la misma BD en memoria)
- Sustituye la dependencia `get_db` de FastAPI para que apunte a SQLite en vez de MariaDB
- Expone los fixtures `client` (cliente HTTP de prueba) y `db` (sesión de BD para insertar datos de prueba)

### Ejecutar los tests

```bash
source venv/bin/activate
pytest -v                          # todos los tests
pytest tests/test_auth.py -v      # solo un archivo
pytest -k "filtro"                 # solo tests cuyo nombre contiene "filtro"
```

### Tests por archivo

En lugar de una tabla fila a fila (que se desincronizaba cada vez que se añadía
un test), este resumen se **deriva de la propia suite** y se regenera en segundos:

```bash
pytest tests/ --collect-only -q            # lista todos los tests recogidos
pytest tests/ --collect-only -q | grep -c "::"   # total de ejecuciones (1.341)
```

Recuento por archivo (**funciones** escritas / **ejecuciones** de pytest; solo
difieren en los once que usan `@pytest.mark.parametrize`: `test_accesibilidad_modales.py`, `test_aviso_provisional_2026.py`, `test_check_bdns.py`, `test_conclusiones_exclusiones_eell.py`, `test_deteccion_convocatorias.py`, `test_js_sin_funciones_fantasma.py`, `test_paginas_transparencia_herramientas.py`, `test_parser_epa_2026.py`, `test_scheduler.py`, `test_sin_credito_epa.py`, `test_tipo_beneficiario.py`):

| Archivo | Func. | Ejec. | Qué cubre |
|---|---:|---:|---|
| `test_accesibilidad_modales.py` | 3 | 7 | Que el foco salga de un modal **antes** de marcarlo `aria-hidden`: si un descendiente lo conserva, el navegador rechaza el atributo y el modal sigue anunciándose |
| `test_aclaracion_no_oficial.py` | 4 | 4 | Que todas las páginas con pie aclaren que el sitio no es oficial |
| `test_admin.py` | 46 | 46 | Panel admin: **alta de usuarios**, listado paginado, cambio de rol/activo, logs de la app y del cron |
| `test_agrupaciones.py` | 7 | 7 | `GET /agrupaciones/{id}`: miembros de agrupaciones EELL |
| `test_auth.py` | 10 | 10 | Login, JWT y validación de contraseña (el alta vive en `test_admin.py`) |
| `test_aviso_provisional_2026.py` | 10 | 16 | Los avisos de 2026 de EELL y EPA, cada uno en su fase: que enlacen el documento oficial, que la portada y las anclas cuadren, y que **el propio test avise cuando haya que retirarlos**. Desde el 22-12-2026 exige además lo que toca según la fase (`FASE`): mientras es una propuesta hay que advertir de las alegaciones, y cuando ya es definitiva hay que decirlo y no puede quedar rastro del plazo. Dos tests atan las cifras del banner a lo que dice el parser, para que no se escriban a ojo |
| `test_aviso_visitas.py` | 11 | 11 | Correo mensual de visitas: que no saque IPs del servidor, que un fallo de SMTP no tumbe el cron y que no afirme cuántos informes están sin descargar, cosa que el servidor no puede saber |
| `test_avisos.py` | 11 | 11 | `/avisos/`: convocatorias del año en curso sin resolución |
| `test_backup_db.py` | 11 | 11 | Copias de seguridad: credenciales del `.env`, descarte de volcados incompletos y rotación |
| `test_bloque_bdns_transparencia.py` | 6 | 6 | Que el bloque de la BDNS en la portada no falle en silencio: nace `hidden` y la cifra la calcula el JS, así que un id o un campo renombrado lo dejarían invisible sin dar error |
| `test_cache_headers.py` | 4 | 4 | Cabeceras `Cache-Control` en los endpoints públicos |
| `test_js_sin_funciones_fantasma.py` | 1 | 25 | **Que no se llame a funciones de JavaScript que no existen**: un test parametrizado por cada fichero de `frontend/js/` |
| `test_paginas_transparencia_herramientas.py` | 14 | 23 | **El reparto en tres páginas**: que el menú sea el mismo y en el mismo orden en las 21 páginas, que cada bloque viva en una sola, que la portada termine en el umbral, que ningún enlace mande a Recursos a por algo que se mudó y que cada página tenga un único `<h1>`. Y, desde el 23-12-2026, **el directorio de organizaciones**: que ningún enlace apunte a un dominio provisional de alojamiento (el de GARRA llevaba meses muerto), que los documentos de una entidad se enlacen en su web y no acaben en `.pdf`, y que el enlace a esos documentos conserve el `a` en su selector CSS, sin el cual pierde por especificidad y se coloca donde va el logo |
| `test_descarga_png_ficha.py` | 16 | 16 | **La ficha descargable en PNG**: que los botones no salgan dentro de la imagen, que no se recorten las tablas con scroll, que el botón no aparezca antes de haber datos y que la imagen lleve fuente y fecha |
| `test_busqueda_apostrofo.py` | 6 | 24 | Que el buscador **ignore cómo está escrito el apóstrofo**: las cuatro grafías del origen (`'`, `´`, `’` y comido) encuentran lo mismo, el AND entre palabras no se afloja y el umbral del expediente mide el patrón ya pelado |
| `test_alias_busqueda.py` | 25 | 37 | Que un municipio se encuentre por sus **dos nombres oficiales**. Vigila las dos mitades: que el cruce con el INE siga dando los mismos 25 ayuntamientos —y ninguno de los falsos que daba el cruce por subcadena, cada uno de otra provincia—, y que el alias **encuentre sin mostrarse**, ni en la API ni en el CSV. Incluye el caso que cazó un bug real: recortar el artículo como prefijo de texto dejaba `AJUNTAMENT DE LLEIDA` en «EIDA» Y desde el 23-12-2026, que **el diccionario del INE viaje con el repo**: estaba en `.gitignore` y nunca había llegado al servidor, donde la carga solo lo AVISA en vez de fallar. Un test lo exige para ese fichero y otro, general, saca del propio código las rutas que abre el cargador y las exige todas versionadas Y que la **nomenclatura del INE** encuentre lo mismo que la del BOE: «Montesinos, Los» daba cero resultados y «Los Montesinos», cinco, porque la coma viajaba pegada a la palabra. Los tests de que la barra del expediente y el apóstrofo sobreviven están comprobados contra la mutación que de verdad los rompe —borrar puntuación en cualquier posición—, no contra una inofensiva |
| `test_nombre_unico_por_entidad.py` | 19 | 19 | Que una entidad tenga **un solo nombre y siempre el mismo**. Son 850 los CIF que el origen publica con más de una grafía, y el cargador se quedaba con la del primer registro que pasara: el test clave añade un año de mentira a un historial y exige que el nombre **no se mueva**. Vigila también que la coletilla «(AGRUPACIÓN CON…)» no entre en el nombre pero siga en el dataset, que la excepción de los acentos **no** llegue a las abreviaturas, que el nombre que te da una agrupación no gane al propio, y que los tres empates de `NOMBRE_ELEGIDO` sean grafías que la fuente publica de verdad |
| `test_causa_visible_en_buscador.py` | 17 | 17 | Que la causa de exclusión se vea en la ficha rápida y en la ficha completa, con el escapado en un solo sitio, y que las columnas de importe y motivo solo salgan si tienen algo que contar |
| `test_check_bdns.py` | 19 | 65 | Reintentos con backoff y detección de la resolución en la ficha de la BDNS |
| `test_conclusiones_exclusiones_eell.py` | 11 | 15 | Que los textos de los modales de exclusiones de EELL cuadren con el dataset: años, cifras y el rango que pinta la gráfica |
| `test_conexion_bd.py` | 3 | 3 | Salud del pool de conexiones: que el motor no pueda volver a crearse sin `pool_pre_ping`, y que `pool_recycle` quede por debajo del `wait_timeout` de MariaDB. Es la causa raíz de la caída del 7-8 de septiembre de 2026 |
| `test_contacto.py` | 9 | 9 | Formulario de contacto: honeypot, rate limiting, validación, error SMTP |
| `test_convocatorias.py` | 4 | 4 | `GET /convocatorias/` (lista, BD vacía, `Cache-Control`) |
| `test_css_indice.py` | 4 | 4 | Que el índice de secciones de `styles.css` refleje el cuerpo del archivo |
| `test_datos_sin_escribir_a_mano.py` | 45 | 46 | **Cifras que no deben estar en el HTML**: el rango de años de las cabeceras, la nota de recurrencia de EELL, el año del modal de causas de EPA, el top acumulado frente al de un año suelto, la referencia por habitante de la portada, el desglose de entidades únicas por tipo que el desplegable de CCAA cubra toda España y que los dos filtros de comunidad del buscador no solo cubran lo mismo sino que además se lean igual (mismas etiquetas y mismo orden) , y que la cifra redonda de la `og:description` del buscador —la única que no puede salir de la API, porque la leen los rastreadores antes de que corra el JavaScript— no se quede más de un millar por detrás del total real. Desde el 23-12-2026 vigila también **la gráfica del punto de corte**: que lea el mismo `umbrales` que la tabla de al lado, que no tenga ni un número escrito a mano, que los `id` del HTML y del JS coincidan —uno mal escrito no da error, la gráfica simplemente no sale—, que el subtítulo avise de que los baremos de EPA y EELL no son comparables, que la tabla vaya antes que la gráfica en el HTML —que es lo que decide cuál queda arriba al apilarse— y que la rejilla sea asimétrica y colapse a 900 px. Y las tres reglas de dibujo que podían volver a romperse: que los años sin corte se filtren **comparando `hubo_corte`** y no recortando una lista, que las dos líneas de protectoras compartan color y lleven rótulo, y que **solo una de las dos** oculte el punto repetido, porque si lo ocultan las dos el año en que coinciden se queda sin ningún punto , y que **el tramo que sale de ese punto vaya discontinuo** en las dos, que es lo que distingue el salto de 2024 a 2025 —sin EPA por medio— de los tramos con dato en los dos extremos. Y dos reglas del móvil que solo se ven en una pantalla estrecha: que la tabla del corte se deslice **dentro de su envoltorio** en vez de ensanchar la página entera, y que la foto de la portada **no quede pegada al navbar** al apilarse. Y el **modelo de cita** del aviso legal, que es el mismo fallo con otra cara: una referencia bibliográfica necesita un año, y escrito a mano caduca el 1 de enero sin que falle nada, así que lo pone `fechas.js` y el respaldo del HTML dice «s. f.» en vez de inventar una fecha; con él, que el enlace del buscador apunte a un **ancla que existe de verdad** —un ancla rota no da 404, deja al lector arriba del todo de otra página—. Y el **año del «©»** del pie de las 21 páginas, por lo mismo: que no esté pegado al símbolo sino dentro del hueco que rellena `fechas.js`, y que ninguna página lleve el hueco sin cargar el script. Los dos sentidos, porque el año suelto y la página olvidada son fallos distintos. Y que las dos frases de **cada uno de los dos bloques del pie** —la aclaración de que la web es independiente y los créditos con la procedencia y el copyright— vayan cada una en su renglón: el marcado en las 21 páginas y la regla que lo hace visible, porque con el marcado solo los dos `span` seguirían seguidos y no se notaría que falta nada. Va parametrizado por bloque: el fallo se arregló primero en uno y luego en el otro, y vigilar solo el primero habría dejado el segundo sin red |
| `test_despliegue_secretos.py` | 10 | 10 | Despliegue con secretos propios: credenciales fuera de los ficheros versionados y puertos de administración solo en local |
| `test_deteccion_convocatorias.py` | 5 | 20 | Qué convocatorias de la BDNS son las de este proyecto: premios, certámenes y otras líneas quedan fuera, y las dos copias del detector (pipeline y cron) clasifican igual |
| `test_estadisticas.py` | 37 | 37 | `/estadisticas/`, `/epas`, `/eell`: cálculos, umbrales, tramos, recurrencia, **exclusiones** y **resumen por convocatoria** (público + privado protegido) |
| `test_estudio_ayuntamientos.py` | 12 | 12 | Bloque del estudio municipal y cierre de la portada: cada porcentaje con su base, y las anclas fuera del alcance de la barra fija |
| `test_evolucion_visitas.py` | 18 | 18 | Histórico y evolución: que no guarde IPs ni cadenas de ataque, que siga versionándose, que los meses incompletos se marquen y que la gráfica vaya en SVG para que se imprima |
| `test_familias_causas.py` | 10 | 10 | **Familias de causas**: cobertura del catálogo, agregación por solicitudes (no por marcas) y cruce de años con numeraciones distintas |
| `test_favicon.py` | 4 | 4 | Que exista un `favicon.ico` de verdad en la raíz —con cabecera ICO y los tamaños de 16 y 32 px—, y que Nginx le siga poniendo caché larga |
| `test_filtros_anio_dinamicos.py` | 10 | 10 | Que no haya listas de años escritas a mano ni en el HTML ni en el JS del buscador |
| `test_health_check.py` | 15 | 15 | Aviso de caída: que salga **un solo correo** por incidente, que avise al recuperarse, que detecte una base de datos caída aunque el proceso viva, y que ni un fallo de correo ni uno de escritura tumben la comprobación |
| `test_https_config.py` | 9 | 9 | TLS/HTTPS y redirección (comprueba los ficheros, sin Docker) |
| `test_informe_visitas.py` | 22 | 22 | Informes de visitas: formato de log a la par con Nginx, robots y centros de datos descontados sin tocar operadoras de consumo, y que los informes no acaben publicados |
| `test_justificacion_eell.py` | 15 | 15 | Bloque de justificación de las ayudas (respuesta de transparencia), que vive en `transparencia.html`: que no se afirme que alguien devolvió dinero, que el rótulo de cada desplegable cuadre con su lista, y que la página de EELL remita al bloque **sin volver a repetir las cifras** |
| `test_logging.py` | 10 | 10 | Logging de la aplicación y **formato de los registros de Nginx** (procedencia y dispositivo, declarados en la política de privacidad) |
| `test_mantenimiento.py` | 4 | 4 | Modo mantenimiento (503 controlado) |
| `test_mapa_ccaa.py` | 7 | 7 | Que el tooltip de Leaflet no se enlace en táctil: enlazarlo y deshacerlo dejaba escuchadores huérfanos que reventaban al tocar el mapa |
| `test_navbar_paginas.py` | 3 | 3 | Que toda página con botón de menú cargue `navbar.js`: seis lo mostraban sin cargarlo y no hacía nada |
| `test_nginx_canonico.py` | 6 | 6 | Una sola dirección: `www` y `/index.html` redirigen, y la portada NO (un 301 ahí sería un bucle) |
| `test_nginx_tls.py` | 12 | 12 | Configuración TLS de Nginx: ruta del reto ACME antes de la redirección y rutas del certificado fuera del fichero versionado |
| `test_parser_eell_2026.py` | 12 | 12 | Parser de la resolución definitiva EELL 2026 (agrupaciones, causas en prosa, estados) |
| `test_parser_epa2025.py` | 22 | 22 | Parser EPA 2025 (extracción heurística) y captura de causas |
| `test_parser_epa_2026.py` | 28 | 57 | Parser de la resolución definitiva EPA 2026. Vigila sobre todo los **nombres**: dieciséis se partían al leer por celdas —uno de ellos entre dos páginas— y un nombre cortado no rompe ningún recuento. Cubre además el catálogo de los 40 motivos de exclusión, sin el cual la carga del año no arranca |
| `test_parser_epa_admitidas_2024.py` | 10 | 10 | Parser de la línea EPA 2024 (anclaje por CIF, nombres con "COLONIAS") |
| `test_portada_anios_dinamicos.py` | 26 | 26 | Que las gráficas de la portada deriven sus años de los datos, que no vuelva el badge de tendencia y que cada tarjeta diga lo que de verdad cuenta |
| `test_privado.py` | 6 | 6 | Zona privada: perfil, cambiar nombre/contraseña, `resumen-tabla` protegido |
| `test_rate_limiting.py` | 6 | 6 | Rate limiting de Nginx (comprueba la configuración, sin Docker) |
| `test_recordatorio_licitaciones.py` | 6 | 6 | Aviso por correo de los plazos de las licitaciones de pienso |
| `test_recordatorio_transparencia.py` | 7 | 7 | Aviso por correo del vencimiento de las solicitudes de transparencia |
| `test_recuentos_de_la_doc.py` | 4 | 4 | **Que estos números no mientan.** Los recuentos de este mismo documento están escritos a mano, que es justo el fallo que `test_datos_sin_escribir_a_mano.py` persigue en la web. Comprueba que la tabla liste todos los ficheros y ninguno que ya no exista, que la columna de funciones de cada fila sea la real (con AST, no con un grep de `^def test_`, que no vería un test dentro de una clase), que el total citado sea el mismo en los cinco sitios del documento donde aparece y que las **ejecuciones** sean las que pytest recoge de verdad — el número que más fácil se pone mal, porque un fichero JS nuevo o un caso más en un `parametrize` lo cambian sin tocar ninguna función de test. Recolecta (`--collect-only`), no ejecuta |
| `test_recuperar_password.py` | 9 | 9 | Flujo de recuperación/reset de contraseña |
| `test_coherencia_dataset.py` | 6 | 6 | **Coherencia del dataset publicado**: que solo las concedidas lleven importe y todas lo lleven, que el total del fichero sea el de la web, que no haya expedientes repetidos, que las beneficiarias de EELL 2025 cuadren con el anexo del BOE, y que ningún CIF aparezca con dos escrituras distintas de su dígito de control —la trampa que partió al Ayuntamiento de Llíria en dos fichas y que ni la comprobación de forma ni la del dígito podían cazar |
| `test_colores_de_estado.py` | 2 | 2 | **Que cada estado se pinte de un solo color.** El ámbar de «no beneficiaria» llegó a estar escrito a mano en la portada (#D97706, que es el color de acento) mientras la variable CSS y las dos páginas de estadísticas decían #B45309: el mismo estado salía de dos colores según la página, y el badge de una ficha no coincidía con su trozo de rosco. No rompe nada ni sale en consola, solo desafina, así que solo lo caza una comprobación |
| `test_tipo_beneficiario.py` | 6 | 14 | **Protectora o entidad local**: que ningún CIF de administración pública cuente como protectora, que toda entidad presentada a los dos tipos de convocatoria esté revisada a mano, y que el cargador y la migración digan lo mismo. Al cargar EPA 2026 saltó con tres ayuntamientos y con dos asociaciones recolocadas que, por primera vez, SÍ cobraron: la comprobación pasó de «ninguna recolocada cobra» —que ya no es verdad— a «cada una cobra en la convocatoria que su tipo dice que le toca», que es más fuerte y no enmudece |
| `test_recursos_documentos.py` | 28 | 28 | Lista de Herramientas: las diecinueve entradas repartidas en cinco grupos sin perder ni duplicar ninguna, el contraste de los enlaces sobre cada pastel **calculado**, las portadas de los PDF apuntando al documento que dicen, y que los PDF propios existen de verdad en `assets/docs/` y no solo enlazados |
| `test_refresh_token.py` | 7 | 7 | Rotación y revocación del refresh token |
| `test_robots_sitemap.py` | 11 | 11 | `robots.txt`, `sitemap.xml` y canónicas, y que los tres textos que permiten el rastreo de IA sigan diciendo lo mismo |
| `test_scheduler.py` | 24 | 169 | Calendario del cron (parametrizado por días del mes y por meses) |
| `test_sin_credito_eell.py` | 9 | 9 | **Admitidas sin presupuesto en EELL**: que las cifras salgan de la API y los nombres de campo sigan existiendo |
| `test_sin_credito_epa.py` | 12 | 14 | **Admitidas sin presupuesto en EPA**: nota de corte por línea de actuación, años sin corte y las tres barras por año |
| `test_smoke.py` | 3 | 3 | Humo: `GET /` responde y la app arranca |
| `test_smtp_config.py` | 22 | 22 | Correo saliente: STARTTLS, credenciales, `SITE_URL` de los enlaces y valores por defecto de Mailpit |
| `test_solicitudes.py` | 22 | 22 | Buscador: filtros, paginación, búsqueda, export CSV y **causas de exclusión** (filtro por token, catálogo `/solicitudes/causas`) |
| `test_tabla_convocatorias_enlaces.py` | 5 | 5 | Enlaces de la tabla de convocatorias de la portada (BOE y ficha BDNS) |
| `test_traer_copias.py` | 6 | 6 | Traer las copias del servidor: que vayan a su propia carpeta y no se versionen, y que se compruebe la marca de cierre del volcado |
| `test_tramos_poblacion_eell.py` | 13 | 13 | **Tramos de población** EELL, ranking CCAA unificado y los dos KPIs reetiquetados (importe por municipio, defecto formal) |
| `test_unificar_datasets.py` | 86 | 173 | Pipeline: unificación, deduplicación cross-year, provincia/CCAA desde CIF, estados, los nombres que el origen publica rotos —truncados, con la codificación mal o con una anotación interna del Ministerio dentro— y las filas que llevan el CIF de otra entidad. Desde el 22-12-2026 cubre también las tres maneras en que falla deducir la provincia del prefijo del CIF, incluida la silenciosa: los prefijos 51 y 52 **sí** son códigos de provincia, así que una entidad supramunicipal que los lleve aterriza en Ceuta o Melilla sin que salte nada. Desde el 23-12-2026 cubre también **el apóstrofo que el origen se come** —«AJUNTAMENT DANGLÉS» por d'Anglès— en los 22 nombres afectados, que el apóstrofo guardado sea el normal y no el tipográfico (si no, el buscador no encuentra la entidad) y que los seis casos que solo cambian de lengua NO se traten como erratas, y **los 19 municipios que la fuente escribe mal** (erratas de letra, un nombre truncado y trece apóstrofos comidos en todos los años): que cada uno quede con el nombre que dan INE y BDNS, que el nombre nuevo **contenga un municipio real del listado del INE** —para que nadie pueda añadir uno inventado—, que la corrección alcance a los miembros de una agrupación y que un nombre castellanizado o abreviado (Buñol, Vejer, Añón) **no** se corrija |
| `test_verificacion_email.py` | 7 | 7 | Verificación de email por token |
| **Total** | **822** | **1.106** | 66 archivos |

> Para el detalle de qué comprueba cada archivo, ver la sección siguiente
> ("Descripción por módulo"). Al añadir tests, basta con actualizar el recuento
> de la fila correspondiente (o regenerarlo con `--collect-only`).


### Descripción por módulo

#### test_smoke.py

Comprueba lo más básico: que la API arranca y responde. Si este test falla, algo fundamental está roto.

#### test_convocatorias.py

Verifica que `/convocatorias/` responde correctamente, que devuelve una lista JSON y que no da error cuando la base de datos está vacía (devuelve `[]`, no un fallo 500).

#### test_solicitudes.py

Inserta 3 solicitudes de prueba con dos beneficiarios distintos (EPA/asociación y EELL/entidad local) y comprueba filtros, paginación y búsqueda. Incluye el filtro `?cif=` (añadido en la fase 8b) y verifica que la respuesta tiene el formato `{"total": N, "resultados": [...]}` que permite al frontend mostrar "Página X de Y".

Incluye además el bloque de **causas de exclusión** (fixture `db_con_causas`): causa en la respuesta, filtro `?causa=` con match por token exacto ("6" no casa con "16" ni con "6.a"), códigos con punto (`6.a`), estructura del catálogo `GET /solicitudes/causas`, su Cache-Control de 24 h y la columna `causa_exclusion` en el CSV de exportación.

**Nota:** estos tests se actualizaron durante el desarrollo cuando se cambió el formato de respuesta de lista directa a objeto paginado. El test `test_solicitudes_devuelve_lista` se renombró a `test_solicitudes_estructura_paginada` y se adaptaron todos los que accedían a `response.json()` directamente como lista.

#### test_estadisticas.py

Cubre tres endpoints: el general `/estadisticas/` (4 tests) y los específicos `/estadisticas/epas` (10 tests) y `/estadisticas/eell` (14 tests). Para los dos nuevos, cada bloque incluye: respuesta 200, estructura del JSON, comportamiento con BD vacía (ceros sin error), corrección de cálculos con fixture, y cabecera `Cache-Control`. Los tests más importantes son los de cálculo: nuevos vs recurrentes en EPAs (una entidad solo cuenta como nueva la primera vez que aparece), ratio de exclusión en EELL, la concentración top 10 % (los porcentajes deben sumar exactamente 100), la distribución por tramos de importe EELL y la recurrencia de entidades EELL (con un fixture multiaño donde una entidad repite en 2023 y 2024).

Incluye además el bloque de **exclusiones** de las estadísticas (nº por año + causas frecuentes del último año, con `db_exclusiones`) y el **resumen por convocatoria**: el endpoint público `GET /estadisticas/resumen-convocatorias` (estructura, recuento por estado e importe, y `Cache-Control`) y que su gemelo privado `GET /privado/resumen-tabla` sigue exigiendo login (401 sin token).

#### test_auth.py

Los tests más importantes. Cubren tres bloques:

- **Registro**: usuario nuevo se crea correctamente, email duplicado es rechazado (400), contraseña débil es rechazada por el validador Pydantic (422).
- **Login**: credenciales correctas devuelven token JWT; contraseña incorrecta o email inexistente devuelven 401.
- **Zona privada**: los endpoints `/privado/perfil` y `/privado/resumen-exclusivo` devuelven 401 sin token y 200 con token válido.

#### test_agrupaciones.py

Verifica el endpoint `/agrupaciones/{id_solic}`, que devuelve el desglose de municipios miembro de una agrupación EELL. Cubre los casos de error (ID inexistente, solicitud sin agrupación asociada) y el camino feliz con una fixture completa que construye toda la cadena de relaciones: Convocatoria → Beneficiario → Solicitud → Concesion → Agrupacion → AgrupacionMiembro.

Se añadieron dos tests al detectar bugs en el frontend (ver "Error 3" en pruebas manuales): uno verifica que `representante` es un objeto con campo `nombre` (y no una cadena o tipo incorrecto), y otro verifica que `importe_asignado` de cada miembro llega con el valor numérico correcto.

**Bug detectado por estos tests:** el router usaba `joinedload("miembros")` y `joinedload("representante")` con strings, que no están admitidos en SQLAlchemy 2.x. Los tests fallaron con `ArgumentError` en todos los entornos, lo que llevó a corregir el router para usar atributos de clase (`Agrupacion.miembros`, `Agrupacion.representante`).

#### test_avisos.py

Verifica el endpoint `/avisos/` añadido en la rama `9e`. Cubre tres casos principales: BD vacía devuelve lista vacía, solo se devuelven convocatorias del año en curso sin resolución (las que tienen `fecha_resolucion IS NULL`), y las convocatorias ya resueltas o de años anteriores quedan excluidas. Incluye una fixture que inserta tres convocatorias con distintas combinaciones de año y estado de resolución para cubrir los casos límite.

#### test_privado.py

Verifica el endpoint `PUT /privado/cambiar-contrasena`. Cubre los tres casos de error (sin token → 401, contraseña actual incorrecta → 401, nueva contraseña débil → 422) y el camino feliz completo: el cambio devuelve 200, el login con la contraseña nueva funciona, y el login con la contraseña vieja falla. Este último par de tests es el más importante: confirma que el hash en base de datos se actualizó realmente.

#### test_refresh_token.py

Verifica el sistema de refresh token implementado en la rama `9gh`. Cubre el ciclo completo: el login genera un token opaco de 64 caracteres, el refresh devuelve un nuevo access token y rota el refresh token (el anterior queda revocado), un token inventado o ya usado devuelve 401, y el logout revoca correctamente el token en la base de datos. El test de rotación es el más importante: garantiza que cada refresh token solo puede usarse una vez, lo que limita el daño si un token es interceptado. El séptimo test verifica que cambiar la contraseña revoca todos los refresh tokens activos del usuario — una medida de seguridad que impide que sesiones abiertas en otros dispositivos sigan activas tras un cambio de contraseña.

#### test_cache_headers.py

Verifica que los endpoints con datos raramente cambiantes incluyen la cabecera `Cache-Control` correcta. `/convocatorias/` recibe `public, max-age=86400` (1 día); `/estadisticas/` recibe `public, max-age=3600` (1 hora). La cabecera se inyecta en el router FastAPI mediante el parámetro `Response`, que FastAPI resuelve automáticamente como dependencia.

#### test_rate_limiting.py

Verifica la configuración de rate limiting en Nginx siguiendo el mismo patrón que `test_https_config.py`: lee `docker/nginx/default.conf` directamente sin necesitar Docker levantado. Comprueba que la zona `login` está definida con un límite de `10r/m`, que el status de rechazo es `429` y que el bloque de rate limiting está asociado únicamente a `/auth/login`.

#### test_logging.py

Verifica el sistema de logging implementado en la rama `9c`. Cubre dos partes:

- **Middleware de requests**: comprueba que cada petición HTTP queda registrada con método, ruta, código de respuesta e IP del cliente. Usa `caplog` de pytest para capturar los registros del logger `bdns` sin necesitar archivos en disco.
- **Configuración del logger**: verifica directamente la función `setup_logging()` y el `generic_exception_handler` usando mocks para no depender del sistema de archivos ni de llamadas HTTP reales.

#### test_recuperar_password.py

Verifica el flujo completo de recuperación de contraseña implementado en la rama `11b`. Cubre los dos endpoints nuevos:

- **`POST /auth/recuperar`**: comprueba que devuelve 200 tanto si el email existe como si no (para no revelar qué cuentas están registradas), que se crea un `ResetToken` en la BD, y que la función de envío de email se invoca con los parámetros correctos. En tests, `enviar_email_recuperacion` se mockea con `unittest.mock.patch` para no necesitar un servidor SMTP real.

- **`POST /auth/reset`**: cubre el camino feliz (token válido → contraseña cambiada → login funciona con nueva contraseña) y los tres casos de error: token inventado (400), token ya usado (400) y token expirado (400). El test de token expirado inserta directamente en la BD un `ResetToken` con `expira_en` en el pasado, sin necesidad de esperar 15 minutos reales.

#### test_verificacion_email.py

Cubre el flujo completo de verificación de email en el registro: el usuario se crea con `email_verificado=0`, se genera un token en `verificacion_tokens`, el login queda bloqueado hasta verificar, y `GET /auth/verificar?token=...` activa la cuenta. Incluye casos de token inválido, expirado y ya usado. Un test adicional verifica que completar el flujo de recuperación de contraseña también activa `email_verificado` (porque demostrar que recibes el email de reset equivale a demostrar que controlas esa dirección).

#### test_admin.py

Cubre el panel de administración completo: control de acceso (401 sin token, 403 con rol `registrado`), lectura del estado del sistema, CRUD de usuarios con las protecciones anti-autoedición (400 al intentar modificar la propia cuenta), gestión completa de avisos (listar, desactivar, reactivar, eliminar, protección 409 si hay solicitudes asociadas), y visor de logs de acceso y de error (`GET /admin/logs` y `GET /admin/logs/errores`). Detectó dos diferencias entre SQLite y MariaDB durante el desarrollo: `date(2025, 1, 1)` como tipo Python en lugar de string para columnas DATE, y `tipo_benef="asociacion"` (valor ENUM válido) en lugar de `"epa"`.

#### test_check_bdns.py

Cubre dos cosas del script `docker/cron/scripts/check_bdns.py`.

**Los reintentos.** El helper `_get_bdns_con_retry` centraliza el backoff exponencial (2s → 4s → 8s) de las llamadas a la API BDNS. Cinco casos: primer intento OK (sin sleeps), recuperación tras un fallo puntual, abandono tras 3 errores de red, abandono tras 3 respuestas 500 y verificación de que el patrón de espera es exponencial.

**La detección de la resolución**, que es lo que cierra solo el aviso de la portada. La API no expone ninguna fecha de resolución, así que hay que reconocer la resolución de concesión entre los documentos de la ficha de la convocatoria, y ahí conviven la resolución provisional de admitidos y excluidos, la definitiva, las correcciones de errores de ambas y la propuesta de resolución. Equivocarse hacia el lado fácil es peor que no detectar nada: el aviso desaparecería en agosto diciendo que ya hay resolución cuando el procedimiento va por la mitad, y pondría esa fecha en la tabla pública de convocatorias.

Los tests llevan dentro **las diez fichas reales** (EPA 2021–2026 y EELL 2023–2026) con los títulos y las fechas literales de la API, descargados el 22 de diciembre de 2026, así que corren sin red. Comprueban que de cada ficha sale la fecha que le toca, que ninguna tiene dos documentos que parezcan la resolución, y que se descartan los más de veinte señuelos. Tres casos concretos van aparte por ser los que habrían roto la web: «Propuesta provisional de Resolución de concesión» (la EPA 2026, que habría cerrado el aviso mes y medio antes), «Resolución definitiva de admitidos y excluidos» (que sale en agosto) y la consulta al endpoint `GET /convocatorias/{num}`, que devuelve 404 siempre y era justo lo que se consultaba antes.

De las diez fichas acierta en nueve. La que se le escapa es EPA 2021, cuyo documento se titula solo «Resolución de 21/12/2021»: es historia, ya tiene su fecha en la base y el cron solo pregunta por las del año en curso sin `fecha_resolucion`.

Los tests mockean `requests.get` y `time.sleep` para no esperar tiempo real ni golpear la API. El módulo se carga con `importlib.util` porque `docker/cron/scripts/` no es un paquete Python y porque tiene side effects al importarse (creación de logs en `/app/logs/cron` y llamada a `logging.basicConfig`) que se neutralizan con `unittest.mock.patch`. Además, `pymysql` se sustituye en `sys.modules` por un mock porque solo se instala en el contenedor cron, no en el venv local.

#### test_scheduler.py

Verifica el calendario completo del scheduler del cron (`docker/cron/scheduler.py`), que antes no tenía cobertura. Comprueba que `_jobs_for(dt)` devuelve los scripts correctos en función de la fecha y hora UTC. Cubre tres bloques:

- **`health_check.py`**: corre **cada media hora** (minutos 0 y 30) los 365 días del año. Los tests cubren además el aviso por correo: que salga uno al caer, **ninguno más mientras siga caída** —96 comprobaciones en dos días serían 96 correos—, uno al recuperarse, y que un fallo al enviarlo o al escribir el log no tumbe la comprobación.
- **`check_bdns.py` — temporada convocatorias (marzo–junio)**: marzo y junio cada 4 días; abril y mayo cada 2 días; siempre a las 08:00 UTC.
- **`check_bdns.py` — temporada resoluciones (noviembre–enero)**: noviembre y diciembre cada 2 días; enero cada 4 días.

Incluye además casos negativos (fuera de temporada, horas distintas a 08:00, días no múltiplos del intervalo) y combinaciones realistas (un mismo instante puede activar `health_check`, `check_bdns` o ninguno).

Fue el primer archivo del proyecto en usar `@pytest.mark.parametrize`: 24 funciones de test se expanden a **169 ejecuciones** independientes, una por cada fecha probada. Carga el módulo con `importlib.util` porque `docker/cron/` no es un paquete Python (sin `__init__.py`).

#### test_unificar_datasets.py

Prueba las funciones puras de transformación de `unificar_datasets.py`. Dos casos relevantes:

- `normalizar_estado_epa` mapea "denegada" a valores distintos según el año (≤2023 → `excluida`; ≥2024 → `no_beneficiaria`), porque el BOE usa la misma palabra para dos realidades distintas.
- `corregir_identidad` aplica las correcciones de origen, y desde diciembre de 2026 también `CIF_DE_OTRO`: filas en las que la resolución pone el CIF de otra entidad. Los tests de este bloque sustituyen a uno que afirmaba lo contrario —que lo equivocado era el nombre—, y el más importante es el que comprueba que **la fila del dueño legítimo del CIF no se toca**: la corrección va por expediente porque el CIF equivocado es, a la vez, el CIF bueno de otra fila del mismo documento, y aplicarla por CIF se llevaría por delante a Carlet y a Carrión.
- `provincia_ccaa_de_cif` deduce la provincia del prefijo del CIF, y desde el 22-12-2026 hay tests para **las tres maneras distintas en que eso falla**, porque solo una avisa. (a) El prefijo no es un código de provincia —entidades supramunicipales con series 53, 56, 61, 64, 67, 75, 79, 85—: la entidad se queda sin provincia y el hueco se ve. (b) **El prefijo sí es un código de provincia, pero no el suyo**: los prefijos **51 y 52 son Ceuta y Melilla**, así que una cuadrilla alavesa con prefijo 51 aterriza en Ceuta y no salta nada. Es el caso que lo destapó, y lo vio una lectora, no un test. (c) El CIF está bien pero **el mapa ha cambiado**: Gátova pasó de Castellón a Valencia por la LO 15/1995 y su NIF nunca se reexpidió. Hay además un test que exige que el override se consulte **antes** que el prefijo —si alguien invirtiera ese orden, (b) y (c) volverían a fallar en silencio— y otro que impide que un CIF esté a la vez en `_CIF_OVERRIDE` y en `CIF_CORREGIDO`, porque el override quedaría muerto.
- Los **nombres y CIF que llegan rotos del origen**: un CIF con un carácter de más (`G67946921s`, que partía una asociación en dos fichas), un nombre truncado en seco («AYUNTAMIENTO DE LOS», que es Los Montesinos) y una **anotación interna del Ministerio** publicada dentro del nombre de una entidad («… VINO 2 VECES»). Las tres se veían en la web por la misma razón: el cargador es aditivo y se queda con el nombre del primer año que ve para cada CIF. Hay una red de seguridad que rechaza cualquier nombre de `NOMBRE_CORREGIDO` que arrastre palabras de nota de trabajo.
- `resolver_anio_epa` decide si un registro es una **resolución tardía** que hay que atribuir a la convocatoria del año anterior. Los tests cubren los dos casos que sí se reatribuyen (La Sexta Huella y Amibichos) y, sobre todo, los dos falsos positivos que **no** deben reatribuirse: el número de expediente reutilizado por otra entidad (`SUBV2022021`) y la errata de año (`SUBV2032021`). Sin la comprobación del CIF, ambos colapsarían bajo la misma clave de deduplicación.

#### test_parser_epa2025.py

Prueba las funciones del parser EPA 2025 con XMLs mínimos generados en memoria (sin conexión a internet). Documenta dos bugs históricos resueltos:

- `mapear_indices`: la columna "Concedido entidad – Euros" sobreescribía el índice de la columna Entidad. Ahora va a `importe_idx`.
- `extraer_entidad_2025`: cuando el índice apuntaba al importe en lugar del nombre, el fallback heurístico recupera el nombre real recorriendo las celdas.

#### test_bloque_bdns_portada.py

Protege el bloque del cierre de la portada que cuenta cuántas concesiones nunca se comunicaron a la Base de Datos Nacional de Subvenciones.

Existe por un motivo concreto: ese bloque **falla de forma invisible**. El párrafo de la cifra nace con `hidden` y solo se muestra si `pintarCifraBdns()` encuentra sus `id` y consigue sumar los campos de `/estadisticas/resumen-convocatorias`. Si algo se rompe no hay hueco, ni error en consola, ni un 500: simplemente el dato deja de estar, y eso no se detecta mirando la página.

Se comprueban los tres puntos de rotura reales: que los `id` del HTML sigan siendo los que busca el JS, que el endpoint siga exponiendo `concedidas` e `importe_total`, y que la convocatoria EPA 2022 siga declarada en `CONVOCATORIAS_EN_BDNS` —sus 592 concesiones sí se comunicaron, y si se cayera de esa lista la web pasaría a afirmar que no se comunicó ninguna—.

No se comprueba el número en sí: sale de la base de datos y cambia cuando entra un año nuevo. Lo que se verifica es que la maquinaria que lo calcula sigue conectada.

Dos comprobaciones más, sobre cómo se presenta el dato: que el número lleve **punto de millar** (en español los de cuatro cifras no lo llevan, y «2030 concesiones» rodeado de años se lee como si fuera uno), y que la cifra **no se presente como el total absoluto** — excluye una concesión de 4.684,91 € de 2022 que la BDNS tampoco tiene, así que decir «en total» contradiría al párrafo siguiente de la propia página.

#### test_deteccion_convocatorias.py

Fija qué convocatorias de la API BDNS son las que recoge este proyecto y cuáles no. La búsqueda por descripción devuelve también premios, certámenes artísticos y otras líneas de subvención de la misma Dirección General.

Cubre las **dos copias** del detector —`bdns_lookup._detectar_tipo` y `check_bdns.detectar_tipo`, duplicadas a propósito porque la carga y el cron no comparten código— con los títulos literales que devuelve la API, e incluye un test de que ambas clasifican igual: si se toca una y no la otra, salta.

El riesgo que cubre es asimétrico, y por eso el detector prefiere descartar: clasificar de menos hace que la carga caiga al respaldo de `_FECHAS` y que el cron registre «Tipo no detectado — Omitida», dos fallos visibles; clasificar de más escribe el número, la fecha y el título equivocados en la base, o da de alta una convocatoria que no toca, sin que nadie se entere.

El último test es una segunda red sobre `cargar_indice_bdns()`: aunque el detector fallara, dos convocatorias en la misma clave `(año, tipo)` deben avisar y conservar la primera, en vez de que la última gane en silencio.

#### test_coherencia_dataset.py — el fichero que se publica

`data/final/dataset_unificado.json` va en el repo, así que cualquiera puede
sumarlo por su cuenta. Si sus totales no coinciden con los de la web, el que
queda mal es el proyecto.

Lo que vigila son incoherencias que **no rompen nada**. `cargar_dataset` filtra
por estado al crear las concesiones, así que la base sale bien aunque el
fichero esté mal, y nadie se entera.

Es lo que pasó con el Ayuntamiento de Ejea de los Caballeros: 79 puntos, que es
exactamente el umbral de corte de EELL 2025. El xlsx del BOE trae, para algunas
de las que se quedan en la línea, lo que habrían recibido, y el parser lo
copiaba sin mirar el estado. Quedó como no beneficiaria y con 63.365,28 €: el
fichero sumaba 16.848.845,14 € y la web 16.785.479,86.

El último test compara las beneficiarias de EELL 2025 con el anexo oficial y
documenta una errata del propio BOE: **publica a dos municipios con el mismo
NIF** —`P4601200A`, que es el de Alborache, puesto también en Bellreguard—. El
parser cruza por expediente y no le afecta; el test fija ese comportamiento y
avisa si algún día el Ministerio corrige el anexo.

#### test_tipo_beneficiario.py — protectora o entidad local

`cargar_dataset` no sabe lo que es una entidad: lo deduce de la convocatoria en
la que aparece. Acierta en 3.494 de 3.501 casos y falla cuando alguien se
presenta a la que no le toca, que pasa todos los años: **diecisiete entidades
aparecen en los dos tipos de convocatoria**, cinco de ellas aparecidas con EPA
2026. Dos ayuntamientos acabaron contados como protectoras en la portada.

El error no da ningún síntoma: la cifra sale, suma bien con el total y nadie
sospecha. Se descubrió cuadrando la API contra la base.

Lo que vigila el fichero **no es la cifra**, que cambiará al cargar cada
convocatoria nueva, sino que ningún caso dudoso entre sin que alguien lo mire:

| Test | Qué caza |
|------|----------|
| Ningún CIF que empiece por P, Q o S cuenta como protectora | La letra P es exclusiva de corporaciones locales y no admite excepciones. Es el caso que se escapó |
| Toda entidad presentada a los DOS tipos está revisada a mano | El punto exacto donde la deducción puede fallar. Al cargar un año nuevo es normal que salte: se revisa cada caso una vez |
| El cargador y la migración dicen lo mismo | Son dos sitios que no se llaman entre ellos: el script arregla las bases nuevas y la migración las que ya existen. Si uno se queda atrás, la cifra depende de cómo se montara la base |
| Ninguna entidad recolocada cobró | Es lo que permite afirmar que el arreglo no toca importes ni concesiones. Si algún día hubiera que mover a una que sí cobró, habría que repasar esas cifras también |

**La G no sirve como regla**, y por eso no hay test en ese sentido: la usan las
asociaciones, pero también algunas mancomunidades, que sí son entidades
locales. La señal buena es la resolución del BOE —la causa de exclusión nº 1
dice literalmente qué no es la entidad—, y eso no se puede automatizar: se
mira una vez por caso.

#### test_recursos_documentos.py — los PDF propios y el reparto en grupos

Comprobación sobre los PDF que la web sirve en vez de enlazar fuera. Existe
porque el fallo típico aquí no es de código: el HTML enlaza
`assets/docs/loquesea.pdf`, el fichero se queda sin subir al repo y el enlace
devuelve un 404 que nadie ve hasta que alguien lo pulsa. El test recorre los
nombres declarados, exige que estén enlazados, que el fichero exista, que pese
algo razonable y que empiece por `%PDF-`.

**El reparto en cuatro grupos añadió tres cosas más.**

La primera la destapó el propio reparto: el helper `_bloque_lista()` cogía la
**primera** lista de la página y devolvía las cuatro primeras entradas, dejando
nueve sin comprobar. No falló nada —los tests siguieron en verde sobre un
tercio de los datos— hasta que uno de ellos buscó una frase que había quedado
fuera. Ahora junta las cuatro y exige que sean cuatro.

La segunda cuenta las entradas y busca repetidas. Mover trece bloques de HTML
de una lista a cuatro es un copiar y pegar largo: deja una entrada duplicada en
dos grupos o la pierde entera, y ninguna de las dos cosas se ve —la página
queda igual de bien y nadie echa de menos lo que no está—.

La tercera **calcula el contraste** de los enlaces sobre el fondo de cada grupo
y falla por debajo de 4,5:1. No es un test de estilo: el verde del sitio
(`#2E7D32`) se quedaba en 4,07–4,35:1 sobre los pastel, y un enlace que no
contrasta se sigue viendo —de ahí que el fallo pase desapercibido—, solo que no
para todo el mundo. Si mañana se añade un grupo con otro color, el test lo
calcula solo.

**Las portadas.** Seis entradas llevan la miniatura de la primera página de su
PDF. Se comprueba que la portada lleve al mismo documento que el título (si no,
la imagen enseña una cosa y el enlace lleva a otra, y las dos funcionan), que
las dimensiones declaradas en el HTML sean las reales del fichero, y que la
forma de la miniatura coincida con la de la primera página del PDF. Esto
último es **parcial y conviene saberlo**: distingue un apaisado de un A4, así
que caza que el tríptico lleve la portada de un informe, pero no que dos A4
estén intercambiados.

**El origen de lo que no es nuestro.** Tres de los documentos alojados no los
ha hecho esta web, o se apoyan en material de otros: la guía para adoptantes
(La Gata Pirata), las protecciones de ventanas (SOS Felinos, que es lo que
citan sus propias Fuentes) y la gestión ética de colonias (FDCats). El test
exige que cada entrada lo diga en la web, no solo dentro del PDF: mucha gente
lee la lista y no abre el documento.

**Y que la marca del PDF coincida con lo que dice su entrada.** Dos de esos
documentos se sirven desde el 1-12-2026 en una versión **sin** la marca de la
asociación, mientras la versión con marca sigue existiendo fuera del repo. El
día que haya que actualizar el contenido, reexportar desde el original y
subirlo encima no da ningún error: el enlace funciona y la portada se regenera
igual, pero la web empieza a servir un logo que su entrada no menciona.
`test_la_marca_del_pdf_coincide_con_lo_que_dice_su_entrada` abre los PDF y
revisa **tres sitios**: el texto de todas las páginas —el pie no iba en la
primera—, el diccionario de metadatos y los paquetes XMP. Y busca cosas
distintas en cada uno, que es la parte que importa: en el cuerpo, solo los
datos de contacto (`RASTROS_EN_EL_CUERPO`), porque el nombre de la asociación
a secas es ahí una **cita legítima** —protecciones la nombra entre sus
fuentes—; en los metadatos, también el nombre (`RASTROS_EN_METADATOS`), porque
un campo «autor» no es una cita, es una firma. El primer intento de este test
usaba la misma lista en los dos sitios y daba por bueno un fichero que llevaba
`/Author = Asociación La Gata Pirata`. El test gemelo comprueba lo contrario:
que una entrada sin marca no atribuya el documento a la asociación.

**Y los metadatos no se buscan en los bytes crudos del PDF, a propósito.**
Parece más simple y sería un test traicionero: hoy «Gata Pirata» no aparece en
crudo solo porque el cuerpo del documento va comprimido, y el día que un
exportador no comprima, el test fallaría señalando una cita que es correcta.
`_paquetes_xmp()` extrae únicamente los paquetes `<?xpacket …?>`.

**La ruta del disco de quien imprimió el PDF.** Ya pasó: el resumen del
RD 986/2026 salió de Edge con el pie del navegador puesto y
`file:///C:/Users/<usuario>/…` impreso en las cuatro páginas, y se vio
extrayendo el texto, no mirándolo.
`test_ningun_pdf_publica_la_ruta_del_disco_de_quien_lo_hizo` lo revisa en
**todos** los documentos alojados y no solo en los nuevos, porque son ficheros
que se regeneran de vez en cuando y el riesgo vuelve con cada exportación.

**Que la lista de alojados no se deje ninguno fuera.**
`DOCUMENTOS_ALOJADOS` se mantiene a mano, así que comprobaba lo que alguien se
acordó de apuntar: le faltaba el escrito principal de la entrada de compra
pública de pienso, el único PDF enlazado de la página que nada comprobaba que
existiera. `test_la_lista_de_alojados_no_se_deja_ninguno_fuera` saca los
enlaces de la propia página y exige que todos estén vigilados, así que un
documento nuevo entra solo.

Los cinco fallos se provocaron a mano para comprobar que se cazan, y se
verificó aparte que el barrido llega de verdad a los tres sitios, con una
cadena conocida de cada uno.

**El panel blanco.** Un test exige que las listas vayan sobre
`.lista-documentos--panel` y que el panel reserve el hueco de las viñetas. Es
lo que iguala esta página con Recursos: los pastel son los mismos valores en
las dos, pero allí solo asoman alrededor de unas tarjetas blancas y aquí
cubrían el bloque entero, así que la misma tinta parecía más oscura. Y tiene un
efecto que no es estético: con la lista sobre blanco, los enlaces en línea
recuperan el contraste del resto del sitio.

**El sello de caché.** Nginx sirve los `.webp` con `expires 1y`, así que una
portada regenerada no llegaría a quien ya tiene la anterior —hasta un año, y
sin ningún síntoma: la página carga igual de bien—. Cada `src` lleva un `?v=`
sacado del hash del fichero, y el test compara los dos. Cuando falla, **da el
valor correcto en el mensaje**, que es lo único útil que puede decir un test
así.

**El plegado.** Dos entradas larguísimas van en un `<details>`. El test exige
que el título y la descripción se queden fuera, y que el rótulo diga qué hay
dentro en vez de «leer más»: el buscador del navegador no entra en un
`<details>` cerrado, así que un rótulo vago hace que ese texto deje de poder
encontrarse en la página.

#### test_aviso_visitas.py

Protege el correo mensual con la evolución de las visitas. Lo que vigila por
encima de todo es **que ese correo no saque datos personales del servidor**: el
resumen de visitas lleva direcciones IP de los visitantes, y adjuntarlo o
pegarlo en el cuerpo sería dejarlas en un buzón sin ninguna necesidad. Se
comprueba que no haya adjuntos, que las cifras salgan del histórico —que va
filtrado— y no de los registros crudos, y que la salida del modo seco no
contenga ni una IP.

Dos más que fallarían en silencio: que un error de SMTP **no tumbe la tarea
programada** —un aviso que no sale no puede llevarse por delante lo demás— y
que el correo no diga cuántos informes están «sin descargar», porque el
servidor no tiene forma de saberlo. Ese último test mira la salida y no el
código, porque en el código la frase aparece en el comentario que explica por
qué no se usa.

#### test_evolucion_visitas.py

Protege el histórico de visitas y el informe de evolución. Lo que vigila son
cuatro cosas que fallarían sin dar ningún error:

- **Que el histórico no guarde direcciones IP.** Es el único fichero de
  `informes/` que se versiona, así que una IP aquí acaba publicada en el
  repositorio. Llegan por la cabecera Referer cuando alguien enlaza desde una
  URL con IP en vez de dominio, y ya pasó: se coló una IPv6 en la primera
  versión. Lo mismo con las cadenas tipo `${jndi:ldap:…}`, sondeos buscando
  Log4Shell que no son visitas de nadie.
- **Que siga versionándose.** Si alguien «limpia» el `.gitignore` y vuelve a
  excluir `informes/` entero, el fichero deja de subir y nadie se entera hasta
  que hace falta y no está. El test lo comprueba ejecutando `git check-ignore`,
  no leyendo el fichero de reglas, porque el detalle que lo hace funcionar es
  sutil: la carpeta se ignora como `informes/*` y no como `informes/`, ya que
  git no puede rescatar un fichero cuyo directorio padre está excluido.
- **Que los meses incompletos se marquen.** Comparar por totales un mes de 17
  días con otro de 30 inventa una caída del 45 % que no existe.
- **Que la gráfica vaya en SVG.** Los navegadores no imprimen fondos de color
  por defecto, así que unas barras hechas con `div` y `background` salen en
  blanco al guardar como PDF — con los números y las etiquetas flotando en el
  vacío. Se detectó imprimiéndolo, no leyéndolo.

#### test_traer_copias.py

Protege `scripts/traer_copias.sh`, que baja las copias de seguridad del
servidor. No comprueba que el `scp` funcione —eso se ve ejecutándolo— sino las
tres cosas que fallarían en silencio:

- Que las copias del servidor **no se mezclen** con los volcados locales.
  Restaurar la equivocada está entre los errores más caros posibles aquí, y los
  nombres son casi idénticos.
- Que **no acaben versionadas**: llevan las cuentas de usuario con sus hashes de
  contraseña.
- Que se verifique la **marca de cierre** del volcado. Uno cortado a medias
  restaura una base de datos incompleta, y eso es peor que no tener copia porque
  parece que ha funcionado.

Esa última no es una precaución teórica: al probar el script apareció
`backups/backup_20260806_000000.sql`, de **0 bytes**, ahí desde agosto. El
fichero existe y tiene buen nombre, así que nunca habría saltado a la vista.

#### test_favicon.py

Nace de un dato del informe de visitas de septiembre de 2026: **224 peticiones a
`/favicon.ico` devolviendo 404** en treinta días. Las páginas declaran
`<link rel="icon" href="assets/img/logo.png">`, pero navegadores, lectores de RSS
y buscadores piden `/favicon.ico` a la raíz de todas formas, y allí no había
nada.

Es el tipo de fallo que dura meses porque **no rompe nada visible**: la web se ve
igual, nadie recibe un error, solo se ensucia el registro. Se detectó mirando el
apartado «rutas que no existen» del informe, donde casi todo es ruido de sondeos
automáticos —y por eso el propio informe avisa de que ahí solo preocupa lo que
sea tuyo.

Se comprueba que el fichero existe en la raíz y no en `assets/`, que tiene
cabecera ICO de verdad (renombrar un PNG no vale: parte de los clientes que
piden esa ruta son justamente los que no interpretan PNG), que lleva los tamaños
de 16 y 32 px, y que la regla de Nginx con `expires 1y` sigue incluyendo la
extensión `.ico`.

#### test_aviso_provisional_2026.py

Vigila los avisos de las **propuestas de resolución provisional de 2026** que
hay en `estadisticas-eell.html` y en `estadisticas-epas.html`, y sobre todo su
caducidad.

Dos cosas pueden quedarse obsoletas sin dar ningún error. **El enlace**: la
propuesta provisional no se publica en el BOE —el art. 13.4 de la Orden
DSA/1352/2022 solo obliga a ponerla en el portal del Ministerio— y desaparece de
allí cuando sale la definitiva; de ahí la copia propia en `data/raw/eell/2026/`.
Y **el aviso entero**: en cuanto los datos de 2026 entren en el análisis, el
texto pasa a contradecir a su propia página, porque dice «las cifras llegan
hasta 2025» mientras los gráficos muestran 2026.

Lo interesante es el último test: no mira el calendario, **mira los datos**. Si
aparecen registros EELL de 2026 en el dataset con el aviso todavía puesto, falla
y el mensaje dice qué editar —el bloque de la página y la entrada `'eell-2026'`
de `DOCS_PROVISIONALES` en `home.js`—. El recordatorio no es un comentario en el
HTML que se pueda pasar por alto, es un test rojo.

**En qué fase está cada línea** (22-12-2026). Las dos convocatorias ya no van a
la vez, y el fichero lo dice explícitamente en `FASE`. Mientras un aviso es una
propuesta hay que advertir de que las cifras pueden cambiar por alegaciones;
cuando la resolución ya es definitiva hay que decirlo —si no, quien lo lea
seguirá creyendo que son números en el aire— y **no puede quedar rastro del
plazo de alegaciones**, que es un trámite cerrado. Dos tests más atan las cifras
del banner de EPA a lo que sale del parser de la resolución, para que no se
escriban de memoria.

Esto se añadió porque el banner de EPA se quedó obsoleto en producción **por
segunda vez**. La definitiva salió el 21-12-2026 y durante un día entero el
aviso siguió diciendo que la convocatoria «sigue en trámite», con las cifras de
la propuesta (444/196/119) cuando las buenas eran 448/189/122. Ningún test lo
cazó, ni esa vez ni la anterior, y por el mismo motivo las dos: todos
comprobaban **si el aviso debía existir** —y debía, porque 2026 no está
cargado—, no **qué decía**.

De paso salió un fallo en el propio fichero de tests: buscaban las palabras en
el **fichero crudo**, así que se daban por satisfechos con lo que pusiera un
comentario de mantenimiento y daban verde contra un banner que decía otra cosa.
Ahora hay un `_texto_visible()` que quita comentarios y etiquetas antes de
buscar. La lección es general: **un test que lee el fichero entero no está
leyendo lo que lee la gente.**

Los otros comprueban decisiones que parecen de estilo y no lo son. **Que cada
plazo se dé como su fuente permita**, que es donde las dos líneas se separan: el
de EELL corre desde una notificación individual que no se publica, así que la
web dice «en torno al 23 de octubre» y un test impide que alguien lo "limpie" a
una fecha cerrada; el de EPA corría desde la publicación en la BDNS, que sí es
pública —la propia API la expone en el campo `datPublicacion`—, así que su plazo
se dio cerrado mientras existió. **Que las anclas existan** en la página a la que enlaza la
portada, porque una mal escrita lleva al principio sin avisar. Y que las URL de
los documentos **no se dupliquen** en `home.js`: la de EELL caduca, y tenerla en
dos ficheros es garantía de corregir solo uno.


### Tipos de test utilizados

- **Smoke**: verifica que el sistema arranca y responde mínimamente.
- **Funcional**: comprueba que una funcionalidad completa (endpoint + lógica + BD) produce el resultado esperado.
- **Unitario**: prueba una pieza de lógica aislada (validador de contraseña, funciones de normalización, helpers del parser).
- **Seguridad**: verifica que el control de acceso funciona correctamente (rutas protegidas).
- **Configuración**: verifica que los archivos de infraestructura (certificados, Nginx) tienen el contenido correcto sin necesitar el stack levantado.

La técnica de **caja negra** se aplica cuando el test solo mira la entrada y la salida (código de respuesta, estructura JSON). La técnica de **caja blanca** se aplica cuando el test conoce la lógica interna y diseña los casos en función de ella (filtros, paginación, validaciones específicas, casos límite del parser).

#### test_datos_sin_escribir_a_mano.py — el fallo que no da error

Agrupa los tests de un fallo que se ha repetido tres veces y que nunca da un
error: **una cifra o un año escritos en el HTML mientras el dato de verdad lo
elige la API**. No hay excepción, no hay hueco en blanco, no hay nada en
consola; la página simplemente empieza a afirmar algo que ya no es cierto.

Casos que lo originaron:

| Dónde | Qué pasó |
|-------|----------|
| Portada | Anunciaba un rango de años fijo mientras los gráficos avanzaban |
| Nota del asterisco de EELL | Decía 5 entidades recurrentes cuando el KPI, ya dinámico, decía 14 |
| Modal de causas de EELL | Explicaba 2025 mientras la gráfica pintaba 2026, porque el año lo decide `causas_anio` |
| Modal de causas de EPA | El mismo caso, detectado antes de que salieran las definitivas de 2026 |
| Top beneficiarios de EPA | El subtítulo prometía importe acumulado y la gráfica pintaba el top de un año: de diez nombres solo coincidían dos |

Qué NO exige: que *todo* salga de la API. Los nombres de las entidades
recurrentes siguen escritos a mano a propósito, porque en la base están en
mayúsculas y sin acentos (`DIPUTACION DE CUENCA`) y generarlos produciría
«Diputacion» y «de el Carpio de Tajo». Se comprobó antes de decidirlo. Lo que
el test exige es que el **texto de respaldo** del hueco que rellena el JS no
lleve cifras: si la petición falla, la página no debe afirmar nada que no haya
calculado.

Los dos últimos tests son candados de regresión del top de EPA: una fixture
con tres convocatorias monta a propósito dos entidades que solo se distinguen
si el cálculo es acumulado —una cobra 1.000 € tres veces, la otra 2.000 € una
sola vez y es la primera del último año—, de forma que leer el año suelto en
vez del acumulado invierte el resultado y el test lo ve.

Los de la gráfica del punto de corte leen el cuerpo de `crearGraficoUmbral`
**sin los comentarios**, con el helper `_codigo_de_la_grafica_del_corte()`. Hace
falta porque esos comentarios citan 2021 y 2022 para explicar por qué se filtran
esos años, y los tests que vigilan que no haya años escritos a mano pasaban por
culpa del propio comentario que explicaba el filtro. La regla que queda: **el
comentario puede nombrar el dato; el código, no**. Al revés también cuenta —una
comprobación llegó a afirmar sobre el texto de un comentario, y eso es vigilar la
prosa, no el código—, así que lo que se mira es la estructura: que el
`pointRadius` numérico vaya pegado al `rotulo: 'Colonias'` y el calculado al de
abandonados.

**La referencia de escala de la portada** (siete tests) entra aquí por lo
mismo. Bajo los «16,8 M€» del importe total se dice ahora a cuánto sale por
habitante **y año** y qué parte es del gasto del Estado, y esa frase entera la
calcula `home.js`. Escrita a mano envejecería al revés que el
resto: el número grande de al lado crece solo cada convocatoria y la
referencia se quedaría quieta, que es peor que no ponerla.

Los tres tests que no van de eso vigilan cosas que **no dan error**:

| Test | Lo que ata |
|------|-----------|
| `..._anual_divide_de_verdad_y_descarta_el_ano_a_medias` | Dos trampas: decir «al año» sin dividir (16,8 M€ entre la población son 34 céntimos, pero de seis años) y dividir entre seis años cuando 2026 va a medias, que rebaja la media de 6,0 a 5,6 céntimos — en la dirección que le conviene a la frase |
| `..._poblacion_usada_es_un_dato_externo_con_fuente...` | Que la población del INE cite su fuente y esté en el orden correcto: con un cero de menos la web diría «3,38 € por habitante» con el mismo aplomo |
| `..._gasto_del_estado_cita_su_fuente_y_es_del_orden_correcto` | Lo mismo con el presupuesto, que además no es *un* número sino varios agregados |

A ese último lo acompaña `..._no_promete_mas_precision_de_la_que_tiene`: el
porcentaje se redondea a una cifra significativa porque el cuarto decimal
depende del agregado presupuestario que se elija (0,0006 % con 500.000
millones, 0,0004 % con 700.000).

Todos se probaron contra el fallo que dicen cazar antes de darlos por buenos,
según la regla del proyecto: se rompió a propósito el HTML, el periodo, la
población, el presupuesto, la unidad de tiempo y el redondeo, y todos
fallaron.

#### test_descarga_png_ficha.py — una descarga que sale bien y está mal

La ficha de entidad se puede descargar como imagen. Una descarga rota se nota
sola; lo que vigila este fichero es lo contrario: un PNG impecable —buen
fondo, buena resolución, su pie— al que le falta algo.

| Fallo | Cómo se ve |
|-------|------------|
| Los botones dentro de la zona capturada | La imagen lleva dibujado un «← Volver al buscador» |
| Recortar de más el envoltorio | Falta la tabla, o el desglose de agrupación, que solo sale en algunas EELL |
| Las tablas hacen scroll horizontal | La imagen sale entera salvo la última columna |
| Fondo transparente | Ilegible en un chat con tema oscuro, que es donde se reenvía |
| Sin pie de procedencia | Circula sin decir de dónde salen los datos ni de cuándo son |
| `ficha-png.js` cargado después de `entidad.js` | El botón no aparece nunca, sin error ni consola |
| El pie añadido después de medir el alto | La última línea sale partida por la mitad |
| El lienzo de Chart.js copiado por su bitmap | El gráfico sale al doble y se mete encima del rótulo |
| El gráfico dibujado a la resolución de la pantalla | Las gráficas borrosas y el texto nítido, en la misma imagen |
| Badges con `padding` vertical y sin `line-height` | El texto sale fuera de la pastilla |
| Márgenes entre párrafo y tabla | La tabla se dibuja encima del texto y lo tapa |

**Los botones «↓ PNG» de las gráficas** tuvieron el mismo problema de fondo y
no se notaba: `chart.toBase64Image()` exporta el lienzo y nada más, así que la
imagen salía perfecta —nitidez, colores— y era un rosco sin título, sin leyenda
y sin la nota que dice de qué convocatoria es. Ahora fotografían la tarjeta
entera (`captura-png.js`), escondiendo los botones durante la foto.

Los tres últimos salieron de mirar un PNG de verdad, no de imaginarlos, y los
tres comparten causa: **html2canvas no dibuja igual que el navegador**. Las
correcciones viven en un «modo foto» (`.ficha-captura--en-foto`) que se pone
justo antes de medir y se quita siempre en el `finally`. Como esa clase toca la
página de verdad y no una copia, hay un test dedicado a que la limpieza no
dependa de que todo vaya bien: si sobreviviera a un error, la ficha se quedaría
con un pie de imagen puesto y las tablas desbordando en móvil.

Y el del orden de los `<script>` es el que mejor resume el fichero: un oyente
que se registra después del aviso no se queja.

#### test_js_sin_funciones_fantasma.py — el corte que se lleva de más

Al retirar los badges de tendencia se borró un bloque de `home.js` tomando como
límites dos cadenas de texto. Entre esas dos cadenas no estaba solo lo que se
quería quitar: se fueron por delante `mostrarErrores()`, `configurarDescarga()`,
`formatearMiles()` y `formatearMillones()`.

**Tres de las cuatro gráficas de la portada dejaron de dibujarse.** Ningún test
falló —esas funciones solo se usan al pintar gráficos, que los tests no
ejecutan— y no se veía nada salvo tres tarjetas vacías, que es exactamente el
aspecto que tiene una tarjeta que todavía no ha cargado.

Es la **segunda vez** que un corte por índices se lleva más de la cuenta en este
proyecto. La primera la cazaron los tests por casualidad; esta no la cazó nadie,
la vio la usuaria mirando la página.

El test no comprueba una función concreta: comprueba la regla general de que
**todo lo que se llama tiene que existir**. Lee cada fichero de `frontend/js/`,
saca los identificadores invocados y los contrasta con lo que hay definido en
ese fichero, lo que otros publican en `window`, las funciones globales que
comparten `utils.js` y `mapa-ccaa.js`, y los globales del navegador.

Límite conocido y comprobado: si la función borrada existe con el mismo nombre
en otro fichero, no la ve. De las cuatro del accidente habría cazado tres —
`configurarDescarga` está también en las dos páginas de estadísticas. Es una red
de seguridad, no una demostración; con que salte una de las cuatro, basta.

#### test_paginas_transparencia_herramientas.py — una mudanza a medias

`recursos.html` mezclaba tres cosas que no se parecen —un directorio de
organizaciones, un estudio sobre qué datos no publican los ayuntamientos y una
lista de documentos para hacer trámites— y la portada terminaba con el bloque
más largo de la página, justo donde menos se lee.

La distinción fina, que no es evidente y conviene no deshacer: **qué datos
faltan** es una denuncia y vive en Transparencia; **cómo pedir información
pública** es ayudar con un trámite y vive en Herramientas. Las dos hablan de la
Ley 19/2013 y aun así son cosas distintas.

Lo que vigila el fichero es lo que una mudanza rompe sin dar error:

| Fallo | Cómo se ve |
|-------|------------|
| Un bloque que se queda en las dos páginas | Las dos se ven bien por separado |
| Un enlace que apunta a donde ya no está | Lleva a una página que existe, sin lo que prometía |
| Una página con el menú viejo | Pierde una entrada, y nadie mira un menú que «ya estaba bien» |
| El JS que se queda en la página de origen | El párrafo nace con `hidden`: ni hueco ni error |

Ese último es el caso real de la cifra de la BDNS: la calculaba `home.js` de
paso, aprovechando una petición que ya hacía para otra cosa. La tabla se quedó
en la portada y el bloque se fue, así que el cálculo se mudó a
`js/transparencia.js` con su propia petición.

Y un enlace que no estaba en ninguna página: `scripts/recordatorio_licitaciones.py`
lee de la web la fecha de los datos para no duplicarla, y leía `recursos.html`.
Al mudarse esa tabla, el aviso habría salido sin fecha. Lo cazó su test.

**La misma cabecera en las tres, y un solo `<h1>` por página.** `<h1>` con el
nombre de la página, subtítulo de una línea, y debajo las tarjetas con su rótulo
en `<h2>`. Herramientas repetía el suyo dentro de la tarjeta —«Guías, documentos
y herramientas» justo debajo de «Herramientas»—, y dos `<h1>` no dan error en
ningún sitio: dejan sin saber cuál es el título y quien navega por encabezados
los oye los dos.

Se comprueba además que la cabecera esté en el **mismo `<section>`** que la
primera tarjeta. Separadas se suman los dos `padding` de `.seccion` y la tarjeta
arranca media pantalla por debajo del menú, que es el hueco que tenían
Transparencia y Herramientas.

Y de ahí sale un test que parece ajeno al fichero. Al probar a titular
Transparencia con el propio `id="estadistica-titulo"`, ese título pasó a `<h1>`
y se salió de la regla de `scroll-margin-top`, que cubría `h2[id]`, `h3[id]` y
`section[id]`. Como ese id es el destino de un enlace desde `metodo-cer.html`,
el salto dejaba el título tapado por la barra fija, sin error de ningún tipo.
El título volvió a `<h2>`, pero el test exige que la regla cubra `h1`, `h2` y
`h3`: qué nivel tenga un encabezado hoy no debería decidir si el salto
funciona.

---

## Pruebas manuales de HTTPS

Realizadas con Docker levantado y `subvencionesDGDA.local` añadido al `/etc/hosts`.

| # | Prueba | Resultado esperado | Verificado |
|---|--------|-------------------|------------|
| 1 | `https://subvencionesDGDA.local` en el navegador | Carga la aplicación con aviso de certificado autofirmado; al aceptar, funciona completamente | ✔ |
| 2 | `http://subvencionesDGDA.local` en el navegador | Redirige automáticamente a HTTPS (código 301 visible en Network del DevTools) | ✔ |
| 3 | Network tab del DevTools en `/solicitudes/` | La petición fetch a la API va por `https://` y devuelve 200 | ✔ |
| 4 | Headers de respuesta en DevTools | `Strict-Transport-Security`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` presentes | ✔ |
| 5 | `Remote Address` en DevTools | Muestra `127.0.0.1:443` — confirma que va por el puerto HTTPS | ✔ |
| 6 | `http://localhost` sigue funcionando | La aplicación sigue accesible por localhost sin romper el flujo de desarrollo | ✔ |

---

## Pruebas manuales del frontend

Las pruebas manuales se realizaron navegando por la aplicación en `http://localhost/` con la aplicación levantada en Docker. Se verificaron los flujos principales y se detectaron tres errores que no estaban cubiertos por los tests automáticos.

### Flujos verificados

| # | Pantalla | Acción | Resultado esperado | OK |
|---|----------|--------|-------------------|-----|
| 1 | Inicio | Carga de métricas del dashboard | Números correctos (6396 solicitudes, 8 convocatorias, etc.) | ✔ |
| 2 | Solicitudes | Buscar sin filtros | Tabla con resultados y "Página 1 de N" | ✔ |
| 3 | Solicitudes | Filtrar por tipo EPA | Solo aparecen protectoras de animales | ✔ |
| 4 | Solicitudes | Filtrar por tipo EELL | Solo aparecen ayuntamientos; aparecen filtros CCAA y Provincia | ✔ |
| 5 | Solicitudes | Filtrar por EPA 2025 | Aparece el filtro de Línea de actuación | ✔ |
| 6 | Solicitudes | Navegar entre páginas | El contador "Página X de Y" se actualiza correctamente | ✔ |
| 7 | Solicitudes | Clic en una fila | Navega a la ficha de entidad con el CIF correcto | ✔ |
| 8 | Ficha entidad | Carga con `?cif=` en la URL | Muestra solo las solicitudes de esa entidad | ✔ |
| 9 | Login | Introducir contraseña incorrecta | Mensaje de error sin revelar si el email existe | ✔ |
| 10 | Login | Intentar acceder a zona privada sin sesión | Redirige al login | ✔ |
| 11 | Registro | Contraseña sin mayúscula | Validación client-side impide enviar el formulario | ✔ |
| 12 | Zona privada | Acceder con sesión activa | Muestra email, fecha de alta y rol correctamente | ✔ |
| 13 | Estadísticas | Carga de gráficos | Los tres gráficos se renderizan con datos reales | ✔ |

### Errores detectados y corregidos

#### Error 1 — Filtro CCAA no devolvía resultados en ninguna comunidad

**Detectado en:** prueba manual del filtro de CCAA en el buscador de solicitudes.

**Síntoma:** al seleccionar cualquier comunidad autónoma y buscar, el resultado era siempre "No se encontraron solicitudes". Afectaba a las 17 comunidades del selector.

**Causa:** los atributos `value` de las opciones del `<select>` usaban claves internas sin tildes ni espacios (ej: `"valencia"`, `"madrid"`, `"castilla_la_mancha"`), mientras que la base de datos almacena los nombres oficiales completos (ej: `"Comunidad Valenciana"`, `"Comunidad de Madrid"`, `"Castilla-La Mancha"`). El backend hace una comparación exacta, por lo que nunca coincidían.

**Corrección:** se actualizaron los 17 `value` del select en `buscador.html` para que coincidan exactamente con los valores de la BD. Algunos casos especiales:

| Valor anterior | Valor corregido |
|---|---|
| `valencia` | `Comunidad Valenciana` |
| `madrid` | `Comunidad de Madrid` |
| `asturias` | `Principado de Asturias` |
| `navarra` | `Comunidad Foral de Navarra` |
| `baleares` | `Illes Balears` |
| `murcia` | `Región de Murcia` |

Además se añadieron **Ceuta** (`Ciudad Autónoma de Ceuta`) y **Melilla** (`Ciudad Autónoma de Melilla`), que existían en la BD pero no aparecían en el selector.

---

#### Error 2 — El selector de año mostraba 2021 y 2022 al filtrar por EELL

**Detectado en:** prueba manual del filtro de tipo EELL.

**Síntoma:** al seleccionar "EELL (ayuntamientos)" en el filtro de tipo, el desplegable de año seguía mostrando todas las opciones (2021–2025), incluyendo 2021 y 2022, años en los que no existe ninguna convocatoria EELL. Seleccionar esos años devolvía 0 resultados sin ningún aviso.

**Causa:** la función `actualizarFiltrosCondicionales()` en `solicitudes.js` gestionaba la visibilidad de los filtros CCAA, Provincia y Línea, pero no contenía lógica para filtrar las opciones del selector de año según el tipo seleccionado.

**Corrección:** se añadió lógica a `actualizarFiltrosCondicionales()` para ocultar las opciones 2021 y 2022 cuando el tipo es EELL, y para resetear el año seleccionado si el valor actual deja de estar disponible al cambiar de tipo.

---

### Comportamiento verificado del buscador por nombre

Se comprobó que el campo de búsqueda por nombre de entidad es tolerante a variaciones de escritura gracias a la configuración de cotejamiento (collation) de MariaDB:

| Búsqueda introducida | Resultado |
|---|---|
| `PROTECTORA` | Igual que `protectora` (insensible a mayúsculas) |
| `asociacion` | Igual que `asociación` (insensible a tildes) |
| `A Coruna` | Igual que `A Coruña` (la ñ se trata como n) |

El filtro de provincia (campo de texto libre) tiene el mismo comportamiento: el usuario puede escribir `Malaga`, `málaga` o `MÁLAGA` y obtendrá los mismos resultados.

---

## Prueba manual rápida de la API (con Docker levantado)

Para verificar los endpoints directamente o preparar una demostración, abrir `http://localhost/docs`.

Crear el usuario de demo en `POST /auth/registro`:

```json
{
  "email": "demo@bdns.es",
  "password": "Demo1234"
}
```

Respuesta esperada: `201`. Después hacer login en `POST /auth/login` con las mismas credenciales, copiar el `access_token` y pegarlo en el botón **Authorize** (campo HTTPBearer).

### Casos probados

| # | Endpoint | Parámetros | Código | Resultado |
|---|----------|-----------|--------|-----------|
| 1 | `GET /solicitudes/` | `anio=aaaa` | 422 | Error de validación — FastAPI rechaza el tipo incorrecto |
| 2 | `GET /solicitudes/` | `anio=2025&tipo=epa&limite=5&pagina=2` | 200 | Segunda página de EPA 2025, 5 registros, `total` correcto |
| 3 | `GET /solicitudes/` | `anio=2024&tipo=epa&estado=no_beneficiaria&limite=2` | 200 | 2 primeras EPA 2024 no beneficiarias |
| 4 | `GET /solicitudes/` | `tipo=eell&estado=concedida&limite=8` | 200 | 8 EELL concedidas |
| 5 | `GET /solicitudes/` | `cif=G23705205` | 200 | Solo solicitudes de ese CIF; `total` = número real de sus solicitudes |
| 6 | `GET /convocatorias/` | — | 200 | Lista de las 8 convocatorias del sistema |
| 7 | `GET /estadisticas/` | — | 200 | Agregados por año y tipo con importes totales |
| 8 | `GET /privado/perfil` | sin token | 401 | `{"error": 401, "mensaje": "No autenticado", ...}` |
| 9 | `GET /privado/perfil` | con token | 200 | Email, rol y fecha de alta del usuario |
| 10 | `GET /privado/resumen-exclusivo` | con token | 200 | Mensaje de bienvenida y lista de contenido exclusivo |

---

## Pruebas manuales de caché y rate limiting

Realizadas con Docker levantado. Verifican el comportamiento en el stack completo (Nginx → FastAPI) que los tests automáticos no pueden cubrir directamente.

| # | Prueba | Cómo realizarla | Resultado esperado | Verificado |
|---|--------|-----------------|-------------------|------------|
| 1 | `Cache-Control` en `/convocatorias/` | Abrir `https://subvencionesDGDA.local/convocatorias/` en el navegador con F12 → Network → seleccionar la petición → Response Headers | `cache-control: public, max-age=86400` visible en las cabeceras de respuesta | ✔ |
| 2 | Rate limiting en `/auth/login` | Ejecutar el bucle curl de abajo desde la terminal WSL | Los primeros 6 intentos (1 base + 5 burst) devuelven `401`; a partir del 7.º devuelven `429 Too Many Requests` | ✔ |

### Comando para verificar el rate limiting

```bash
for i in $(seq 1 16); do
  curl -sk -o /dev/null -w "%{http_code}\n" \
    -X POST https://subvencionesDGDA.local/auth/login \
    -H "Content-Type: application/json" \
    -d '{"email":"x@x.com","password":"Mal1234"}';
done
```

Resultado esperado:

```text
401  ← peticiones 1-6 (dentro del límite + burst)
401
401
401
401
401
429  ← peticiones 7-16 (límite superado)
429
429
...
```

---

## Pruebas manuales — agrupaciones, tramos y UX (rama 10a)

Realizadas con Docker levantado en `https://localhost`.

### Bugs corregidos en esta rama

#### Error 3 — Ficha de agrupación mostraba `[object Object]` e importes vacíos

**Detectado en:** prueba manual de la ficha de entidad para un ayuntamiento miembro de una agrupación EELL 2025.

**Síntoma 1:** el campo "Entidad representante" mostraba `[object Object]` en lugar del nombre del ayuntamiento.

**Causa:** el backend devuelve `representante` como objeto `{id_benef, nombre, cif, tipo_benef}`. En `entidad.js` se pintaba directamente `datos.representante` en un template literal, lo que convierte cualquier objeto a su representación string `[object Object]`.

**Corrección:** `datos.representante` → `datos.representante?.nombre`.

**Síntoma 2:** la columna "Importe asignado (€)" mostraba `—` para todos los miembros de la agrupación aunque la BD tenía valores reales.

**Causa:** el schema `MiembroAgrupacionOut` usa el campo `importe_asignado`, pero `entidad.js` buscaba `m.importe` (nombre incorrecto).

**Corrección:** `m.importe` → `m.importe_asignado` en el renderizado de la tabla de miembros.

**Tests añadidos:** entradas 145 y 146 de la tabla.

---

### Flujos verificados (rama 10a)

| # | Pantalla | Acción | Resultado esperado | OK |
|---|----------|--------|-------------------|-----|
| 14 | Buscador | Buscar EELL 2025 concedidas | Aparecen badges `T1`, `T2`, `T3` junto al nombre de cada entidad; la leyenda de tramos se muestra encima de la tabla | ✔ |
| 15 | Buscador | Buscar EPA o EELL de otro año | No aparecen badges de tramo ni leyenda | ✔ |
| 16 | Ficha entidad | Entidad EELL 2025 concedida con tramo | Badge `T1`/`T2`/`T3` visible junto al importe en la fila correspondiente; leyenda visible encima de la tabla | ✔ |
| 17 | Ficha entidad | Entidad miembro de agrupación EELL | "Entidad representante" muestra el nombre correcto (no `[object Object]`); importes asignados visibles para cada miembro | ✔ |
| 18 | Buscador | Buscar con filtros → clic en una fila → botón "Volver al buscador" | Los filtros y resultados se restauran exactamente igual que antes de entrar en la ficha | ✔ |
| 19 | Buscador | Abrir ficha desde una búsqueda → pulsar Atrás del navegador | Mismo comportamiento que el botón "Volver al buscador" | ✔ |
| 20 | Buscador | Limpiar filtros | La URL vuelve a `buscador.html` sin parámetros | ✔ |
| 21 | Ficha entidad | Acceder directamente a `entidad.html?cif=X` sin historial previo | El botón "Volver al buscador" redirige a `buscador.html` | ✔ |
| 22 | Buscador | Descargar CSV con filtros de provincia y línea activos | El archivo CSV contiene solo los registros filtrados (bug previo: estos filtros se ignoraban en la exportación) | ✔ |
| 23 | Buscador | Verificar campo `tramo` en la respuesta de la API | `curl -sk "https://localhost/solicitudes/?tipo=eell&anio=2025&estado=concedida&limite=1" \| python3 -c "import sys,json; d=json.load(sys.stdin); print(d['resultados'][0]['tramo'])"` → imprime `1`, `2` o `3` | ✔ |
| 24 | Home | Cargar `index.html` con Docker levantado | Aparece el bloque "Convocatorias" debajo de los KPIs con dos columnas: EELL y EPA, cada una con sus años, fechas y botones "Ver →" | ✔ |
| 25 | Home | Clic en "Ver →" de EPA 2025 | Abre el buscador con filtros `tipo=epa&anio=2025` pre-aplicados y resultados cargados | ✔ |
| 26 | Home | Fila 2026 EELL | Muestra fecha "8 abr 2026" y texto "Pendiente de resolución" en cursiva (sin botón Ver) | ✔ |
| 27 | Home | Verificar fechas de convocatoria en la API | `curl -sk "https://localhost/convocatorias/" \| python3 -c "import sys,json; [print(c['tipo_convoc'], c['anio_convocatoria'], c['fecha_convocatoria']) for c in json.load(sys.stdin)]"` → muestra fechas reales para todas las convocatorias excepto 2026 EELL que ya las tenía | ✔ |

---

## Pruebas manuales — recuperación de contraseña (rama 11b)

Realizadas con Docker levantado. Mailpit accesible en `http://localhost:8025`.

### Flujo principal

| # | Pantalla | Acción | Resultado esperado | OK |
|---|----------|--------|-------------------|-----|
| 28 | Login | Clic en "¿Olvidaste tu contraseña?" | Navega a `recuperar-password.html` | ✔ |
| 29 | Recuperar contraseña | Introducir email registrado y pulsar "Enviar enlace" | El formulario desaparece y aparece el mensaje "Si ese email está registrado, recibirás un enlace en breve"; en Mailpit aparece el email con el enlace | ✔ |
| 30 | Mailpit | Abrir el email recibido | Muestra remitente `noreply@subvencionesDGDA.local`, asunto correcto y enlace con token en el cuerpo | ✔ |
| 31 | Reset password | Copiar el enlace del email, abrirlo en el navegador, introducir contraseña válida y pulsar "Guardar" | Mensaje de éxito verde y aparece el enlace "Ir a iniciar sesión" | ✔ |
| 32 | Login | Iniciar sesión con la nueva contraseña | Login correcto, accede a la zona privada | ✔ |

### Casos límite verificados

| # | Prueba | Cómo realizarla | Resultado esperado | OK |
|---|--------|-----------------|-------------------|-----|
| 33 | Token inventado → 400 | `curl -sk -X POST https://subvencionesDGDA.local/auth/reset -H "Content-Type: application/json" -d '{"token":"tokenfalso123","contrasena_nueva":"Nueva1234"}'` | `{"error": 400, "mensaje": "Enlace inválido o expirado"}` | ✔ |
| 34 | Token ya usado → 400 | Abrir el enlace del email en el navegador por segunda vez, introducir contraseña válida y enviar; verificar en F12 → Network | Status 400, mensaje "Enlace inválido o expirado" en la página y en Response del DevTools | ✔ |
| 35 | Contraseña débil → 422 | `curl -sk -X POST https://subvencionesDGDA.local/auth/reset -H "Content-Type: application/json" -d '{"token":"cualquiera","contrasena_nueva":"debil"}'` | `{"error": 422, "mensaje": "Datos de entrada inválidos"}` | ✔ |
| 36 | Contraseñas no coinciden → validación frontend | Abrir `reset-password.html?token=inventado`, introducir contraseñas distintas y pulsar "Guardar" | Mensaje de error "Las contraseñas no coinciden" sin petición de red al backend (visible en F12 → Network: sin POST a `/auth/reset`) | ✔ |
| 37 | Token expirado → 400 | Abrir el enlace de un email pedido hace más de 15 minutos, introducir contraseña válida y pulsar "Guardar" | Status 400, mensaje "Enlace inválido o expirado" en la página y en F12 → Network → Response | ✔ |
