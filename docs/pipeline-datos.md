# Pipeline de datos

Documentación técnica del proceso completo de obtención, extracción, transformación y carga del dataset de subvenciones de bienestar animal (BDNS + DGDA).

→ Ver también: [Modelo de datos](modelo-datos.md)

---

## API BDNS

La API pública BDNS (<https://www.infosubvenciones.es/bdnstrans/doc>) es el punto de partida del pipeline. Da las convocatorias completas, pero **de las concesiones de la DGDA solo publica las de una de las ocho convocatorias resueltas** — el resto solo existe en los documentos oficiales del BOE. El apartado siguiente detalla la comprobación.

### Endpoints utilizados

**`GET /convocatorias/busqueda`** — convocatorias registradas en la BDNS.

Campos principales: `id`, `numeroConvocatoria`, `descripcion`, `fechaRecepcion`, `nivel1` / `nivel2` / `nivel3` (organismo convocante jerárquico).

**`GET /concesiones/busqueda`** — concesiones con beneficiarios e importes.

Campos principales: `id`, `codConcesion`, `fechaConcesion`, `beneficiario`, `importe`, `numeroConvocatoria`, `nivel1` / `nivel2` / `nivel3`.

### Qué publica realmente la BDNS de la DGDA

**Comprobado el 13 de septiembre de 2026 preguntando a la API por las 19
convocatorias de la Dirección General, una a una.** Conviene tener el dato medido
y no de oído, porque es la justificación de que exista todo el pipeline del BOE y
es lo primero que alguien va a rebatir.

| Convocatoria | Concesiones en la BDNS |
|---|---|
| EPA 2021 · 2023 · 2024 · 2025 · 2026 | 0 |
| EELL 2023 · 2024 · 2025 · 2026 | 0 |
| Certámenes y premios (7 convocatorias) | 0 |
| Subvención nominativa PGE 2023 | 1 |
| **EPA 2022** (nº 645245) | **592** |

La DGDA ha comunicado concesiones **una sola vez**: las de 2022, dadas de alta el
14 de febrero de 2023. Comprobado también que no están registradas en otro sitio:
`/minimis/busqueda` y `/ayudasestado/busqueda` devuelven 0 para las ocho
convocatorias del proyecto.

En cifras del propio dataset, **2.030 concesiones y 12.835.954 €** corresponden a
convocatorias que nunca se comunicaron. El total real de lo que no llegó a la BDNS
es **2.031 y 12.840.639,32 €**: hay que sumar una concesión de 4.684,91 € de la
convocatoria de 2022 que sí se comunicó, pero de cuyas 593 concedidas la BDNS solo
registró 592 (ver más abajo). La portada publica la primera cifra, que es la que se
calcula sola desde la API, y por eso dice «de convocatorias que nunca se
comunicaron» y no «en total» — decir lo segundo contradiría al párrafo siguiente de
la propia página.

**Matiz que hay que tener claro para no equivocarse: los PDF sí están.** La ficha
de cada convocatoria (`GET /convocatorias?numConv=<n>`, campo `documentos`) trae
los documentos que la DGDA ha ido subiendo, y **de las ocho convocatorias
resueltas las ocho tienen su resolución de concesión**, varias con sus anexos de
estimadas, desestimadas y desistidas:

| Convocatoria | Fichero de resolución en la BDNS |
|---|---|
| EPA 2021 | `Resolución Concesion Subvenciones Convocatoria 2021.pdf` |
| EPA 2022 | `Resolución Concesión Subvenciones 2022.pdf` + anexos I, II y III |
| EPA 2023 | `RESOLUCION 2023 CON ANEXOS.pdf` |
| EPA 2024 | `Resolución Concesión Subvenciones EPA2024.pdf` |
| EPA 2025 | `report_Resol_conc_conv_epas_2025.pdf` |
| EELL 2023 | `report_231207_Resolución Concesión EELL.pdf` + anexos |
| EELL 2024 | `Resolucion con Anexos.pdf` |
| EELL 2025 | `Resol_conc_EELL_2025.pdf` |

Las de 2026 no la tienen porque aún no están resueltas: solo convocatoria y
listados de admitidos y excluidos.

Así que **la afirmación correcta no es «no están las resoluciones», sino «no están
las concesiones como datos»**. Son cosas distintas: lo que el artículo 18.2 obliga
a remitir es el registro de cada concesión —beneficiario, importe, fecha—, que es
lo que aparece en la pestaña Concesiones, se puede filtrar, agregar y descargar en
CSV, XLSX, JSON o XML. Un PDF colgado en la ficha no es eso: para explotarlo hay
que parsearlo, que es exactamente el trabajo que hace este pipeline. Decirlo mal
es además fácil de rebatir, porque cualquiera que abra la ficha ve los PDF.

**Esto no es un hueco legal, es un incumplimiento.** El artículo 18.2 de la Ley
38/2003 General de Subvenciones obliga a las administraciones concedentes a
remitir a la BDNS «información sobre las convocatorias **y las resoluciones de
concesión recaídas**», y el artículo 20.2 concreta que debe incluir
«identificación de los beneficiarios, importe de las subvenciones otorgadas». El
RD 130/2019 fija el plazo: antes de que acabe el mes siguiente al de la concesión.
La única excepción es para concesiones de 100 € o menos, y aquí la más pequeña es
de 600 €. El órgano concedente de las ocho convocatorias —EELL incluidas— es la
DGDA: los ayuntamientos son beneficiarios, no concedentes, así que la obligación
no es suya.

### Por qué el volcado de 2022 tampoco habría bastado

Aun en el único año disponible, `/concesiones/busqueda` devuelve **solo las
concedidas**. No trae puntuaciones, ni causas de exclusión, ni las solicitudes que
no obtuvieron nada:

| Estado | Registros | % |
|---|---|---|
| concedida | 2.623 | 41,0 % |
| no beneficiaria | 2.627 | 41,1 % |
| excluida | 641 | 10,0 % |
| desistida | 505 | 7,9 % |

**El 59 % del dataset no existe en la BDNS de ninguna forma**, ni las 5.250
puntuaciones ni las 641 causas de exclusión. El buscador de exclusiones sería
imposible de construir desde esta fuente. El formato nunca fue el obstáculo —hay
CSV, XLSX, JSON y XML—: la BDNS publica quién cobró, y el BOE publica quién pidió,
cuánto puntuó y por qué se quedó fuera.

### El cruce de 2022, y lo que revela

Comparadas una a una las 592 concesiones de la BDNS con las 593 concedidas de 2022
del dataset, difieren en exactamente dos cosas, y las dos a favor del BOE:

1. **A la BDNS le falta una concesión.** `G90180365` (Protectora de Animales La
   Sexta Huella, 4.684,91 €), que es justo la diferencia entre los dos importes
   totales (1.999.525,45 € frente a 1.994.840,54 €). Fue denegada en la resolución
   de 2022 por causa 10 y **concedida después**, publicada en el BOE de 2023 pero
   perteneciente al expediente `SUBV2022659` de la convocatoria de 2022 — el caso
   que `resolver_anio_epa` detecta y reatribuye. La BDNS se quedó con la foto de
   febrero de 2023 y no la actualizó.
2. **La BDNS arrastra un CIF que el BOE ya rectificó.** Registra `G72307358` para
   Gatos de El Puerto, cuando el **BOE-A-2023-13752** lo corrigió a `G72296254`.
   La corrección oficial nunca se propagó.

Es decir: para el único año en que ambas fuentes coinciden, la reconstruida desde
el BOE está más completa y más al día que la oficial.

### Lo concedido no es lo que se queda cada entidad

Un tercer hueco del artículo 20.2, que exige publicar los importes «efectivamente
percibidos» y las «resoluciones de reintegros».

**Las dos líneas NO cobran igual, y es fácil equivocarse aquí:**

| | Norma | Pago |
|---|---|---|
| Entidades locales | [Orden DSA/1352/2022](https://www.boe.es/buscar/act.php?id=BOE-A-2023-104), art. 19 | «se realizará **con carácter anticipado** por el 100 por ciento de la subvención concedida». Sin condición y sin garantía (art. 18) |
| Protectoras | [Orden DSA/1045/2021](https://www.boe.es/buscar/act.php?id=BOE-A-2021-16021), art. 14 | El anticipo del 100 % solo procede «**cuando la naturaleza de los gastos subvencionables lo permita**»; para gastos ya realizados se paga «una vez dictada la resolución de concesión» |

En la práctica, como la resolución EPA llega con el periodo subvencionable ya
cumplido, **la protectora adelanta el dinero de su bolsillo y cobra después**. En
EELL sí lo recibe antes de gastarlo. Lo confirmó la autora del proyecto, que es
beneficiaria, y se verificó contra el texto consolidado de ambas órdenes.

En los dos casos hay que justificar, y lo no justificado se **reintegra con
intereses de demora**; en EELL, ejecutar menos del 60 % del proyecto ya es
incumplimiento parcial.

Nada de eso se publica, así que el dataset solo puede contener **lo concedido**.
Los campos `importe` de esta web son eso, no lo que cada entidad acabó reteniendo.

**Lo único que se sabe viene de una solicitud de transparencia** (septiembre de
2026). El Ministerio respondió que ninguna entidad local renunció en 2023, 2024 ni
2025 y que no consta expediente de reintegro alguno, y facilitó los expedientes que
**no presentaron la justificación en plazo**:

| Convocatoria | Sin justificar en plazo | Importe | Nota |
|---|---|---|---|
| EELL 2023 | 5 de 60 concedidas (8,3 %) | 188.250 € | tras requerimiento solo 2 presentaron |
| EELL 2024 | **21 de 55 (38,2 %)** | 624.986 € | se les requiere el trámite |
| EELL 2025 | — | — | en ejecución, aún no vencen |

**Verificado**: los 26 expedientes que cita la respuesta se cruzaron uno a uno con
`dataset_unificado.json`. Existen los 26, los 26 constan como `concedida` y el
nombre coincide en todos. El documento es coherente con el BOE hasta el número de
expediente, lo que descarta que sea una respuesta genérica.

Tres cautelas al usar estas cifras:

1. **No justificar en plazo no es haber devuelto el dinero.** Es un trámite
   incumplido cuyo paso siguiente es el requerimiento.
2. **Es una foto a la fecha de la respuesta.** La convocatoria de 2025 sigue en
   ejecución y sus justificaciones no han vencido, así que un «ninguna» de hoy no
   cierra el asunto.
3. **Solo cubre entidades locales**, que es por lo que se preguntó. De las
   protectoras no hay equivalente, y eso no permite suponer que allí no ocurra.

Los numeradores (5 y 21) son transcritos: no salen de ninguna resolución del BOE y
no se pueden calcular. Los denominadores (60 y 55) sí son del dataset, y son
convocatorias cerradas que ya no cambian.

### Parámetros de la API que conviene no volver a averiguar

El filtro por convocatoria del endpoint de concesiones es **`numeroConvocatoria`**.
Los nombres intuitivos (`numConv`, `codigoBDNS`, `idConvocatoria`) **no dan error**:
se ignoran en silencio y la respuesta devuelve las concesiones de toda España, lo
que se confunde fácilmente con «aquí no hay filtro que valga». La API también
responde `ERR_MANTENIMIENTO_BBDD` con HTTP 200 en sus ventanas de mantenimiento,
así que cualquier script que la consulte debe mirar el cuerpo, no el código HTTP.

---

## Fuentes alternativas (BOE)

Para cubrir la ausencia de datos en la API se combinan dos tipos de documentos oficiales:

**XMLs del BOE** — fuente principal cuando están disponibles. Formato estructurado que elimina los problemas de extracción. Usados para EPA 2021–2025 y EELL 2025. Parser: `BeautifulSoup`.

**PDFs de resoluciones** — usados para EELL 2023–2024, donde no existe XML. Presentan limitaciones: tablas con diseños complejos, saltos de página y, en el caso de EELL 2025, parte del listado de beneficiarias fue publicado como **imágenes escaneadas dentro del PDF**, lo que impidió la extracción automática. Esos datos tuvieron que obtenerse del Excel complementario que publicó la DGDA. Parser: `pdfplumber`.

En conjunto, el dataset se construye de tres fuentes: API BDNS (convocatorias), XMLs BOE (resoluciones EPA y EELL 2025) y PDFs BOE + Excel (resoluciones EELL 2023–2024).

---

## Estrategia técnica

La API BDNS proporciona las convocatorias, pero las concesiones de la DGDA solo están comunicadas para 2022 (ver §API BDNS) y aun así sin puntuaciones ni exclusiones. Se utiliza un pipeline adicional basado en documentos oficiales del BOE (XML, PDF, Excel) para reconstruir los datos completos.

```text
API BDNS
↓
Convocatorias
↓
Relación con PDFs
↓
Datos completos
```

### Pipeline real implementado

```text
XML / PDF BOE (DGDA) + Excel manual (EELL 2025)
↓
Parsing (pdfplumber / BeautifulSoup / openpyxl)
↓
JSON por año (data/processed/)
  · EELL 2025: incluye es_agrupacion y municipios_agrupacion
    (leído de las hojas Entidades_beneficiarias y Municipios del xlsx)
↓
Unificación y normalización de estados (unificar_datasets.py)
↓
Dataset unificado (data/final/dataset_unificado.json)
↓
Normalización de causas de exclusión (normalizar_causa_exclusion.py)
  · Deja causa_exclusion como código(s) canónicos separados por ";"
    validados contra el catálogo data/final/causas_exclusion.json
↓
Carga en base de datos (cargar_dataset.py)
  · 7 pasos: convocatorias → beneficiarios → solicitudes
             → concesiones → agrupaciones → agrupacion_miembros
             → causas_exclusion (catálogo código→motivo por tipo y año)
  · Los municipios miembro sin registro propio en el dataset
    se insertan en beneficiarios en el paso 2
  · Paso 1 (convocatorias): consulta los snapshots BDNS de
    data/raw/convBDNS/ vía scripts/data_processing/bdns_lookup.py
    para obtener num_convoc, fecha_convocatoria y titulo_convoc
    oficiales. Los diccionarios _FECHAS y _TITULO de cargar_dataset.py
    quedan como fallback para casos sin BDNS (típicamente años
    futuros antes de que la DGDA publique en BDNS).
```

**Dos propiedades del pipeline que no son evidentes y conviene tener presentes:**

1. **`unificar_datasets.py` revierte la normalización de causas.** Reconstruye `dataset_unificado.json` desde los JSON procesados, donde `causa_exclusion` está tal cual la publica el BOE (`10, 12, 16`). Ejecutarlo suelto deshace el trabajo de `normalizar_causa_exclusion.py` en ~370 registros. Los dos pasos van siempre juntos y en ese orden: **`make dataset`** los encadena.
2. **`cargar_dataset.py` es aditivo, no sincronizador.** Antes de insertar una solicitud comprueba si ya existe por `(num_expediente, id_convoc)` y, si está, la salta. Nunca hace `UPDATE` ni `DELETE`. Eso lo hace idempotente y seguro para poblar una BD vacía o añadir una convocatoria nueva, pero significa que **un cambio en registros ya cargados no llega a la BD volviendo a ejecutarlo**: hay que recrearla con **`make reset-db`** (`docker compose down -v && up -d` + carga). No hace falta esperar a la BD a mano; `up -d` ya bloquea hasta que su healthcheck pasa, porque backend, cron y adminer declaran `condition: service_healthy`.

### Integración con BDNS en la carga (`bdns_lookup.py`)

El módulo `scripts/data_processing/bdns_lookup.py` actúa de **puente** entre los snapshots BDNS (descargados por `scripts/ingestion/bdns_client.py`, ver §API BDNS) y el paso 1 de `cargar_dataset.py`. Lee el snapshot más reciente de cada patrón (`*_convocatorias_proteccion_animal.json` y `*_convocatorias_colonias_felinas.json`), detecta el tipo (`epa` / `eell`) por palabras clave del título y devuelve un índice `{(anio, tipo): {num_convoc, fecha_convocatoria, titulo, bdns_id}}`.

`cargar_convocatorias()` consulta primero el índice BDNS:

- Si encuentra la `(anio, tipo)` → usa los datos oficiales y deja `_FECHAS` solo para validación cruzada (avisa si difieren).
- Si no la encuentra → usa los diccionarios hardcodeados como fallback y deja `num_convoc` a `NULL`.

Esto sustituye el flujo anterior, en el que las fechas y títulos se mantenían a mano en `_FECHAS` / `_TITULO` y `num_convoc` quedaba siempre vacío para las históricas — perdiéndose la trazabilidad a la ficha BDNS oficial.

**El snapshot se queda viejo, y conviene saber cuándo importa y cuándo no.** El
que había en `data/raw/convBDNS/` era del **22 de marzo de 2026**, anterior a las
dos convocatorias de ese año: **EPA 904714** (registrada el 11/05/2026) y
**EELL 897468** (08/04/2026). Se ha regenerado el 13 de septiembre de 2026 y ya
están las diez.

Esto **no era un defecto de la base de datos en producción**. `cargar_convocatorias()`
solo crea las convocatorias que aparecen en el dataset, y el dataset llega hasta
2025: las de 2026 las insertó `check_bdns.py`, que consulta la API en directo y
las da de alta con su `num_convoc` correcto. Los diccionarios `_FECHAS` y
`_TITULO` tienen entradas de 2026 esperando a que haya datos que cargar.

Donde sí habría mordido es en el futuro: cuando se publique la resolución de 2026
y sus solicitudes entren en el dataset, una carga desde cero con el snapshot viejo
habría dejado `num_convoc` a `NULL` para ese año, perdiendo el enlace a la ficha
oficial. Conviene por tanto **regenerar el snapshot antes de incorporar un año
nuevo**, lanzando `scripts/ingestion/bdns_client.py`.

---

## Procesamiento de datos

### Entidades Locales (EELL)

- 2023 → PDF (pdfplumber, diseño en dos pasadas para celdas multilinea)
- 2024 → PDF (pdfplumber, misma arquitectura)
- 2025 → XML BOE + Excel manual (beneficiarias publicadas como imagen)
- 2026 → PDF del portal del Ministerio (capa de texto rota, agrupaciones)

Scripts:

- `parser_eell_PDF_base.py` → EELL 2023 y 2024
- `parser_eell_BOE_2025.py` → EELL 2025
- `parser_eell_PDF_2026.py` → EELL 2026 (fichero aparte, no un parámetro del base)

> **Los anexos de EELL 2026 cambiaron de contenido sin cambiar de número**, que es la peor forma de cambiar: el II pasó de desestimadas a inadmitidas, el III de excluidas a desistidas y el IV de desistidas a no beneficiarias por insuficiencia de crédito. Pasarle el PDF de 2026 al parser base no daría error: publicaría a 949 entidades como desistidas cuando lo que les pasó fue quedarse sin presupuesto. Por eso `main.py` **se niega** a usar el parser base por defecto con un año sin parser propio, en vez de intentarlo.

> La resolución EELL 2025 publica las tablas de entidades beneficiarias como imágenes incrustadas en el BOE, lo que impide extraerlas directamente del XML. Las tablas se **transcribieron manualmente** desde las imágenes a un Excel complementario (`eell_2025_beneficiarias.xlsx`) que el parser lee después con `openpyxl`. Este fichero es por tanto una entrada manual del pipeline, no un artefacto generado.

---

### Entidades de Protección Animal (EPA)

- 2021 → XML BOE
- 2022 → XML BOE
- 2023 → XML BOE
- 2024 → XML BOE
- 2025 → XML BOE
- 2026 → PDF de la BDNS (el BOE aún no la ha publicado)

Scripts:

- `parser_EPAs_BOE_base.py` → EPA 2021–2024 (lógica común)
- `parser_EPAs_BOE_2025.py` → EPA 2025 (estructura diferente)
- `parser_EPAs_admitidas_2024.py` → línea de subvención EPA 2024 (ver nota)
- `parser_EPAs_PDF_2026.py` → EPA 2026 (del PDF, mientras no haya XML)

> **EPA 2026 se extrae del PDF porque todavía no hay XML.** La resolución es de 30 de noviembre de 2026 y se publicó en la BDNS el 21 de diciembre; a 22 de diciembre no había nada en el BOE (comprobado día a día en el sumario de todo el mes). El retraso es lo normal: 2023 tardó 18 días desde la firma, 2024 catorce y 2025 veintisiete. Cuando el BOE publique, **el XML no sustituye al PDF**: quedan dos extracciones independientes de la misma resolución y compararlas es gratis.

> **Por qué ese parser lee palabras con sus coordenadas y no celdas.** En este PDF los nombres largos se parten en dos renglones y pdfplumber no los devuelve como una celda con salto de línea, sino como dos filas, la segunda sin expediente ni NIF. Además el trozo que sobra no siempre va debajo —el contenido de cada celda está centrado en vertical, así que el primer renglón de un nombre de dos líneas sale *por encima* del renglón del expediente—, el índice de la celda se desplaza según el texto esté centrado o no, y en tres páginas la línea de actuación partida sale como una tabla aparte. Leído por celdas, dieciséis entidades se quedaban con el nombre a medias y quince perdían la línea de actuación, sin que nada diera error (las dos cifras salen de extraer el documento de las dos maneras y comparar los 759 registros uno a uno). El parser usa la rejilla solo para lo que es de fiar —la celda del expediente, que está fusionada a lo alto de todo el registro, y el rectángulo de cada rótulo de la cabecera— y coloca cada palabra por su posición. Es el mismo mecanismo que dejó publicado «Ayuntamiento de Los» (por Los Montesinos) en los datos de EELL 2023.

> En la resolución EPA 2025 las cabeceras de las columnas cambian respecto a años anteriores: aparece "Cuantía concedida a la entidad" (que contiene la palabra *entidad*) y la cabecera de puntuación varía entre anexos. Esto rompe el mapeo por palabras clave del parser base. El parser 2025 usa extracción heurística por contenido de celda: importes > 100 para el campo importe, valores entre 0 y 100 para puntuación.

> **Línea de subvención EPA 2024.** El BOE de concesión 2024 no desglosa la línea (colonias felinas / animales abandonados) por entidad, así que las concesiones quedaban con `linea = NULL`. La "relación definitiva de admitidas y excluidas" (PDF de la Sede, `data/raw/epas/2024/relacion-def-admitidas-EPA2024.pdf`) sí trae esa columna en el Anexo I. `parser_EPAs_admitidas_2024.py` la extrae por texto anclando el CIF (la línea es lo que va **después** del CIF, para no confundirse con nombres que contienen "COLONIAS") y `enriquecer_linea_epa2024.py` la añade a `epas_2024.json` cruzando por `num_expediente`. Cruce completo: 628/628 concedidas (627 con línea + 1 "No aplica" → NULL). Desde 2025 el XML sí incluye la línea directamente, sin este paso.

### Causas de exclusión

Los anexos de excluidas/desestimadas del BOE indican por entidad el/los **código(s) de causa** ("Motivo de desestimación", "Causas de exclusión", "Criterios de exclusión"). Ambos parsers EPA capturan esa columna cuando existe (los parsers EELL ya lo hacían); las tablas-leyenda embebidas (cabeceras "Ref./Motivo") se descartan solas porque no tienen columna de expediente ni de entidad.

Particularidades resueltas:

- **Numeración por convocatoria**: cada (tipo, año) usa su propia numeración de causas. La leyenda código→motivo vive en `data/final/causas_exclusion.json`, transcrita de las tablas de referencia revisadas manualmente y cotejada con los anexos oficiales (la fuente publicada tiene huecos y erratas: p. ej. EPA 2025 omite el motivo del código 11 y dos resoluciones ponen "Ley 38/2033"). Es dato de referencia histórico e inmutable — excepción documentada a la regla de no hardcodear.
- **Separadores inconsistentes**: `4; 5`, `6, 7, 8`, `2. 6.a` e incluso `16.18.19.` (sin espacios), con códigos que llevan punto propio (`6.a`, `3.1`). `normalizar_causa_exclusion.py` tokeniza **guiado por el catálogo** (match voraz del código válido más largo en cada posición) y guarda el resultado canónico separado por `;`. Validación: 875/875 excluidas resuelven contra el catálogo, las 122 de EPA 2026 incluidas (29 códigos distintos, ninguno fuera de catálogo).
- **EPA 2021 en texto libre**: ese anexo no usa códigos sino el motivo literal; se mapea a código por match exacto del texto contra el catálogo (21/21).
- **Desistidas por no subsanar (EELL 2023, ANEXO IV)**: 198 ayuntamientos "se tienen por desistidos al no haber subsanado en plazo" (causa 18). El BOE los clasifica como **desistidas**, no excluidas, y así se mantienen (fuera del buscador de exclusiones, por consistencia con el resto de años, donde las desistidas tampoco aparecen).
- **Conciliación con el Excel de referencia**: EPA 2022 muestra 58 excluidas frente a las 60 del anexo por dos motivos, ambos correctos: `SUBV2022271` aparece también como concedida y la deduplicación intra-año conserva la concedida; y `SUBV2022659` (La Sexta Huella) se resolvió a favor en el BOE de 2023, así que su registro de 2022 pasa a concedida (ver "Duplicados cross-year"). Por lo mismo, EPA 2023 muestra 12 en vez de 13: `2023B628` (Amibichos) se resolvió a favor en el BOE de 2024. Los desajustes de ±1 en EELL quedaron cerrados sin tocar datos: EELL 2025 ya era correcto (303 excluidas, cotejadas por NIF contra el ANEXO III del XML oficial) y en EELL 2024 el Ayuntamiento de Oñati (`EXP2024/007460`) aparece a la vez en el ANEXO II —desestimada, 52,31 puntos— y en el ANEXO III —excluida, con la causa en blanco—; ante la contradicción de la fuente se mantiene como `no_beneficiaria`, de ahí 84 y no 85.

---

### Formatos del `num_expediente` por año y tipo

El identificador oficial del BOE para cada solicitud cambia entre años y entre tipos. Conservamos los valores exactos publicados en el BOE — no los unificamos — porque son la única forma de cruzar nuestro dataset con el documento original. Estado de los formatos verificado en el dataset:

**EPA (asociaciones)** — formato cambia cada par de años:

| Año | Formato dominante | Ejemplo | N | Notas |
|---|---|---|---:|---|
| 2021 | `SUBV` + 3 díg + año (4 díg) | `SUBV0012021` | 328 | Año al final |
| 2022 | `SUBV` + año (4 díg) + 3 díg | `SUBV2022001` | 653 | Año al inicio — inversión |
| 2023 | año + `B` + 3 díg | `2023B002` | 649 | Formato nuevo, ruptura |
| 2023 | `SUBV2022659` (cross-year) | — | 1 | Resolución desplazada (entidad de 2022) |
| 2023 | `2023PF01` | — | 1 | Caso único |
| 2024 | año + `B` + 3 díg | `2024B651` | 881 | Mismo que 2023 |
| 2025 | año + `B` + 3 díg | `2025B001` | 730 | Mismo |
| 2025 | `SIN_EXP_2025_NNN` | `SIN_EXP_2025_001` | 110 | IDs **sintéticos** generados por `cargar_epas()` para excluidas que el BOE no numera |
| 2026 | año + `B` + 3 díg | `2026B542` | 759 | Mismo, y **sin IDs sintéticos**: el PDF de la BDNS numera también las excluidas |

**EELL (entidades locales)** — más consistente, pero 23 casos sin año en 2025:

| Año | Formato dominante | Ejemplo | N | Notas |
|---|---|---|---:|---|
| 2023 | `EXP` + año + `/` + 6 díg | `EXP2023/007446` | 592 | Estándar |
| 2023 | `EXP2023/...SI` | `EXP2023/009021SI` | 1 | Sufijo único |
| 2024 | `EXP` + año + `/` + 6 díg | `EXP2024/003873` | 1137 | Estándar |
| 2025 | `EXP` + año + `/` + 6 díg | `EXP2025/008399` | 1292 | Estándar |
| 2025 | `EXP/` + 5–6 díg **sin año** | `EXP/98789`, `EXP/100024` | 23 | Solo en `no_beneficiaria` (19) y `excluida` (4) — convención BOE |

Implicación para la búsqueda: `GET /solicitudes/?buscar=...` admite tokens de **≥ 4 caracteres** sobre `num_expediente` además del nombre. Permite buscar por número exacto (`100024`, `EXP/100024`, `2024B651`) o por nombre, todo desde el mismo campo. Tokens más cortos solo se buscan en nombre para evitar explosión de resultados.

---

## Herramientas de extracción

Se utiliza:

- `pdfplumber` → extracción de tablas desde PDF
- `BeautifulSoup` → parsing de XML del BOE
- `openpyxl` → lectura de Excel (correcciones manuales EELL 2025)

Alternativas evaluadas para PDF:

- `tabula-py`
- `camelot`

---

## Problemas encontrados y soluciones

### Problemas generales

1. Datos incompletos en BDNS → uso de PDFs
2. PDFs inconsistentes → parsers separados
3. Saltos de línea → normalización
4. Múltiples CIF → selección del primero válido
5. Puntuaciones no numéricas → `NULL`
6. Importes europeos → conversión a `float`
7. Filas partidas → reconstrucción

---

### Problemas específicos EELL

#### Parsing 2023–2024

Problemas: filas partidas, importes mal parseados y valores null
Soluciones: limpieza de texto, normalización y conversión de datos

#### XML BOE 2025

Problemas: sin importes, inconsistencia nif/cif y sin estado
Soluciones: parsing con BeautifulSoup, unificación de campo `cif` y `"estado": "concedida"`

**Formato de expediente heterogéneo:** el XML del BOE 2025 incluye dos esquemas de numeración para los expedientes EELL:

- `EXP2025/NNNNN` — formato estándar con año, presente en el Excel principal
- `EXP/NNNNN` — formato sin año, usado por 23 entidades que aparecen solo en el XML (no en el Excel), todas con estado `excluida` o `no_beneficiaria`

No son duplicados de las mismas entidades: los números no coinciden entre formatos. El parser acepta ambos (`if exp.startswith("EXP")`). Sin impacto económico. Si el BOE de años futuros vuelve a usar este formato mixto, habrá que verificar que no aparezca la misma entidad con ambos identificadores en el mismo año.

#### Integración Excel

Problema: importes manuales
Solución: Excel + merge por expediente

#### CIF

Problemas: `"None"` como string y ausencias
Solución: `limpiar_cif()` y normalización a `null`

#### Estado

Problema: valores null
Solución: inclusión en parsers y normalización

---

### Problemas del proceso de unificación (unificar_datasets.py)

#### Duplicados cross-year (mismo número de expediente en años distintos)

Situación detectada: cuatro expedientes aparecían en más de un año del dataset.

- **SUBV2022021** — mismo código de expediente en el BOE de 2021 (Amores Perros Cádiz) y 2022 (Can Terrassa). Probablemente error del BOE al reutilizar el número.
- **SUBV2022271** — la protectora Peludosos aparece dos veces dentro del JSON de 2022 (concedida con importe y denegada sin importe). Publicada en dos anexos distintos del BOE. Se conserva la concedida (prioridad al registro con importe > 0).
- **SUBV2022659** — La Sexta Huella aparece en el BOE de 2022 como excluida (causa 10) y en el de 2023 como concedida con 4.684,91 €. **Es la misma solicitud**: el recurso se resolvió a favor y la resolución salió publicada un año tarde.
- **2023B628** — Amibichos aparece en el BOE de 2023 como excluida y en el de 2024 como concedida con 4.028,42 €. Mismo caso.
- **SUBV2032021** — Mes Que Gossos, con `anio` 2032 por una errata en el número de expediente. No es cross-year real.

**Problema adicional detectado:** el campo `anio` en los JSON de origen refleja el año del número de expediente (ej: SUBV2022659 → anio=2022), no el año del BOE que publica el registro. Con la tolerancia ±1 original, los registros cross-year colapsaban bajo el mismo año aunque estuvieran en ficheros distintos.

Solución implementada:

- Se cambia la clave de deduplicación de `(tipo, num_expediente)` a `(tipo, num_expediente, anio)`.
- Regla de prioridad intra-año: cuando dos registros compiten por la misma clave, se prefiere el que tiene importe > 0 sobre el que tiene importe = 0. Si ambos tienen o ambos no tienen importe, prevalece el último procesado.
- El campo `anio` se fija al año del **fichero fuente**, no al que trae el JSON, salvo en las **resoluciones tardías** (ver más abajo). Esto evita que expedientes distintos que comparten número colapsen bajo la misma clave.

**Resoluciones tardías (`resolver_anio_epa`).** Una solicitud presentada en el año N cuya resolución no se publica hasta el BOE de N+1 aparece en el fichero de N+1 pero pertenece económicamente a la convocatoria de N. Atribuirla al año del fichero infla los importes de N+1. Por eso se reatribuye al año que declara el JSON, pero **solo cuando está probado que es la misma solicitud**: el mismo `num_expediente` **y** el mismo `cif` tienen que existir también en el fichero del año declarado.

Esa condición es imprescindible, porque hay dos falsos positivos que no deben reatribuirse:

| Caso | Por qué NO se reatribuye |
|------|--------------------------|
| `SUBV2022021` | En el BOE de 2021 es Amores Perros Cádiz (`G01779131`) y en el de 2022 es Can Terrassa (`G66561812`). El BOE **reutilizó el número** para otra entidad: el CIF no coincide, así que cada una se queda en su año. |
| `SUBV2032021` | Declara `anio` 2032 por errata. No existe fichero de 2032, así que se queda en el año de su BOE (2021). |

Reatribuir sin comprobar el CIF volvería a colapsar registros distintos bajo la misma clave — exactamente el fallo que arregló el cambio de clave.

Resultado: se reatribuyen **dos** registros (`SUBV2022659` → 2022, `2023B628` → 2023). Al caer en el año donde ya estaba su versión excluida, la prioridad intra-año conserva la concedida, de modo que cada solicitud queda con **un solo registro y su estado final**. El importe global no cambia (14.835.479,86 € concedidos); solo se reparte al año correcto: EPA 2022 +4.684,91 €, EPA 2023 −656,49 €, EPA 2024 −4.028,42 €. El total de registros pasa de 6398 a **6396**, y `periodo_meses` sigue al año reatribuido, no al del fichero.

#### El periodo subvencionable no es el año de la convocatoria

Éste es el punto que más confunde a quien consulta los datos, incluidas las
propias entidades: **el año de una convocatoria no es el año de gasto que
financia.**

| Convocatoria | Periodo subvencionable | Meses |
|---|---|---|
| EPA 2021 | año 2022 | 12 |
| EPA 2022 | año 2023 | 12 |
| EPA 2023 | **1.er semestre de 2024** | 6 |
| EPA 2024 | **2.º semestre de 2024** | 6 |
| EPA 2025 | año 2025 | 12 |
| EPA 2026 | año 2026 | 12 |
| EELL 2023 | **1 oct 2023 – 31 mar 2024** | **6** |
| EELL 2024 | año 2025 | 12 |
| EELL 2025 | año 2026 | 12 |
| EELL 2026 | no declarado en el extracto | 12 |

Las EPA de 2021 a 2024 financiaban el año siguiente y a partir de 2025 se
realinearon; las EELL siguen desfasadas un año. Dos consecuencias que conviene
tener presentes: **ninguna convocatoria EPA financió el año 2021**, y las EPA de
2023 y 2024 no son dos años consecutivos sino **las dos mitades de 2024**.

**Corrección de un dato que estaba mal.** Hasta agosto de 2026 el pipeline daba
`periodo_meses = 12` a todas las EELL, con el comentario «las EELL siempre
tienen periodo anual». No es cierto: la de 2023 fue de seis meses. Los importes
EELL de 2023 no eran comparables con los de otros años sin normalizar, y no se
estaban normalizando.

**De dónde sale el dato.** De ningún campo de la API: solo aparece en la prosa
del extracto del BOE, apartado «Objeto». La BDNS sí devuelve ese texto íntegro
en `anuncios[].texto` del endpoint `convocatorias?numConv=<n>`, que es como se
obtuvo. Parsear prosa automáticamente sería frágil, así que está transcrito una
sola vez en `_PERIODO_SUBVENCIONABLE` (`scripts/data_processing/cargar_dataset.py`)
con la cita literal de cada convocatoria al lado, y de ahí pasa a la base de
datos en los campos `periodo_anio` y `periodo_matiz`. El frontend solo pinta lo
que le llega: un año nuevo aparece en blanco hasta que alguien transcriba su
extracto, en vez de mostrar un dato inventado.

Contexto normativo relevante: el 17 de mayo de 2024 se modifica la Orden sobre las Bases de las subvenciones para EPAs (publicada en BOE el 29 de mayo 2024). Entre otros cambios, se crean dos líneas diferenciadas: animales abandonados y gestión de colonias felinas. Estas líneas aparecen por primera vez en la resolución de 2025.

#### Derivación de provincia y CCAA para EELL desde el CIF

El CIF de las entidades locales españolas codifica la provincia en sus posiciones 1–2 (ej: `P3802200J` → código `38` → Santa Cruz de Tenerife). Se implementó una función de extracción que permite añadir los campos `provincia` y `ccaa` a todos los registros EELL.

Casos especiales gestionados:

- **Mancomunidades y Consells Comarcals** con códigos de provincia no estándar (56, 64, 67, 53, 79): se resuelven mediante un diccionario de overrides manuales por CIF completo. Ejemplos:
  - P5606301I (Mancomunidad Cijara, Extremadura)
  - P6400601H (Mancomunidad Los Pedroches, Córdoba/Andalucía)
  - P6700008C (Consell Comarcal Alt Empordà, Girona/Cataluña)
  - S7900010E (Ciudad Autónoma de Melilla)
  - G79458618 (Mancomunidad El Molar, Madrid)
- **Asociaciones (G-type CIF)** en el dataset EELL: corresponden a entidades que desistieron o fueron excluidas. Se dejan con `provincia=null` y `ccaa=null`.
- **Mancomunidades que cruzan varias provincias**: `provincia=null` pero `ccaa` asignada.

Para las EPAs (asociaciones con CIF tipo G), la provincia no es derivable del CIF de forma estándar. Se deja como mejora futura (`null`).

11 registros EELL permanecen sin provincia (0,4% del total EELL): 7 asociaciones desistidas/excluidas + 1 empresa + 1 asociación excluida + 2 más con CIF no resoluble.

#### Punto final tipográfico en nombres de entidad

El BOE termina con `.` el 80 % de los nombres de entidad (2 478 de 3 103 únicos en el dataset de junio 2026) como convención tipográfica de tabla. Eso provoca apariciones inconsistentes ("ASOCIACIÓN X." en una resolución, "ASOCIACIÓN X" en otra) y ruido visual en la UI.

Verificación SQL: cero nombres con punto solo en posición intermedia (`LIKE '%.%' AND NOT LIKE '%.'`). El punto es siempre final.

Solución: `limpiar_entidad()` en `unificar_datasets.py` aplica `.rstrip('.').strip()`. La normalización es segura — no hay siglas legales como "S.L." que dependan del punto final, y la deduplicación de beneficiarios se hace por CIF, no por nombre.

#### Qué grafía se guarda cuando el origen publica varias (`elegir_nombre`)

**850 de los 3.501 CIF del dataset aparecen con más de una grafía.** En
`beneficiarios` solo cabe una, y como `cargar_dataset.py` es aditivo —si el CIF
ya existe, no lo actualiza— la que se queda es la del **primer registro que
pase**. Eso convierte el orden de los ficheros en una decisión editorial: al
cargar EPA 2026, seis nombres ya publicados cambiaron solos.

La regla está en `cargar_dataset.py` (`elegir_nombre`, `normalizar_nombre`) y
tiene cuatro pasos, por este orden:

1. **Se limpia la coletilla de la agrupación.** El BOE publica a la entidad que
   encabeza una agrupación como «CONCELLO DE CELANOVA (AGRUPACIÓN CON LOS
   CONCELLOS DE TOÉN, A MERCA)». Son 27 registros, y ese paréntesis es la
   composición de la agrupación, no parte del nombre de nadie. Se quita **del
   nombre que va a la base, no del dataset**: en 6 de los 27 —agrupaciones
   excluidas de EELL 2026— el paréntesis es el **único sitio** donde consta
   quiénes la formaban, porque `municipios_agrupacion` solo se extrae de las
   concedidas. También se normaliza el espacio duro (`U+00A0`), que no se ve y
   basta para que una búsqueda no case.
2. **Gana la grafía del año más antiguo.** No por ser mejor nombre, sino por la
   única propiedad que importa aquí: **una convocatoria nueva no puede mover un
   nombre ya publicado**. Medido sobre el dataset antes de elegir la regla — con
   el orden del fichero divergen 6 nombres; con el año **más reciente**, **733**;
   con el más antiguo, **2**.
3. **Excepción, y solo una: los acentos.** Si dos grafías del mismo CIF son
   idénticas salvo tildes, gana la acentuada aunque sea posterior. Es el mismo
   criterio que el repo venía aplicando a mano. **Las abreviaturas no entran**:
   «ASOC FELINA…» y «ASOCIACIÓN FELINA…» no son la misma cadena, y completarla
   sería decidir por la fuente. Misma línea que deja fuera a «Vejer» frente a
   «Vejer de la Frontera».
4. **Entre grafías del mismo año manda la que la fuente repite más veces**, y el
   alfabético queda solo de último recurso, para que la elección sea
   reproducible. Hoy esta regla **no cambia ni un nombre de los 3.501**: es una
   red para entidades que lleguen en años futuros con dos grafías de golpe.

**Cómo te llama otro no gana a cómo te llamas tú.** Los nombres que una
agrupación da a sus miembros (`municipios_agrupacion`) solo se usan si la
entidad **no aparece por su cuenta en ningún año**. Sin esa separación, el
Ayuntamiento de Oropesa y Corchuela pasaba a llamarse «Ayuntamiento de Oropesa
de Toledo», que es como lo nombraba el ayuntamiento que encabezaba su
agrupación.

**Lo que ninguna regla deshace: `NOMBRE_ELEGIDO`.** Tres CIF aparecen con dos
grafías distintas **del mismo año**, así que no hay «la de otro año» a la que
acudir. Se fijan uno a uno al valor **ya publicado**, y un test exige que sea una
grafía que la fuente realmente publica, para que ahí no entre un nombre
inventado. Uno de los tres, `G88249727`, no es un problema de grafía sino **dos
asociaciones distintas con el mismo CIF**, y sigue abierto: corregir un CIF sin
autoridad para hacerlo sería inventar.

> Esta regla **elige** entre lo que el origen publica; no corrige nada. Lo que
> está mal en todos los años se arregla con el diccionario `NOMBRE_CORREGIDO` y
> siempre contra una fuente externa — ver «Erratas del origen corregidas».

#### Escapes Unicode rotos en nombres de entidad

Algunos parsers (PDF/XML) generan secuencias del tipo `uXXXX` sin la barra invertida — el carácter Unicode original quedó codificado como su escape Python (`Ç` para `Ç`) y en algún paso se perdió la barra. Ejemplos detectados: `PUu00C7OL`, `CADAQUu00C9S`, `MAu00C7ANET`, `ANIu00D1ON`, `VALLu00C8S`, `ASSOCIACIu00D3`. Total: 6 beneficiarios (todos catalanes/aragoneses/valencianos con `Ç`, `É`, `È`, `Ñ`, `Ó`).

Solución: `_arreglar_escapes_unicode()` en `unificar_datasets.py` convierte `uXXXX` → carácter Unicode **solo dentro del rango Latin-1 Suplemento (U+00A0–U+00FF)**, que cubre los acentos y caracteres latinos comunes en castellano, catalán, gallego, etc. Esa restricción evita falsos positivos: nombres legítimos como `AYUNTAMIENTO DE UBEDA` (donde `UBEDA` es una secuencia "U" + 4 hex puramente casual) no se tocan porque `U+BEDA` cae fuera del rango protegido.

---

#### Erratas del origen corregidas (`corregir_identidad`)

Algunas entidades salían partidas en dos fichas porque el BOE publicó su CIF con
una errata en un año concreto, o directamente sin CIF. El histórico de esas
entidades se veía incompleto: faltaban años y faltaba dinero.

Se corrigen en `unificar_datasets.py`, en el único punto por el que pasan todos
los registros, y **no en la base de datos**, para que sobrevivan a un `reset-db`
y a cualquier recarga. El criterio es el mismo que en `resolver_anio_epa`: solo
se toca lo que está **probado** contra una fuente oficial.

| Entidad | Qué pasaba | Corrección | Verificado en |
|---|---|---|---|
| ASSOCIACIÓ GAT I CUA | El BOE de 2024 transpuso dos dígitos (`…37041` → `…34071`), y ese año quedaba fuera del histórico | `G16734071` → `G16737041` | Los otros tres años (2022, 2023, 2025) llevan el mismo CIF, y la BDNS registra con él la concesión de 2022 |
| ASOCIACIÓN "GATOS DE EL PUERTO" | El registro de 2022 conserva el NIF anterior a la rectificación del BOE | `G72307358` → `G72296254` | **BOE-A-2023-13752**, corrección de errores de la convocatoria 2022 |
| LAS ALMAS DE COCOA | El registro de 2021 salió sin CIF | Se le asigna `G67811000` | Sus registros de 2022 y 2024, y la concesión de 2022 en la BDNS |
| AYUNTAMIENTO DE CARLET | El BOE lo nombra «Casavieja» | Nombre → Carlet | Web municipal y diccionario del INE |
| AYUNTAMIENTO DE CARRIÓN DE CALATRAVA | El BOE lo nombra «Castilforte» | Nombre → Carrión de Calatrava | Web municipal y diccionario del INE |
| ASOCIACIÓN PROYECTO CES GATOS TORREVIEJA | El BOE de 2024 le pone un NIF con «B», de sociedad limitada | `B54999156` → `G54999156` | Inscrita en el Registro de Asociaciones de Alicante: siendo asociación, su NIF empieza por G |
| SOS PELUDOS LEPEROS | Dos NIF distintos en 2024 y 2025 | `G56705338` → `G56725328` | **Sin fuente externa** — ver más abajo |

En los dos municipios **el CIF sí era correcto**, solo el nombre estaba mal. Por
eso la provincia, el mapa y las estadísticas por comunidad ya eran correctos
antes de la corrección, y las seis solicitudes afectadas eran todas
`no_beneficiaria`: no había ni un euro mal atribuido. Casavieja (Ávila,
`P0505400B`) y Castilforte (Guadalajara, `P1909200F`) **existen** y aparecen en
el dataset con su propio CIF; no se tocan.

**El caso de SOS PELUDOS LEPEROS es distinto al resto** y conviene tenerlo
presente: es la única entrada de la tabla que **no** está verificada contra una
fuente externa. Sus dos NIF validan, difieren en dos posiciones (no es una
transposición limpia) y ninguno aparece en la web indexada asociado a entidad
alguna. Tampoco se resolverá solo: sus dos solicitudes son `no_beneficiaria`,
así que nunca llegará a la BDNS, que solo publica concesiones. Se adopta el de
2025 por ser la publicación más reciente de la misma autoridad. Es una decisión
consciente y revisable, no un hecho comprobado.

**Cómo comprobar un NIF dudoso**, por orden de solidez:

1. **Corrección de errores en el BOE.** Es lo que zanjó Gatos de El Puerto.
2. **BDNS**, `concesiones/busqueda?nifCif=<CIF>`. Su campo `beneficiario` trae
   NIF y nombre juntos. Confirmó Gat i Cua y Las Almas de Cocoa.
3. **Consulta pública de asociaciones** del Ministerio del Interior. No publica
   el NIF, pero sí confirma que la entidad es una asociación —y por tanto que su
   NIF empieza por G—, que es lo que resolvió Torrevieja. Ojo: si la entidad
   está en un registro autonómico, la consulta nacional la lista pero no ofrece
   ficha de detalle.
4. **La propia entidad.** Muchas protectoras publican su CIF para donativos.

**Contraste con la BDNS.** El endpoint `concesiones/busqueda?nifCif=<CIF>` de
`infosubvenciones.es` permite comprobar un NIF contra una fuente oficial
distinta del BOE, y su campo `beneficiario` trae NIF y nombre juntos. Tiene un
límite importante: de nuestras convocatorias solo están cargadas las concesiones
de la de **2022** (`645245`), y solo publica **concedidas**, así que no sirve
para nada que sea `no_beneficiaria`, `excluida` o `desistida`.

#### Detección de estos casos (`scripts/revisar_duplicados.py`)

Herramienta de auditoría, no parte del pipeline. Avisa de **cinco** cosas:
posibles duplicados por nombre, entidades sin CIF, CIF que no cuadra con la
comunidad declarada, municipios cuyo nombre no cuadra con la provincia de su
CIF, y **un mismo CIF usado por dos entidades distintas en el mismo documento**.

Para lo último cruza con el diccionario de municipios del INE,
`data/raw/ine/diccionario_municipios.xlsx`, que **sí se versiona desde el
23-12-2026** —antes no, y el día que el cargador pasó a necesitarlo resultó que
nunca había llegado al servidor; está contado en `data/raw/ine/README.md`—. La
variable `INE_MUNICIPIOS` permite apuntar a otra copia. Sin el fichero, las
otras tres comprobaciones siguen funcionando.

Un aviso importante sobre el método: **los tres dígitos de municipio del CIF no
son el código del INE**. Los asigna Hacienda por orden de alta. Traducir el CIF
a un nombre por esa vía da falsos positivos masivos (715 de 1.759 en la prueba).
Lo que sí es fiable son los **dos dígitos de provincia**, así que la
comprobación va al revés: se busca el nombre en el INE y se mira si alguna de
sus provincias coincide con la del CIF. Así, de 1.750 ayuntamientos salieron 7
sospechosos, de los que 4 eran nombres abreviados, 1 el cambio de provincia de
Gátova y 2 los errores reales de la tabla anterior.

#### Un CIF, dos entidades (apartado 5, añadido en diciembre de 2026)

Es el control que faltaba, y el que habría cazado el caso de Carlet año y medio
antes. Las cuatro comprobaciones anteriores leen de la **base de datos**, y ahí
este fallo es invisible: las dos solicitudes ya cuelgan de un único beneficiario
por CIF, así que el segundo nombre se ha perdido antes de llegar. Esta lee los
**JSON intermedios** de `data/processed/`, que conservan el nombre tal y como lo
publicó cada resolución.

Tampoco vale con mirar que un CIF se repita: una entidad puede presentar dos
solicitudes el mismo año —en EPA 2026 eso es la causa de exclusión nº 3— y es
legítimo. Lo que delata el fallo es que el CIF se repita con **dos nombres que
no son el mismo**.

Encontró cinco casos: los dos de EELL 2023 (Casavieja con el CIF de Carlet y
Castilforte con el de Carrión de Calatrava), dos de EPA 2022 (la Federación de
Las Palmas con el CIF de L'Aldea, y Huellas Malagueñas con el de Gatos
Pobladores) y una variante de grafía que no es un fallo. Las ya corregidas en
`CIF_DE_OTRO` salen marcadas, porque estos JSON son el origen y siguen trayendo
el CIF equivocado para siempre: la corrección vive en el unificador y no se
escribe sobre la fuente.

Y una advertencia que vale para todo este apartado: **una corrección mal
razonada no solo mete el error, lo blinda**. Al renombrar Casavieja como Carlet,
el nombre y el CIF quedaron coherentes y la comprobación de provincia —que
existía precisamente para esto— dejó de verlo.

### La provincia se deduce del CIF, y eso falla de tres maneras

La provincia de una entidad local sale del prefijo de dos dígitos de su CIF.
Funciona para 1.937 de los 1.941 ayuntamientos del dataset, pero los casos en
que no funciona no se parecen entre sí, y conviene saber distinguirlos porque
**solo uno de los tres avisa**.

**1. El prefijo no es un código de provincia.** Les pasa a las entidades
supramunicipales —mancomunidades, cuadrillas, consells comarcals, ciudades
autónomas—, que reciben CIF de series nacionales: 53, 56, 61, 64, 67, 75, 79,
85. El prefijo no está en `_PROVINCIA_CCAA`, la entidad se queda sin provincia
y el hueco se ve en cuanto alguien mira. Se resuelve añadiéndola a
`_CIF_OVERRIDE`.

**2. El prefijo SÍ es un código de provincia, pero no el suyo.** Esta es la
mala. Los prefijos **51 y 52 son Ceuta y Melilla**, así que una entidad
supramunicipal que los lleve no se queda en blanco: aterriza en Ceuta o en
Melilla con toda naturalidad y no salta nada. Así estuvo la Cuadrilla de la
Llanada Alavesa —alavesa— figurando en Ceuta, hasta que lo vio una lectora.

> Al añadir una entidad nueva con prefijo 51 o 52, comprobar que de verdad es
> de Ceuta o de Melilla antes de darla por buena. Es el único prefijo raro que
> no se delata solo.

**3. El CIF está bien pero el mapa ha cambiado.** **Gátova** era de Castellón y
pasó a Valencia por la Ley Orgánica 15/1995, de 27 de diciembre. El NIF nunca
se reexpidió y sigue empezando por 12. No hay nada roto en el dato: lo que ha
caducado es la equivalencia entre prefijo y provincia. Es el único caso del
dataset, pero si algún municipio vuelve a cambiar de provincia, se comportará
igual —y, como el 2, tampoco avisará—.

**Cómo se barre esto entero.** Cruzando los nombres de los municipios contra
`data/raw/ine/diccionario_municipios.xlsx` y comparando la provincia del INE
con la derivada del CIF. Sobre 1.937 ayuntamientos salieron cuatro desajustes,
de los cuales tres eran **homónimos** y no fallos: La Mata de Morella, El
Cuervo de Sevilla y Burguillos de Toledo comparten nombre corto con municipios
de otra provincia. El cuarto era Gátova.

> **No cruzar por el código del CIF.** Las tres cifras que van detrás del
> prefijo **no son el código INE del municipio**: Sabadell es 08187 en el INE y
> su CIF es `P0818600I`. Un cruce por código da más de doscientos falsos
> positivos. Hay que cruzar por nombre.

### Nombres y CIF que llegan rotos desde el origen

Cinco formas distintas, todas corregidas en el unificador y ninguna sobre el
fichero de origen:

| Qué pasa | Ejemplo | Dónde se arregla |
|---|---|---|
| El CIF trae un carácter de más | EPA 2024 publica `G67946921s` | `CIF_CORREGIDO` |
| El control va como cifra en un año y como letra en otro | EELL 2023 publica `P4614900A` y EELL 2026 `P46149001` | `CIF_CORREGIDO` |
| El nombre llega truncado | EELL 2023 publica «AYUNTAMIENTO DE LOS» | `NOMBRE_CORREGIDO` |
| El nombre lleva una nota interna | EPA 2021 publica «… (TIENE UNA CARPETA DENTRO, VINO 2 VECES)» | `NOMBRE_CORREGIDO` |
| **Al nombre le falta el apóstrofo y las letras salen pegadas** | EELL 2025 publica «AJUNTAMENT DANGLÉS» por d'Anglès | `NOMBRE_CORREGIDO` |
| **El municipio está mal escrito y con esa grafía no existe** | EELL 2026 publica «AYUNTAMIENTO DE DORTE DE PELEAS» por Corte de Peleas | `NOMBRE_CORREGIDO` |

**La quinta afecta a 22 nombres** catalanes y valencianos: «LA VALL DUIXO» por
la Vall d'Uixó, «MORA DEBRE» por Móra d'Ebre, «LLOCNOU DEN FENOLLET» por
Llocnou d'En Fenollet. No es un fallo de lectura: está así en los PDF.

Lo que la hace corregible sin inventar nada es que **la misma autoridad lo
publica bien en otro año**. En EELL el apóstrofo falta en 2023, 2024 y 2025 y
aparece en 2026; en EPA el año malo es 2022 —el mismo que ya constaba por
publicar «sin acentos ni apóstrofos»— frente a tres o cuatro años que lo
escriben bien.

Se copia la grafía de la fuente **tal cual**, sin mejorarla: por eso queda
`D'ARTA` y no «d'Artà», `D'AGER` y no «d'Àger», `MORA D'EBRE` y no «Móra
d'Ebre». Poner los acentos sería corregir por nuestra cuenta un nombre que la
fuente no acentúa, y eso ya no es copiar una fuente.

**Hay una sola desviación deliberada**, y es por el buscador: el Pla de
l'Estany lo publica 2026 con el apóstrofo tipográfico (`’`, U+2019) y se guarda
con el normal (`'`). La búsqueda por nombre hace `ilike` sobre el nombre sin
normalizar, así que un nombre guardado con `’` es invisible para quien lo
teclee con el apóstrofo de su teclado. Medido en vivo: `WHITINA'S` devolvía 0
resultados y `WHITINA’S`, 5. Los 7 nombres que quedaban con `’` o `´` dejaron
de ser un problema el mismo día: **la búsqueda ya ignora el apóstrofo**, así
que las cuatro grafías encuentran lo mismo.

**No se tocan seis casos que se le parecen**: Esporles, Inca, Artesa de Lleida,
Atzeneta, Ontinyent y la Lliga de Barcelona. Ahí la diferencia entre años no es
un apóstrofo perdido sino la **lengua** en que se publica el nombre
(«AYUNTAMIENTO DE INCA» / «AJUNTAMENT D'INCA»), y las dos formas son correctas.
Elegir lengua sería una decisión editorial, no una corrección de datos.

Un dato que conviene tener presente antes de pensar en generalizar esto: **854
de los 3.501 CIF tienen más de una grafía** en el dataset, porque el origen
escribe «ASOC» y «ASOCIACIÓN», con acentos y sin ellos, según el año. No se
corrigen, y no es dejadez: son variantes, no defectos. Solo se corrige cuando
la diferencia deja el nombre **mal** (truncado, con una nota dentro, con el
apóstrofo comido), no cuando lo deja distinto.

### La sexta: el municipio que con esa grafía no existe

Salió de un **aviso de una lectora** —«en Badajoz pone DORTE DE PELEAS y es
CORTE DE PELEAS»— y acabó siendo una familia de **19 nombres**.

**Por qué no lo vio la quinta, que es la lección que hay que guardar.** El
método del apóstrofo comparaba las grafías de un mismo CIF **entre años de
nuestros propios datos**. Por construcción eso no puede detectar un nombre que
está mal en **todos** los años, y trece de estos diecinueve no aparecen bien en
ninguna de nuestras fuentes: eran invisibles a esa comprobación por muchas
veces que se repitiera. Para verlos hace falta una autoridad **externa**.

Hay dos, y cada una de las 19 correcciones está confirmada por las dos:

- La **relación de municipios del INE**
  (`data/raw/ine/diccionario_municipios.xlsx`, 8.132 municipios), que hasta
  ahora solo se usaba para comprobar provincias. Da el municipio **y** su
  provincia, que tiene que cuadrar con el prefijo del NIF.
- La **BDNS**, que devuelve el nombre con el que la propia Administración
  registra ese NIF (`concesiones/busqueda?vpd=GE&nifCif=…`). El nombre que se
  escribe en `NOMBRE_CORREGIDO` es **literalmente** el que ella devuelve, así
  que se sigue sin inventar nada.

Son tres clases de fallo:

| Clase | Cuántos | Ejemplo |
|---|---|---|
| Errata de letra del BOE | 4 | `BARBASTO` por Barbastro, `ALMOVODAR` por Almodóvar del Río |
| Nombre truncado | 1 | `P3801000E` figura como «AYUNTAMIENTO DE», sin municipio |
| Apóstrofo comido en todos los años | 13 | `DODENA` por d'Òdena, `DALTAFULLA` por d'Altafulla |

**Dos de esos trece no se arreglan con el apóstrofo, sino con otra grafía.**
`P0702600H` y `P1700700F` son los únicos a los que la **propia fuente** da una
forma buena en otro año: EELL 2026 los publica «AYUNTAMIENTO DE IBIZA
(EIVISSA)» y «AYUNTAMIENTO DE AMER», frente a «AJUNTAMENT DEIVISSA» (2024) y
«AJUNTAMENT DAMER» (2025). Se usa esa, que es el criterio del resto del
diccionario —la forma buena la da la misma autoridad en otro año— y manda por
encima de la BDNS, que aquí devolvería la catalana. De paso quedan más
encontrables: quien buscara «Ibiza» no daba con «d'Eivissa». Y no desentona:
en estos datos lo más frecuente es la palabra institucional en castellano con
el topónimo en su lengua (1.682 «AYUNTAMIENTO» frente a 264 «AJUNTAMENT», 29
«CONCELLO» y 44 «UDALA»; solo 36 nombres son bilingües).

### Los municipios con dos nombres oficiales: no se corrigen, se indexan

Caso distinto de todos los anteriores, y por eso se resuelve al revés. **Aquí la
fuente no se equivoca**: publica una de las dos formas oficiales del municipio,
y las dos son válidas. Lo que fallaba era que **solo se podía llegar a la
entidad por la forma publicada**, y el BOE no usa siempre la misma: unas veces
la castellana («AYUNTAMIENTO DE MOGENTE») y otras la valenciana («AJUNTAMENT DE
SAGUNT»). No es cuestión de acentos —la collation `_ai_ci` de la columna ya los
ignora— sino de palabras distintas.

Medido sobre los 2.067 nombres de entidad local antes de tocar nada: de los
**25** ayuntamientos cuyo municipio tiene dos nombres oficiales, **18 no
aparecían** al teclear la otra forma y **5 devolvían una entidad distinta**, que
es peor porque parece que ha encontrado algo:

| se teclea | devolvía | y es |
|---|---|---|
| `Alacant` | Sant Joan d'Alacant | Ayuntamiento de **Alicante** |
| `Montcada` | Montcada i Reixac (Barcelona) | el **Moncada** valenciano |
| `Xilxes` | una protectora del pueblo | Ayuntamiento de **Chilches** |
| `Montroy` | una protectora del pueblo | Ayuntamiento de **Montroi** |
| `Llucena` | una protectora del pueblo | Ayuntamiento de **Lucena del Cid** |

Los otros dos acertaban de casualidad, porque la otra forma es subcadena de la
guardada (Sueras/Suera, Pinoso/el Pinós).

**La solución no toca el nombre.** Se añade un campo `alias_busqueda` con la
otra forma oficial, que **solo entra en el `WHERE`**: no está en ningún esquema
de salida, así que no aparece ni en la API ni en el CSV. Reescribir el nombre
habría obligado a elegir lengua y habría roto el criterio de que lo que se
publica es literalmente lo que publica el BOE. Así se amplía por dónde se llega
al dato sin tocar el dato.

**Se calcula, no se escribe.** `scripts/data_processing/alias_busqueda.py` cruza
los nombres con la relación de municipios del INE —de sus 8.132 municipios, 130
traen las dos lenguas separadas por barra, «Campezo/Kanpezu»— y lo hace
`cargar_dataset.py` al insertar cada beneficiario, así que **un ayuntamiento que
aparezca por primera vez el año que viene recibe su alias solo**, sin tocar
ninguna lista. La migración para la base ya cargada sale del mismo cruce
(`--migracion`), para que no puedan discrepar.

**El cruce es por provincia del NIF e igualdad del núcleo del nombre, nunca por
subcadena.** Es la tercera vez que esa trampa muerde en este fichero, así que
conviene el detalle: comparar por subcadena da falsos como «Burguillos»→Burgi o
«Peralta de Alcofea»→Azkoien, que son municipios distintos de provincias
distintas, y el NIF municipal —que no lleva el código del INE pero sí los dos
dígitos de provincia— los descarta todos. Y el núcleo se saca **por palabras**:
recortar el artículo como prefijo de texto deja «Lleida» en «leida» y
«Duesaigües» en «uesaigües». La primera versión del fichero hacía justo eso y lo
cazó un test; al arreglarlo aparecieron **tres municipios más** que el recorte
estaba perdiendo (Elche/Elx, Vila Joiosa/Villajoyosa y Lucena del Cid/Llucena).

**Lo que esto no resuelve**, anotado para no descubrirlo dos veces: las palabras
equivalentes entre lenguas que no son topónimos. `asociacion` y `associacio` son
conjuntos disjuntos, igual que `animales`/`animals`/`animais`. Como el filtro es
un AND, una sola palabra en la otra lengua deja la búsqueda en cero. Afecta sobre
todo a las **193 protectoras** con nombre en catalán o valenciano, y ahí no hay
autoridad que valga: el nombre de una asociación es su razón social, no un
topónimo con dos formas oficiales.

Lo que sí se arregló del mismo tirón son las **palabras de enlace catalanas**:
la lista de stopwords era solo castellana, así que `dels`, `els`, `als`, `pels`,
`amb` y `per` se exigían como parte del nombre. `das` y `dos` se dejaron fuera a
propósito, porque en castellano son topónimos (Das, Dos Hermanas, Dos Aguas).

El truncado es el más visible de los diecinueve: es **Buenavista del Norte** y
es el **único que ha cobrado**, 19.153,00 € en EELL 2023.

**Uno de los 19 no es culpa de la fuente**, y conviene que conste. `P4509700C`
es Mazarambroz, y el PDF de EELL 2025 lo escribe **bien** en la tabla de
miembros con NIF y **mal** en el paréntesis que describe la agrupación
(«agrup. Pulgar, Mazambroz» — donde el BOE además escribe «AYUTAMIENTOS»). Al
hacer el volcado de apoyo se copió el del paréntesis. Aparece **solo como
miembro** de la agrupación de Sonseca, sin solicitud propia, y de ahí sale un
arreglo de paso: `NOMBRE_CORREGIDO` se aplica ahora también a
`municipios_agrupacion` (`corregir_miembros_agrupacion`). Antes esos nombres se
copiaban tal cual y el hueco no se notaba porque ningún CIF del diccionario
había sido miembro de una agrupación.

**No se tocan unos treinta nombres** que tampoco casan con el INE y que no son
erratas: el nombre castellanizado o en la otra lengua oficial (Bunyol/Buñol,
Puigverd de Lérida/de Lleida, Massanet/Maçanet, San Acisclo/Sant Iscle),
grafías antiguas legítimas (Estellenchs, Benisanet, Pedret y Marzà) y nombres
**abreviados** (Vejer por Vejer de la Frontera, Olías por Olías del Rey, Añón
por Añón de Moncayo, VVA de los Infantes). Es la misma línea que deja fuera a
Ontinyent y Esporles: completar un topónimo o elegir lengua no es corregir una
errata.

**Dos trampas del cruce, apuntadas porque costaron dos intentos fallidos.**
La primera: quitar el prefijo «Ajuntament de l'» a ciegas se come la L de
**Lleida**, Lladó o Llagostera, y «Ajuntament d'» la D de **Duesaigües**; hay
que probar todas las variantes, no una. La segunda, peor: buscar el municipio
como subcadena del nombre completo **no funciona**, porque la palabra
«AYUNTAMIENTO» contiene «YUNTA», que es un municipio real de Guadalajara, y
entonces todo casa por casualidad —incluido «AYUNTAMIENTO DE DORTE DE PELEAS»,
que es el caso que se estaba buscando—. Hay que quitar primero las palabras
institucionales.

**La segunda es la más traicionera de las cuatro, y conviene entender por qué.**
El carácter de control de un CIF puede escribirse como cifra o como letra: para
`P4614900` el control es 1, que vale tanto `1` como `A` —la posición 1 de
`JABCDEFGHI`—. Las dos escrituras son CIF perfectamente válidos, así que pasan
la comprobación de **forma** y también la del **dígito de control**: las dos
defensas del pipeline dan el caso por bueno. No hay nada dentro del CIF que
delate el problema. Lo delató el apartado 1 de `revisar_duplicados.py`, que
compara NOMBRES —y solo porque los dos se parecían lo bastante («LLÍRIA» y
«LLIRIA»)—.

Cuál de las dos es la buena no lo decide la validación, porque validan las dos:
lo decide la fuente. `concesiones/busqueda?nifCif=P4614900A` devuelve 195
concesiones del Ayuntamiento de Llíria y `nifCif=P46149001` devuelve cero.

Desde entonces lo vigila una invariante sobre el dataset entero, en
`test_coherencia_dataset.py`: **ningún CIF puede aparecer con dos escrituras
distintas de su control**. Es más fuerte que mirar nombres parecidos, porque no
depende de que se parezcan. Al escribirla se comprobó que falla con el dataset
anterior a la corrección y pasa con el de después; hoy no hay ningún otro caso
entre los 3.501 CIF.

Las cinco se veían en la web **por la misma razón**: `cargar_dataset.py` es
aditivo y se queda con el nombre y el tipo del primer registro que ve para cada
CIF. Si el año malo es el primero, los años buenos que vienen después no lo
reescriben. Por eso estas correcciones, además de tocar el pipeline, necesitan
migración sobre los datos ya cargados.

El caso del CIF con una `s` de más merece atención aparte, porque es el que
cambia cifras publicadas: partía la asociación en **dos fichas de beneficiario**
e inflaba en uno los contadores de entidades únicas de la portada. Era el único
valor del dataset —7.538 registros entonces, 8.297 desde que entró EPA 2026—
que ni siquiera tenía **forma** de CIF, así que una
simple comprobación de formato lo caza:

```python
re.match(r"^[A-Z]\d{7}[0-9A-J]$", cif)
```

Conviene recordar la jerarquía de pruebas: que un CIF **tenga forma válida** es
más débil que **pasar el dígito de control**, y las dos son más débiles que
**aparecer en la BDNS a nombre de esa entidad**. Los 3.500 CIF del dataset que
tienen forma de CIF pasan el dígito de control (el 3.501 es el DNI censurado de
la persona física de EPA 2023, que no es un CIF y no debe pasarlo).

### El tipo de beneficiario se deduce de la convocatoria (corregido)

Detectado el 28 de noviembre de 2026 al cuadrar los KPI de la portada contra
la base, y corregido el 30.

`cargar_dataset.py`, en `cargar_beneficiarios()`, asignaba:

```python
tipo = "asociacion" if r["tipo"] == "epa" else "entidad_local"
```

Es decir, **el tipo salía de la primera convocatoria en la que aparecía la
entidad**, y ganaba la primera que se leyera —el orden del fichero, no un
criterio—. Acierta en 3.494 de 3.501 casos, porque a las convocatorias de EPA
se presentan protectoras y a las de EELL, ayuntamientos. Falla en los cruces,
que existen: **diecisiete entidades aparecen en los dos tipos de convocatoria**
(eran doce antes de EPA 2026, que trajo cinco más). De esas diecisiete, la
heurística desnuda clasificaría mal a siete; las siete están en
`TIPO_BENEF_REVISADO`, así que una carga desde cero también acierta.

**La señal buena no es la letra del CIF: es el propio BOE.** La causa de
exclusión nº 1 de cada convocatoria dice literalmente «la entidad solicitante
no es una entidad de protección animal» (EPA) o «no reúne la condición de
beneficiaria» (EELL). Cuando el Ministerio excluye a alguien por eso, está
diciendo que la etiqueta que le pondríamos es la equivocada. La letra del CIF
confirma, pero solo en un sentido: **la P es exclusiva de corporaciones
locales y no admite excepciones; la G no vale**, porque la usan las
asociaciones y también algunas mancomunidades, que sí son entidades locales.

Las seis corregidas:

| CIF | Entidad | Estaba | Es | Prueba |
|---|---|---|---|---|
| P1608400F | Ayuntamiento de Chumillas | protectora | entidad local | excluido de EPA 2025: «no es una entidad de protección animal» |
| P2800900I | Ayuntamiento de Algete | protectora | entidad local | igual |
| G06968168 | Asociación Vecinal Margarida | entidad local | asociación | excluida de EELL 2026: «no reúne la condición de beneficiaria» |
| G09726068 | El Refugio de Lluna | entidad local | asociación | igual |
| G13661483 | Associació Protectora Gatcanyet | entidad local | asociación | desistió antes de ser evaluada; nombre y CIF |
| G70706387 | Asoc. Felina Purísima Concepción | entidad local | asociación | igual |

**Cuatro que parecen errores y no lo son**, y conviene no «arreglarlas»:

- Tres **mancomunidades** con CIF G o V (Debabarrena, El Molar, Tramuntana).
  Son entidades locales; las excluyeron por documentación, no por no poder ser
  beneficiarias.
- La **Asoc. Comarcal Castillos del Medio Tajo**: el nombre dice «asociación»
  y el CIF empieza por G, pero en EELL 2025 quedó `no_beneficiaria`, o sea que
  **fue admitida** y solo se quedó sin crédito. Si no pudiera ser beneficiaria
  la habrían excluido por la causa 1. Se respeta el criterio del Ministerio.

**Y cuatro que no son ni una cosa ni la otra:** dos personas físicas y dos
empresas, las cuatro excluidas por no poder ser beneficiarias. El campo solo
admite dos valores, así que cada una se queda del lado de la convocatoria a la
que se presentó. Son 4 de 3.502 y ninguna cobró; darles categoría propia
obligaría a enseñarlas en la portada —ruido— o a esconderlas, y entonces el
desglose dejaría de sumar el total.

**Qué cambió en la web.** El KPI de la portada pasó de «1.339 protectoras y
2.022 entidades locales» a **«1.341 y 2.020»**. Nada más: las seis salieron
excluidas o desistidas, así que no se movieron el importe (16.785.479,86 €), las
concesiones (2.659), las entidades con ayuda (1.263) ni el total (3.361).
Son las cifras del 30 de noviembre de 2026, antes de cargar EPA 2026; lo que
importa aquí es el **±2**, no los totales, que hoy son otros.

**El arreglo va en dos sitios y tiene que ser así.** `cargar_dataset` es
aditivo: busca al beneficiario por CIF y, si ya existe, lo reutiliza sin
tocarle el tipo. Por eso hay:

- la lista `TIPO_BENEF_REVISADO` en el script, para las bases nuevas;
- `scripts/migraciones/2026-11-30_tipo_beneficiario.sql`, para las que ya
  están cargadas.

`tests/test_tipo_beneficiario.py` comprueba que las dos dicen lo mismo, y
sobre todo que **ninguna entidad nueva que se presente a las dos
convocatorias entre sin que alguien la haya mirado**. Al cargar la próxima
convocatoria es normal que ese test salte: se revisa cada caso con el criterio
de arriba y se apunta en la lista que corresponda.

### Dos trampas de EELL 2025, y cómo se esquivan

Las dos salieron el 30 de noviembre de 2026, cuadrando el dataset contra la
base. La web nunca enseñó mal ninguna cifra; las dos habrían mordido a quien
rehiciera el cruce de otra manera.

**1. El BOE publica dos municipios con el mismo NIF.** En
`eell_2025_beneficiarias.xlsx`, el NIF `P4601200A` aparece dos veces: en el
Ayuntamiento de Alborache, que es el suyo —código INE 46012—, y en el de
Bellreguard, que es el 46048 y tiene `P4604800E`. Si el parser cruzara el
listado completo con el de beneficiarias **por NIF**, uno pisaría al otro y se
perderían 22.500 €.

No pasa porque `parser_eell_BOE_2025.py` cruza **por expediente**, que sí es
único. Conviene no «mejorarlo»: hay un test que fija ese comportamiento y que
además comprueba que el NIF duplicado siga en el anexo, para avisar el día que
el Ministerio lo corrija.

**2. Un `no_beneficiaria` con dinero.** El xlsx base trae, para algunas
entidades que se quedan justo en la línea de corte, el importe que habrían
recibido. El parser lo copiaba sin mirar el estado, y el Ayuntamiento de Ejea
de los Caballeros —79 puntos, que es **exactamente** el umbral de 2025—
quedaba como no beneficiaria y con 63.365,28 €.

En la web no se veía: `cargar_dataset` solo crea concesiones para las
concedidas, así que la base sumaba bien. Pero `dataset_unificado.json` se
publica en el repo, y sumado entero daba 16.848.845,14 € en vez de
16.785.479,86. Corregido en el parser (`importe` solo si `estado ==
"concedida"`) y en el fichero, y vigilado por
`tests/test_coherencia_dataset.py`.

## Organización del proyecto

```text
data/
  raw/        → datos originales (XMLs y PDFs del BOE)
  processed/  → JSONs intermedios por año y fuente
  final/      → dataset unificado listo para cargar
```

Separación por fuentes dentro de cada carpeta:

- `eell/` → entidades locales
- `epas/` → protección animal
- `convBDNS/` → datos de la API BDNS

Esta separación evita mezclar fuentes, facilita el debugging por año y mejora la trazabilidad del pipeline.
