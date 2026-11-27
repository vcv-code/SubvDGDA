# EELL 2026 — resoluciones de la convocatoria

## Propuesta de resolución provisional

`propuesta-provisional-EELL2026.pdf` — firmada el 8 de octubre de 2026 a las
14:27 por el director general de Derechos de los Animales. 110 páginas.

### El plazo de alegaciones no tiene fecha pública

El punto CUARTO concede «un plazo de **diez días hábiles**, contado a partir del
día siguiente al de **la notificación**». La notificación es individual y no se
publica; el documento la distingue expresamente de la publicación en el portal,
que es el punto TERCERO (art. 13.4 de la Orden). Así que **no hay una fecha de
cierre única**:

- notificada el mismo 8 → vence el **23 de octubre de 2026** (viernes)
- notificada el 9 → vence el **26 de octubre de 2026** (lunes)

El 12 de octubre es Fiesta Nacional y en 2026 cae en lunes, lo que ya mete tres
días seguidos no hábiles tras el 9. Y los festivos autonómicos y locales de cada
entidad pueden moverlo todavía más. Por eso la web dice «en torno al 23 de
octubre» y advierte de que la fecha exacta depende de la notificación: dar una
fecha cerrada sería afirmar algo que el documento no dice.

En el mismo plazo, las propuestas como beneficiarias aceptan o renuncian; el
silencio se entiende como aceptación.

### Por qué está guardada aquí si no es la definitiva

**Porque no va al BOE.** El art. 13.4 de la Orden DSA/1352/2022 solo obliga a
publicar la propuesta provisional en el portal de subvenciones del Ministerio,
y de ahí desaparece cuando sale la definitiva. Al BOE llega únicamente esta
última. Si no se guarda ahora, el estado provisional de la convocatoria no se
puede reconstruir después.

Y ese estado tiene valor propio: comparar provisional con definitiva es la
única forma de medir **cuánto mueven las alegaciones, las renuncias y las
subsanaciones** — algo que no se sabe de ningún año anterior porque no se
conservó la provisional.

### Lo que dice

| | |
|---|---|
| Convocatoria | Resolución de 7 de abril de 2026 · 1.950.000 € |
| Solicitudes registradas | 1.142 |
| Admitidas y evaluadas | 985 |
| **Propuestas como beneficiarias** | **35** |
| Inadmitidas | 112 |
| Desistidas | 45 |
| Admitidas sin fondos por insuficiencia de crédito | 950 (tramo 1: 638 · tramo 2: 241 · tramo 3: 71) |
| Puntuación mínima subvencionable | tramo 1: 81 · tramos 2 y 3: 80 |

Importes por tramo: 868.799,02 € (T1), 836.165,75 € (T2), 245.035,23 € (T3).

### Cuánto se espera que cambie

De 2025 se conservan **las dos** versiones, y comparándolas se ve que la
provisional predijo la definitiva casi exactamente: las concedidas pasaron de
39 a 40, las 303 excluidas no se movieron y una entidad desistió. El detalle
está en `../2025/README.md`.

Si 2026 se comporta igual, las 35 propuestas serán 35 o 36. Con un solo año de
contraste no da para sentar una regla, pero sí para dejar de tratar la
provisional como una incógnita.

Lo que sí ha cambiado respecto a 2025 es **el listón**: las puntuaciones
mínimas suben de 79/80/79 a **81/80/80**. Con 1.142 solicitudes frente a 1.315,
hacen falta más puntos para entrar.

### Qué NO hacer con esto todavía

**No cargarlo en la base de datos.** Es provisional: hay diez días hábiles de
alegaciones desde la notificación, y las entidades propuestas pueden renunciar.
El pipeline del proyecto se construye sobre resoluciones definitivas del BOE, y
mezclar un estado intermedio rompería esa garantía.

Cuando salga la definitiva, se carga esa y este fichero se queda como
referencia de lo que cambió por el camino.

### Lo que sí está publicado en la web

`frontend/estadisticas-eell.html` lleva un aviso (`#aviso-provisional-2026`)
con las cifras de arriba, el plazo de alegaciones y un enlace al PDF **del
portal del Ministerio** (no a esta copia: `data/raw/` no se sirve por web). Está
ahí porque la página solo llega a 2025 y quien busque 2026 se quedaba sin nada.

El **banner de la portada** añade una frase que enlaza ese aviso, en la entrada
`'eell-2026'` de `DOCS_PROVISIONALES` (`frontend/js/home.js`). Enlaza la página
y no el PDF a propósito: la URL del Ministerio caduca y tenerla en dos ficheros
es garantía de corregir solo uno.

**Hay que retirar las dos cosas al cargar la definitiva**, o el aviso contradice a la propia
página: seguiría diciendo «las cifras llegan hasta 2025» con 2026 en los
gráficos. No hace falta acordarse:
`tests/test_aviso_provisional_2026.py` falla en cuanto aparezcan registros EELL
de 2026 en el dataset con el aviso todavía puesto, y el mensaje de error dice
qué tocar.

