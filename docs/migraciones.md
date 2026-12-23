# Migraciones de base de datos

Una migración lleva una base de datos **que ya tiene datos** de una versión a la
siguiente. Aquí está cuándo hacen falta, cómo saberlo, y cómo ensayarlas antes
de tocar el servidor.

Los ficheros `.sql` viven en `scripts/migraciones/`.

## Por qué existen

`docker/init/modelo-fisico.sql` está montado en `/docker-entrypoint-initdb.d/`,
y MariaDB solo ejecuta lo que hay ahí **cuando el directorio de datos está
vacío**. En un despliegue con datos no se vuelve a ejecutar nunca.

Eso tiene dos consecuencias que no son obvias:

- **Una columna nueva no aparece sola.** Pero el modelo ORM sí la mapea, así que
  la API pediría `SELECT … columna_nueva …` contra una tabla que no la tiene:
  error 1054 y **500 en la portada**.
- **`cargar_dataset` no arregla datos ya cargados.** Es aditivo: inserta lo que
  falta, pero no reescribe filas existentes. No corrige nombres ni fusiona
  entidades duplicadas.

> **Nunca `reset-db` en el servidor.** Borraría la cuenta de administración y las
> `fecha_fin_plazo`, que no están en el dataset y se rellenan a mano desde el
> panel.

## Cómo saber si el despliegue que viene necesita una

Antes de desplegar, comparar lo que va a `main` con lo que corre en el servidor
(la última etiqueta desplegada):

```bash
# ¿Cambió el esquema?
git diff v1.6..main -- docker/init/modelo-fisico.sql

# ¿Cambió el modelo ORM?
git diff v1.6..main -- backend/app/models.py

# ¿Cambió el dataset o el pipeline que lo genera?
git diff --stat v1.6..main -- data/final/ scripts/data_processing/
```

**Si el primero o el segundo tienen salida, hace falta migración.** No hay
excepción: cualquier columna añadida, renombrada o borrada rompe la API si no se
aplica también en el servidor.

Si solo cambió el tercero, depende: datos **nuevos** los carga `cargar_dataset`
sin más, pero **correcciones sobre filas existentes** necesitan migración.

## Cómo escribirlas

- Un fichero por migración, `AAAA-MM-DD_descripcion.sql`, en `scripts/migraciones/`.
- **Idempotentes**: lanzarlas dos veces no puede estropear nada. `ADD COLUMN IF
  NOT EXISTS`, `UPDATE` con valores absolutos, y comprobar antes de borrar o
  fusionar.
- Comentar **de dónde sale cada dato**. Una migración que corrige datos públicos
  tiene que poder justificarse: en `2026-08-23_periodo_y_erratas.sql` cada
  corrección lleva su fuente (BOE, BDNS, registro de asociaciones).
- Cuidado con los nombres de columna: se escriben de memoria y **no coinciden con
  los del ORM**. `Agrupacion.id_represent` es `id_represent` en la tabla, no
  `id_benef_representante`. Ese error concreto tumbó el primer ensayo.

## Cómo ensayarlas

Esto no es opcional para una migración que toca datos. Se monta una réplica del
estado del servidor en una base aparte y se lanza ahí primero.

```bash
# 1. Sacar el esquema y el dataset de la versión que corre en el servidor
git show v1.6:docker/init/modelo-fisico.sql > /tmp/esquema_v16.sql
git show v1.6:data/final/dataset_unificado.json > /tmp/dataset_v16.json
git show v1.6:data/final/causas_exclusion.json > /tmp/causas_v16.json
git show v1.6:scripts/data_processing/cargar_dataset.py > /tmp/cargar_v16.py

# 2. Redirigir el esquema a la base de ensayo: el fichero trae su propio
#    `USE bdns_dgda` y si no se cambia escribe en la base real
sed -E 's/bdns_dgda/bdns_ensayo/g' /tmp/esquema_v16.sql > /tmp/esquema_ensayo.sql

# 3. Crearla y cargarla (ver el detalle en el historial de implementación)
#    Importante: añadir a mano lo que el dataset NO trae y el servidor sí tiene
#    —las convocatorias que insertó el cron y la cuenta de administración—,
#    porque son justo las que una migración mal escrita se lleva por delante.

# 4. Lanzar la migración contra bdns_ensayo, y comprobar TRES cosas:
#      · que no da error
#      · que el resultado es idéntico al de una carga limpia desde el pipeline
#      · que lanzarla una segunda vez no cambia nada
#      · que la cuenta de administración sigue ahí

# 5. Borrar la réplica
DROP DATABASE bdns_ensayo;
```

