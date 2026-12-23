-- =============================================================================
-- 2026-12-23 (3) — Alias de búsqueda: los municipios con dos nombres oficiales
-- =============================================================================
--
-- GENERADO, NO ESCRITO A MANO
--
--   python -m scripts.data_processing.alias_busqueda --migracion
--
-- Sale del mismo cruce que usa el cargador, así que la migración y las cargas
-- futuras no pueden discrepar. Si cambia el cruce o el xlsx del INE, se vuelve
-- a generar; no se edita.
--
-- QUÉ PROBLEMA ARREGLA
--
-- El BOE publica cada ayuntamiento con UNA de sus formas oficiales, y no
-- siempre la misma: unas veces la castellana («AYUNTAMIENTO DE MOGENTE») y
-- otras la valenciana («AJUNTAMENT DE SAGUNT»). Quien buscaba por la otra no
-- lo encontraba, y no es cuestión de acentos —eso ya lo resuelve la collation
-- _ai_ci de la columna— sino de palabras distintas.
--
-- Medido antes de tocar nada, sobre los 2.067 nombres de entidad local: de los
-- 25 ayuntamientos cuyo municipio tiene dos nombres oficiales, 18 no
-- aparecían al teclear la otra forma y 5 devolvían UNA ENTIDAD DISTINTA, que
-- es peor que no devolver nada porque parece que ha encontrado algo:
--
--   «Alacant»  → traía Sant Joan d'Alacant, no el Ayuntamiento de Alicante
--   «Montcada» → traía Montcada i Reixac (Barcelona), no el Moncada valenciano
--   «Xilxes»   → traía una protectora, no el Ayuntamiento de Chilches
--   «Montroy»  → traía una protectora, no el Ayuntamiento de Montroi
--   «Llucena»  → traía una protectora, no el Ayuntamiento de Lucena del Cid
--
-- Los otros dos acertaban de casualidad, porque la otra forma es subcadena de
-- la guardada: Sueras/Suera y Pinoso/el Pinós.
--
-- POR QUÉ UN CAMPO APARTE Y NO CORREGIR EL NOMBRE
--
-- Porque no hay nada que corregir: las dos formas son oficiales y la fuente no
-- se equivoca al elegir una. Reescribir el nombre obligaría a elegir lengua y
-- rompería el criterio de que lo que se publica es literalmente lo que publica
-- el BOE. El alias NO se muestra en ninguna parte —no sale en la API ni en el
-- CSV, solo entra en el WHERE de la búsqueda—, así que amplía por dónde se
-- llega al dato sin tocar el dato.
--
-- DE DÓNDE SALEN LAS FORMAS
--
-- De data/raw/ine/diccionario_municipios.xlsx, que ya estaba en el repo: de
-- sus 8.132 municipios, 130 llevan las dos lenguas separadas por barra
-- («Campezo/Kanpezu»). El cruce es por provincia del NIF y por igualdad del
-- núcleo del nombre, nunca por subcadena: así se descartan los falsos del
-- tipo «Burguillos»→Burgi o «Peralta de Alcofea»→Azkoien, que son municipios
-- distintos de provincias distintas.
--
-- QUÉ PASA CON LOS NOMBRES DEL AÑO QUE VIENE
--
-- Nada que recordar: el alias lo calcula cargar_dataset.py al insertar, así
-- que un ayuntamiento nuevo lo recibe solo. Esta migración existe solo para
-- las bases YA cargadas, que el cargador no reescribe.
--
-- ES IDEMPOTENTE: ADD COLUMN IF NOT EXISTS, y los UPDATE fijan un valor
-- constante por CIF, así que relanzarla no cambia nada.
--
-- CUATRO ayuntamientos ya traen las dos formas en el propio nombre
-- (Erriberagoitia/Ribera Alta, Urduña-Orduña, Campezo/Kanpezu, Labastida) y
-- por eso no reciben alias: ya se encuentran por cualquiera de las dos.
-- =============================================================================

ALTER TABLE beneficiarios
    ADD COLUMN IF NOT EXISTS alias_busqueda VARCHAR(255) NULL
    COMMENT 'Otra forma oficial del municipio (INE). Solo para buscar, no se muestra'
    AFTER nombre;

SELECT COUNT(*) AS sin_alias_antes FROM beneficiarios WHERE alias_busqueda IS NULL;

