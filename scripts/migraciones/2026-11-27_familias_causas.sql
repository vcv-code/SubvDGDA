-- =============================================================================
-- Migración 2026-11-27 — familias de causas de exclusión
-- =============================================================================
-- Añade la columna `familia` a `causas_exclusion`.
--
-- POR QUÉ HACE FALTA. La gráfica de «causas de exclusión más frecuentes» de la
-- página de EELL solo podía mostrar UNA convocatoria, porque los códigos no son
-- comparables entre años: 2024 numera con letras (A-M), los demás con números, y
-- el «5» de 2023 no es el «5» de 2025. Agrupando los 78 códigos de 2023-2026 por
-- el requisito que falla —el programa municipal de colonias felinas, el
-- cronograma del Anexo II, las declaraciones responsables…— sí se pueden sumar
-- las cuatro, que es lo que contesta a «qué falla siempre».
--
-- `modelo-fisico.sql` está montado en /docker-entrypoint-initdb.d/ y MariaDB
-- solo lo ejecuta con el directorio de datos vacío, así que en un despliegue con
-- datos la columna no aparece sola. El ORM sí la mapea: sin esta migración la
-- API pediría `SELECT ... familia ...` contra una tabla que no la tiene (error
-- 1054) y la página de estadísticas daría un 500.
--
-- ES IDEMPOTENTE: se puede lanzar dos veces. La columna usa IF NOT EXISTS y los
-- valores los rellena después `cargar_dataset`, que desde esta versión actualiza
-- la familia también en las filas que ya existían (antes solo insertaba las que
-- faltaban, así que las de una base ya cargada se habrían quedado a NULL).
--
-- CÓMO LANZARLA (con backup previo, desde /opt/subvdgda):
--   bash scripts/backup_db.sh
--   cd docker
--   docker compose exec -T db sh -c 'mariadb -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE"' \
--       < ../scripts/migraciones/2026-11-27_familias_causas.sql
--   cd .. && python3 scripts/data_processing/cargar_dataset.py
--
-- Las comillas SIMPLES no son un detalle: las variables MYSQL_* están en
-- docker/.env, no en el shell del servidor. Con comillas dobles llegan vacías y
-- mariadb responde «Access denied for user '-p'@'localhost'».
--
-- Sin la segunda orden (cargar_dataset) la columna queda creada pero vacía, y la
-- gráfica de causas se queda sin barras. No da error: sale vacía.
-- =============================================================================

ALTER TABLE causas_exclusion
    ADD COLUMN IF NOT EXISTS familia VARCHAR(80) NULL
        COMMENT 'Requisito que falla, común a las cuatro convocatorias EELL. NULL en EPA'
        AFTER articulo;

ALTER TABLE causas_exclusion
    ADD INDEX IF NOT EXISTS idx_causa_familia (tipo_convoc, familia);
