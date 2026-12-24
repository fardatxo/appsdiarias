"""Crea datos/readmes.txt con el texto de los README de los proyectos anteriores del repo.

Se queda solo la prosa: fuera bloques de código, tablas, imágenes, URLs y marcas de
Markdown. Se ejecuta una vez y el resultado se guarda en el repo, para que el corpus no
cambie aunque se añadan proyectos nuevos.

    python herramientas/preparar_corpus.py
"""

import re
from pathlib import Path

PROYECTO = Path(__file__).resolve().parent.parent
REPO = PROYECTO.parent
SALIDA = PROYECTO / "datos" / "readmes.txt"


def limpiar_markdown(md):
    md = re.sub(r"```.*?```", "", md, flags=re.S)          # bloques de código
    lineas = []
    for linea in md.splitlines():
        linea = linea.strip()
        if linea.startswith("|") or linea.startswith(">"):  # tablas y citas
            continue
        linea = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", linea)   # imágenes
        linea = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", linea)  # enlaces: solo el texto
        linea = re.sub(r"https?://\S+", "", linea)
        linea = re.sub(r"`[^`]*`", "", linea)                # código en línea
        linea = re.sub(r"^#+\s*|^[-*]\s+|^\d+\.\s+", "", linea)  # títulos y listas
        linea = re.sub(r"[*_]{1,3}", "", linea)              # negritas y cursivas
        linea = re.sub(r"[^\w\s.,;:¿?¡!()'\"%+=/-]", "", linea)  # emojis y símbolos raros
        linea = re.sub(r"\s+", " ", linea).strip()
        linea = re.sub(r"^[^\w¿¡(]+", "", linea)             # restos al principio (": ...")
        linea = re.sub(r"\(\s*\)|\s+(?=[.,;:])", "", linea)  # paréntesis vacíos
        if len(linea.split()) >= 4:                          # títulos sueltos fuera
            lineas.append(linea)
    return "\n".join(lineas)


def main():
    textos = []
    for readme in sorted(REPO.glob("*/README.md")):
        if readme.parent == PROYECTO:
            continue
        textos.append(limpiar_markdown(readme.read_text(encoding="utf-8")))
    SALIDA.write_text("\n".join(textos) + "\n", encoding="utf-8")
    print(f"{SALIDA.relative_to(PROYECTO)}: {len(textos)} README, "
          f"{SALIDA.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
