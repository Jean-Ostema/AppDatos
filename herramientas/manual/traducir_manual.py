"""Arma el manual de usuario en inglés y portugués (Word y PDF) a partir del manual en español.

    python herramientas/manual/traducir_manual.py CARPETA_CAPTURAS

Los textos están en `textos.txt`: bloques de tres líneas (español, inglés, portugués) separados por una línea en blanco.
«|» separa los trozos con distinto formato (negrita y normal). Si un párrafo del manual en español no está en ese
archivo, el programa se detiene y lo muestra, así ninguna página queda a medio traducir.
Las imágenes salen de CARPETA_CAPTURAS/cap_en y cap_pt (N.png = imageN del Word); las toma `capturas.js`.
Necesita python-docx, Pillow y LibreOffice.
"""
import io
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from PIL import Image

AQUI = Path(__file__).resolve().parent
MANUAL = AQUI.parent.parent / "static" / "manual"
NOMBRE = "Manual_de_usuario_DataCleanboard"
IDIOMAS = {"en": (1, "en-US"), "pt": (2, "pt-BR")}


def leer_textos() -> dict[str, tuple[str, str, str]]:
    out = {}
    for bloque in (AQUI / "textos.txt").read_text(encoding="utf-8").strip("\n").split("\n\n"):
        lineas = bloque.split("\n")
        if len(lineas) != 3 or len({x.count("|") for x in lineas}) != 1:
            raise SystemExit(f"Bloque mal formado en textos.txt:\n{bloque}")
        out[lineas[0].strip()] = tuple(lineas)
    return out


def traducir_parrafo(p: Paragraph, textos: dict, col: int, faltan: list) -> None:
    runs = [r for r in p.runs if r.text]
    clave = "|".join(r.text for r in runs)
    if not clave.strip():
        return
    if clave.strip() not in textos:
        faltan.append(clave)
        return
    for r, nuevo in zip(runs, textos[clave.strip()][col].split("|"), strict=True):
        # el texto se cambia dentro de <w:t>, sin tocar el formato ni los campos (número de página)
        t = r._r.findall(qn("w:t"))
        t[0].text = nuevo
        t[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        for sobra in t[1:]:
            r._r.remove(sobra)


def cambiar_imagenes(doc, carpeta: Path) -> None:
    for dibujo in doc.element.body.iter(qn("wp:inline")):
        blip = next(dibujo.iter(qn("a:blip")))
        parte = doc.part.related_parts[blip.get(qn("r:embed"))]
        numero = Path(str(parte.partname)).stem.removeprefix("image")
        img = Image.open(carpeta / f"{numero}.png").convert("RGB")
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=82)
        parte._blob = buf.getvalue()
        for ext in (dibujo.find(qn("wp:extent")), next(dibujo.iter(qn("a:ext")))):       # mismo alto, sin deformar
            if numero == "16":                                    # el menú: un poco más bajo, para que su pie quepa en la página
                ext.set("cy", str(round(int(ext.get("cy")) * 0.92)))
            ext.set("cx", str(round(int(ext.get("cy")) * img.width / img.height)))


def main(capturas: Path) -> None:
    textos = leer_textos()
    for idioma, (col, codigo) in IDIOMAS.items():
        doc = Document(str(MANUAL / f"{NOMBRE}.docx"))
        faltan: list[str] = []
        partes = [doc.element.body] + [s.footer._element for s in doc.sections]
        for raiz in partes:
            for el in raiz.iter(qn("w:p")):
                traducir_parrafo(Paragraph(el, doc), textos, col, faltan)
        if faltan:
            raise SystemExit("Faltan en textos.txt:\n" + "\n".join(faltan))
        titulos = [p for p in doc.paragraphs if p.style.name == "Heading 1"]
        titulos[-1].paragraph_format.page_break_before = True      # la tabla de problemas, entera en una página
        cambiar_imagenes(doc, capturas / f"cap_{idioma}")
        for lang in doc.styles.element.iter(qn("w:lang")):
            lang.set(qn("w:val"), codigo)
        doc.core_properties.title = textos["Manual de usuario"][col] + " · DataCleanboard"
        doc.core_properties.language = codigo
        destino = MANUAL / f"{NOMBRE}_{idioma}.docx"
        doc.save(str(destino))
        subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(MANUAL), str(destino)], check=True,
                       stdout=subprocess.DEVNULL)
        print(destino.name, "y PDF listos")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