---

## Resolución definitiva

`resolucion-def-EELL2026.pdf` — firmada el **24 de noviembre de 2026** a las
15:16 por el director general de Derechos de los Animales, por delegación de la
Secretaría de Estado. 68 páginas. CSV de verificación en el pie de cada hoja.

### Tampoco está en el BOE

El resuelvo NOVENO manda publicarla en la **Base de Datos Nacional de
Subvenciones y en el portal del Ministerio**, y dice que esa publicación
sustituye a la notificación individual. Al BOE fue solo el extracto de la
convocatoria, el 10 de abril de 2026. Buscarla allí es perder el rato.

### LOS ANEXOS CAMBIARON DE CONTENIDO SIN CAMBIAR DE NÚMERO

Es lo más importante de este año y la razón de que exista
`scripts/data_extractor/parser_eell_PDF_2026.py`:

| anexo | 2023 / 2024 | **2026** |
|-------|-------------|----------|
| I | beneficiarias | entidades beneficiarias |
| II | desestimadas | **solicitudes inadmitidas** |
| III | excluidas | **solicitudes desistidas** |
| IV | desistidas | **no beneficiarias por insuficiencia de crédito** |

Pasarle este PDF al parser base no da error: devuelve los 1.142 registros con
el estado cambiado, y las 949 entidades que se quedaron sin presupuesto salen
publicadas como si hubieran desistido. `main.py` ya no manda al parser base
ningún año que no conozca: se niega y obliga a mirar el documento.

### La capa de texto viene rota

El PDF no trae tabla ToUnicode: pdfplumber devuelve `(cid:83)(cid:69)...` en vez
de letras. Por suerte el número coincide con el carácter en Latin-1, así que
`descifrar()` lo recupera con `chr()`. Si algún año el PDF viene bien, la
función no estorba. Dos efectos secundarios de esa maquetación:

- **los NIF se parten** por el ancho de columna (`P460120 0A`) y los
  expedientes largos también (`REGAGE26e000551 68082`) → `compactar()`;
- **los miembros de cada agrupación salen duplicados**, dentro de una celda
  fusionada de la tabla principal y otra vez como tabla suelta al final de la
  página. Las sueltas llegan tarde y sus miembros se le pegaban a la
  beneficiaria siguiente, así que se descartan.

### Novedades de 2026 que no existían antes

- **Agrupaciones.** 21 de las 36 beneficiarias concurren agrupadas: cobra el
  representante y reparte entre sus 83 municipios miembros. Los miembros NO son
  beneficiarios —no tienen expediente ni puntuación propios— y se guardan
  dentro del registro del representante, en `es_agrupacion` y
  `municipios_agrupacion` (cada miembro con `cif`, `nombre` e
  `importe_asignado`). Contarlos como entidades convierte 36 beneficiarias
  en 98.

  Esos nombres de campo son los que ya usaba EELL 2025, y están elegidos
  así a propósito: con ellos `cargar_dataset.py` rellena las tablas
  `agrupaciones` y `agrupacion_miembros` sin que haya que tocar el pipeline
  ni migrar el esquema. **Si alguien los renombra, no salta ningún error:**
  el cargador los busca con `.get()`, así que las agrupaciones de 2026
  simplemente dejarían de cargarse en silencio. Lo vigila
  `tests/test_parser_eell_2026.py`.
- **Once solicitudes «Sin Nº de expediente»**, presentadas fuera de plazo.
- **CIF de asociaciones** acabados en dígito (`G06968168`) junto a los de
  ayuntamiento acabados en letra (`P1204300F`).

### Las cifras, para contrastar

Las declara la propia resolución y `validar()` las comprueba antes de devolver
nada; si no cuadran, revienta.

| | |
|---|---|
| Solicitudes registradas | **1.142** |
| Concedidas | 36 (3,2 %) |
| Inadmitidas | 112 |
| Desistidas | 45 |
| **Sin crédito** | **949 (83,1 %)** |
| Crédito | 1.950.000,00 € (868.799,02 + 836.165,75 + 245.035,23) |
| Puntos de corte | 81 (tramo 1), 80 (tramos 2 y 3) |
| Ejecución | 1 enero – 31 diciembre de **2027**, pago anticipado del 100 % |

El dato que más dice: **la mejor solicitud que se quedó fuera sacó 80 puntos en
los tres tramos**, uno menos que el corte en el tramo 1 y empatada a puntos en
los otros dos. 44 se resolvieron por el criterio de desempate (% de
cofinanciación).

### Las causas de exclusión vienen en prosa, no en códigos

Los años anteriores publicaban una lista numerada de causas y el dataset guarda
el **código**; la resolución de 2026 escribe el motivo entero dentro de la fila
de cada entidad. Son frases de unos 200 caracteres y la columna
`solicitudes.causa_exclusion` es `VARCHAR(100)`, así que guardarlas tal cual
exigiría una migración de esquema.

