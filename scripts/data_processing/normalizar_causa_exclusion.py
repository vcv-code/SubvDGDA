"""
normalizar_causa_exclusion.py
=============================
Normaliza el campo `causa_exclusion` de data/final/dataset_unificado.json a un
formato canónico: uno o varios CÓDIGOS separados por ';' (p. ej. "2;6.a").

Motivo: cada anexo del BOE usa un separador distinto (';', ', ', '. ') y algunos
códigos llevan punto propio ('6.a', '3.1'). Además, EPA 2021 no usa códigos sino
el texto literal del motivo. Este paso deja todo homogéneo usando como fuente de
verdad el catálogo data/final/causas_exclusion.json:

  - EPA 2021 (texto literal)  → se mapea el texto a su código (1..6).
  - EELL 2026 (prosa)         → se identifica por la frase que el catálogo
                                guarda en `texto_resolucion` y se sustituye por
                                el código. Su resolución no publica lista
                                numerada: escribe la causa entera en la fila de
                                cada entidad, con variantes tipográficas.
  - Resto (códigos)           → se tokeniza y se valida contra el catálogo.

Uso:
    python scripts/data_processing/normalizar_causa_exclusion.py [--dry-run]
"""
import json
import re
import sys

_DATASET = "data/final/dataset_unificado.json"
_CATALOGO = "data/final/causas_exclusion.json"


def _tokenizar(raw, codigos):
    """Tokeniza una cadena de códigos guiándose por el catálogo. '.' es a la vez
    separador ('2. 6.a', '16.18.19.') y parte de códigos ('3.1', '6.a'), así que
    se resuelve con match voraz del código válido más largo en cada posición.
    Los fragmentos que no casan con ningún código se devuelven tal cual (se
    reportarán como no resueltos)."""
    # Homogeneizar separadores: fuera espacios, ';'/',' pasan a '.'
    s = re.sub(r"\s+", "", raw)
    s = re.sub(r"[;,]", ".", s).strip(".")
    codes_desc = sorted(codigos, key=len, reverse=True)

    tokens, i = [], 0
    while i < len(s):
        elegido = None
        for c in codes_desc:
            if s[i:i + len(c)] == c and (i + len(c) == len(s) or s[i + len(c)] == "."):
                elegido = c
                break
        if elegido is None:
            nxt = s.find(".", i)
            elegido = s[i:] if nxt < 0 else s[i:nxt]
            i = len(s) if nxt < 0 else nxt + 1
        else:
            i += len(elegido)
            if i < len(s) and s[i] == ".":
                i += 1
        if elegido:
            tokens.append(elegido)
    return tokens


def normalizar(raw, codigos, texto_a_codigo, frases=None):
    """Devuelve (causa_normalizada, tokens_no_resueltos)."""
    raw = str(raw).strip()
    if not raw:
        return None, []

    # Caso texto literal (EPA 2021): match exacto contra los motivos del catálogo.
    clave = raw.rstrip(".").strip().lower()
    if clave in texto_a_codigo:
        return texto_a_codigo[clave], []

    # Caso prosa (EELL 2026): la resolución no publica lista numerada de causas,
    # escribe el motivo entero en la fila de cada entidad. Son frases largas
    # —unos 200 caracteres, y la columna de la BD admite 100— y además el
    # documento las escribe con variantes: «4.1ª» por «4.1º», «quinta.5,a)»,
    # una coma de más, un espacio de más. Tokenizarlas no tiene sentido: no son
    # códigos. Lo que las distingue es la frase final («por solicitar una
    # cuantía inferior al mínimo...»), idéntica en todas las variantes de una
    # misma causa, y es lo que el catálogo guarda en `texto_resolucion`.
    #
    # Se busca como subcadena, no por igualdad, justo para que las variantes de
    # la disposición citada no impidan el match. Si una frase llegara a casar
    # con dos códigos, se devuelve sin resolver en vez de elegir uno: un
    # criterio ambiguo aquí se traduce en una exclusión mal etiquetada.
    if frases:
        hallados = sorted({c for c, frase in frases.items() if frase in clave})
        if len(hallados) == 1:
            return hallados[0], []
        if len(hallados) > 1:
            return raw, [f"ambiguo: casa con {', '.join(hallados)}"]

    # Caso códigos: tokenizar (guiado por catálogo), dedup conservando orden.
    ordenados = []
    for t in _tokenizar(raw, codigos):
        if t not in ordenados:
            ordenados.append(t)
    no_resueltos = [t for t in ordenados if t not in codigos]
    return ";".join(ordenados), no_resueltos


def main():
    dry = "--dry-run" in sys.argv
    catalogo = json.load(open(_CATALOGO, encoding="utf-8"))
    registros = json.load(open(_DATASET, encoding="utf-8"))

    # índices por (tipo, anio)
    idx_codigos = {}
    idx_texto = {}
    idx_frases = {}
    for tipo, anios in catalogo.items():
        if tipo.startswith("_"):
            continue
        for anio, mapa in anios.items():
            idx_codigos[(tipo, anio)] = set(mapa.keys())
            idx_texto[(tipo, anio)] = {
                v["motivo"].rstrip(".").strip().lower(): k for k, v in mapa.items()
            }
            # Solo los años cuya resolución escribe la causa en prosa traen
            # `texto_resolucion`. El resto deja este índice vacío y no cambia.
            idx_frases[(tipo, anio)] = {
                k: v["texto_resolucion"].strip().lower()
                for k, v in mapa.items() if v.get("texto_resolucion")
            }

    total = cambiados = 0
    problemas = []
    for r in registros:
        raw = r.get("causa_exclusion")
        if not raw:
            continue
        total += 1
        k = (r["tipo"], str(r["anio"]))
        codigos = idx_codigos.get(k, set())
        texto = idx_texto.get(k, {})
        nueva, no_res = normalizar(raw, codigos, texto, idx_frases.get(k))
        if no_res:
            problemas.append((r["tipo"], r["anio"], r.get("cif"), raw, no_res))
        if nueva != raw:
            cambiados += 1
            if not dry:
                r["causa_exclusion"] = nueva

    print(f"Registros con causa: {total} | normalizados: {cambiados}")
    if problemas:
        print(f"\n⚠ {len(problemas)} registros con tokens SIN resolver:")
        for p in problemas[:20]:
            print(f"   {p[0]} {p[1]} {p[2]}: {p[3]!r} -> no resuelto {p[4]}")
    else:
        print("✅ Todos los códigos resuelven contra el catálogo.")

    if not dry and not problemas:
        json.dump(registros, open(_DATASET, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
        print(f"\nGuardado {_DATASET}")
    elif not dry and problemas:
        print("\nNO se guarda: resuelve los problemas antes.")


if __name__ == "__main__":
    main()
