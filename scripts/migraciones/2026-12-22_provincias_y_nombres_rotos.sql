-- =============================================================================
-- Migración 2026-12-22 (segunda) — provincias mal deducidas y nombres rotos
-- =============================================================================
-- Corrige once registros repartidos en cuatro problemas distintos que tienen
-- el mismo síntoma desde fuera: una fila en el sitio equivocado, o con un
-- nombre que no es el de nadie.
--
-- NINGUNO MUEVE UN EURO. Las once filas afectadas son `excluida`,
-- `desistida` o `no_beneficiaria` con importe 0, salvo los dos cambios de
-- nombre, que no tocan importes por definición. El total publicado sigue
-- siendo 16.785.479,86 €.
--
-- DE DÓNDE SALE TODO ESTO. Una lectora —Cristina Aybar, profesora de
-- estadística en la Universitat de València— avisó de cuatro cosas raras.
-- Tres de ellas están aquí; la cuarta (Carlet) se corrigió en la migración
-- anterior del mismo día. Buscando más casos del mismo tipo aparecieron los
-- demás.
--
-- ─────────────────────────────────────────────────────────────────────────
-- 1. GÁTOVA ESTÁ EN VALENCIA, NO EN CASTELLÓN
-- ─────────────────────────────────────────────────────────────────────────
-- La provincia se deduce del prefijo del CIF del ayuntamiento, y el de Gátova
-- empieza por 12 (Castellón). El pueblo ERA de Castellón: pasó a Valencia por
-- la Ley Orgánica 15/1995, de 27 de diciembre (BOE núm. 310, de 28-12-1995),
-- cuyo artículo único dice que el municipio «queda agregado a la provincia de
-- Valencia». El NIF nunca se reexpidió. La comunidad ya era correcta por
-- casualidad: las dos provincias son de la Comunidad Valenciana.
--
-- ─────────────────────────────────────────────────────────────────────────
-- 2. LA CUADRILLA DE LA LLANADA ALAVESA SALÍA EN CEUTA
-- ─────────────────────────────────────────────────────────────────────────
-- Las entidades supramunicipales (cuadrillas, mancomunidades, consells
-- comarcals) reciben CIF con un prefijo que NO es el de su provincia. El de
-- esta empieza por 51, que da la casualidad de ser el código de Ceuta.
--
-- Esto es lo que hace el fallo peligroso: los otros prefijos raros (53, 56,
-- 67, 75, 85…) no son códigos de provincia, así que la entidad se queda sin
-- provincia y se ve al momento. El 51 y el 52 sí lo son, de modo que la fila
-- aterriza en Ceuta o Melilla con toda naturalidad y no salta nada.
-- La BDNS registra tres concesiones a P5100003B a nombre de
-- «CUADRILLA DE LA LLANADA ALAVESA / ARABAKO LAUTADAKO KUADRILLA».
--
-- ─────────────────────────────────────────────────────────────────────────
-- 3. CUATRO ENTIDADES DE 2026 SIN PROVINCIA NI COMUNIDAD
-- ─────────────────────────────────────────────────────────────────────────
-- Prefijos que no son códigos de provincia, así que se quedaban en blanco.
-- Identidades confirmadas una por una en `concesiones/busqueda?nifCif=`:
--
--   S6100007A  Ciudad de Ceuta                      -> Ceuta / C.A. de Ceuta
--   P7500003D  Consell Comarcal de l'Urgell         -> Lleida / Cataluña
--   P7500012E  Consell Comarcal del Pla d'Urgell    -> Lleida / Cataluña
--   P8503001C  Mancom. Centro Sur de Fuerteventura  -> Las Palmas / Canarias
--
-- Lo de Ceuta era además una asimetría: la Ciudad de Melilla (S7900010E) sí
-- estaba resuelta desde siempre y la de Ceuta no.
--
-- ─────────────────────────────────────────────────────────────────────────
-- 4. DOS NOMBRES QUE NO SON NOMBRES, Y UN CIF CON UNA LETRA DE MÁS
-- ─────────────────────────────────────────────────────────────────────────
-- · P0314100I salía como «AYUNTAMIENTO DE LOS» —el artículo sin el nombre—.
--   EELL 2023 lo publicó así; 2024, 2025 y 2026 lo traen entero con el mismo
--   CIF. Se veía en la web porque el cargador es ADITIVO y 2023 es el primer
--   año de esta entidad: la ficha se quedó con el nombre cortado aunque los
--   tres años siguientes lo trajeran bien.
--
-- · G54922125 salía con una ANOTACIÓN INTERNA del Ministerio pegada dentro
--   del nombre: «... DE MURO D'ALCOI (TIENE UNA CARPETA DENTRO, VINO 2
--   VECES)». Viene de EPA 2021, su primer año; 2023, 2024 y 2025 publican el
--   nombre limpio letra por letra.
--
-- · G67946921s: la relación definitiva de EPA 2024 publica el CIF con una «s»
--   minúscula de más (página 13: «2024B243 G67946921s SÍ COLONIAS»). Es el
--   único valor de todo el dataset que ni siquiera tiene FORMA de CIF, y
--   partía a la asociación de Daimiel en DOS fichas de beneficiario. Lo
--   zanjan tres cosas: G67946921 pasa el dígito de control y la forma con «s»
--   no puede pasarlo; son dos años (2022, 2023) frente a uno; y la BDNS
--   devuelve la concesión de 2022 a nombre de esa misma asociación para el
--   CIF limpio, y cero para el otro.
--
-- IDEMPOTENTE: todos los UPDATE filtran por el valor viejo, así que relanzarla
-- no toca nada. Los id se buscan por CIF, nunca se escriben a mano.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Gátova: Castellón -> Valencia
-- -----------------------------------------------------------------------------
UPDATE solicitudes s
JOIN beneficiarios b ON b.id_benef = s.id_benef
SET s.provincia = 'Valencia'
WHERE b.cif = 'P1206600G'
  AND s.provincia = 'Castellón';

