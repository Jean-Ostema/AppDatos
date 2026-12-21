"""Informe «según el requerimiento»: solo lo que pidió el jefe, en Word, PDF y PowerPoint.

Lleva el pedido tal como llegó, la limpieza que se aplicó, cada tarea con su respuesta, su tabla y su gráfico,
y al final lo que no se pudo resolver con los datos (para no esconderlo).
"""
from __future__ import annotations

import datetime as dt
import io
import re

import pandas as pd

from . import documentos as dc
from . import preguntas as pq
from .analisis import fmt


def _plano(t: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", str(t or ""))


def armar(nombre: str, fuente: str, texto: str, res: dict, resumen: dict, notas_limpieza: list[str],
          titulo: str | None = None, marca: dict | None = None, empresa: str = "", autor: str = "") -> dict:
    """Contenido común a los tres formatos."""
    tareas = []
    for x in res["tareas"]:
        if x["tipo"] == "sin_resolver":
            continue
        g = x.get("grafico_datos")
        tipo_v = (x.get("visual") or {}).get("tipo", "")
        elegido = {"🍩 Dona": "🍩 Dona", "📈 Líneas": "📈 Línea", "🏔️ Área": "🏔️ Área", "📊 Columnas": "📊 Columnas"}.get(tipo_v, "")
        tareas.append(dict(n=x["n"], texto=x["texto"], respuesta=_plano(x["respuesta"]), aviso=x.get("aviso"),
                           tabla=pq.tabla_presentable(x["tabla"]).head(25) if x["tipo"] == "pregunta" else None,
                           img=dc.graf_pregunta({**g, "elegido": elegido}) if g else None))
    a, d = resumen["antes"], resumen["despues"]
    limpieza = list(notas_limpieza) or ["Limpieza automática completa (el requerimiento no pidió reglas especiales)"]
    limpieza.append(f"Resultado: {fmt(a['filas'])} → {fmt(d['filas'])} filas · {fmt(a['duplicados'])} duplicados eliminados · "
                    f"{fmt(a['faltantes'])} → {fmt(d['faltantes'])} celdas faltantes")
    return dict(titulo=titulo or f"Informe según el requerimiento · {nombre}", nombre=nombre, fuente=fuente, texto=texto.strip(),
                fecha=dt.datetime.now().strftime("%d-%m-%Y %H:%M"), limpieza=limpieza, tareas=tareas,
                pendientes=[(x["texto"], x.get("aviso") or "") for x in res["tareas"] if x["tipo"] == "sin_resolver"],
                indicadores=[(x["texto"], _plano(x["respuesta"])) for x in res["tareas"] if x["tipo"] == "indicador"],
                marca=dc.marca_normal(marca), empresa=empresa, autor=autor)


def a_word(c: dict) -> bytes:
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2)
    estilo = doc.styles["Normal"]
    estilo.font.name, estilo.font.size = "Calibri", Pt(10.5)
    color = RGBColor(*dc._titulos(c["marca"]["color"]))
    if c["marca"].get("logo"):
        doc.add_picture(io.BytesIO(c["marca"]["logo"]), height=Cm(1.4))

    def titulo(txt, nivel):
        h = doc.add_heading(txt, nivel)
        for r in h.runs:
            r.font.color.rgb = color

    titulo(c["titulo"], 0)
    p = doc.add_paragraph()
    p.add_run(" · ".join(x for x in (c["empresa"], c["autor"], f"Fuente: {c['fuente']}", c["fecha"]) if x)).italic = True
    titulo("Lo que se pidió", 1)
    for linea in c["texto"].split("\n"):
        if linea.strip():
            doc.add_paragraph(linea.strip(), style="Intense Quote" if len(c["texto"]) < 600 else None)
    if c["indicadores"]:
        titulo("Indicadores", 1)
        t = doc.add_table(rows=1, cols=2)
        t.style = "Light Grid Accent 1"
        t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Indicador pedido", "Resultado"
        for k, v in c["indicadores"]:
            fila = t.add_row().cells
            fila[0].text, fila[1].text = k, v
    titulo("Limpieza de los datos", 1)
    for x in c["limpieza"]:
        doc.add_paragraph(x, style="List Bullet")
    titulo("Respuestas", 1)
    for x in c["tareas"]:
        titulo(f"{x['n']}. {x['texto']}", 2)
        doc.add_paragraph(x["respuesta"])
        if x["aviso"]:
            doc.add_paragraph("⚠️ " + x["aviso"]).runs[0].italic = True
        if x["img"]:
            doc.add_picture(io.BytesIO(x["img"]), width=Cm(15))
        tb = x["tabla"]
        if tb is not None and not tb.empty:
            t = doc.add_table(rows=1, cols=tb.shape[1])
            t.style = "Light Grid Accent 1"
            for i, col in enumerate(tb.columns):
                t.rows[0].cells[i].text = str(col)
            for _, r in tb.iterrows():
                celdas = t.add_row().cells
                for i, v in enumerate(r.tolist()):
                    celdas[i].text = fmt(v) if isinstance(v, float) else str(v)
    if c["pendientes"]:
        titulo("Lo que no se pudo resolver con estos datos", 1)
        for k, v in c["pendientes"]:
            doc.add_paragraph(f"{k} — {v}", style="List Bullet")
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def a_pdf(c: dict) -> bytes:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    reg, neg = dc._fuente_unicode()
    color = dc._titulos(c["marca"]["color"])
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 16)
    pdf.add_font("dv", "", str(reg))
    pdf.add_font("dv", "B", str(neg))
    pdf.add_page()
    ancho = pdf.w - 36
    NL = dict(new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def h(txt, tam):
        pdf.ln(2)
        pdf.set_font("dv", "B", tam)
        pdf.set_text_color(*color)
        pdf.multi_cell(ancho, tam * 0.5, txt, **NL)
        pdf.set_text_color(31, 41, 55)
        pdf.ln(1)

    def parrafo(txt, tam=9.5):
        pdf.set_font("dv", "", tam)
        pdf.multi_cell(ancho, 5, txt, **NL)
        pdf.ln(1)

    def tabla(df: pd.DataFrame):
        if df is None or df.empty:
            return
        pdf.set_font("dv", "", 7.5)
        with pdf.table(width=ancho, line_height=4.2, text_align="LEFT", borders_layout="HORIZONTAL_LINES") as t:
            fila = t.row()
            for col in df.columns:
                fila.cell(str(col))
            for _, r in df.iterrows():
                fila = t.row()
                for v in r.tolist():
                    fila.cell(fmt(v) if isinstance(v, float) else str(v))
        pdf.ln(3)

    def imagen(png):
        from PIL import Image
        im = Image.open(io.BytesIO(png))
        alto = ancho * im.height / im.width
        if pdf.get_y() + alto > pdf.h - 18:
            pdf.add_page()
        pdf.image(io.BytesIO(png), x=18, w=ancho)
        pdf.ln(2)

    if c["marca"].get("logo"):
        pdf.image(io.BytesIO(c["marca"]["logo"]), x=18, h=12)
        pdf.ln(2)
    h(c["titulo"], 17)
    parrafo(" · ".join(x for x in (c["empresa"], c["autor"], f"Fuente: {c['fuente']}", c["fecha"]) if x), 8.5)
    h("Lo que se pidió", 13)
    parrafo(c["texto"], 9)
    if c["indicadores"]:
        h("Indicadores", 13)
        tabla(pd.DataFrame(c["indicadores"], columns=["Indicador pedido", "Resultado"]))
    h("Limpieza de los datos", 13)
    for x in c["limpieza"]:
        parrafo("• " + x)
    h("Respuestas", 13)
    for x in c["tareas"]:
        h(f"{x['n']}. {x['texto']}", 11)
        parrafo(x["respuesta"])
        if x["aviso"]:
            parrafo("⚠ " + x["aviso"], 8.5)
        if x["img"]:
            imagen(x["img"])
        tabla(x["tabla"])
    if c["pendientes"]:
        h("Lo que no se pudo resolver con estos datos", 13)
        for k, v in c["pendientes"]:
            parrafo(f"• {k} — {v}")
    return bytes(pdf.output())


def a_ppt(c: dict) -> bytes:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    color = RGBColor(*dc._titulos(c["marca"]["color"]))
    vacia = prs.slide_layouts[6]

    def diapositiva(titulo):
        sl = prs.slides.add_slide(vacia)
        tf = sl.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12.1), Inches(1)).text_frame
        tf.word_wrap = True
        tf.text = titulo
        tf.paragraphs[0].runs[0].font.size = Pt(26)
        tf.paragraphs[0].runs[0].font.bold = True
        tf.paragraphs[0].runs[0].font.color.rgb = color
        return sl

    def texto(sl, lineas, x, y, w, h, tam=15):
        tf = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
        tf.word_wrap = True
        for i, linea in enumerate(lineas):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = linea
            p.font.size = Pt(tam)

    sl = diapositiva(c["titulo"])
    texto(sl, [f"Fuente: {c['fuente']} · {c['fecha']}"] + [x for x in (c["empresa"], c["autor"]) if x], 0.6, 1.4, 12, 1, 14)
    texto(sl, ["Lo que se pidió:"] + [x for x in c["texto"].split("\n") if x.strip()][:14], 0.6, 2.4, 12, 4.8, 13)
    if c["indicadores"]:
        sl = diapositiva("Indicadores")
        texto(sl, [f"{k}: {v}" for k, v in c["indicadores"]], 0.6, 1.5, 12, 5.5, 18)
    sl = diapositiva("Limpieza de los datos")
    texto(sl, ["• " + x for x in c["limpieza"]], 0.6, 1.5, 12, 5.5, 16)
    for x in c["tareas"]:
        if x["tabla"] is None and not x["img"]:
            continue                    # los indicadores ya están en su diapositiva
        sl = diapositiva(f"{x['n']}. {x['texto']}"[:110])
        texto(sl, [x["respuesta"]] + ([x["aviso"]] if x["aviso"] else []), 0.6, 1.5, 4.6, 5.5, 14)
        if x["img"]:
            sl.shapes.add_picture(io.BytesIO(x["img"]), Inches(5.4), Inches(1.5), width=Inches(7.4))
    if c["pendientes"]:
        sl = diapositiva("Lo que no se pudo resolver con estos datos")
        texto(sl, [f"• {k} — {v}" for k, v in c["pendientes"]], 0.6, 1.5, 12, 5.5, 14)
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()