La comparación del punto 4 es la que de verdad prueba algo: si la base migrada
queda igual que una cargada desde cero, la migración es correcta.

## Cómo aplicarlas en el servidor

En `manuales/manual-despliegue.md`, apartado «Cuando el despliegue trae cambios
de esquema o de datos». Resumen: backup, migración, y **después** reconstruir el
backend — al revés, el servidor sirve 500 hasta que la migración pase.

Un detalle que cuesta un intento fallido si se pasa por alto: las variables
`MYSQL_*` viven en `docker/.env`, **no en el shell del servidor**. Hay que dejar
que las expanda el `sh` de dentro del contenedor, con comillas simples:

```bash
docker compose exec -T db sh -c 'mariadb -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE"' \
    < ../scripts/migraciones/AAAA-MM-DD_descripcion.sql
```

Con comillas dobles las expande el shell del servidor, llegan vacías y `mariadb`
toma el `-p` como nombre de usuario: «Access denied for user `'-p'@'localhost'`».

## Historial

| Fichero | Qué hace |
|---|---|
| `2026-08-23_periodo_y_erratas.sql` | Añade `periodo_anio` y `periodo_matiz`; corrige el periodo de las 10 convocatorias, incluida la EELL de 2023 que constaba como anual siendo semestral; corrige el nombre de Carlet y Carrión de Calatrava; y fusiona las cinco entidades que el BOE publicó con dos CIF distintos |
| `2026-11-27_familias_causas.sql` | Añade la columna `familia` a `causas_exclusion`, para poder sumar los 78 códigos de 2023-2026 en la gráfica de EELL. **Necesita que se lance `cargar_dataset` después**: la columna la crea la migración, pero los valores los rellena el script, y sin ellos la gráfica sale vacía sin dar error |
| `2026-11-30_tipo_beneficiario.sql` | Corrige el `tipo_benef` de seis entidades: dos ayuntamientos contados como protectoras y cuatro asociaciones contadas como entidades locales. El KPI de la portada pasa de «1.339 y 2.022» a «1.341 y 2.020»; no toca importes ni concesiones, porque las seis salieron excluidas o desistidas |
| `2026-12-22_cif_de_otra_entidad.sql` | Reasigna tres solicitudes que colgaban del beneficiario equivocado porque la resolución les puso el CIF de otra entidad: Casavieja y Castilforte en EELL 2023, y la Federación de Las Palmas en EPA 2022. **Corrige en sentido contrario una parte de `2026-08-23_periodo_y_erratas.sql`**, que había renombrado a dos municipios en vez de arreglarles el CIF. No mueve ni un euro: las tres son no beneficiaria o excluida. Ensayada sobre una réplica el 22-12-2026: cambia **tres filas y ninguna más** |
| `2026-12-22_nombres_codificacion.sql` | Corrige el nombre de dos beneficiarios a los que el origen les publica el apóstrofo como «¿»: `G25477191` y `G54952270`. El nombre bueno lo publica otra resolución de la misma Dirección General. Solo toca el nombre: el CIF era correcto, así que provincia, importes y estadísticas ya salían bien. Ensayada sobre una réplica el 22-12-2026: cambia **dos filas y ninguna más** |
| `2026-12-22_provincias_y_nombres_rotos.sql` | Once registros en cuatro problemas distintos, todos con el mismo síntoma: una fila en el sitio equivocado. **Gátova** salía en Castellón porque su CIF empieza por 12 y el pueblo pasó a Valencia en 1995 (LO 15/1995) sin que el NIF se reexpidiera. La **Cuadrilla de la Llanada Alavesa** salía en Ceuta porque su prefijo es 51 —el de Ceuta— siendo una entidad supramunicipal alavesa. **Cuatro entidades de 2026** se quedaban sin provincia ni comunidad (la Ciudad de Ceuta, los dos consells d'Urgell y la mancomunidad de Fuerteventura); lo de Ceuta era además una asimetría, porque Melilla sí estaba resuelta. Y tres cosas de nombre: **Los Montesinos** salía como «AYUNTAMIENTO DE LOS», **Potes i Arrels** arrastraba una anotación interna del Ministerio dentro del nombre, y la asociación de **Daimiel** estaba partida en dos fichas porque EPA 2024 publicó su CIF con una «s» de más. No mueve ni un euro. Ensayada sobre una réplica el 22-12-2026: cambia **21 líneas del volcado y ninguna más**, y es idempotente |
| `2026-12-22_lliria_cif_duplicado.sql` | Fusiona las dos fichas del **Ayuntamiento de Llíria**: `P4614900A` en EELL 2023 y `P46149001` en EELL 2026. Son el mismo CIF con el mismo dígito de control escrito de dos maneras —el control de `P4614900` es 1, y 1 se escribe «1» o «A»—, así que **las dos formas pasan tanto la comprobación de forma como la del dígito de control**: ninguna de las dos defensas del pipeline podía cazarlo. Gana la forma con letra porque es la que existe en la BDNS (195 concesiones frente a 0). El recuento de entidades de la portada baja de 3.503 a **3.502** y el de entidades locales de 2.020 a **2.019**; no mueve ni un euro, porque solo una de las dos fichas cobró. Ensayada sobre una réplica el 22-12-2026: **una fila de beneficiarios menos y nada más**, y es idempotente |
| `2026-12-23_apostrofos_nombres.sql` | Devuelve el apóstrofo a **22 nombres catalanes y valencianos** que el origen publica con las letras pegadas: «AJUNTAMENT DANGLÉS» por d'Anglès, «AYUNTAMIENTO DE LA VALL DUIXO» por la Vall d'Uixó, «MORA DEBRE» por Móra d'Ebre. No es un fallo de lectura: está así en los PDF. Se corrige porque **la misma autoridad lo publica bien en otro año** —en EELL lo arregla la resolución de 2026; en EPA el año malo es 2022, frente a tres o cuatro años que lo escriben bien—. Hace falta migración porque el cargador es aditivo y toma el nombre del primer año que ve: de los 37 casos con las dos grafías, 22 se servían con la rota y 9 con la buena, según qué año entró antes. Solo nombres: los 8.297 registros, las mismas claves y el importe de 18.780.451,44 € quedan intactos. **No incluye** Esporles, Inca, Artesa de Lleida, Atzeneta, Ontinyent ni la Lliga de Barcelona, donde la diferencia entre años no es un apóstrofo perdido sino la lengua de publicación. Aplicada y relanzada el 23-12-2026: el volcado de las dos pasadas sale **idéntico byte a byte** |
| `2026-12-23_municipios_mal_escritos.sql` | **Diecinueve nombres de municipio que la fuente escribe mal**, salidos del aviso de una lectora: en Badajoz figuraba «AYUNTAMIENTO DE DORTE DE PELEAS» y el municipio es **Corte de Peleas**. Tirando del hilo se cruzaron los 2.067 nombres de entidad local contra la relación de municipios del INE, que hasta entonces solo servía para comprobar provincias. Son tres clases de fallo: **cuatro erratas de letra** del BOE (DORTE, BARBASTO, ALMOVODAR, BOLLULOS), **un nombre truncado** —`P3801000E` figuraba como «AYUNTAMIENTO DE», sin municipio, y es **Buenavista del Norte**, el único de los 19 que ha cobrado (19.153,00 € en 2023)— y **trece apóstrofos comidos** que la migración de esa misma mañana no podía ver, porque aquel método comparaba grafías del mismo CIF entre años y estos están mal en todos. La autoridad aquí es doble y externa: el INE da el municipio y su provincia, y la BDNS el nombre con el que la propia Administración registra ese NIF; los 19 están confirmados por las dos. **Uno no es culpa de la fuente**: `P4509700C` (Mazarambroz) está bien escrito en la tabla de miembros del PDF y mal en el paréntesis que describe la agrupación, y se copió el malo al hacer el volcado de apoyo; aparece solo como miembro, sin solicitud propia, y por eso el diccionario pasa ahora también por `municipios_agrupacion`. Solo nombres: mismos 8.297 registros y mismos 18.780.451,44 €. Aplicada y relanzada el 23-12-2026, con el volcado **idéntico byte a byte** y 19 filas de `beneficiarios` como única diferencia |
| `2026-12-23_alias_busqueda.sql` | **Cambia el esquema** —la primera desde `2026-08-23_periodo_y_erratas.sql`—: añade la columna `alias_busqueda` a `beneficiarios` y la rellena en **25 ayuntamientos**: la otra forma oficial de su municipio, cuando el INE lo publica en dos lenguas. No corrige ningún nombre, porque no hay nada que corregir —las dos formas son oficiales y la fuente no se equivoca al elegir una—; lo que arregla es que **solo se podía llegar a la entidad por la forma publicada**. Medido antes de tocar nada: de los 25, **18 no aparecían** al teclear la otra forma y **5 devolvían una entidad distinta**, que es peor porque parece que ha encontrado algo («Alacant» traía Sant Joan d'Alacant en vez del Ayuntamiento de Alicante; «Montcada», Montcada i Reixac en vez del Moncada valenciano; «Xilxes», «Montroy» y «Llucena», una protectora del mismo pueblo en vez de su ayuntamiento). El alias **no se muestra en ninguna parte**: no está en ningún esquema de salida, así que no sale ni en la API ni en el CSV, solo entra en el `WHERE`. **Está generada, no escrita a mano** (`python -m scripts.data_processing.alias_busqueda --migracion`), desde el mismo cruce que usa el cargador, para que la migración y las cargas futuras no puedan discrepar; el cruce es por **provincia del NIF e igualdad del núcleo del nombre**, nunca por subcadena, que es lo que descarta falsos como «Burguillos»→Burgi o «Peralta de Alcofea»→Azkoien. **Los nombres del año que viene no necesitan nada**: el alias lo calcula `cargar_dataset.py` al insertar. No mueve ni un euro ni cambia un solo nombre publicado. Aplicada y relanzada el 23-12-2026: 25 filas con alias en las dos pasadas, y es idempotente (`ADD COLUMN IF NOT EXISTS` más UPDATE de valor constante). Al desplegar, **la columna hay que añadirla antes de arrancar el backend nuevo**: el modelo la declara, así que una consulta contra el esquema viejo fallaría |
| `2026-12-23_nombre_unico_por_entidad.sql` | **120 nombres, y la razón por la que esta es la última migración de nombres que debería hacer falta.** 850 de los 3.501 CIF del dataset aparecen con **más de una grafía**, y el cargador guardaba la del **primer registro que pasara**, es decir, la que decidiera el orden del fichero: al cargar EPA 2026 seis nombres ya publicados **cambiaron solos**, y el Concello de Celanova llevaba meses en producción como «CONCELLO DE CELANOVA (AGRUPACIÓN CON LOS CONCELLOS DE TOÉN, A MERCA)». La regla deja de ser el azar y pasa a ser el **año más antiguo**, elegida por medición y no por gusto: con el orden del fichero divergen 6 nombres, con el año más reciente **733** —el mismo problema multiplicado—, con el más antiguo **2**; lo que importa no es cuál es «el mejor nombre» sino que **una convocatoria nueva no pueda mover uno ya publicado**. Una sola excepción, la que el repo ya aplicaba a mano: entre dos grafías **idénticas salvo acentos** gana la acentuada, y de ahí salen **114 de los 120 cambios**; las abreviaturas no entran, porque «ASOC FELINA…» y «ASOCIACIÓN FELINA…» no son la misma cadena. Los otros seis: **cinco espacios duros** (`U+00A0`) invisibles donde parecía haber un espacio normal, suficientes para que una búsqueda no case, y la coletilla de Celanova. **Cero cambios que alteren qué dice un nombre.** La coletilla se quita del nombre **pero no del dataset**: de los 27 registros con paréntesis, 6 son agrupaciones excluidas de 2026 sin `municipios_agrupacion` —los miembros solo se extraen de las concedidas—, así que ahí el paréntesis es el único sitio donde consta quiénes la formaban. **Tres empates no los deshace ninguna regla**, porque son dos grafías del mismo CIF y del mismo año; van fijadas una a una en `NOMBRE_ELEGIDO` al valor ya publicado, y una de ellas, `G88249727`, no es un problema de grafía sino **dos asociaciones compartiendo CIF**, que sigue abierto. No mueve ni un euro: mismos 8.297 registros, 3.550 beneficiarios y 18.780.451,44 €. Aplicada y relanzada el 23-12-2026, idempotente (UPDATE de valor absoluto por CIF), con `(AGRUPACI%)` a cero y ningún espacio duro, y **divergencia cargador↔base: 0** |
