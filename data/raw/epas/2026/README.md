# EPA 2026 — los documentos de la convocatoria

Dos PDF del mismo expediente: la **propuesta provisional** de noviembre y la
**resolución definitiva** de diciembre. Se guardan los dos a propósito —la
provisional es la única prueba de qué se propuso antes de las alegaciones— pero
solo uno de los dos entra en el pipeline.

| | |
|---|---|
| `resolucion-def-EPA2026.pdf` | **La buena.** Definitiva, firmada el 30-nov-2026 |
| `propuesta-provisional-EPA2026.pdf` | Provisional, firmada el 4-nov-2026 |

## La resolución definitiva

`resolucion-def-EPA2026.pdf` — **Resolución de 30 de noviembre de 2026 de la
Secretaría de Estado de Derechos Sociales**, firmada ese día a las 09:59:16 por
José Ramón Becerra Carollo, director general de Derechos de los Animales (P.D.
Orden DCA/249/2024). 48 páginas, 542.929 bytes.
CSV `OIP_4XY6Y3OB5HLNMFFGN9KLXZWLBVI4`.
SHA-256 `6f11791bd0c7e56982d0057570852b61ffc34f6e75cadad0ccf446a8f537b4c4`.

Se publicó en la BDNS el **21 de diciembre de 2026**, como documento `1580782`
de la ficha de la convocatoria. La copia guardada se descargó de ahí y es
**idéntica al byte** a la que sirve la BDNS —mismo SHA-256, y el tamaño coincide
con el `long` que declara la API—. Con la provisional no pasaba: aquella venía
de la sede electrónica y pesaba 13 KB más por el envoltorio de «informe de
firma».

### No está en el BOE, y por eso se parsea del PDF

Las EPAs de 2021 a 2025 salen del XML del BOE, que publica los anexos en tablas
limpias. La de 2026 **todavía no está ahí**: comprobado día a día en el sumario
de todo diciembre de 2026, ni una mención. El retraso es lo normal —2023 tardó
18 días desde la firma, 2024 catorce y 2025 veintisiete—, así que durante unas
semanas el único documento oficial es este PDF.

De ahí `scripts/data_extractor/parser_EPAs_PDF_2026.py`. Cuando el BOE publique,
**el XML no sustituye a esto**: habrá dos extracciones independientes de la misma
resolución y compararlas es gratis. Si no coinciden al céntimo, una de las dos
está mal.

Para saber si ya ha salido sin mirar la web a ojo:

```text
GET https://boe.es/datosabiertos/api/boe/sumario/AAAAMMDD
```text

### Lo que dice

| | |
|---|---|
| Convocatoria | Resolución de 5 de mayo de 2026 · BOE de 13 de mayo · 1.994.971,58 € |
| Solicitudes presentadas | 759 (759 proyectos) |
| **Beneficiarias** (anexo I) | **448** |
| Excluidas (anexo II) | 122 |
| Sin crédito (anexo III) | 189 |
| Puntuación mínima, colonias felinas | 41,00 |
| Puntuación mínima, animales abandonados | 45,55 |

Los tres anexos suman las 759 solicitudes, y 448 + 189 son las 637 evaluadas que
declara el fundamento sexto. La Comisión de Valoración se reunió **dos veces**:
el 3 de noviembre, antes de la propuesta provisional, y el 19 de noviembre para
estudiar las alegaciones.

El reparto entre líneas estaba fijado de antemano, no salió de la valoración:

| Línea | Beneficiarias | Importe | €/punto | Corte |
|---|---:|---:|---:|---:|
| Colonias felinas | 220 | **1.000.000,00 €** | 72,9813 | 41,00 |
| Animales abandonados | 228 | 994.971,58 € | 66,0965 | 45,55 |
| | **448** | **1.994.971,58 €** | | |

### Qué cambió desde la propuesta provisional

Los **mismos 759 expedientes**, ni uno más ni uno menos. Lo que se movió fueron
diez:

| | |
|---|---:|
| Desistieron durante el trámite de audiencia (motivo 42) | **3** |
| Subieron de «sin crédito» a beneficiarias | **7** |

444 + 7 − 3 = 448.

**Las siete no entraron por el crédito que liberaron las tres.** Entraron porque
el trámite de audiencia les cambió la puntuación, y no de milésimas: la
Comisión de Valoración volvió a reunirse el 19 de noviembre para estudiar las
alegaciones y estas siete subieron entre diez y cincuenta y seis puntos.

| Expediente | Entidad | Provisional | Definitiva |
|---|---|---:|---:|
| `2026B645` | MIRADAS FELINAS | 29,90 | **85,70** |
| `2026B700` | LAST HOPE SANCTUARY | 29,90 | **83,00** |
| `2026B351` | ABADIÑO KALEKATUAK | 37,50 | **84,00** |
| `2026B169` | PROTECTORA DE ANIMALES CALLEJEROS | 32,30 | **49,80** |
| `2026B547` | ALMA GATUNA HUMANES | 33,50 | **51,00** |
| `2026B644` | GATITUD | 44,35 | **55,00** |
| `2026B638` | AMANECER ANIMAL | 36,67 | **46,67** |