Los **157 textos se reducen a 6 causas**. Lo que varía es la disposición citada
y las erratas de la propia fuente: `4.1ª` por `4.1º`, `quinta.5,a)` con coma,
`quinta. 4.1º` con espacio de más, y un `Cumplimiento` donde debería decir
`Incumplimiento` (causa 1). Lo que identifica cada causa es la frase final
—«por solicitar una cuantía inferior al mínimo…»—, idéntica en todas las
variantes de la misma causa.

Por eso `data/final/causas_exclusion.json` tiene ahora un bloque `eell.2026` con
seis códigos y un campo **`texto_resolucion`** que guarda esa frase.
`normalizar_causa_exclusion.py` la busca como subcadena, y si una causa llegase a
casar con dos códigos la deja sin resolver en vez de elegir: un criterio ambiguo
ahí se traduce en una exclusión mal etiquetada. **La numeración 1-6 es propia de
este proyecto**, porque la resolución no numera nada.

| cód. | disposición | causa | entidades |
|---|---|---|---|
| 1 | segunda.3 | No reunir la condición de beneficiaria | 3 |
| 2 | tercera.3 | Pedir **menos** del mínimo (10.000 €) | **77** |
| 3 | tercera.3 | Pedir más del máximo (80.000 €) | 6 |
| 4 | quinta.1 | Participar en más de una solicitud | 3 |
| 5 | quinta.2 | Fuera de plazo | 12 |
| 6 | quinta.4, 5 y 6 | No subsanar tras el requerimiento | 11 + 45 desistidas |

Dos cosas que conviene no pasar por alto:

- **77 de las 112 inadmitidas (69 %) lo fueron por pedir menos del mínimo.** Es
  la causa principal con diferencia, y no es un defecto de forma: son
  ayuntamientos que pedían menos dinero del que la convocatoria admite.
- **2026 es el primer año en que las desistidas también traen causa** (45). Hasta
  ahora solo las excluidas. `frontend/js/exclusiones.js` solo muestra excluidas,
  así que esas 45 están cargadas pero no se ven en la web.

### Las once solicitudes sin número, y por qué casi se pierden

`cargar_eell` en `unificar_datasets.py` llevaba un `continue` que descartaba
**sin avisar** los registros sin número de expediente. Ningún año anterior tenía
ninguno, así que nunca se notó. Las once de 2026 desaparecían, y además juntas:
al compartir expediente vacío, la deduplicación posterior las colapsaba en una
sola. Ahora reciben un ID sintético `SIN_EXP_EELL_2026_NNN`, igual que ya hacía
`cargar_epas` con las excluidas de EPA 2025 que el BOE no numera.

### Dónde fallan los papeles: qué pide cada apartado de la disposición quinta

De las 157 solicitudes con causa, **56 lo son por no subsanar** (11 inadmitidas
y las 45 desistidas). La causa es siempre la misma frase, pero cada una cita los
apartados concretos que no completó. Esos apartados solo se entienden con la
convocatoria delante, así que está guardada aquí como
`convocatoria-EELL2026.pdf` (se descarga de la BDNS: documento 1431240 de la
convocatoria 897468).

Contando cada apartado citado —una solicitud puede citar varios—:

| citas | apartado | qué pide |
|---|---|---|
| **32** | quinta.5.a) | **Programa municipal de gestión ética de colonias felinas**, aprobado por la entidad local **antes** de que acabe el plazo |
| **30** | quinta.4.1º | **Anexo I**: datos de la entidad y memoria del proyecto (cuenta bancaria, presupuesto, cuantía solicitada, financiación) |
| 12 | quinta.4.3º | Anexo III: declaración de estar al corriente con Hacienda y Seguridad Social y sin deudas por reintegro |
| 12 | quinta.4.2º | Anexo II: declaración de no estar incursa en las prohibiciones del art. 13.2 de la Ley 38/2003 |
| 7 | quinta.6 | Toda la documentación **redactada en castellano** (art. 15 de la Ley 39/2015) |
| 3 | quinta.5.b) | Poder bastante en derecho de quien firma |
| 2 | quinta.4.4º | Anexo IV: la misma declaración, para cada entidad de una agrupación |

**El dato que más conviene difundir** es el primero, por una razón que la
convocatoria dice expresamente en ese mismo apartado: **no valen «convenios,
contratos o encargos suscritos por la entidad local con asociaciones o entidades
de protección animal, colegios veterinarios u otras entidades»**. Es decir, un
ayuntamiento que tenga las colonias delegadas en una protectora **no cumple**
por eso: necesita su propio programa aprobado. Sí vale incluir en el Anexo I un
enlace desde el que verificar el programa y su fecha de aprobación.

### Cómo regenerar el JSON

```bash
venv/bin/python -I scripts/data_extractor/parser_eell_PDF_2026.py
```

Sale a `data/processed/eell/2026/resolucion-def-EELL2026.json`.
Lo vigila `tests/test_parser_eell_2026.py`.