-- -----------------------------------------------------------------------------
-- 2. Cuadrilla de la Llanada Alavesa: Ceuta -> Álava / País Vasco
-- -----------------------------------------------------------------------------
UPDATE solicitudes s
JOIN beneficiarios b ON b.id_benef = s.id_benef
SET s.provincia = 'Álava',
    s.ccaa      = 'País Vasco'
WHERE b.cif = 'P5100003B'
  AND s.provincia = 'Ceuta';

-- -----------------------------------------------------------------------------
-- 3. Las cuatro que se quedaban sin provincia ni comunidad
-- -----------------------------------------------------------------------------
UPDATE solicitudes s
JOIN beneficiarios b ON b.id_benef = s.id_benef
SET s.provincia = 'Ceuta', s.ccaa = 'Ciudad Autónoma de Ceuta'
WHERE b.cif = 'S6100007A' AND s.provincia IS NULL;

UPDATE solicitudes s
JOIN beneficiarios b ON b.id_benef = s.id_benef
SET s.provincia = 'Lleida', s.ccaa = 'Cataluña'
WHERE b.cif IN ('P7500003D', 'P7500012E') AND s.provincia IS NULL;

UPDATE solicitudes s
JOIN beneficiarios b ON b.id_benef = s.id_benef
SET s.provincia = 'Las Palmas', s.ccaa = 'Canarias'
WHERE b.cif = 'P8503001C' AND s.provincia IS NULL;

-- -----------------------------------------------------------------------------
-- 4a. Los Montesinos recupera su nombre
-- -----------------------------------------------------------------------------
UPDATE beneficiarios
SET nombre = 'AYUNTAMIENTO DE LOS MONTESINOS'
WHERE cif = 'P0314100I'
  AND nombre = 'AYUNTAMIENTO DE LOS';

-- -----------------------------------------------------------------------------
-- 4b. Fuera la anotación interna del Ministerio
-- -----------------------------------------------------------------------------
UPDATE beneficiarios
SET nombre = 'POTES I ARRELS, ASSOCIACIÓ PROTECTORA D''ANIMALS I MEDI AMBIENT DE MURO D''ALCOI'
WHERE cif = 'G54922125'
  AND nombre LIKE '%CARPETA DENTRO%';

-- -----------------------------------------------------------------------------
-- 4c. Daimiel: unir las dos fichas que creó la «s» de más
--
-- Se mueve la solicitud de 2024 al beneficiario bueno y se borra la ficha
-- sobrante. El DELETE comprueba que no le quede ninguna solicitud colgando,
-- para no dejar huérfanos si algo fue distinto de lo previsto.
-- -----------------------------------------------------------------------------
UPDATE solicitudes s
JOIN beneficiarios malo  ON malo.id_benef  = s.id_benef AND malo.cif  = 'G67946921s'
JOIN beneficiarios bueno ON bueno.cif = 'G67946921'
SET s.id_benef = bueno.id_benef;

DELETE b FROM beneficiarios b
LEFT JOIN solicitudes s ON s.id_benef = b.id_benef
WHERE b.cif = 'G67946921s'
  AND s.id_solic IS NULL;

-- =============================================================================
-- COMPROBACIONES (ejecutar a mano después; no modifican nada)
-- =============================================================================
--
-- a) Ya no queda ningún CIF con forma inválida ni ficha partida:
--
--    SELECT id_benef, cif, nombre FROM beneficiarios
--    WHERE cif LIKE 'G67946921%';
--    -- esperado: UNA fila, G67946921
--
--    SELECT c.anio_convocatoria, s.num_expediente, s.estado
--    FROM solicitudes s
--    JOIN beneficiarios b ON b.id_benef = s.id_benef
--    JOIN convocatorias c ON c.id_convoc = s.id_convoc
--    WHERE b.cif = 'G67946921' ORDER BY c.anio_convocatoria;
--    -- esperado: 2022, 2023 y 2024
--
-- b) Nadie se queda en Ceuta que no sea de Ceuta:
--
--    SELECT b.cif, b.nombre, s.provincia FROM solicitudes s
--    JOIN beneficiarios b ON b.id_benef = s.id_benef
--    WHERE s.provincia = 'Ceuta';
--    -- esperado: solo la Ciudad de Ceuta (S6100007A)
--
-- c) No queda ninguna entidad local de 2026 sin provincia:
--
--    SELECT b.cif, b.nombre FROM solicitudes s
--    JOIN beneficiarios b ON b.id_benef = s.id_benef
--    JOIN convocatorias c ON c.id_convoc = s.id_convoc
--    WHERE c.tipo_convoc = 'eell' AND s.provincia IS NULL;
--    -- esperado: ninguna
--
-- d) Ningún nombre arrastra anotaciones de trabajo:
--
--    SELECT cif, nombre FROM beneficiarios
--    WHERE nombre LIKE '%CARPETA%' OR nombre LIKE '%VINO 2 VECES%';
--    -- esperado: ninguna
-- =============================================================================
