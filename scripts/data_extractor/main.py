import os
import json
from collections import Counter

# EELL
from scripts.data_extractor.parser_eell_PDF_base import parsear_eell_base
from scripts.data_extractor.parser_eell_BOE_2025 import parsear_eell_2025
from scripts.data_extractor.parser_eell_PDF_2026 import parsear_eell_2026

# EPAs
from scripts.data_extractor.parser_EPAs_BOE_base import parsear_boe_epa_base
from scripts.data_extractor.parser_EPAs_BOE_2025 import parsear_boe_epa_2025
from scripts.data_extractor.parser_EPAs_PDF_2026 import parsear_epa_2026


BASE_DIR = os.path.dirname(__file__)

# Años cuyas resoluciones comparten la estructura de anexos que entiende
# parser_eell_PDF_base. 2026 ya no está: ver parser_eell_PDF_2026.
ANIOS_PARSER_BASE = ("2021", "2022", "2023", "2024")

PDF_DIR = os.path.join(BASE_DIR, "../../data/raw/eell")
OUTPUT_DIR = os.path.join(BASE_DIR, "../../data/processed")

# La resolución definitiva EPA de 2026 todavía no está en el BOE —salió en la
# BDNS el 21 de diciembre de 2026— así que este año se extrae del PDF. Cuando
# el BOE la publique, su URL se añade a `urls_epa` y el PDF se queda como
# segunda lectura con la que comparar: ver parser_EPAs_PDF_2026.
PDF_EPA_2026 = os.path.join(BASE_DIR,
                            "../../data/raw/epas/2026/resolucion-def-EPA2026.pdf")


# =========================
# UTILIDADES
# =========================

def obtener_anio(nombre_archivo):
    if "2021" in nombre_archivo:
        return "2021"
    elif "2022" in nombre_archivo:
        return "2022"
    elif "2023" in nombre_archivo:
        return "2023"
    elif "2024" in nombre_archivo:
        return "2024"
    elif "2025" in nombre_archivo:
        return "2025"
    elif "2026" in nombre_archivo:
        return "2026"
    return "otros"


def mostrar_estadisticas(datos):
    total = len(datos)

    estados = Counter(d["estado"] for d in datos if d.get("estado"))
    con_importe = sum(1 for d in datos if d.get("importe") is not None)
    con_puntuacion = sum(1 for d in datos if d.get("puntuacion") is not None)

    print("\n--- RESUMEN ---")
    print(f"Total registros: {total}")

    print("\nEstados:")
    for estado, count in estados.items():
        print(f"  {estado}: {count}")

    print("\nCalidad:")
    print(f"  Con importe: {con_importe}")
    print(f"  Con puntuación: {con_puntuacion}")

    print("----------------\n")


# =========================
# EELL
# =========================

def procesar_archivo_eell(ruta):
    nombre = os.path.basename(ruta)

    if ruta.lower().endswith(".xml"):
        print(f"Procesando EELL (BOE XML): {nombre}")
        return parsear_eell_2025(ruta)

    elif ruta.lower().endswith(".pdf") and "2025" in nombre:
        print(f"Procesando EELL (2025 PDF): {nombre}")
        return parsear_eell_2025(ruta)

    elif ruta.lower().endswith(".pdf") and "2026" in nombre:
        print(f"Procesando EELL (2026 PDF): {nombre}")
        return parsear_eell_2026(ruta)

    elif ruta.lower().endswith(".pdf") and any(a in nombre for a in ANIOS_PARSER_BASE):
        print(f"Procesando EELL (base {ANIOS_PARSER_BASE[0]}-{ANIOS_PARSER_BASE[-1]}): {nombre}")
        return parsear_eell_base(ruta)

    elif ruta.lower().endswith(".pdf"):
        # Antes caía aquí cualquier PDF y se procesaba con el parser base.
        # En 2026 los anexos cambiaron de contenido sin cambiar de número, así
        # que ese «por defecto» no habría dado error: habría publicado a 949
        # entidades como desistidas cuando se quedaron sin crédito. Mejor
        # negarse y obligar a mirar el PDF nuevo.
        raise ValueError(
            f"{nombre}: no hay parser para este año. NO se usa el parser base "
            f"por defecto: comprueba qué contiene cada anexo antes de elegir, "
            f"que en 2026 cambiaron de significado.")

    else:
        print(f"Formato no soportado: {nombre}")
        return []


# =========================
# MAIN
# =========================

def main():

    # =========================
    # EPAs (SOLO URLs)
    # =========================

    urls_epa = {
        2021: "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2022-602",
        2022: "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2022-22122",
        2023: "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2023-23529",
        2024: "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2024-23749",
        2025: "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2025-27109"
    }

    for anio, url in urls_epa.items():

        print(f"Procesando EPA {anio}...")

        if anio == 2025:
            resultados = parsear_boe_epa_2025(url)
        else:
            resultados = parsear_boe_epa_base(url, anio)

        mostrar_estadisticas(resultados)

        ruta_salida = os.path.join(OUTPUT_DIR, "epas", str(anio), f"epas_{anio}.json")
        os.makedirs(os.path.dirname(ruta_salida), exist_ok=True)

        with open(ruta_salida, "w", encoding="utf-8") as f:
            json.dump(resultados, f, ensure_ascii=False, indent=2)

        print(f"Guardado EPAs: {ruta_salida} ({len(resultados)} filas)")


    # =========================
    # EPA 2026 (PDF, no hay XML del BOE todavía)
    # =========================

    if os.path.exists(PDF_EPA_2026):
        print("Procesando EPA 2026 (PDF de la BDNS)...")

        resultados = parsear_epa_2026(PDF_EPA_2026)

        mostrar_estadisticas(resultados)

        ruta_salida = os.path.join(OUTPUT_DIR, "epas", "2026", "epas_2026.json")
        os.makedirs(os.path.dirname(ruta_salida), exist_ok=True)

        with open(ruta_salida, "w", encoding="utf-8") as f:
            json.dump(resultados, f, ensure_ascii=False, indent=2)

        print(f"Guardado EPAs: {ruta_salida} ({len(resultados)} filas)")
    else:
        print(f"No encontrado, se salta: {PDF_EPA_2026}")


    # =========================
    # EELL (SOLO ARCHIVOS)
    # =========================

    archivos_eell = []

    for root, dirs, files in os.walk(PDF_DIR):
        for file in files:
            if file.lower().endswith((".pdf", ".xml")):
                archivos_eell.append(os.path.join(root, file))

    if not archivos_eell:
        print("No hay archivos en data/raw/eell")
        return

    for archivo in archivos_eell:

        resultados = procesar_archivo_eell(archivo)

        mostrar_estadisticas(resultados)

        nombre_salida = os.path.basename(archivo)
        nombre_salida = nombre_salida.replace(".pdf", ".json").replace(".xml", ".json")

        # El parser EELL 2025 combina XML + xlsx; el unificador espera este nombre.
        if "BOE-A-2025-27204" in nombre_salida:
            nombre_salida = "eell_2025_completo.json"

        anio = obtener_anio(nombre_salida)

        ruta_salida = os.path.join(OUTPUT_DIR, "eell", anio, nombre_salida)
        os.makedirs(os.path.dirname(ruta_salida), exist_ok=True)

        with open(ruta_salida, "w", encoding="utf-8") as f:
            json.dump(resultados, f, ensure_ascii=False, indent=2)

        print(f"Guardado EELL: {ruta_salida} ({len(resultados)} filas)")


if __name__ == "__main__":
    main()