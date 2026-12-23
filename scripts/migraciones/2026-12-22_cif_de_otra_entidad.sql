-- =============================================================================
-- Migración 2026-12-22 — tres solicitudes atribuidas a quien no era
-- =============================================================================
-- Reasigna tres solicitudes cuyo CIF, en la resolución oficial, es el de OTRA
-- entidad. Las tres estaban colgando del beneficiario equivocado.
--
--   EXP2023/008788  AYUNTAMIENTO DE CASAVIEJA    P4608700C -> P0505400B
--   EXP2023/008510  AYUNTAMIENTO DE CASTILFORTE  P1303100J -> P1909200F
--   SUBV2022656     FEDERACIÓN ... LAS PALMAS    G01708437 -> G76317825
--
-- CÓMO SE DESTAPÓ. Una lectora avisó de que el Ayuntamiento de Carlet salía
-- DOS VECES en Valencia en 2023. Salía dos veces porque en agosto de 2026 se
-- corrigió este mismo fallo al revés: se dio por hecho que lo que estaba mal
-- era el NOMBRE y se renombró Casavieja como Carlet (y Castilforte como
-- Carrión de Calatrava), en `2026-08-23_periodo_y_erratas.sql`. Aquello dejó
-- a dos ayuntamientos duplicados y borró de 2023 a otros dos que sí se habían
-- presentado.
--
-- POR QUÉ AHORA SE SABE QUE EL CIF ES LO QUE FALLA:
--
--   · La relación PROVISIONAL de EELL 2023 lista a los cuatro municipios como
--     entidades separadas y en ORDEN ALFABÉTICO, cada uno con su expediente:
--     Casavieja está entre Casatejada y Castellar, donde le toca. Son dos
--     documentos independientes escribiendo el mismo nombre.
--   · Los dos vuelven en años posteriores con su CIF propio: Casavieja en
--     2025 y 2026 con P0505400B, Castilforte en 2024 con P1909200F.
--   · De los 593 registros de esa resolución SOLO se repiten esos dos CIF.
--   · En EPA 2022 pasa lo mismo: L'Aldea lleva G01708437 en 2022, 2023, 2024
--     y 2026, y la Federación de Las Palmas lleva G76317825 en 2023 y 2024.
--     La BDNS lo confirma por el otro lado: las dos concesiones registradas
--     para G01708437 son de L'Aldea.
--
-- QUÉ CAMBIA Y QUÉ NO. Las tres solicitudes son `no_beneficiaria` o
-- `excluida`: **no se mueve un solo euro** ni cambia el número de entidades,
-- porque los tres destinos ya existen por otros años. Carlet pasa de 2
-- solicitudes a 1 y Carrión de 5 a 4; Casavieja gana la de 2023 y Castilforte
-- también. En el mapa, Valencia y Ciudad Real pierden una solicitud de 2023, y
-- Ávila y Guadalajara ganan una.
--
-- LOS IDs SE BUSCAN POR CIF, no se escriben a mano: los id_benef de producción
-- no tienen por qué coincidir con los de desarrollo.
--
-- ES IDEMPOTENTE: la segunda pasada no encuentra nada que mover.
-- =============================================================================

-- 1. Las dos de EELL 2023. La provincia y la comunidad viven en `solicitudes`,
--    no en `beneficiarios`, así que hay que moverlas también: si no, la
--    solicitud se queda en Ávila contada como de Valencia.
UPDATE solicitudes s
  JOIN beneficiarios destino ON destino.cif = 'P0505400B'
   SET s.id_benef   = destino.id_benef,
       s.provincia  = 'Ávila',
       s.ccaa       = 'Castilla y León'
 WHERE s.num_expediente = 'EXP2023/008788';

UPDATE solicitudes s
  JOIN beneficiarios destino ON destino.cif = 'P1909200F'
   SET s.id_benef   = destino.id_benef,
       s.provincia  = 'Guadalajara',
       s.ccaa       = 'Castilla-La Mancha'
 WHERE s.num_expediente = 'EXP2023/008510';

-- 2. La de EPA 2022. En EPA la provincia se deja a NULL a propósito —los
--    dígitos del CIF de una asociación no son una provincia—, así que aquí
--    solo cambia de quién cuelga.
UPDATE solicitudes s
  JOIN beneficiarios destino ON destino.cif = 'G76317825'
   SET s.id_benef = destino.id_benef
 WHERE s.num_expediente = 'SUBV2022656';

-- 3. Comprobación: las tres tienen que colgar ya de su entidad.
SELECT s.num_expediente, b.cif, b.nombre, s.provincia, s.estado
  FROM solicitudes s JOIN beneficiarios b ON b.id_benef = s.id_benef
 WHERE s.num_expediente IN ('EXP2023/008788', 'EXP2023/008510', 'SUBV2022656');

-- 4. Y ninguna entidad puede quedarse con dos solicitudes del mismo año por
--    este motivo. Esta consulta tiene que salir VACÍA para Carlet y Carrión.
SELECT b.cif, b.nombre, c.anio_convocatoria, COUNT(*) AS solicitudes
  FROM solicitudes s
  JOIN beneficiarios b ON b.id_benef = s.id_benef
  JOIN convocatorias c ON c.id_convoc = s.id_convoc
 WHERE b.cif IN ('P4608700C', 'P1303100J')
 GROUP BY b.cif, b.nombre, c.anio_convocatoria
HAVING COUNT(*) > 1;
