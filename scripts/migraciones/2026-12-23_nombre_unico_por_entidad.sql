-- =============================================================================
-- 2026-12-23 (4) — Un solo nombre por entidad, elegido con una regla
-- =============================================================================
--
-- QUÉ PASABA
--
-- 850 de los 3.501 CIF del dataset aparecen con MÁS DE UNA grafía: la fuente
-- los publica un año con acentos y otro sin ellos, un año abreviados y otro
-- enteros, o añade al nombre con quién se presentaron en agrupación. En la
-- base solo cabe uno, y hasta ahora se guardaba el del PRIMER registro que
-- pasara por el cargador. Eso no es una decisión: es el orden del fichero.
--
-- Y el orden cambia. Al cargar EPA 2026 se movieron seis nombres que llevaban
-- años publicados, sin que nadie lo pidiera y sin que fallara nada.
--
-- QUÉ SE HACE AHORA (ver cargar_dataset.py, `elegir_nombre`)
--
--   1. Se quita la coletilla «(AGRUPACIÓN CON LOS AYUNTAMIENTOS DE …)»: no es
--      el nombre de la entidad, es con quién se presentó. Sigue entera en el
--      `entidad` de dataset_unificado.json, que no se toca, y en
--      `municipios_agrupacion` para las concedidas.
--   2. El espacio duro (U+00A0) pasa a espacio normal. Es invisible y viene de
--      copiar del PDF.
--   3. Gana el nombre del año MÁS ANTIGUO. No el más reciente: así una
--      convocatoria nueva no puede volver a cambiar un nombre ya publicado.
--      Con el más reciente se moverían 733.
--   4. Única excepción: si dos grafías son la MISMA CADENA salvo acentos, gana
--      la acentuada. Es el criterio que ya se usaba con «Potes i Arrels».
--      NO se aplica a abreviaturas: «ASOC FELINA…» y «ASOCIACIÓN FELINA…» no
--      son la misma cadena, y elegir ahí sería decidir por la fuente.
--
-- QUÉ NO HACE
--
-- No corrige ninguna errata —eso es NOMBRE_CORREGIDO, en unificar_datasets.py,
-- verificado uno a uno contra fuentes oficiales—. Aquí solo se elige entre
-- grafías que la fuente ha publicado de verdad. Y los tres empates que la
-- regla no puede deshacer (dos grafías del mismo CIF y el mismo año) se dejan
-- como estaban, anotados en `NOMBRE_ELEGIDO`.
--
-- EFECTO: 120 nombres, ninguna cifra. Mismos registros, mismos importes.
-- ES IDEMPOTENTE: cada UPDATE fija un valor absoluto por CIF.
-- =============================================================================

USE bdns_dgda;


-- ── La coletilla de la agrupación, que no es parte del nombre (1) ───
UPDATE beneficiarios SET nombre = 'CONCELLO DE CELANOVA' WHERE cif = 'P3202500I';

-- ── El espacio duro invisible que viene del PDF (5) ─────────────────
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ AMICS DELS GATS DE SANT GUIM DE LA PLANA' WHERE cif = 'G13936760';
UPDATE beneficiarios SET nombre = 'ASOC NO AL MALTRATO DE ANIMALES Y PLANTAS ALPUJARRA' WHERE cif = 'G19611268';
UPDATE beneficiarios SET nombre = 'ASSOCIACIO DE VOLUNTARISES DE LA PROTECTORA DANIMALS A ROSSELLO EL SEGRIA' WHERE cif = 'G25842337';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES CORAZONES PELUDOS ALMONTE' WHERE cif = 'G75701516';
UPDATE beneficiarios SET nombre = 'ASOCIACION PROTECTORA DE ANIMALES LA PROTE Y EL VAGABUNDO' WHERE cif = 'G87470852';

