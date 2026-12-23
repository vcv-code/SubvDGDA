-- =============================================================================
-- 2026-12-22 — Llíria: un ayuntamiento partido en dos por el dígito de control
-- =============================================================================
--
-- QUÉ PASA
--
-- El Ayuntamiento de Llíria aparece con dos CIF que son el mismo:
--
--     P4614900A   EELL 2023   EXP2023/008126          no_beneficiaria
--     P46149001   EELL 2026   REGAGE26e00055032906    concedida, 80.000 €
--
-- El dígito de control de P4614900 es 1, y la norma permite escribirlo como
-- cifra («1») o como letra («A», posición 1 de «JABCDEFGHI»). Las dos formas
-- son válidas, así que ni la comprobación de FORMA ni la del DÍGITO DE CONTROL
-- podían detectarlo: las dos defensas del pipeline lo dan por bueno. Lo detectó
-- el apartado 1 de `scripts/revisar_duplicados.py`, que compara NOMBRES.
--
-- POR QUÉ GANA LA FORMA CON LETRA
--
-- No por validar mejor —validan las dos—, sino porque es la que existe en la
-- fuente oficial:
--
--     concesiones/busqueda?nifCif=P4614900A  →  195 concesiones
--                                                (Ayuntamiento de Llíria)
--     concesiones/busqueda?nifCif=P46149001  →    0 concesiones
--
-- EFECTO
--
-- El ayuntamiento constaba como DOS beneficiarios, así que el recuento de
-- entidades únicas de la portada salía inflado en uno: 3.503 en vez de 3.502,
-- y 2.020 entidades locales en vez de 2.019. No toca importes ni concesiones
-- —solo una de las dos fichas cobró— ni el total de solicitudes. También
-- impedía ver que Llíria se presentó en 2023 y en 2026.
--
-- Esta migración es para bases YA CARGADAS. Para una carga desde cero no hace
-- falta: la corrección vive en CIF_CORREGIDO, en unificar_datasets.py.
--
-- Idempotente: se puede lanzar dos veces sin efecto.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Mover la solicitud de 2026 al beneficiario bueno
--
-- Se cruza por CIF y no por id, porque los id son distintos en cada base.
-- -----------------------------------------------------------------------------
UPDATE solicitudes s
JOIN beneficiarios malo  ON malo.id_benef = s.id_benef AND malo.cif = 'P46149001'
JOIN beneficiarios bueno ON bueno.cif = 'P4614900A'
SET s.id_benef = bueno.id_benef;

-- -----------------------------------------------------------------------------
-- 2. Borrar la ficha sobrante
--
-- El LEFT JOIN exige que no le quede ninguna solicitud colgando. Si el paso 1
-- no hubiera hecho lo previsto, este DELETE no borra nada en vez de dejar
-- solicitudes huérfanas.
--
-- Comprobado antes de escribir esto: la ficha P46149001 no figura en
-- `agrupacion_miembros` ni como `id_represent` en `agrupaciones`, así que no
-- hay más referencias que las solicitudes.
-- -----------------------------------------------------------------------------
DELETE b FROM beneficiarios b
LEFT JOIN solicitudes s ON s.id_benef = b.id_benef
WHERE b.cif = 'P46149001'
  AND s.id_solic IS NULL;

-- =============================================================================
-- COMPROBACIONES (ejecutar a mano después; no modifican nada)
-- =============================================================================
--
-- a) Queda una sola ficha, la de la letra:
--
--    SELECT id_benef, cif, nombre FROM beneficiarios
--    WHERE cif LIKE 'P4614900%';
--    -- esperado: UNA fila, P4614900A
--
-- b) Esa ficha tiene las dos convocatorias:
--
--    SELECT c.anio_convocatoria, s.num_expediente, s.estado
--    FROM solicitudes s
--    JOIN beneficiarios b ON b.id_benef = s.id_benef
--    JOIN convocatorias c ON c.id_convoc = s.id_convoc
--    WHERE b.cif = 'P4614900A' ORDER BY c.anio_convocatoria;
--    -- esperado: 2023 no_beneficiaria y 2026 concedida
--
-- c) La concesión de 80.000 € sigue en pie:
--
--    SELECT co.importe FROM concesiones co
--    JOIN solicitudes s ON s.id_solic = co.id_solic
--    JOIN beneficiarios b ON b.id_benef = s.id_benef
--    WHERE b.cif = 'P4614900A';
--    -- esperado: 80000.00
--
-- d) No queda ningún beneficiario sin solicitud que no sea miembro de
--    agrupación (deben seguir siendo 48, ni uno más):
--
--    SELECT COUNT(*) FROM beneficiarios b
--    LEFT JOIN solicitudes s ON s.id_benef = b.id_benef
--    WHERE s.id_benef IS NULL
--      AND b.id_benef NOT IN (SELECT id_benef FROM agrupacion_miembros);
--    -- esperado: 0
--
-- NOTA SOBRE EL NOMBRE
--
-- La ficha que sobrevive es la de 2023 y su nombre va sin tilde
-- («AYUNTAMIENTO DE LLIRIA»), mientras que la de 2026 lo publicaba con tilde.
-- El INE escribe «Llíria» (código 46147). No se toca aquí: los nombres con
-- tilde son una pasada aparte y manual, como el resto de la base.
-- =============================================================================
