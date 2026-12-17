"""Informe ejecutivo en Word (.docx) y PDF con portada, gráficos, validaciones y conclusiones.

Los gráficos se dibujan con matplotlib (sin depender del navegador) y se insertan como imágenes.
"""
from __future__ import annotations

import datetime as dt
import io
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from .analisis import fmt, pct  # noqa: E402
from .graficos import SERIES, colores_para  # noqa: E402
from .informe import perfil_fmt, tabla_metricas_fmt  # noqa: E402

AZUL = "#257de0"
AZUL_OSC = "#0f3d91"
GRIS = "#6b7280"


def _limpio(t: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"\1", str(t))


# ─────────────── Gráficos ───────────────
def _png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _estilo(ax, titulo):
    ax.set_title(titulo, loc="left", fontsize=11, fontweight="bold", color="#1f2937")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#d1d5db")
    ax.spines["bottom"].set_color("#d1d5db")
    ax.tick_params(colors="#4b5563", labelsize=8)


def graf_composicion(comp: pd.DataFrame, seg: str) -> bytes:
    cols = colores_para(comp[seg])
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    etiquetas = comp[seg].astype(str).tolist()[::-1]
    valores = comp["Registros"].tolist()[::-1]
    ax.barh(etiquetas, valores, color=[cols.get(e, "#999") for e in etiquetas], height=0.6)
    for i, v in enumerate(valores):
        ax.text(v, i, f" {fmt(int(v))} ({pct(v / sum(valores))})", va="center", fontsize=8, color="#1f2937")
    ax.set_xlim(0, max(valores) * 1.3)
    _estilo(ax, f"Registros por {seg}")
    ax.grid(axis="x", color="#eef0f3")
    return _png(fig)


def graf_eta(tm: pd.DataFrame) -> bytes:
    t = tm.dropna(subset=["η²"]).head(10)
    fig, ax = plt.subplots(figsize=(6.2, 0.32 * len(t) + 0.9))
    ax.barh(t["Métrica"][::-1], t["η²"][::-1], color=AZUL, height=0.6)
    for i, v in enumerate(t["η²"][::-1]):
        ax.text(v, i, f" {fmt(v)}", va="center", fontsize=8)
    ax.set_xlim(0, max(t["η²"].max() * 1.2, 0.1))
    _estilo(ax, "Variables que más diferencian los segmentos (η²)")
    return _png(fig)


def graf_histograma(s: pd.Series, nombre: str) -> bytes:
    s = s.dropna()
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    ax.hist(s, bins=20, color=AZUL, edgecolor="white")
    ax.axvline(s.mean(), color="#1f2937", lw=1.5, label=f"Promedio {fmt(s.mean())}")
    ax.axvline(s.median(), color=SERIES[1], lw=1.5, ls="--", label=f"Mediana {fmt(s.median())}")
    ax.legend(frameon=False, fontsize=8)
    _estilo(ax, f"Distribución de {nombre}")
    return _png(fig)


