-- =============================================================================
-- 2026-12-23 (2) — Municipios que la fuente escribe mal: 19 nombres
-- =============================================================================
--
-- DE DÓNDE SALE
--
-- De un aviso de una lectora: en Badajoz figuraba «AYUNTAMIENTO DE DORTE DE
-- PELEAS» y el municipio es «Corte de Peleas». Tirando de ese hilo se cruzaron
-- los 2.067 nombres de entidad local contra la relación de municipios del INE
-- (data/raw/ine/diccionario_municipios.xlsx, 8.132 municipios), que hasta
-- entonces solo se usaba para comprobar provincias.
--
-- POR QUÉ NO LO VIO LA MIGRACIÓN DE ESTA MISMA MAÑANA
--
-- Aquella comparaba las grafías de un mismo CIF ENTRE AÑOS de nuestros propios
-- datos. Por construcción no puede detectar un nombre que está mal en TODOS los
-- años, y trece de estos diecinueve no aparecen bien en ninguna de nuestras
-- fuentes. Para verlos hace falta una autoridad externa.
--
-- CON QUÉ AUTORIDAD SE CORRIGE
--
-- Con dos, y cada uno de los 19 está confirmado por las dos:
--   · El INE da el municipio y su provincia, que cuadra con el prefijo del NIF.
--   · La BDNS da el nombre con el que la propia Administración registra ese NIF
--     (concesiones/busqueda?vpd=GE&nifCif=...).
-- El nombre que se escribe abajo es LITERALMENTE el que devuelve la BDNS, así
-- que no se inventa nada. Se mantiene el criterio de no añadir acentos que la
-- fuente no pone: «D'ODENA» y no «d'Òdena», «ALMODOVAR» y no «Almodóvar».
--
-- TRES CLASES DE FALLO, y conviene distinguirlas
--
--   1. Erratas de letra del BOE (4): DORTE por Corte, BARBASTO por Barbastro,
--      ALMOVODAR por Almodóvar, BOLLULOS por Bollullos. El municipio no existe
--      con esa grafía.
--   2. Un nombre TRUNCADO en el BOE de 2023 (1): P3801000E figura como
--      «AYUNTAMIENTO DE», sin municipio, seguido del NIF. Es Buenavista del
--      Norte, y es el ÚNICO de los 19 que ha cobrado: 19.153,00 € en EELL 2023.
--   3. Apóstrofos comidos (13) que la primera tanda no podía ver.
--
-- Y UNO QUE NO ES CULPA DE LA FUENTE (P4509700C, Mazarambroz)
--
-- El PDF de EELL 2025 lo escribe BIEN en la tabla de miembros con NIF, y mal en
-- el paréntesis que describe la agrupación («agrup. Pulgar, Mazambroz», donde
-- el BOE además escribe «AYUTAMIENTOS»). Al hacer el volcado de apoyo se copió
-- el del paréntesis. Es el único de los 19 que se introdujo en nuestro lado.
-- Aparece SOLO como miembro de la agrupación de Sonseca, sin solicitud propia.
--
-- NO INCLUIDOS, y no es olvido: unos treinta nombres que tampoco casan con el
-- INE y que no son erratas, sino el nombre castellanizado o en la otra lengua
-- oficial (Bunyol/Buñol, Puigverd de Lérida/de Lleida, Massanet/Maçanet, San
-- Acisclo/Sant Iscle), grafías antiguas legítimas (Estellenchs, Benisanet,
-- Pedret y Marzà) o nombres abreviados (Vejer, Olías, Malgrat, Añón, VVA de los
-- Infantes). Mismo criterio que dejó fuera a Ontinyent y Esporles.
--
-- POR QUÉ HACE FALTA ESTA MIGRACIÓN
--
-- `cargar_dataset.py` es aditivo: toma el nombre del PRIMER registro que ve de
-- cada CIF y nunca lo reescribe. Regenerar el dataset no basta.
--
-- EFECTO
--
-- Solo nombres. El dataset regenerado tiene los mismos 8.297 registros, las
-- mismas claves y los mismos 18.780.451,44 €; lo único que cambia es `entidad`
-- en 28 filas de 18 CIF, más el nombre del miembro de agrupación número 19.
--
-- IDEMPOTENTE: cada UPDATE filtra por CIF y deja el nombre final.
--
-- Generada desde `NOMBRE_CORREGIDO` de unificar_datasets.py para que las dos
-- no puedan desincronizarse.
-- =============================================================================

-- Antes: cuántos de estos 19 están guardados con el nombre que no es.
SELECT COUNT(*) AS nombres_por_corregir_antes
FROM beneficiarios
WHERE (cif = 'P0604000J' AND nombre <> 'AYUNTAMIENTO DE CORTE DE PELEAS')
   OR (cif = 'P2206100F' AND nombre <> 'AYUNTAMIENTO DE BARBASTRO')
   OR (cif = 'P1400500C' AND nombre <> 'AYUNTAMIENTO DE ALMODOVAR DEL RIO')
   OR (cif = 'P4101600G' AND nombre <> 'AYUNTAMIENTO DE BOLLULLOS DE LA MITACION')
   OR (cif = 'P3801000E' AND nombre <> 'AYUNTAMIENTO DE BUENAVISTA DEL NORTE')
   OR (cif = 'P4509700C' AND nombre <> 'AYUNTAMIENTO DE MAZARAMBROZ')
   OR (cif = 'P0700100A' AND nombre <> 'AJUNTAMENT D''ALARO')
   OR (cif = 'P0702600H' AND nombre <> 'AYUNTAMIENTO DE IBIZA (EIVISSA)')
   OR (cif = 'P0814200B' AND nombre <> 'AJUNTAMENT D''ODENA')
   OR (cif = 'P0815200A' AND nombre <> 'AJUNTAMENT D''ORRIUS')
   OR (cif = 'P1700700F' AND nombre <> 'AYUNTAMIENTO DE AMER')
   OR (cif = 'P2500300E' AND nombre <> 'AJUNTAMENT D''AGRAMUNT')
   OR (cif = 'P2500600H' AND nombre <> 'AJUNTAMENT DE L''ALBAGES')
   OR (cif = 'P2502500H' AND nombre <> 'AJUNTAMENT D''ANGLESOLA')
   OR (cif = 'P2519800C' AND nombre <> 'AJUNTAMENT DEL PALAU D''ANGLESOLA')
   OR (cif = 'P4300700D' AND nombre <> 'AJUNTAMENT DE L''ALEIXAR')
   OR (cif = 'P4301200D' AND nombre <> 'AJUNTAMENT D''ALTAFULLA')
   OR (cif = 'P4301400J' AND nombre <> 'AJUNTAMENT D''AMPOSTA')
   OR (cif = 'P4600400H' AND nombre <> 'AJUNTAMENT D''AGULLENT');