Esto importa para no contar mal lo que pasó: es tentador leer «subieron siete»
como que el corte bajó, y el corte **no se movió** —sigue en 41,00 y 45,55—.
Ninguna de las siete entró rozando el listón; todas acabaron holgadamente por
encima. Y las tres que se fueron tampoco eran las últimas de la lista: tenían
100,00, 85,45 y 49,27 puntos, o sea que eran beneficiarias que **renunciaron a
su subvención** durante el trámite. Al sumar más puntos el mismo dinero, lo que
baja es el euro por punto: de 73,5231 a 72,9813 en colonias felinas y de 66,7818
a 66,0965 en animales abandonados (importe total dividido entre puntos totales,
que es como se calcularon también los de la provisional).

Las tres que desistieron son `2026B295` (Tobarra Medioambiental TOMA),
`2026B353` (Salvando Peludos) y `2026B499` (Defensa de los Animales de
Badajoz). Que sean **exactamente** las tres que la definitiva excluye con el
motivo 42 —«desistimiento voluntario durante el trámite de audiencia»— no se le
dijo al parser: es una comprobación cruzada que salió sola.

### El anexo I ya sí dice la línea

En la provisional no la traía, y hubo que deducirla del importe —cada línea
reparte a tanto el punto—. La definitiva **trae la columna**, así que la
deducción ya no hace falta. De paso confirma que aquella estaba bien: las mismas
entidades salen en la misma línea.

La relación importe = puntuación × constante sigue cumpliéndose, con una
desviación máxima de 0,0013 €/punto —puro redondeo al céntimo—, y el parser la
usa como comprobación: si una
puntuación o un importe se hubieran leído de la fila de al lado, ese registro se
saldría de la constante aunque los totales siguieran cuadrando.

## Dónde se publica: aquí NO es como en EELL

Esta convocatoria **se publica en la Base de Datos Nacional de Subvenciones**
(antecedente NOVENO y disposición octava.5 de la convocatoria), no en el portal
del Ministerio. La de EELL va al revés: portal del Ministerio, por el art. 13.4
de la Orden DSA/1352/2022. Son órdenes de bases distintas —EPA se rige por la
**Orden DSA/1045/2021**, modificada por la **Orden DCA/505/2024**— y conviene no
dar por hecho que un trámite funciona igual en las dos líneas.

Eso tiene dos consecuencias prácticas:

1. **El enlace no caduca.** La ficha de la convocatoria en la BDNS
   (`infosubvenciones.es/bdnstrans/GE/es/convocatorias/904714`) va acumulando
   documentos: ahí siguen la convocatoria, las dos resoluciones de admitidos, la
   propuesta provisional y ahora la definitiva. El PDF suelto de la provisional
   de EELL, en cambio, desaparece del portal. **Ojo a la ruta: la canónica es la
   plural.** `convocatoria/:id` existe pero es un redirect heredado, y como la
   BDNS es una aplicación de una sola página, una ruta mal escrita no da 404:
   devuelve la misma cáscara y se queda en blanco.
2. **Las fechas son exactas, no aproximadas.** La API da la lista de documentos
   con su fecha de publicación:

   ```
   GET /bdnstrans/api/convocatorias?vpd=GE&numConv=904714
   ```

   De ahí sale que la provisional se publicó el 2026-11-04 (documento `1549551`)
   y la definitiva el 2026-12-21 (documento `1580782`). Con la provisional eso
   permitió calcular el plazo de alegaciones al día —diez días hábiles desde el
   5, que daban el miércoles 18 de noviembre de 2026—, cosa que en EELL no se
   puede: allí el plazo corre desde una notificación individual que no se
   publica, y por eso la web dice «en torno al».

   Esa misma llamada es la forma de enterarse de que hay documento nuevo sin
   mirar la web a ojo.

## La propuesta provisional

`propuesta-provisional-EPA2026.pdf` — firmada el **4 de noviembre de 2026** a
las 10:22 y publicada en la BDNS ese mismo día. 32 páginas, 667.266 bytes. CSV
`GEN-6261-763b-e06f-fd37-c138-a494-5f2d-cd33`.

La copia guardada viene de la sede electrónica; la que sirve la BDNS pesa
653.520 bytes. **Son el mismo documento**: comprobado que las dos tienen 32
páginas, el mismo texto al carácter y los mismos 759 expedientes. La diferencia
es el envoltorio de «informe de firma» que añade la sede.

Decía 444 beneficiarias, 119 excluidas y 196 sin crédito, con los mismos cortes
de 41 y 45,55. **No se cargó en la base de datos** y se hizo bien: el pipeline se
construye sobre resoluciones definitivas, y la propuesta «no pone fin al
procedimiento ni crea derechos» (su punto CUARTO). Se queda guardada porque es
la única prueba de qué se propuso antes de las alegaciones, y porque la
comparación de arriba se apoya en ella.

## Lo que falta por hacer

La extracción está hecha y comprobada —`data/processed/epas/2026/epas_2026.json`,
759 registros— pero **2026 todavía no está en el análisis**. Para meterlo hacen
falta cuatro cosas, y ninguna es automática. Están puestas en el orden en que
hay que hacerlas:

