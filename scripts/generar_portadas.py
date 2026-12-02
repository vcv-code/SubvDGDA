#!/usr/bin/env python3
"""
Genera las miniaturas de portada de los PDF que aloja la web.

Por qué existe
--------------
La página de Herramientas enlaza ocho documentos propios. En una lista de
texto todos se ven igual, y no lo son: uno es un tríptico de una hoja y otro
un informe de veintinueve páginas. La portada real lo dice de un vistazo y,
de paso, enseña qué te vas a descargar antes de descargarlo.

Se genera, no se recorta a mano: cuando un PDF se actualiza —y el de
licitaciones se actualiza cada pocos meses— la portada tiene que seguirle. Si
no, enseña una versión que ya no es la que se descarga.

Uso
---
    ./venv/bin/python scripts/generar_portadas.py          # solo las que falten
    ./venv/bin/python scripts/generar_portadas.py --todas  # rehacerlas todas

Necesita `pdfplumber` y `Pillow`, que ya están en el entorno de desarrollo.
No corre en el servidor: las imágenes se suben al repo ya hechas.

Al sustituir un PDF, además de esto
-----------------------------------
1. Copiar el `?v=` nuevo que imprime este script a `frontend/herramientas.html`.
   Nginx sirve los `.webp` con `expires 1y`: sin eso, quien ya tenía la portada
   anterior la seguiría viendo hasta un año, sin ningún síntoma.
2. Mirar los metadatos del PDF, que no se ven leyéndolo y sí en «Propiedades»
   del lector. Dos cosas se han colado ya por ahí: el nombre de la asociación
   en el `/Author` de un documento que se sirve a propósito sin su marca, y la
   ruta del disco de quien lo imprimió. Hay tests que las vigilan
   (`tests/test_recursos_documentos.py`), pero es más barato verlo al exportar:
   en Word, *Archivo → Información → Comprobar si hay problemas → Inspeccionar
   documento*; al imprimir a PDF, desde Chrome y sin encabezados ni pie, que
   Edge 158 ya no da la casilla.
"""
import argparse
import hashlib
import sys
from pathlib import Path

import pdfplumber

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "frontend" / "assets" / "docs"
SALIDA = RAIZ / "frontend" / "assets" / "img" / "portadas"

#: Ancho real del fichero. Se muestra a 110 px, así que 240 cubre las pantallas
#: de doble densidad sin que la imagen pese de más.
ANCHO = 240

#: Resolución de render antes de reducir. Más baja deja el texto sucio al
#: encoger; más alta no mejora nada y tarda el triple.
DPI = 110


def version(imagen: Path) -> str:
    """Ocho caracteres del hash del fichero, para el `?v=` del `src`.

    Nginx sirve los `.webp` con `expires 1y` (ver `docker/nginx/default.conf`).
    Sin el `?v=`, quien ya ha visto una portada se queda con la vieja hasta un
    año después de actualizarla, y no hay forma de que se entere. Como el valor
    sale del contenido, cambia solo cuando la imagen cambia de verdad.
    """
    return hashlib.sha256(imagen.read_bytes()).hexdigest()[:8]


def generar(pdf: Path, destino: Path) -> tuple[int, int]:
    with pdfplumber.open(pdf) as doc:
        imagen = doc.pages[0].to_image(resolution=DPI).original.convert("RGB")
    alto = round(imagen.height * ANCHO / imagen.width)
    imagen = imagen.resize((ANCHO, alto), resample=1)  # LANCZOS
    destino.parent.mkdir(parents=True, exist_ok=True)
    imagen.save(destino, "WEBP", quality=82, method=6)
    return ANCHO, alto


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--todas", action="store_true",
                        help="rehacer también las que ya existen")
    args = parser.parse_args()

    pdfs = sorted(DOCS.glob("*.pdf"))
    if not pdfs:
        print(f"No hay PDF en {DOCS}", file=sys.stderr)
        return 1

    for pdf in pdfs:
        destino = SALIDA / f"{pdf.stem}.webp"
        if destino.exists() and not args.todas:
            print(f"  ya estaba  {destino.name}  ?v={version(destino)}")
            continue
        ancho, alto = generar(pdf, destino)
        print(f"  {destino.name}  {ancho}x{alto}  "
              f"{destino.stat().st_size // 1024} KB  ?v={version(destino)}")

    print("\nEn herramientas.html, cada portada va con su `?v=` y con el "
          "width/height\nde arriba. Si no cuadran, `pytest "
          "tests/test_recursos_documentos.py` lo dice\ny da el valor correcto.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
