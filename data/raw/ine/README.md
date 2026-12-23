# Relación de municipios del INE

`diccionario_municipios.xlsx` — **«Relación de municipios y códigos por
comunidades autónomas y provincias a 1 de enero de 2026»**, del Instituto
Nacional de Estadística. 8.132 municipios, en la hoja `dic25`, con las columnas
`CODAUTO`, `CPRO`, `CMUN`, `DC` y `NOMBRE`.

## Para qué se usa aquí

- **`scripts/data_processing/alias_busqueda.py`** (y por tanto `cargar_dataset.py`):
  de aquí salen los municipios con **dos nombres oficiales**, para que se
  encuentren tecleando cualquiera de los dos. El cruce es por provincia del NIF
  e igualdad del núcleo del nombre, nunca por subcadena.
- **`scripts/data_processing/unificar_datasets.py`** y
  **`scripts/revisar_duplicados.py`**: para comprobar que el nombre de un
  ayuntamiento cuadra con la provincia que dice su CIF.

## Por qué está versionado

Porque **lo necesita el cargador, que corre en el servidor**. Estuvo en
`.gitignore` con el argumento de que es un fichero de terceros, y el 23-12-2026
eso se cobró un aviso en producción: la carga avisó de que no podía calcular los
alias porque el fichero no estaba allí. El razonamiento está escrito en el
propio `.gitignore`, donde estaba la regla.

## Por qué el INE y no otra fuente

Es la relación **más cuidadosa con la grafía** de las tres que maneja el
proyecto: conserva los apóstrofos (`l'Alcora`), los acentos y las dos formas de
los municipios bilingües. Dos avisos al usarla:

- **Pone el artículo al final**: «Palmas de Gran Canaria, Las». Hay que tenerlo
  en cuenta al comparar con los nombres del BOE, que lo ponen delante.
- **No trae NIF**, así que no se puede cruzar por ahí. El cruce va por nombre y
  provincia.

## Cómo actualizarlo

Se republica cada año, con los datos a 1 de enero. Está en **ine.es**, en la
sección de nomenclátor y padrón («Relación de municipios y códigos por
provincias»). Se descarga el xlsx y se sustituye este fichero, conservando el
nombre. Después, `pytest tests/test_alias_busqueda.py` dice si el cruce sigue
dando los mismos municipios.

## Una cosa que se le ha quitado: los metadatos

El fichero tal y como lo publica el INE lleva en sus propiedades el **nombre de
la persona** que lo editó allí. Este repositorio es público, así que ese nombre
—que no tiene nada que ver con el proyecto— quedaría asociado a él e indexable.
Que ya esté en ine.es no obliga a replicarlo aquí.

Antes de versionarlo se vaciaron `docProps/core.xml` y `docProps/app.xml`
(autor, último editor, título, empresa). **Los datos no se tocaron**: se
reescribió el zip entrada por entrada, y las 8.134 filas dan la misma huella que
el original, comprobado valor a valor.

Para que siga siendo verificable contra la fuente:

| | SHA-256 |
|---|---|
| Original descargado del INE | `07f8e8d64eba73fe9d425196fe82f4e09a9886a287abd650e88ca8d98dd49052` |
| El de este repositorio | `a93ca1cb6360249f154bad4900482d0d19276630ea922c88036f9fc48f2cca88` |

Quien descargue el xlsx del INE y quiera comprobar que es el mismo: los datos
coinciden; lo que cambia son las propiedades del documento.

## Condiciones de uso

Datos del **Instituto Nacional de Estadística** (www.ine.es), reutilizados
citando la fuente, conforme a sus condiciones de reutilización de la información
publicada en su sitio web.