1. ~~**Transcribir los motivos de exclusión al catálogo.**~~ **HECHO el
   22-12-2026.** `data/final/causas_exclusion.json` ya trae el bloque
   `epa.2026` con los motivos que el documento lista en sus páginas 36 y 37.
   Son del 1 al 42 **sin el 30 ni el 31**, que la resolución no numera; de esos
   40, las 122 excluidas usan 29. La numeración **no coincide con la de 2025**:
   allí el código 1 es «no es una entidad de protección animal» y aquí es «la
   entidad no reúne la condición de beneficiaria». Los 40 están comprobados al
   carácter contra el PDF, y `tests/test_parser_epa_2026.py` vigila que no
   falte ninguno de los que usan los datos y que nadie rellene los huecos 30 y
   31, que sería inventarse dos causas. Las familias no hacen falta, que son
   cosa de EELL. Dos epígrafes del documento no se guardan como campo pero
   cambian el sentido de lo que dicen los códigos 32-34 y 35-39: ambos cuelgan
   de un «(Solo cuando no se autoriza la consulta)», o sea que no aportar el
   certificado solo excluye a quien además no autorizó a consultarlo. Queda
   anotado en `_meta.notas`.
2. Añadir `("data/processed/epas/2026/epas_2026.json", 2026)` a `archivos_epas`
   en `scripts/data_processing/unificar_datasets.py`, regenerar el dataset y
   cargarlo. Comprobado en seco: entran los 759 registros limpios, sin
   colisiones de deduplicación, sin resoluciones tardías que reatribuir y sin
   expedientes que haya que inventar. El dataset pasa de 7.538 a 8.297
   registros y el importe publicado, de 16,8 a 18,8 millones.
3. **Retirar los dos avisos de la provisional**: el bloque
   `#aviso-provisional-epa-2026` de `frontend/estadisticas-epas.html` y la
   entrada `'epa-2026'` de `DOCS_PROVISIONALES` en `frontend/js/home.js`. No
   hace falta acordarse: `tests/test_aviso_provisional_2026.py` falla en cuanto
   aparezcan registros EPA de 2026 en el dataset con el aviso todavía puesto.
   Ojo, además, al **banner de la portada**: se apaga cuando la convocatoria
   tiene `fecha_resolucion` en la base, y el cron no se la va a poner solo (ver
   más abajo).
4. Revisar a mano lo que salte en `tests/test_tipo_beneficiario.py`. Comprobado
   en seco: saltan **exactamente tres**, y las tres son inequívocas. Son los
   ayuntamientos que entran por el anexo II —Castellví de Rosanes
   (`P0806500E`), La Guardia de Jaén (`P2303800C`) y Villares de la Reina
   (`P3736500D`)—, excluidos los tres con el motivo 1, «la entidad no reúne la
   condición de beneficiaria». Van a `TIPO_BENEF_REVISADO` como
   `entidad_local`, y también a la migración, porque el cargador no reescribe
   el tipo de un beneficiario que ya está.

## Dos cosas que este año salieron al revisar, y no son del parser

Las dos **ya están arregladas**, el 22 de diciembre de 2026. Se dejan escritas
porque explican por qué se tocaron ficheros que no tienen nada que ver con esta
resolución.

**El cron no podía detectar esta resolución, ni ninguna.**
`consultar_resolucion_bdns()` pedía `GET /bdnstrans/api/convocatorias/{num_convoc}`
y ese camino devuelve **404** —comprobado con las seis convocatorias de EPA,
resueltas y sin resolver—. La forma que sí responde, `?numConv=`, **no trae
ningún campo de fecha de resolución**, tampoco en convocatorias resueltas hace
años. Lo único que delata la resolución es la lista de `documentos`, y ahí el
título cambia cada año: «Resolución del procedimiento» en 2022-2024,
«Resolución de concesión» en 2025 y 2026, y con la tilde puesta o no. Ahora se
reconoce por ese título descartando «propuesta» y «provisional», que es lo que
evita cerrar el aviso en agosto con la lista de admitidos y excluidos. Probado
contra las diez convocatorias del proyecto: acierta en nueve, y la que falla es
EPA 2021, que no se vuelve a consultar.

**Un nombre que llega roto desde el origen.** `G25477191` sale en este documento
como `PROTECTORA D¿ANIMALS LYDIA ARGILÉS`: el PDF trae ahí un `(cid:191)`, que
es un `¿`, y aparece una sola vez en las 48 páginas. No es cosa de nuestro
descifrado —el BOE de 2024 escribe el mismo `¿`—, pero el BOE de 2025 y la
propia propuesta provisional de 2026 escriben el apóstrofo bien. Corregido en
`NOMBRE_CORREGIDO`, junto con `G54952270`, al que 2024 le publicaba
«…EN ALICANTE¿ DE ALICANTE)» y esta resolución de 2026 escribe limpio. Como el
cargador no reescribe el nombre de un beneficiario que ya está, va también en
`scripts/migraciones/2026-12-22_nombres_codificacion.sql`.
