-- =============================================================================
-- Migración 2026-12-22 — dos nombres que el origen publica con la codificación rota
-- =============================================================================
-- Corrige el `nombre` de dos beneficiarios en los que el apóstrofo del nombre
-- sale publicado como «¿».
--
-- QUÉ SE VE EN LA WEB AHORA MISMO:
--   G25477191  PROTECTORA D¿ANIMALS LYDIA ARGILÉS
--   G54952270  ASOCIACIÓN ABAIFA (… DE LOS FELINOS EN ALICANTE¿ DE ALICANTE)
--
-- DE DÓNDE SALE EL «¿», QUE NO ES NUESTRO. El XML del BOE de 2024 trae ese
-- carácter tal cual, y la resolución de EPA 2026 lo repite en el primero de
-- los dos. No es un fallo de lectura del parser: es el origen.
--
-- CUÁL ES EL NOMBRE BUENO Y POR QUÉ. En los dos casos lo publica bien otra
-- resolución de la MISMA Dirección General, que es toda la autoridad que hace
-- falta para esto:
--   G25477191  el BOE de 2025 escribe «PROTECTORA D'ANIMALS LYDIA ARGILÉS».
--              Es el apóstrofo catalán del nombre de la entidad.
--   G54952270  la resolución de EPA 2026 escribe «… EN ALICANTE)», sin el «¿»
--              y sin el «DE ALICANTE» repetido que arrastraba la de 2024.
--
-- POR QUÉ NO BASTA CON RECARGAR EL DATASET. `cargar_dataset` es aditivo: busca
-- al beneficiario por CIF y, si ya existe, lo reutiliza sin tocarle el nombre.
-- La corrección de `NOMBRE_CORREGIDO` en `unificar_datasets.py` arregla el
-- dataset y las cargas limpias, pero en una base ya cargada no llega sola.
--
-- QUÉ NO CAMBIA. Solo el nombre. El CIF es correcto en los dos, así que la
-- provincia, la comunidad, los importes y las estadísticas ya salían bien.
--
-- QUEDAN TRES SIN TOCAR, A PROPÓSITO. En el dataset hay otros tres nombres con
-- el mismo defecto —G01943216 «WHITINA¿S CATS» (2024), P4808700A «AYUNTAMIENTO
-- DE ORDUÃ‘A» (2025) y P1600000B «DIPUTACIÃ«N PROVINCIA DE CUENCA» (2025)—,
-- pero esos NO se ven en la web: la ficha toma el nombre del primer año en que
-- aparece la entidad, y en los tres ese año trae el nombre bien.
--
-- ES IDEMPOTENTE: lanzarla dos veces deja lo mismo (son valores absolutos).
-- =============================================================================

UPDATE beneficiarios
   SET nombre = 'PROTECTORA D''ANIMALS LYDIA ARGILÉS'
 WHERE cif = 'G25477191';

UPDATE beneficiarios
   SET nombre = 'ASOCIACIÓN ABAIFA (ASOCIACION BENEFICA PARA LA ADOPCION E INSERCION DE LOS FELINOS EN ALICANTE)'
 WHERE cif = 'G54952270';

-- Comprobación: las dos fichas tienen que quedar sin rastro del «¿».
SELECT cif, nombre
  FROM beneficiarios
 WHERE cif IN ('G25477191', 'G54952270');
