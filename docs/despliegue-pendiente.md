# Qué hace falta en el próximo despliegue

Última actualización: **30 de noviembre de 2026**.

Este fichero existe porque un despliegue con cambio de datos **no es un
`git pull`**, y lo que falta no da ningún error: la web arranca, las páginas
cargan y una gráfica sale vacía o una cifra sale mal sin que nada avise.

Cuando se despliegue esto, **bórralo o vacíalo**: un fichero de pendientes que
se queda con cosas ya hechas deja de leerse.

---

## Las tres órdenes, en este orden

### Antes de nada: copia de seguridad

Los pasos 1 y 2 **escriben en la base de datos de producción**. Son
reversibles en teoría —una añade una columna, la otra cambia seis filas— pero
no hay que apostar: una copia cuesta un minuto.

```bash
cd /ruta/del/proyecto
make backup          # descarta los volcados incompletos y rota los antiguos
ls -lh backups/      # comprobar que el de hoy está y pesa lo que debe
```

Si `make backup` falla porque la base no está levantada, **parar ahí**: sin
copia no se lanza ninguna migración.

---

```bash
cd /ruta/del/proyecto
git pull

# 1. Esquema: añade la columna `familia` a causas_exclusion
docker exec -i bdns_dgda_db sh -c \
  'exec mariadb -u root -p"$MYSQL_ROOT_PASSWORD" -D "$MYSQL_DATABASE"' \
  < scripts/migraciones/2026-11-27_familias_causas.sql

# 2. Datos: corrige el tipo de seis entidades mal clasificadas
docker exec -i bdns_dgda_db sh -c \
  'exec mariadb -u root -p"$MYSQL_ROOT_PASSWORD" -D "$MYSQL_DATABASE"' \
  < scripts/migraciones/2026-11-30_tipo_beneficiario.sql

# 3. Rellena las familias y recarga lo que falte
set -a; source docker/.env; set +a
venv/bin/python3 -m scripts.data_processing.cargar_dataset

# 4. El backend va horneado en la imagen, no es bind mount
docker compose -f docker/docker-compose.yml up -d --build backend
```

**La 1 tiene que ir antes que la 3.** La migración crea la columna y
`cargar_dataset` la rellena; al revés, el script escribiría en una columna que
no existe. La 2 es independiente de las otras dos.

**Las dos migraciones son idempotentes**: lanzarlas dos veces no hace nada la
segunda. Comprobado.

**La 3 no deshace la 2.** `cargar_dataset` es aditivo: busca al beneficiario
por CIF y, si ya está, lo reutiliza sin tocarle el tipo. Por eso hace falta la
migración, y por eso no se pisan.

---

## Qué pasa si falta cada una

| Si falta | Qué se ve |
|---|---|
| La 1 | La API pide `SELECT ... familia` contra una tabla que no la tiene: **error 1054 y un 500** en la página de estadísticas |
| La 3 después de la 1 | La columna existe pero está vacía: **la gráfica de causas sale en blanco, sin error** |
| La 2 | La portada sigue diciendo «1.339 protectoras y 2.022 entidades locales» en vez de 1.341 y 2.020. **No da ningún síntoma** |
| La 4 | El backend sigue corriendo la imagen vieja: los cambios de `.py` no están, aunque el `git pull` los haya traído |

---

## Después de desplegar, comprobar

```bash
# Las cifras de la portada
curl -s https://subvencionesdgda.org/estadisticas/ \
  | python3 -c "import json,sys; d=json.load(sys.stdin); \
print(d['entidades_unicas_epa'], d['entidades_unicas_eell'], d['importe_global'])"
# Esperado: 1341 2020 16785479.86
```

Y a ojo: que la gráfica de causas de la página de EELL tenga barras, y que
el menú tenga las siete entradas en las páginas nuevas (Transparencia y
Herramientas).

---

## Lo que NO hace falta tocar

- **`modelo-fisico.sql` ya trae la columna `familia`**, así que una instalación
  desde cero no necesita la migración 1.
- **`cargar_dataset` ya aplica la corrección de tipos** (`TIPO_BENEF_REVISADO`),
  así que una base nueva tampoco necesita la 2.
- Las dos migraciones son **solo para bases que ya tienen datos**.

---

## Lo que queda para otro día

- **Hacer público el repositorio.** Ya no hay credenciales dentro: la cuenta de
  administración se crea al instalar. Ver `scripts/crear_admin.sh`.
- **Al actualizar un PDF de `assets/docs/`**: relanzar
  `scripts/generar_portadas.py` y copiar el nuevo `?v=` al `src` de
  `herramientas.html`. Nginx sirve los `.webp` con `expires 1y`, así que sin
  ese sello la portada nueva no le llega a quien ya vio la vieja.
  `pytest tests/test_recursos_documentos.py` da el valor correcto si no cuadra.
- **Al cargar una convocatoria nueva**: `tests/test_tipo_beneficiario.py`
  saltará si alguna entidad se presenta a los dos tipos sin estar revisada. Es
  lo esperado; se mira cada caso una vez y se apunta.
- **Al reimprimir cualquier documento de `documentos/`**: hacerlo desde
  **Chrome**, no desde Edge, y comprobar después que el PDF no lleva la ruta
  del disco en el pie. Ver `documentos/README.md`.
- **Pendiente de antes:** reimprimir
  `nota-compra-publica-pienso-colonias.pdf`, que es anterior a los cambios del
  11-11-2026.

---

## Dos cosas menores, anotadas para cuando toque

Ninguna rompe nada; están aquí para no volver a descubrirlas.

- **Las cajas de error usan `<h3>` y llevan el `display:none` en línea.** Son
  cinco (`index`, `buscador`, `entidad`, `estadisticas-epas`,
  `estadisticas-eell`). El `<h3>` deja un salto de nivel desde el `<h1>` en dos
  de esas páginas —solo cuando la caja se muestra, porque nace oculta— y el
  estilo en línea contradice la norma de no meter CSS en el HTML. Vienen de
  antes de este trabajo.
- **Los PDF de `assets/docs/` ocupan 14 MB**, de los que el de protecciones son
  1,7 MB. No es problema hoy; si algún día lo es, se recomprimen.