def graf_serie(serie: pd.DataFrame, titulo: str) -> bytes:
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    ax.plot(serie["periodo"].astype(str), serie["valor"], color=AZUL, lw=2, marker="o", ms=4)
    if len(serie) > 12:
        for i, lab in enumerate(ax.get_xticklabels()):
            lab.set_visible(i % max(1, len(serie) // 12) == 0)
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    ax.grid(axis="y", color="#eef0f3")
    _estilo(ax, titulo)
    return _png(fig)


def graf_comparacion(tabla: pd.DataFrame, dim: str, actual: str, anterior: str) -> bytes:
    t = tabla.head(10)
    y = np.arange(len(t))
    fig, ax = plt.subplots(figsize=(6.2, 0.38 * len(t) + 1))
    ax.barh(y + 0.2, t[anterior], height=0.38, color="#9dc8f7", label=anterior)
    ax.barh(y - 0.2, t[actual], height=0.38, color=AZUL_OSC, label=actual)
    ax.set_yticks(y, t[dim].astype(str))
    ax.invert_yaxis()
    ax.legend(frameon=False, fontsize=8)
    _estilo(ax, f"{anterior} vs. {actual} por {dim}")
    return _png(fig)


def graf_pregunta(g: dict | None) -> bytes | None:
    """Imagen para Word/PDF del gráfico de una pregunta clave (ver preguntas.datos_grafico)."""
    if not g or not g["valores"]:
        return None
    et, va = [str(e)[:28] for e in g["etiquetas"]], list(g["valores"])
    eleccion = g.get("elegido") or ""
    if eleccion in ("📈 Línea", "🏔️ Área") and g["tipo"] != "variacion":
        g = {**g, "tipo": "linea"}
    elif eleccion == "📊 Columnas" and g["tipo"] != "variacion" and len(va) <= 24:
        g = {**g, "tipo": "barras_v"}
    elif eleccion in ("🍩 Dona", "🧩 Mapa de árbol") and all(pd.notna(v) and v > 0 for v in va) and len(va) <= 10:
        fig, ax = plt.subplots(figsize=(6.2, 3.4))
        ax.pie(va, labels=et, autopct="%1.1f%%", startangle=90, counterclock=False,
               colors=[SERIES[i % len(SERIES)] for i in range(len(va))], wedgeprops=dict(width=0.45, edgecolor="white"),
               textprops=dict(fontsize=7.5))
        ax.set_title(g["titulo"], fontsize=10, color="#1f2937", loc="left")
        return _png(fig)
    if g["tipo"] == "linea":
        fig, ax = plt.subplots(figsize=(6.2, 2.8))
        ax.plot(range(len(va)), va, color=AZUL, marker="o", ms=3)
        paso = max(1, len(et) // 10)
        ax.set_xticks(range(0, len(et), paso), et[::paso], rotation=45, ha="right", fontsize=7)
    elif g["tipo"] == "barras_v":
        fig, ax = plt.subplots(figsize=(6.2, 2.8))
        barras = ax.bar(et, va, color=AZUL)
        ax.bar_label(barras, labels=[fmt(v) for v in va], fontsize=6, padding=1, color="#374151", rotation=90 if len(va) > 8 else 0)
        ax.tick_params(axis="x", labelrotation=45 if len(et) > 8 else 0, labelsize=7)
    else:
        et, va = et[:15], va[:15]
        fig, ax = plt.subplots(figsize=(6.2, 0.32 * len(et) + 1))
        colores = [("#1a8f5a" if v >= 0 else "#c53030") for v in va] if g["tipo"] == "variacion" else AZUL
        barras = ax.barh(range(len(va)), [v * 100 for v in va] if g["tipo"] == "variacion" else va, color=colores)
        ax.bar_label(barras, labels=[(f"{v * 100:+.1f}%" if g["tipo"] == "variacion" else fmt(v)) for v in va], fontsize=6.5,
                     padding=2, color="#374151")
        ax.set_yticks(range(len(et)), et, fontsize=7.5)
        ax.invert_yaxis()
        if g["tipo"] == "variacion":
            ax.axvline(0, color="#6b7280", lw=0.8)
            ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{x:.0f}%"))
    horiz = g["tipo"] not in ("linea", "barras_v")
    ax.set_xlabel(g.get("eje_val", "") if horiz else g.get("eje_cat", ""), fontsize=8, color="#4b5563")
    ax.set_ylabel(g.get("eje_cat", "") if horiz else g.get("eje_val", ""), fontsize=8, color="#4b5563")
    _estilo(ax, g["titulo"])
    return _png(fig)


# ─────────────── Contenido común ───────────────
def armar(nombre, t, a, val, ver, comparacion=None, contexto="", empresa="", autor="", titulo=None, df=None,
          aprobacion="BORRADOR · no enviar a gerencia sin aprobación", preguntas=None, explicacion=None):
    """Prepara textos, tablas e imágenes para ambos formatos."""
    q = a["calidad"]
    res = t["resumen"]
    imgs = []
    if a["composicion"] is not None:
        imgs.append(("Composición", graf_composicion(a["composicion"], a["segmento"])))
    if a["segmento"] and not a["tabla"].empty and a["tabla"]["η²"].notna().any():
        imgs.append(("Diferencias", graf_eta(a["tabla"])))
    if not a["tabla"].empty and df is not None:
        m0 = a["tabla"]["Métrica"].iloc[0]
        imgs.append(("Distribución", graf_histograma(df[m0], m0)))
    comp_img = None
    if comparacion:
        c = comparacion["resultado"]
        if comparacion.get("serie") is not None and len(comparacion["serie"]) >= 2:
            imgs.append(("Evolución", graf_serie(comparacion["serie"], comparacion["titulo_serie"])))
        if c.get("tabla") is not None and len(c["tabla"]):
            comp_img = graf_comparacion(c["tabla"], comparacion["dimension"], c["actual"], c["anterior"])
    kpis = [("Registros", fmt(res["despues"]["filas"])), ("Variables", fmt(res["despues"]["columnas"])),
            ("Completitud original", pct(q["completitud"])), ("Índice de calidad", f"{q['indice']:.0f}/100"),
            ("Segmentos", str(len(a["composicion"])) if a["segmento"] else "—"),
            ("Pares |r| ≥ 0,7", str(len(a["fuertes"]))), ("Valores atípicos", pct(q["p_atipicos"])),
            ("Veredicto de datos", ver["estado"])]
    return dict(titulo=titulo or f"Informe ejecutivo · {nombre}", nombre=nombre, fuente=t["fuente"], empresa=empresa,
                autor=autor, fecha=dt.datetime.now().strftime("%d-%m-%Y %H:%M"), contexto=contexto, kpis=kpis,
                hallazgos=[(e, _limpio(x)) for e, x in a["hallazgos"]], recomendaciones=a["recomendaciones"],
                tabla=tabla_metricas_fmt(a["tabla"]), perfil=perfil_fmt(a["perfil"]), segmento=a["segmento"],
                validaciones=val, veredicto=ver, imgs=imgs, comparacion=comparacion, comp_img=comp_img,
                bitacora=[(p, d, n) for p, d, n in t["bitacora"] if p != "Tipos"], resumen=res, aprobacion=aprobacion, explicacion=[_limpio(x) for x in (explicacion or [])],
                preguntas=[dict(pregunta=x["pregunta"], por_que=x["por_que"], respuesta=_limpio(x["respuesta"]),
                                tabla=x["tabla"], img=graf_pregunta(x.get("grafico"))) for x in (preguntas or [])])


# ─────────────── Word ───────────────
def a_word(c: dict) -> bytes:
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    estilo = doc.styles["Normal"]
    estilo.font.name = "Calibri"
    estilo.font.size = Pt(10.5)
    azul = RGBColor(0x0F, 0x3D, 0x91)

    def sombrear(celda, color):
        tcPr = celda._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), color)
        tcPr.append(shd)

    def titulo(txt, nivel=1):
        h = doc.add_heading(txt, level=nivel)
        for r in h.runs:
            r.font.color.rgb = azul
        return h

    def tabla_df(df: pd.DataFrame, ancho_fuente=8.5):
        if df is None or df.empty:
            return
        t = doc.add_table(rows=1, cols=len(df.columns))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, col in enumerate(df.columns):
            cel = t.rows[0].cells[i]
            cel.text = str(col)
            sombrear(cel, "E8EFFB")
            for p in cel.paragraphs:
                for r in p.runs:
                    r.font.bold = True
                    r.font.size = Pt(ancho_fuente)
        for _, fila in df.iterrows():
            celdas = t.add_row().cells
            for i, v in enumerate(fila.tolist()):
                celdas[i].text = fmt(v) if isinstance(v, float) else str(v)
                for p in celdas[i].paragraphs:
                    for r in p.runs:
                        r.font.size = Pt(ancho_fuente)
        doc.add_paragraph()

    # Portada
    for _ in range(6):
        doc.add_paragraph()
    if c["empresa"]:
        p = doc.add_paragraph(c["empresa"].upper())
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].font.size = Pt(12)
        p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
    p = doc.add_paragraph(c["titulo"])
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.runs[0].font.size = Pt(26)
    p.runs[0].font.bold = True
    p.runs[0].font.color.rgb = azul
    p = doc.add_paragraph(f"Fuente: {c['fuente']}")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph(f"Generado el {c['fecha']}" + (f" · Preparado por {c['autor']}" if c["autor"] else ""))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
    v = c["veredicto"]
    p = doc.add_paragraph(f"Calidad de los datos: {v['estado']} · puntaje {v['puntaje']:.0f}/100")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.runs[0].font.bold = True
    p.runs[0].font.color.rgb = RGBColor.from_string(v["color"].lstrip("#").upper())
    p = doc.add_paragraph(c.get("aprobacion", ""))
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if p.runs:
        p.runs[0].font.bold = True
        p.runs[0].font.color.rgb = RGBColor(0x13, 0x79, 0x4A) if c.get("aprobacion", "").startswith("APROBADO") else RGBColor(0x94, 0x62, 0x00)
    doc.add_page_break()

    # Resumen
    titulo("Resumen ejecutivo")
    if c["contexto"].strip():
        p = doc.add_paragraph()
        p.add_run("Contexto de negocio: ").bold = True
        p.add_run(c["contexto"].strip())
    if c.get("explicacion"):
        titulo("De qué se trata el dataset", 2)
        for x in c["explicacion"]:
            doc.add_paragraph(x)
    t = doc.add_table(rows=2, cols=4)
    t.style = "Table Grid"
    for i, (l, val) in enumerate(c["kpis"]):
        cel = t.rows[i // 4].cells[i % 4]
        cel.text = ""
        r1 = cel.paragraphs[0].add_run(str(val) + "\n")
        r1.font.size = Pt(14)
        r1.font.bold = True
        r1.font.color.rgb = azul
        r2 = cel.paragraphs[0].add_run(l)
        r2.font.size = Pt(8)
        sombrear(cel, "F5F8FF")
    doc.add_paragraph()
    titulo("Hallazgos clave", 2)
    for e, x in c["hallazgos"]:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(f"[{e}] ").bold = True
        p.add_run(x)
    if c["comparacion"]:
        titulo("Comparación entre periodos", 2)
        doc.add_paragraph(c["comparacion"]["resultado"]["texto"])
    titulo("Conclusiones y recomendaciones", 2)
    for r in c["recomendaciones"]:
        doc.add_paragraph(_limpio(r), style="List Number")

    # Preguntas clave de negocio
    if c.get("preguntas"):
        doc.add_page_break()
        titulo("Preguntas clave de negocio")
        doc.add_paragraph("Preguntas que este dataset permite responder para tomar decisiones. Cada respuesta se calculó "
                          "solo con los datos limpios: describe qué pasó, no explica las causas.")
        for i, x in enumerate(c["preguntas"], 1):
            titulo(f"{i}. {x['pregunta']}", 2)
            p = doc.add_paragraph()
            r_ = p.add_run("Para qué sirve: ")
            r_.bold = True
            p.add_run(x["por_que"]).italic = True
            p = doc.add_paragraph()
            p.add_run("Respuesta: ").bold = True
            p.add_run(x["respuesta"])
            if x["img"]:
                doc.add_picture(io.BytesIO(x["img"]), width=Cm(14))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif x["tabla"] is not None and len(x["tabla"]) and x["tabla"].shape[1] <= 7:
                tabla_df(x["tabla"].head(12))

    # Gráficos
    titulo("Gráficos")
    for nombre, img in c["imgs"]:
        doc.add_picture(io.BytesIO(img), width=Cm(15.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if c["comp_img"]:
        doc.add_picture(io.BytesIO(c["comp_img"]), width=Cm(15.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Detalle
    doc.add_page_break()
    titulo("Tabla de métricas")
    tabla_df(c["tabla"])
    if c["perfil"] is not None:
        titulo(f"Perfil de segmentos ({c['segmento']})", 2)
        doc.add_paragraph("Promedio de las métricas que más diferencian los segmentos y diferencia frente al promedio global.")
        tabla_df(c["perfil"])
    if c["comparacion"] and c["comparacion"]["resultado"].get("tabla") is not None:
        tb = c["comparacion"]["resultado"]["tabla"].copy()
        if "Variación %" in tb:
            tb["Variación %"] = tb["Variación %"].map(lambda x: pct(x) if pd.notna(x) else "—")
        if "Aporte a la variación" in tb:
            tb["Aporte a la variación"] = tb["Aporte a la variación"].map(lambda x: pct(x) if pd.notna(x) else "—")
        titulo("Detalle de la comparación", 2)
        tabla_df(tb)
    titulo("Validación y calidad de datos")
    doc.add_paragraph(f"{v['estado']}: {v['texto']} Índice de calidad {v['indice']:.0f}/100; "
                      f"{v['errores']} errores y {v['advertencias']} advertencias.")
    tabla_df(pd.DataFrame([{"Nivel": r["nivel"].capitalize(), "Regla": r["regla"], "Detalle": r["detalle"]}
                           for r in c["validaciones"]]))
    titulo("Limpieza aplicada", 2)
    a_, d_ = c["resumen"]["antes"], c["resumen"]["despues"]
    doc.add_paragraph(f"Antes: {fmt(a_['filas'])} filas, {fmt(a_['faltantes'])} celdas faltantes y {fmt(a_['duplicados'])} duplicados. "
                      f"Después: {fmt(d_['filas'])} filas, {fmt(d_['faltantes'])} faltantes y {fmt(d_['duplicados'])} duplicados.")
    for p_, d, n in c["bitacora"]:
        doc.add_paragraph(f"{p_}: {d}", style="List Bullet")
    p = doc.add_paragraph("Cifras calculadas sobre los datos limpios (desviación estándar muestral, regla IQR, η², Pearson). "
                          "Verifica las cifras clave con una fuente independiente antes de decidir.")
    p.runs[0].font.size = Pt(8)
    p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ─────────────── PDF ───────────────
def _fuente_unicode():
    base = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    return base / "DejaVuSans.ttf", base / "DejaVuSans-Bold.ttf"


def a_pdf(c: dict) -> bytes:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    reg, neg = _fuente_unicode()

    class PDF(FPDF):
        def footer(self):
            if self.page_no() == 1:
                return
            self.set_y(-12)
            self.set_font("dv", size=7)
            self.set_text_color(120, 120, 120)
            self.cell(0, 8, f"{c['titulo']} · página {self.page_no()}", align="C")

    pdf = PDF(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 16)
    pdf.add_font("dv", "", str(reg))
    pdf.add_font("dv", "B", str(neg))
    ancho = pdf.w - 36
    NL = dict(new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def h1(txt):
        pdf.ln(3)
        pdf.set_font("dv", "B", 15)
        pdf.set_text_color(15, 61, 145)
        pdf.multi_cell(ancho, 8, txt, **NL)
        pdf.set_draw_color(220, 226, 236)
        pdf.line(18, pdf.get_y(), 18 + ancho, pdf.get_y())
        pdf.ln(2)
        pdf.set_text_color(31, 41, 55)

    def h2(txt):
        pdf.ln(2)
        pdf.set_font("dv", "B", 11.5)
        pdf.set_text_color(15, 61, 145)
        pdf.multi_cell(ancho, 6.5, txt, **NL)
        pdf.set_text_color(31, 41, 55)

    def parrafo(txt, tam=9.5):
        pdf.set_font("dv", "", tam)
        pdf.multi_cell(ancho, 5, txt, **NL)
        pdf.ln(1)

    def tabla_df(df: pd.DataFrame, tam=7.2, anchos=None):
        if df is None or df.empty:
            return
        pdf.set_font("dv", "", tam)
        with pdf.table(width=ancho, line_height=4.2, text_align="LEFT", col_widths=anchos,
                       headings_style=__import__("fpdf").FontFace(emphasis="BOLD", fill_color=(232, 239, 251)),
                       borders_layout="HORIZONTAL_LINES") as t:
            fila = t.row()
            for col in df.columns:
                fila.cell(str(col))
            for _, r in df.iterrows():
                fila = t.row()
                for v in r.tolist():
                    fila.cell(fmt(v) if isinstance(v, float) else str(v))
        pdf.ln(3)

    def imagen(png):
        alto = None
        from PIL import Image
        im = Image.open(io.BytesIO(png))
        alto = ancho * im.height / im.width
        if pdf.get_y() + alto > pdf.h - 18:
            pdf.add_page()
        pdf.image(io.BytesIO(png), x=18, w=ancho)
        pdf.ln(3)

    # Portada
    pdf.add_page()
    pdf.set_fill_color(15, 61, 145)
    pdf.rect(0, 0, pdf.w, 95, "F")
    pdf.set_y(34)
    pdf.set_text_color(220, 230, 250)
    pdf.set_font("dv", "", 11)
    if c["empresa"]:
        pdf.multi_cell(ancho, 6, c["empresa"].upper(), align="C", **NL)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("dv", "B", 22)
    pdf.multi_cell(ancho, 11, c["titulo"], align="C", **NL)
    pdf.set_y(110)
    pdf.set_text_color(31, 41, 55)
    pdf.set_font("dv", "", 10.5)
    pdf.multi_cell(ancho, 6, f"Fuente: {c['fuente']}", align="C", **NL)
    pdf.multi_cell(ancho, 6, f"Generado el {c['fecha']}" + (f" · Preparado por {c['autor']}" if c["autor"] else ""), align="C", **NL)
    v = c["veredicto"]
    pdf.ln(6)
    rgb = tuple(int(v["color"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    pdf.set_text_color(*rgb)
    pdf.set_font("dv", "B", 13)
    pdf.multi_cell(ancho, 7, f"Calidad de los datos: {v['estado']} · {v['puntaje']:.0f}/100", align="C", **NL)
    if c.get("aprobacion"):
        pdf.ln(3)
        pdf.set_text_color(*((19, 121, 74) if c["aprobacion"].startswith("APROBADO") else (148, 98, 0)))
        pdf.set_font("dv", "B", 11)
        pdf.multi_cell(ancho, 6, c["aprobacion"], align="C", **NL)
    pdf.set_text_color(31, 41, 55)

    # Resumen
    pdf.add_page()
    h1("Resumen ejecutivo")
    if c["contexto"].strip():
        pdf.set_fill_color(238, 244, 255)
        pdf.set_font("dv", "", 9.5)
        pdf.multi_cell(ancho, 5.5, "Contexto de negocio: " + c["contexto"].strip(), fill=True, **NL)
        pdf.ln(2)
    if c.get("explicacion"):
        h2("De qué se trata el dataset")
        for x in c["explicacion"]:
            parrafo(x, 9)
        pdf.add_page()
    w = ancho / 4
    y0 = pdf.get_y()
    for i, (l, val) in enumerate(c["kpis"]):
        x = 18 + (i % 4) * w
        y = y0 + (i // 4) * 17
        pdf.set_fill_color(245, 248, 255)
        pdf.rect(x + 0.8, y, w - 1.6, 15.5, "F")
        pdf.set_xy(x + 2.5, y + 1.5)
        pdf.set_font("dv", "B", 12 if len(str(val)) <= 14 else 8.5)
        pdf.set_text_color(15, 61, 145)
        pdf.cell(w - 5, 6.5, str(val))
        pdf.set_xy(x + 2.5, y + 8.5)
        pdf.set_font("dv", "", 7.5)
        pdf.set_text_color(107, 114, 128)
        pdf.cell(w - 5, 5, l)
    pdf.set_text_color(31, 41, 55)
    pdf.set_y(y0 + 36)
    h2("Hallazgos clave")
    for e, x in c["hallazgos"]:
        parrafo(f"• [{e}] {x}")
    if c["comparacion"]:
        h2("Comparación entre periodos")
        parrafo(c["comparacion"]["resultado"]["texto"])
    h2("Conclusiones y recomendaciones")
    for i, r in enumerate(c["recomendaciones"], 1):
        parrafo(f"{i}. {_limpio(r)}")

    if c.get("preguntas"):
        pdf.add_page()
        h1("Preguntas clave de negocio")
        parrafo("Preguntas que este dataset permite responder para tomar decisiones. Cada respuesta se calculó solo con los "
                "datos limpios: describe qué pasó, no explica las causas.")
        for i, x in enumerate(c["preguntas"], 1):
            if pdf.get_y() > pdf.h - 60:
                pdf.add_page()
            h2(f"{i}. {x['pregunta']}")
            pdf.set_text_color(107, 114, 128)
            parrafo("Para qué sirve: " + x["por_que"], 8.5)
            pdf.set_text_color(31, 41, 55)
            parrafo("Respuesta: " + x["respuesta"])
            if x["img"]:
                imagen(x["img"])
            elif x["tabla"] is not None and len(x["tabla"]) and x["tabla"].shape[1] <= 7:
                tabla_df(x["tabla"].head(12))

    pdf.add_page()
    h1("Gráficos")
    for _, img in c["imgs"]:
        imagen(img)
    if c["comp_img"]:
        imagen(c["comp_img"])

    pdf.add_page()
    h1("Tabla de métricas")
    tabla_df(c["tabla"])
    if c["perfil"] is not None:
        h2(f"Perfil de segmentos ({c['segmento']})")
        tabla_df(c["perfil"])
    if c["comparacion"] and c["comparacion"]["resultado"].get("tabla") is not None:
        tb = c["comparacion"]["resultado"]["tabla"].copy()
        for col in ("Variación %", "Aporte a la variación"):
            if col in tb:
                tb[col] = tb[col].map(lambda x: pct(x) if pd.notna(x) else "—")
        h2("Detalle de la comparación")
        tabla_df(tb)
    h1("Validación y calidad de datos")
    parrafo(f"{v['estado']}: {v['texto']} Índice de calidad {v['indice']:.0f}/100; {v['errores']} errores y {v['advertencias']} advertencias.")
    tabla_df(pd.DataFrame([{"Nivel": r["nivel"].capitalize(), "Regla": r["regla"], "Detalle": r["detalle"]} for r in c["validaciones"]]),
             anchos=(14, 26, 60))
    h2("Limpieza aplicada")
    a_, d_ = c["resumen"]["antes"], c["resumen"]["despues"]
    parrafo(f"Antes: {fmt(a_['filas'])} filas, {fmt(a_['faltantes'])} celdas faltantes y {fmt(a_['duplicados'])} duplicados. "
            f"Después: {fmt(d_['filas'])} filas, {fmt(d_['faltantes'])} faltantes y {fmt(d_['duplicados'])} duplicados.")
    for p_, d, n in c["bitacora"]:
        parrafo(f"• {p_}: {d}", 8.5)
    pdf.set_text_color(107, 114, 128)
    parrafo("Cifras calculadas sobre los datos limpios (desviación estándar muestral, regla IQR, η², Pearson). "
            "Verifica las cifras clave con una fuente independiente antes de decidir.", 7.5)
    return bytes(pdf.output())

