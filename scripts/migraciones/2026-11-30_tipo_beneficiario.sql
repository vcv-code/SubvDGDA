-- =============================================================================
-- Migración 2026-11-30 — tipo de beneficiario mal asignado (ampliada 22-12-2026)
-- =============================================================================
-- Corrige el `tipo_benef` de seis beneficiarios: dos ayuntamientos contados
-- como protectoras y cuatro asociaciones contadas como entidades locales.
--
-- POR QUÉ HACE FALTA. `cargar_dataset` deduce el tipo de la PRIMERA
-- convocatoria en la que aparece la entidad: a las de EPA se presentan
-- protectoras y a las de EELL, ayuntamientos. Acierta en 3.355 de 3.361 casos
-- y falla cuando alguien se presenta a la que no le toca, que pasa: doce
-- entidades aparecen en los dos tipos de convocatoria.
--
-- CÓMO SE DECIDIÓ CADA UNA. Con la resolución del BOE. La causa de exclusión
-- nº 1 dice literalmente «la entidad solicitante no es una entidad de
-- protección animal» (EPA) o «no reúne la condición de beneficiaria» (EELL):
-- cuando el Ministerio excluye a alguien por eso, está diciendo que la
-- etiqueta que le pondríamos es la equivocada. La letra del CIF confirma: la P
-- es exclusiva de corporaciones locales. OJO: la G NO basta por sí sola, la
-- usan también algunas mancomunidades, que sí son entidades locales.
--
-- QUÉ CAMBIA EN LA WEB. El KPI de la portada pasa de «1.339 protectoras y
-- 2.022 entidades locales» a «1.341 y 2.020». Nada más: las seis salieron
-- excluidas o desistidas, así que no tocan importes, ni concesiones, ni las
-- 1.263 entidades que han recibido ayuda, ni el total de 3.361.
--
-- POR QUÉ NO BASTA CON RECARGAR EL DATASET. `cargar_dataset` es aditivo:
-- busca al beneficiario por CIF y, si ya existe, lo reutiliza sin tocarle el
-- tipo. En una base ya cargada el arreglo del script no llega solo.
--
-- ES IDEMPOTENTE: lanzarla dos veces no hace nada la segunda vez.
--
-- Uso (desde la raíz del proyecto):
--   docker exec -i bdns_dgda_db sh -c \
--     'exec mariadb -u root -p"$MYSQL_ROOT_PASSWORD" -D "$MYSQL_DATABASE"' \
--     < scripts/migraciones/2026-11-30_tipo_beneficiario.sql
-- =============================================================================

-- Ayuntamientos que se presentaron a la convocatoria de protectoras.
-- Excluidos de EPA 2025 por «no ser una entidad de protección animal».
--
-- AMPLIADA EL 22-12-2026 con tres más, que salieron al cargar EPA 2026: es la
-- convocatoria a la que se presentaron. Los tres fueron excluidos por la causa
-- 1 de ese año, «la entidad no reúne la condición de beneficiaria», así que lo
-- dice el propio Ministerio.
--
-- Esos tres son HOY un no-op, y se dejan a propósito. Los tres entraron en la
-- base por una convocatoria de EELL anterior, así que ya constan como
-- `entidad_local` y el UPDATE no toca ninguna fila. Están aquí porque esta
-- migración y la tabla del cargador tienen que decir lo mismo: una base
-- reconstruida en otro orden —si EPA 2026 entrara antes que su EELL— sí los
-- clasificaría mal, y entonces esto deja de ser un no-op. Hay un test que
-- compara las dos listas y falla si se separan.
UPDATE beneficiarios SET tipo_benef = 'entidad_local'
 WHERE cif IN ('P1608400F',   -- Ayuntamiento de Chumillas
               'P2800900I',   -- Ayuntamiento de Algete
               'P0806500E',   -- Ajuntament de Castellví de Rosanes
               'P2303800C',   -- Ayuntamiento de La Guardia de Jaén
               'P3736500D')   -- Ayuntamiento de Villares de la Reina
   AND tipo_benef <> 'entidad_local';

-- Asociaciones que se presentaron a la convocatoria de entidades locales.
-- Margarida y El Refugio de Lluna, excluidas por la causa 1 de EELL. Gatcanyet
-- y Purísima Concepción desistieron antes de ser evaluadas, así que no hay
-- resolución que lo diga: se clasifican por el nombre y el CIF.
UPDATE beneficiarios SET tipo_benef = 'asociacion'
 WHERE cif IN ('G06968168',   -- Asociación Vecinal Margarida
               'G09726068',   -- El Refugio de Lluna
               'G13661483',   -- Associació Protectora Gatcanyet
               'G70706387')   -- Asoc. Felina Purísima Concepción
   AND tipo_benef <> 'asociacion';

-- Comprobación: debe devolver 1341 asociaciones y 2020 entidades locales
-- contando solo las que han presentado alguna solicitud.
SELECT b.tipo_benef, COUNT(DISTINCT s.id_benef) AS entidades
  FROM solicitudes s JOIN beneficiarios b ON b.id_benef = s.id_benef
 GROUP BY b.tipo_benef;