-- AYUNTAMIENTO DE IRUÑA DE OCA
UPDATE beneficiarios SET alias_busqueda = 'Iruña Oka' WHERE cif = 'P0104300I';
-- AYUNTAMIENTO DE VALDEGOVIA
UPDATE beneficiarios SET alias_busqueda = 'Gaubea' WHERE cif = 'P0106300G';
-- AYUNTAMIENTO DE ALICANTE
UPDATE beneficiarios SET alias_busqueda = 'Alacant' WHERE cif = 'P0301400H';
-- AYUNTAMIENTO DE ELCHE
UPDATE beneficiarios SET alias_busqueda = 'Elx' WHERE cif = 'P0306500J';
-- AYUNTAMIENTO DE HONDÓN DE LAS NIEVES
UPDATE beneficiarios SET alias_busqueda = 'el Fondó de les Neus' WHERE cif = 'P0307700E';
-- AYUNTAMIENTO DE MONOVAR
UPDATE beneficiarios SET alias_busqueda = 'Monòver' WHERE cif = 'P0308900J';
-- AYUNTAMIENTO DE PINOSO
UPDATE beneficiarios SET alias_busqueda = 'el Pinós' WHERE cif = 'P0310500D';
-- AYUNTAMIENTO DE SAN VICENTE DEL RASPEIG
UPDATE beneficiarios SET alias_busqueda = 'Sant Vicent del Raspeig' WHERE cif = 'P0312200I';
-- AYUNTAMIENTO DE VILA JOIOSA
UPDATE beneficiarios SET alias_busqueda = 'Villajoyosa' WHERE cif = 'P0313900C';
-- AYUNTAMIENTO DE BENICASSIM
UPDATE beneficiarios SET alias_busqueda = 'Benicasim' WHERE cif = 'P1202800G';
-- AYUNTAMIENTO DE BURRIANA
UPDATE beneficiarios SET alias_busqueda = 'Borriana' WHERE cif = 'P1203200I';
-- AYUNTAMIENTO DE CHILCHES
UPDATE beneficiarios SET alias_busqueda = 'Xilxes' WHERE cif = 'P1205300E';
-- AYUNTAMIENTO DE LUCENA DEL CID
UPDATE beneficiarios SET alias_busqueda = 'Llucena' WHERE cif = 'P1207200E';
-- AYUNTAMIENTO DE SUERAS
UPDATE beneficiarios SET alias_busqueda = 'Suera' WHERE cif = 'P1210800G';
-- AYUNTAMIENTO DE VILAFRANCA
UPDATE beneficiarios SET alias_busqueda = 'Villafranca del Cid' WHERE cif = 'P1212900C';
-- AYUNTAMIENTO DE ALQUERIAS DEL NIÑO PERDIDO
UPDATE beneficiarios SET alias_busqueda = 'les Alqueries' WHERE cif = 'P1214300D';
-- AYUNTAMIENTO DE GUESALAZ
UPDATE beneficiarios SET alias_busqueda = 'Gesalatz' WHERE cif = 'P3111900A';
-- AYUNTAMIENTO DE PERALTA
UPDATE beneficiarios SET alias_busqueda = 'Azkoien' WHERE cif = 'P3120200E';
-- AYUNTAMIENTO DE ALBORAYA
UPDATE beneficiarios SET alias_busqueda = 'Alboraia' WHERE cif = 'P4601300I';
-- AYUNTAMIENTO DE MOGENTE
UPDATE beneficiarios SET alias_busqueda = 'Moixent' WHERE cif = 'P4617200C';
-- AYUNTAMIENTO DE MONCADA
UPDATE beneficiarios SET alias_busqueda = 'Montcada' WHERE cif = 'P4617300A';
-- AYUNTAMIENTO DE MONTICHELVO
UPDATE beneficiarios SET alias_busqueda = 'Montitxelvo' WHERE cif = 'P4617700B';
-- AYUNTAMIENTO DE MONTROI
UPDATE beneficiarios SET alias_busqueda = 'Montroy' WHERE cif = 'P4617800J';
-- AJUNTAMENT DE SAGUNT
UPDATE beneficiarios SET alias_busqueda = 'Sagunto' WHERE cif = 'P4622200F';
-- AYUNTAMIENTO DE VILLALONGA
UPDATE beneficiarios SET alias_busqueda = 'Vilallonga' WHERE cif = 'P4625700B';

-- Tienen que quedar 25 filas con alias:
SELECT COUNT(*) AS con_alias_despues FROM beneficiarios WHERE alias_busqueda IS NOT NULL;
SELECT cif, nombre, alias_busqueda FROM beneficiarios WHERE alias_busqueda IS NOT NULL ORDER BY nombre;