-- Los 19 UPDATE.
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE CORTE DE PELEAS' WHERE cif = 'P0604000J';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE BARBASTRO' WHERE cif = 'P2206100F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ALMODOVAR DEL RIO' WHERE cif = 'P1400500C';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE BOLLULLOS DE LA MITACION' WHERE cif = 'P4101600G';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE BUENAVISTA DEL NORTE' WHERE cif = 'P3801000E';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE MAZARAMBROZ' WHERE cif = 'P4509700C';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ALARO' WHERE cif = 'P0700100A';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE IBIZA (EIVISSA)' WHERE cif = 'P0702600H';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ODENA' WHERE cif = 'P0814200B';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ORRIUS' WHERE cif = 'P0815200A';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE AMER' WHERE cif = 'P1700700F';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''AGRAMUNT' WHERE cif = 'P2500300E';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE L''ALBAGES' WHERE cif = 'P2500600H';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ANGLESOLA' WHERE cif = 'P2502500H';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DEL PALAU D''ANGLESOLA' WHERE cif = 'P2519800C';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE L''ALEIXAR' WHERE cif = 'P4300700D';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''ALTAFULLA' WHERE cif = 'P4301200D';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''AMPOSTA' WHERE cif = 'P4301400J';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT D''AGULLENT' WHERE cif = 'P4600400H';

-- Después: tiene que dar 0.
SELECT COUNT(*) AS nombres_por_corregir_despues
FROM beneficiarios
WHERE (cif = 'P0604000J' AND nombre <> 'AYUNTAMIENTO DE CORTE DE PELEAS')
   OR (cif = 'P2206100F' AND nombre <> 'AYUNTAMIENTO DE BARBASTRO')
   OR (cif = 'P1400500C' AND nombre <> 'AYUNTAMIENTO DE ALMODOVAR DEL RIO')
   OR (cif = 'P4101600G' AND nombre <> 'AYUNTAMIENTO DE BOLLULLOS DE LA MITACION')
   OR (cif = 'P3801000E' AND nombre <> 'AYUNTAMIENTO DE BUENAVISTA DEL NORTE')
   OR (cif = 'P4509700C' AND nombre <> 'AYUNTAMIENTO DE MAZARAMBROZ')
   OR (cif = 'P0700100A' AND nombre <> 'AJUNTAMENT D''ALARO')
   OR (cif = 'P0702600H' AND nombre <> 'AYUNTAMIENTO DE IBIZA (EIVISSA)')
   OR (cif = 'P0814200B' AND nombre <> 'AJUNTAMENT D''ODENA')
   OR (cif = 'P0815200A' AND nombre <> 'AJUNTAMENT D''ORRIUS')
   OR (cif = 'P1700700F' AND nombre <> 'AYUNTAMIENTO DE AMER')
   OR (cif = 'P2500300E' AND nombre <> 'AJUNTAMENT D''AGRAMUNT')
   OR (cif = 'P2500600H' AND nombre <> 'AJUNTAMENT DE L''ALBAGES')
   OR (cif = 'P2502500H' AND nombre <> 'AJUNTAMENT D''ANGLESOLA')
   OR (cif = 'P2519800C' AND nombre <> 'AJUNTAMENT DEL PALAU D''ANGLESOLA')
   OR (cif = 'P4300700D' AND nombre <> 'AJUNTAMENT DE L''ALEIXAR')
   OR (cif = 'P4301200D' AND nombre <> 'AJUNTAMENT D''ALTAFULLA')
   OR (cif = 'P4301400J' AND nombre <> 'AJUNTAMENT D''AMPOSTA')
   OR (cif = 'P4600400H' AND nombre <> 'AJUNTAMENT D''AGULLENT');

-- Control: los 19 nombres tal como quedan.
SELECT cif, nombre FROM beneficiarios
WHERE cif IN ('P0604000J', 'P2206100F', 'P1400500C', 'P4101600G', 'P3801000E', 'P4509700C', 'P0700100A', 'P0702600H', 'P0814200B', 'P0815200A', 'P1700700F', 'P2500300E', 'P2500600H', 'P2502500H', 'P2519800C', 'P4300700D', 'P4301200D', 'P4301400J', 'P4600400H')
ORDER BY nombre;

-- Control: que no se ha movido ningún número.
SELECT (SELECT COUNT(*) FROM solicitudes)            AS solicitudes,
       (SELECT COUNT(*) FROM beneficiarios)          AS beneficiarios,
       (SELECT COUNT(*) FROM concesiones)            AS concesiones,
       (SELECT ROUND(SUM(importe), 2) FROM concesiones) AS importe_total;
