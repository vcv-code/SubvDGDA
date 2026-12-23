#!/usr/bin/env python3
"""Comprueba los enlaces externos de las páginas del sitio.

Por qué existe
--------------
Un enlace roto no falla por nuestro lado: la página carga, el test pasa y
nadie se entera. Quien lo pulsa no concluye que la entidad cambió de web,
concluye que el directorio está abandonado.

Ya ha pasado: la tarjeta de Plataforma GARRA apuntaba a
`lightblue-kangaroo-745053.hostingersite.com`, el dominio provisional que
reparte el alojamiento mientras una web no tiene el suyo. Cuando estrenaron
dominio propio dejaron de renovarlo y el enlace quedó muerto durante meses.

Por qué NO es un test
---------------------
La batería de tests no puede depender de la red: fallaría sin conexión, sería
lenta y un servidor caído un rato dejaría el repo en rojo sin que hubiéramos
tocado nada. Esto se lanza a mano de vez en cuando —al revisar Recursos, o
antes de un despliegue— y se lee con la cabeza puesta.

Lo que el resultado NO significa
--------------------------------
· **403, 400 y 429 casi nunca son un enlace roto.** Muchos sitios rechazan
  cualquier petición que no venga de un navegador de verdad: el CDC y la ICAM
  responden 403, y Facebook contesta 400 a todas sus páginas. Hay que abrirlos
  a mano para saber si existen.
· **«Sin respuesta» tampoco prueba que el sitio esté caído.** Comprobado el
  23-12-2026: desde esta máquina, `losgatostienenley.org`, `sosfelinos.org`,
  `sosvencejos.org` e `institutodeproteccionanimal.com` cortan la conexión sin
  contestar, y los cuatro cargan perfectamente desde un navegador. Si todo un
  grupo de dominios da «sin respuesta» a la vez, sospecha de la salida a
  internet de la máquina antes que de las webs.
· **522** sí es una señal: es Cloudflare diciendo que el servidor de la
  entidad no contesta. Puede ser una caída de un rato o de meses; conviene
  reintentar otro día antes de tocar nada.
· **Un 200 no dice que el contenido siga siendo el que esperamos.** Un dominio
  caducado y recomprado responde 200 y enseña otra cosa.

Por eso solo se da por **caído** lo que responde con un error del propio
servidor. Todo lo demás va a la lista de «mirar a mano»: este script señala
dónde mirar, no decide.

Uso
---
    python scripts/comprobar_enlaces.py
    python scripts/comprobar_enlaces.py --todos    # incluye tipografías y CDN

Solo biblioteca estándar, para que funcione en un servidor pelado.
"""
import argparse
import re
import socket
import ssl
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FRONT = RAIZ / "frontend"

#: Dominios de infraestructura: tipografías, CDN de librerías. Responden 404 a
#: la raíz porque no son páginas, y eso no es un enlace roto. Se omiten salvo
#: que se pida `--todos`.
INFRAESTRUCTURA = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "unpkg.com",
    "cdn.jsdelivr.net",
)

#: Lo que ve el servidor. Deliberadamente genérico: ni el nombre del proyecto
#: ni ningún dato de quien lo ejecuta salen de aquí.
AGENTE = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

ESPERA = 25


def enlaces_del_sitio():
    """Devuelve {url: [páginas donde aparece]}, para saber qué hay que tocar."""
    donde = defaultdict(list)
    for pagina in sorted(FRONT.glob("*.html")):
        html = pagina.read_text(encoding="utf-8")
        # Se miran solo los href: un src roto de imagen sí se nota al mirar la
        # página, mientras que un href roto hay que pulsarlo para descubrirlo.
        for url in re.findall(r'href="(https?://[^"]+)"', html):
            donde[url].append(pagina.name)
    return donde


def comprobar(url):
    """Devuelve (codigo, detalle). `codigo` es None si no se pudo ni conectar."""
    peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(peticion, timeout=ESPERA) as r:
            return r.status, r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.reason
    except urllib.error.URLError as e:
        return None, str(e.reason)
    except (socket.timeout, ssl.SSLError, ConnectionError) as e:
        return None, str(e)
    except Exception as e:                      # noqa: BLE001
        # Un enlace suelto no debe tumbar el repaso de los otros noventa.
        return None, f"{type(e).__name__}: {e}"


def main():
    opciones = argparse.ArgumentParser(description=__doc__)
    opciones.add_argument("--todos", action="store_true",
                          help="comprueba también tipografías y CDN")
    args = opciones.parse_args()

    donde = enlaces_del_sitio()
    urls = sorted(donde)
    if not args.todos:
        urls = [u for u in urls
                if not any(d in u for d in INFRAESTRUCTURA)]

    print(f"Comprobando {len(urls)} enlaces externos…\n")
    bien, revisar, caidos = [], [], []
    for url in urls:
        codigo, detalle = comprobar(url)
        if codigo == 200:
            bien.append(url)
        elif codigo is None:
            # No se pudo ni conectar. NO es un veredicto: desde esta máquina
            # hay dominios vivos que cortan la conexión sin contestar.
            revisar.append((url, f"sin respuesta ({detalle}) — ábrelo en el "
                                 f"navegador antes de concluir nada"))
        elif codigo in (400, 401, 403, 429, 999):
            revisar.append((url, f"HTTP {codigo}: rechaza peticiones automáticas"))
        else:
            # Un error que da el propio servidor: 404, 410, 5xx…
            caidos.append((url, f"HTTP {codigo} {detalle}"))

    if caidos:
        print("CAÍDOS — el servidor responde con un error:")
        for url, motivo in caidos:
            print(f"  · {url}\n      {motivo}\n      en: {', '.join(donde[url])}")
        print()
    if revisar:
        print("MIRAR A MANO — no hay veredicto, solo falta de respuesta útil:")
        for url, motivo in revisar:
            print(f"  · {url}\n      {motivo}\n      en: {', '.join(donde[url])}")
        print()
    print(f"Responden bien: {len(bien)} de {len(urls)}")
    if revisar:
        print(f"Sin veredicto: {len(revisar)} (ver arriba)")
    return 1 if caidos else 0


if __name__ == "__main__":
    sys.exit(main())