-- ── Acentos que la fuente perdió un año y respeta en otro (114) ───────
UPDATE beneficiarios SET nombre = 'LILICAT ASOCIACIÓN' WHERE cif = 'G01626779';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN ANIMALISTA DONKEY DREAMLAND' WHERE cif = 'G01665686';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN DE RESCATE ANIMAL OHANA' WHERE cif = 'G01671288';
UPDATE beneficiarios SET nombre = 'AMORES PERROS CÁDIZ' WHERE cif = 'G01779131';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES MININOS MURCIA' WHERE cif = 'G01815992';
UPDATE beneficiarios SET nombre = 'LAS REINAS DEL BIBERÓN' WHERE cif = 'G01821842';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES EL REFUGIO' WHERE cif = 'G02383370';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ PETITS PELUTS' WHERE cif = 'G02677292';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN RESERVA FÉNIX' WHERE cif = 'G02784668';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN GHATO VERDE GUILLENA' WHERE cif = 'G02858298';
UPDATE beneficiarios SET nombre = 'ASOCIACION PARA EL RESCATE Y PROTECCIÓN DE FAUNA EQUINAC' WHERE cif = 'G04422028';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES LA HUELLA BLANCA' WHERE cif = 'G04809042';
UPDATE beneficiarios SET nombre = 'ACCIÓN POR EL RESCATE DE LOS DESFAVORECIDOS' WHERE cif = 'G04888806';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ BENESGAT' WHERE cif = 'G09739194';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN DE VOLUNTARIOS POR EL BIENESTAR ANIMAL DE LÁCHAR Y PEÑUELAS' WHERE cif = 'G09932369';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ ALLÀ ON VIUEN ELS GATS (AOVEG)' WHERE cif = 'G10624377';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES LA MANADA DE MOLLY' WHERE cif = 'G10631083';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES GATICOS ALCAÑIZANOS' WHERE cif = 'G10934115';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ D''ANIMALS D''ALARÓ' WHERE cif = 'G16549479';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN GATICOS Y PERRETES MALLORCA' WHERE cif = 'G16626509';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ GATEJADES' WHERE cif = 'G16813859';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN SOL AYUDA ANIMALES ABANDONADOS' WHERE cif = 'G19186402';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN ZARPAS Y HUELLAS' WHERE cif = 'G21564018';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ AMICS DELS ANIMALS DEL SEGRIÁ' WHERE cif = 'G25378761';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES EN LA RIOJA' WHERE cif = 'G26075200';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN COLABORACIÓN ANIMAL' WHERE cif = 'G26560342';
UPDATE beneficiarios SET nombre = 'PRO ANIMALES VERÍN' WHERE cif = 'G32446734';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA PROYECTO GATO' WHERE cif = 'G36982197';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN SALMANTINA PROTECTORA DE ANIMALES Y PLANTAS' WHERE cif = 'G37061470';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN SALMANTINA PARA LA DEFENSA DE ANIMALES EL HOCICO' WHERE cif = 'G37473196';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES GATUNA Y FELINA' WHERE cif = 'G40257818';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES TERRENITO ASOS' WHERE cif = 'G42504589';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ PER AL REFUGI I CURA DELS ANIMALS' WHERE cif = 'G43649326';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN DE AMIGOS BICHEROS AMIBICHOS' WHERE cif = 'G45844933';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA CASA GATUNA' WHERE cif = 'G45916129';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN ECOLÓGICA FELINA DE TOLEDO' WHERE cif = 'G45916665';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN LOCURA GATUNA' WHERE cif = 'G52571734';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN AKIRA' WHERE cif = 'G54557574';
UPDATE beneficiarios SET nombre = 'FUNDACIÓN SANTUARIO GAIA' WHERE cif = 'G55274989';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ REUS GATS' WHERE cif = 'G55574354';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ HUELLAS CALLEJERAS COSTA DAURADA' WHERE cif = 'G55693469';
UPDATE beneficiarios SET nombre = 'FUNDACIÓ DAINA PER LA DEFENSA DELS ANIMALS I LA NATURA' WHERE cif = 'G65327553';
UPDATE beneficiarios SET nombre = 'RODAMONS DE RUBÍ' WHERE cif = 'G65361941';
UPDATE beneficiarios SET nombre = 'GATS DE GRÀCIA' WHERE cif = 'G65952152';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ GATS I GOSSOS SANT FELIU' WHERE cif = 'G66549908';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ PROGAT ALT BERGUEDÀ' WHERE cif = 'G66638016';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ 7 VIDES ANIMALS ÒDENA' WHERE cif = 'G67232611';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ AMAR COMO ANIMAL' WHERE cif = 'G67606186';
UPDATE beneficiarios SET nombre = 'PROGAT BADÍA DEL VALLÉS' WHERE cif = 'G67610634';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN HUELLAS DE LA SOLIDARIDAD' WHERE cif = 'G67752766';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES EL REFUGIO DE LOS SABIOS' WHERE cif = 'G67785683';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN ADOPCIONES FELINAS DE VALENCIA' WHERE cif = 'G67810770';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN VACALOURA SANTUARIO ANIMAL' WHERE cif = 'G70382825';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES SIEMPRE CONTIGO' WHERE cif = 'G72062110';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PULGOSAS' WHERE cif = 'G72233026';
UPDATE beneficiarios SET nombre = 'ASSOCIACIÓ GATS AMICS AIGUAMÙRCIA' WHERE cif = 'G72432883';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES PINTOR JOSÉ MARÍA PÁRRAGA' WHERE cif = 'G73610867';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN NACIONAL ESPAÑOLA DE REHABILITACIÓN Y PROTECCIÓN ANIMAL - ANERPA' WHERE cif = 'G73832354';
UPDATE beneficiarios SET nombre = 'FUNDACIÓN CENTAURO QUIRÓN' WHERE cif = 'G73919904';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE ANIMALES EL HOCICO' WHERE cif = 'G73955593';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN SANTUARIO ESPÍRITU LIBRE' WHERE cif = 'G73971194';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PLATAFORMA ANIMALISTA DE LORCA' WHERE cif = 'G73975435';
UPDATE beneficiarios SET nombre = 'KATUETXE HERNANIKO ELKARTEA PARA EL CONTROL Y PROTECCIÓN DE LOS GATOS CALLEJEROS' WHERE cif = 'G75229534';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN LA VOZ ANIMAL' WHERE cif = 'G80572852';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN GATA (GATUNO ANIMALISTA TRICANTINA)' WHERE cif = 'G83733469';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA DE PEQUEÑOS ANIMALES LA MADRIGUERA' WHERE cif = 'G85595296';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN POSADA ANIMAL EL VALLE ENCANTADO' WHERE cif = 'G86712833';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN CON G DE GATO' WHERE cif = 'G86776440';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN GATOS LIBRES' WHERE cif = 'G87376802';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN COLONIA PROCATS' WHERE cif = 'G87599890';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN HUELLAS FELICES VILLACONEJOS' WHERE cif = 'G87635397';
UPDATE beneficiarios SET nombre = 'GESTIÓN FELINA AEROPORTUARIA MADRID' WHERE cif = 'G87916169';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN MAJADACATS' WHERE cif = 'G88522859';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN TIERSTATION ESPERANZA' WHERE cif = 'G92219237';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN GRUPO ANIMALISTA BENALMÁDENA' WHERE cif = 'G93559862';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN COLONIAS CANGUESAS' WHERE cif = 'G94108453';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN DE RESCATE ANIMAL CADELIÑOS' WHERE cif = 'G94138914';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA BIGOTES COLONIAS DE GATOS DE LALIN' WHERE cif = 'G94174125';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN PROTECTORA FELINA HOGAR FELIZ' WHERE cif = 'G97002166';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN ESPOLONES ZARAGOZA' WHERE cif = 'G99415796';
UPDATE beneficiarios SET nombre = 'ASOCIACIÓN BIGOTES CALLEJEROS' WHERE cif = 'G99486425';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ALCALÁ DEL JÚCAR' WHERE cif = 'P0200700C';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE VILLALGORDO DEL JÚCAR' WHERE cif = 'P0207800D';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ÁVILA' WHERE cif = 'P0501900E';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE EL BARCO DE ÁVILA' WHERE cif = 'P0502100A';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE MOMBELTRÁN' WHERE cif = 'P0513200F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE LAS NAVAS DEL MARQUÉS' WHERE cif = 'P0516800J';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE COLLBATÓ' WHERE cif = 'P0806800I';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE MOLLET DEL VALLÉS' WHERE cif = 'P0812300B';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE BARBERÁ DEL VALLÉS' WHERE cif = 'P0825200I';
UPDATE beneficiarios SET nombre = 'Ayuntamiento de Viladecans' WHERE cif = 'P0830200B';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE CASAR DE CÁCERES' WHERE cif = 'P1005000C';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE LES COVES DE VINROMÀ' WHERE cif = 'P1205000A';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ALQUERíAS DEL NIÑO PERDIDO' WHERE cif = 'P1214300D';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE FERNÁN CABALLERO' WHERE cif = 'P1304000A';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE DÚRCAL' WHERE cif = 'P1807300G';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE GÓJAR' WHERE cif = 'P1808600I';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE LÁCHAR' WHERE cif = 'P1811700B';
UPDATE beneficiarios SET nombre = 'DIPUTACIÓN DE GUADALAJARA' WHERE cif = 'P1900000I';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE GALÁPAGOS' WHERE cif = 'P1914900D';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ALCALÁ LA REAL' WHERE cif = 'P2300200I';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE BAILÉN' WHERE cif = 'P2301000B';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE SANTO TOMÉ' WHERE cif = 'P2308000E';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ÚBEDA' WHERE cif = 'P2309200J';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE EL VELLÓN' WHERE cif = 'P2816800C';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE MÁLAGA' WHERE cif = 'P2906700F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE LA VELLÉS' WHERE cif = 'P3735000F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE PIÉLAGOS' WHERE cif = 'P3905200F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ALCALÁ DEL RÍO' WHERE cif = 'P4100500J';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE AZNALCÁZAR' WHERE cif = 'P4101200F';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ALMAZÁN' WHERE cif = 'P4203200C';
UPDATE beneficiarios SET nombre = 'AJUNTAMENT DE LA BISBAL DEL PENEDÈS' WHERE cif = 'P4302800J';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE LLÍRIA' WHERE cif = 'P4614900A';
UPDATE beneficiarios SET nombre = 'AYUNTAMIENTO DE ALFAJARÍN' WHERE cif = 'P5001700C';

-- Comprobación: debe devolver 0 filas.
-- SELECT cif, nombre FROM beneficiarios
--  WHERE nombre LIKE '%(AGRUPACI%' OR HEX(nombre) LIKE '%C2A0%';
