-- =============================================================================
-- 2026-12-23 — El apóstrofo comido: 22 nombres catalanes y valencianos
-- =============================================================================
--
-- QUÉ PASA
--
-- El origen publica una veintena de nombres con el apóstrofo fuera y las letras
-- pegadas: «AJUNTAMENT DANGLÉS» por d'Anglès, «AYUNTAMIENTO DE LA VALL DUIXO»
-- por la Vall d'Uixó, «AYUNTAMIENTO DE MORA DEBRE» por Móra d'Ebre. No es un
-- fallo de lectura: está así en los PDF, comprobado abriéndolos.
--
-- POR QUÉ SE PUEDE CORREGIR SIN INVENTAR NADA
--
-- Porque la MISMA autoridad lo publica bien en otro año:
--   · En EELL, 2023/2024/2025 lo pegan y la resolución de 2026 ya lo separa.
--   · En EPA el año malo es 2022 —el mismo que ya constaba por publicar «sin
--     acentos ni apóstrofos»— y 2023 a 2026 lo escriben bien: tres o cuatro
--     años frente a uno.
--
-- Se copia la grafía de la fuente TAL CUAL. Por eso queda «D'ARTA» y no
-- «d'Artà», «MORA D'EBRE» y no «Móra d'Ebre»: poner los acentos sería corregir
-- por nuestra cuenta algo que la fuente no acentúa.
--
-- POR QUÉ HACE FALTA ESTA MIGRACIÓN
--
-- `cargar_dataset.py` es aditivo: toma el nombre del PRIMER registro que ve de
-- cada CIF y nunca lo reescribe. De los 37 casos con las dos grafías, 22 se
-- estaban sirviendo con la forma rota y 9 con la buena, según qué año entró
-- antes. Es azar, no criterio. Regenerar el dataset no basta.
--
-- EFECTO
--
-- Solo nombres. Ni un importe, ni un estado, ni un recuento se mueven: el
-- dataset regenerado tiene los mismos 8.297 registros, las mismas claves y el
-- único campo que cambia es `entidad`, en 34 filas de estos 22 CIF.
--
-- IDEMPOTENTE: cada UPDATE filtra por el CIF y deja el nombre final, así que
-- relanzarla no cambia nada.
--
-- NO INCLUIDOS, y no es olvido: Esporles, Inca, Artesa de Lleida, Atzeneta,
-- Ontinyent y la Lliga de Barcelona. Ahí la diferencia entre años no es un
-- apóstrofo perdido sino la lengua en que se publica el nombre, y elegir lengua
-- no es corregir una errata.
-- =============================================================================

-- Antes: cuántos de los 22 llevan todavía la forma rota (esperado: 22)
SELECT COUNT(*) AS con_forma_rota
FROM beneficiarios
WHERE cif IN ('P0700400E', 'P0700600J', 'P0810600G', 'P1212600I', 'P1700800D', 'P1706800H', 'P1708900D', 'P1724800F', 'P2500200G', 'P2504100E', 'P2506900F', 'P4309400B', 'P4318600F', 'P4611800F', 'P4615300C', 'P4618500E', 'P6700010I', 'G02639227', 'G05447842', 'G55647994', 'G55772057', 'G63685853')
  AND nombre NOT LIKE '%''%';

-- Las correcciones, una por CIF
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ALGAIDA' WHERE cif = 'P0700400E';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ARTA' WHERE cif = 'P0700600J';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE LLIÇA D''AMUNT' WHERE cif = 'P0810600G';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE LA VALL D''UIXO' WHERE cif = 'P1212600I';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ANGLÉS' WHERE cif = 'P1700800D';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE L''ESCALA' WHERE cif = 'P1706800H';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''HOSTALRIC' WHERE cif = 'P1708900D';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE VILOBÍ D''ONYAR' WHERE cif = 'P1724800F';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''AGER' WHERE cif = 'P2500200G';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ARTESA DE SEGRE' WHERE cif = 'P2504100E';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ES BÒRDES' WHERE cif = 'P2506900F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE MORA D''EBRE' WHERE cif = 'P4309400B';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE L''AMPOLLA' WHERE cif = 'P4318600F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE L''ELIANA' WHERE cif = 'P4611800F';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE LLOCNOU D''EN FENOLLET' WHERE cif = 'P4615300C';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE L''OLLERIA' WHERE cif = 'P4618500E';
UPDATE beneficiarios SET nombre = 'CONSELL COMARCAL DEL PLA DE L''ESTANY' WHERE cif = 'P6700010I';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ ANIMALISTA D''ALÒS DE BALAGUER' WHERE cif = 'G02639227';
UPDATE beneficiarios SET nombre = 'CAT''S CLUB BENIDORM' WHERE cif = 'G05447842';
UPDATE beneficiarios SET nombre = 'ASSOCIACIO CONTRA L''ABANDONAMENT I MALTRACTAMENT ANIMAL (ACOLAMA)' WHERE cif = 'G55647994';
UPDATE beneficiarios SET nombre = 'ASSOCIACIO PETJADES DE L''EBRE' WHERE cif = 'G55772057';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ PROTECTORA D''ANIMALS DE GRANOLLERS' WHERE cif = 'G63685853';

-- Después: ninguno debe quedar sin apóstrofo (esperado: 0)
SELECT COUNT(*) AS siguen_rotos
FROM beneficiarios
WHERE cif IN ('P0700400E', 'P0700600J', 'P0810600G', 'P1212600I', 'P1700800D', 'P1706800H', 'P1708900D', 'P1724800F', 'P2500200G', 'P2504100E', 'P2506900F', 'P4309400B', 'P4318600F', 'P4611800F', 'P4615300C', 'P4618500E', 'P6700010I', 'G02639227', 'G05447842', 'G55647994', 'G55772057', 'G63685853')
  AND nombre NOT LIKE '%''%';

-- Y que no se haya colado ningún apóstrofo raro en toda la tabla
-- (esperado: las 7 de antes, que son otro asunto y van aparte)
SELECT COUNT(*) AS apostrofo_no_estandar
FROM beneficiarios
WHERE nombre LIKE '%’%' OR nombre LIKE '%´%';

-- Control de que no se ha tocado nada más
SELECT (SELECT COUNT(*) FROM solicitudes)  AS solicitudes,   -- 8297
       (SELECT COUNT(*) FROM beneficiarios) AS beneficiarios, -- 3550
       (SELECT ROUND(SUM(importe), 2) FROM concesiones) AS importe_total; -- 18780451.44

