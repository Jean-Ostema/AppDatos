"""Recomendaciones para vender más: consejos concretos sacados de los datos cargados.

Cada recomendación dice:
  · por qué (el dato que la respalda, calculado con los datos limpios),
  · qué hacer (pasos concretos),
  · cuánto podría aportar (estimación simple y explicada) y
  · cuándo hacerlo (este mes, próximo mes, próximo año).
No inventa causas: muestra dónde está la oportunidad y deja la decisión a la persona.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from . import alertas as al
from .analisis import candidatas_segmento, fmt, pct
from .pronostico import MESES, nombre_mes

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
PRIORIDAD = {"Alta": ("🔴", "#b42324"), "Media": ("🟡", "#946200"), "Baja": ("🟢", "#13794a")}


def _r(prioridad, area, titulo, por_que, que_hacer, impacto="", plazo="Este mes"):
    return dict(prioridad=prioridad, icono=PRIORIDAD[prioridad][0], color=PRIORIDAD[prioridad][1], area=area,
                titulo=titulo, por_que=por_que, que_hacer=list(que_hacer), impacto=impacto, plazo=plazo)


def generar(df: pd.DataFrame, cols: dict | None = None, resumen: dict | None = None, pron: dict | None = None,
            maximo: int = 12) -> list[dict]:
    cols = cols or al.elegir_columnas(df)
    fecha, monto, seg, cli = cols.get("fecha"), cols.get("monto"), cols.get("segmento"), cols.get("cliente")
    out: list[dict] = []
    if not fecha or fecha not in df or not monto or monto not in df:
        return [_r("Media", "Datos", "Para recomendar cómo vender más, faltan fecha y montos",
                   "Los consejos para vender más se calculan con datos de ventas: la tabla necesita una columna de fecha "
                   "y otra de montos (ventas, total, monto).",
                   ["Carga un archivo de ventas con fecha, monto y, si se puede, cliente y producto o categoría.",
                    "Si la tabla tiene otro nombre para esas columnas, elígelas arriba en esta página."])]
    val = pd.to_numeric(df[monto], errors="coerce")
    f = pd.to_datetime(df[fecha], errors="coerce") if fecha and fecha in df else None
    per = f.dt.to_period("M") if f is not None else None
    mes = al.ultimo_mes_completo(df, fecha) if f is not None else None
    segs = [c for c in ([seg] if seg else []) + al.dimensiones(df, excluir=(cli,)) if c and c != cli]
    segs = list(dict.fromkeys(segs))[:4]

    # 1) Tendencia reciente: últimos 3 meses frente a los mismos 3 meses del año anterior (o los 3 anteriores)
    if per is not None and mes is not None:
        por_mes = val.groupby(per).sum()
        u3 = [mes - i for i in range(3)]
        base = [m - 12 for m in u3] if all((m - 12) in por_mes.index for m in u3) else [m - 3 for m in u3]
        txt_base = "los mismos meses del año anterior" if base[0] == u3[0] - 12 else "los 3 meses anteriores"
        a, b = float(por_mes.reindex(u3).fillna(0).sum()), float(por_mes.reindex(base).fillna(0).sum())
        if b > 0:
            v = a / b - 1
            mejor_seg, peor = _cambio_por_segmento(df, per, val, segs, u3, base)
            if v <= -0.05:
                pasos = ["Reúne al equipo comercial y revisa los 10 clientes que más bajaron (página «Cierre de mes»)."]
                if peor:
                    pasos.insert(0, f"Empieza por «{peor[1]}» ({peor[0]}): es el que más explica la baja "
                                    f"(−{fmt(abs(peor[2]), 0)}).")
                pasos.append("Define una meta semanal y mírala en el Dashboard cada lunes.")
                out.append(_r("Alta", "Ventas", f"Detener la baja de {monto}",
                              f"Los últimos 3 meses suman {fmt(a, 0)}, {pct(abs(v))} menos que {txt_base} ({fmt(b, 0)}).",
                              pasos, f"Volver al nivel anterior significa recuperar {fmt(b - a, 0)} en 3 meses.", "Este mes"))
            elif v >= 0.05 and mejor_seg:
                out.append(_r("Media", "Ventas", f"Aprovechar lo que está creciendo: «{mejor_seg[1]}»",
                              f"Los últimos 3 meses suben {pct(v)} frente a {txt_base}; «{mejor_seg[1]}» ({mejor_seg[0]}) "
                              f"es el que más aporta (+{fmt(mejor_seg[2], 0)}).",
                              ["Asegura stock y capacidad para atender ese crecimiento.",
                               "Pon más presupuesto de marketing y vendedores donde ya funciona.",
                               "Pregunta a esos clientes qué los hizo comprar más y repítelo en los otros grupos."],
                              "Mantener el ritmo de crecimiento actual.", "Próximo mes"))
            if peor and peor[2] < 0 and v > -0.05:
                out.append(_r("Media", "Ventas", f"Revisar «{peor[1]}», que va a la baja",
                              f"En {peor[0]}, «{peor[1]}» bajó {fmt(abs(peor[2]), 0)} frente a {txt_base}, aunque el total "
                              "no cae.",
                              ["Compara precios y disponibilidad con la competencia.",
                               "Revisa si se perdió algún cliente grande de ese grupo.",
                               "Prueba una promoción acotada (2-4 semanas) y mide el resultado."],
                              f"Recuperar la mitad = +{fmt(abs(peor[2]) / 2, 0)} en 3 meses.", "Este mes"))

    # 2) Clientes que dejaron de comprar o compran menos
    if cli and cli in df and per is not None and mes is not None:
        perdidos = al._clientes_perdidos(df, per, val, cli, mes)
        if len(perdidos):
            top = perdidos.head(5)
            out.append(_r("Alta", "Clientes", f"Recuperar {len(perdidos)} cliente(s) que dejaron de comprar",
                          f"Compraban todos los meses ({nombre_mes(mes - 3)} a {nombre_mes(mes - 1)}) y en {nombre_mes(mes)} "
                          "no compraron. Los principales: " + ", ".join(f"{k} ({fmt(v, 0)}/mes)" for k, v in top.items()) + ".",
                          ["Llámalos esta semana: pregunta si hubo un problema (precio, atención, despacho).",
                           "Ofrece una condición especial para volver (despacho gratis, descuento en el próximo pedido).",
                           "Anota el motivo de cada uno para que no se repita."],
                          f"Valor en riesgo: {fmt(perdidos.sum(), 0)} al mes ({fmt(perdidos.sum() * 12, 0)} al año).",
                          "Este mes"))
        menos = _clientes_que_bajan(df, per, val, cli, mes)
        if len(menos):
            top = menos.head(5)
            out.append(_r("Media", "Clientes", f"{len(menos)} cliente(s) grandes están comprando menos",
                          "En los últimos 3 meses compraron al menos 30 % menos que en los 3 meses anteriores: "
                          + ", ".join(f"{k} (−{fmt(v, 0)})" for k, v in top.items()) + ".",
                          ["Agenda una visita o llamada con cada uno.",
                           "Revisa si la competencia les está ofreciendo algo.",
                           "Propón un acuerdo por volumen para los próximos meses."],
                          f"Diferencia total: {fmt(menos.sum(), 0)} en 3 meses.", "Este mes"))
        part = val.groupby(df[cli].astype(str)).sum().sort_values(ascending=False)
        if part.sum() > 0 and len(part) >= 5 and part.iloc[0] / part.sum() >= 0.15:
            out.append(_r("Media", "Clientes", "Depender menos de un solo cliente",
                          f"«{part.index[0]}» compra el {pct(part.iloc[0] / part.sum())} de todo. Si se va, el golpe es grande.",
                          ["Busca 3 clientes nuevos de tamaño parecido (mismo rubro o zona).",
                           "Firma un contrato o acuerdo anual con el cliente grande."],
                          "", "Próximo año"))
        if per is not None and len(part) >= 10:
            n_meses = per.nunique()
            frec = df.groupby(df[cli].astype(str))[fecha].apply(lambda s: s.dt.to_period("M").nunique())
            una = (frec == 1).sum()
            if n_meses >= 6 and una / len(frec) >= 0.3:
                out.append(_r("Media", "Clientes", "Lograr que los clientes vuelvan a comprar",
                              f"{fmt(int(una))} de {fmt(len(frec))} clientes ({pct(una / len(frec))}) compraron en un solo mes.",
                              ["Envía un mensaje o correo a los 30 días de la primera compra.",
                               "Crea un beneficio por segunda compra (descuento, regalo, puntos).",
                               "Mide cada mes cuántos clientes nuevos vuelven."],
                              f"Si vuelve 1 de cada 5, son {fmt(int(una / 5))} clientes más comprando.", "Próximo mes"))

    # 3) Temporada: mejores y peores meses del año
    if per is not None and per.nunique() >= 12:
        por_mes = val.groupby(per).sum()
        prom_mes = por_mes.groupby(por_mes.index.month).mean()
        if len(prom_mes) >= 10 and prom_mes.mean() > 0:
            rel = prom_mes / prom_mes.mean() - 1
            mejor, peor_m = int(rel.idxmax()), int(rel.idxmin())
            if rel[mejor] >= 0.15:
                prep = MESES[(mejor - 2) % 12]
                out.append(_r("Alta" if mes is not None and (mes + 1).month in (mejor - 1, mejor) else "Media", "Temporada",
                              f"Prepararse para {MESES[mejor - 1]}, el mejor mes del año",
                              f"En {MESES[mejor - 1]} se vende {pct(rel[mejor])} más que en un mes promedio.",
                              [f"Compra stock y define promociones en {prep}.",
                               f"Contacta a los clientes de {MESES[mejor - 1]} del año pasado antes de que empiece el mes.",
                               "Refuerza el equipo (vendedores, despacho) para no perder ventas por falta de capacidad."],
                              f"Un mes promedio vale {fmt(prom_mes.mean(), 0)}; {MESES[mejor - 1]} vale {fmt(prom_mes[mejor], 0)}.",
                              f"Antes de {MESES[mejor - 1]}"))
            if rel[peor_m] <= -0.15:
                out.append(_r("Media", "Temporada", f"Levantar {MESES[peor_m - 1]}, el mes más flojo",
                              f"En {MESES[peor_m - 1]} se vende {pct(abs(rel[peor_m]))} menos que en un mes promedio.",
                              ["Lanza una campaña o un producto de temporada para ese mes.",
                               "Ofrece condiciones de pago o descuentos por compra anticipada.",
                               "Aprovecha el mes tranquilo para capacitar al equipo y visitar clientes."],
                              f"Llevarlo al promedio = +{fmt(prom_mes.mean() - prom_mes[peor_m], 0)}.", "Próximo año"))

    # 4) Día de la semana
    if f is not None and f.dt.hour.fillna(0).eq(0).all() and f.dt.day_of_week.nunique() >= 5 and len(df) >= 100:
        dsem = val.groupby(f.dt.day_of_week).sum()
        dsem = dsem / dsem.mean() - 1
        if dsem.max() - dsem.min() >= 0.4:
            out.append(_r("Baja", "Operación", f"Ajustar el equipo a los días de más venta",
                          f"El {DIAS[int(dsem.idxmax())]} se vende {pct(dsem.max())} sobre el promedio y el "
                          f"{DIAS[int(dsem.idxmin())]} {pct(abs(dsem.min()))} bajo el promedio.",
                          [f"Pon más personal el {DIAS[int(dsem.idxmax())]}.",
                           f"Haz promociones el {DIAS[int(dsem.idxmin())]} para mover ventas a ese día."],
                          "", "Próximo mes"))

    # 5) Segmentos: concentración, monto promedio bajo y cola larga
    for s_ in segs[:2]:
        g = val.groupby(df[s_].astype(str))
        tot = g.sum().sort_values(ascending=False)
        if tot.sum() <= 0 or len(tot) < 3:
            continue
        prom = g.mean()
        bajo = prom.idxmin()
        if prom.max() > 0 and prom[bajo] / prom.max() <= 0.5 and tot[bajo] / tot.sum() >= 0.1:
            out.append(_r("Media", "Precio y ticket", f"Subir el monto por venta en «{bajo}» ({s_})",
                          f"Cada venta de «{bajo}» deja en promedio {fmt(prom[bajo], 0)}, contra {fmt(prom.max(), 0)} en "
                          f"«{prom.idxmax()}».",
                          ["Ofrece packs o combos («lleva 2 y ahorra»).",
                           "Sugiere un producto complementario en cada venta.",
                           "Define un monto mínimo para despacho gratis."],
                          f"Subir 10 % el promedio de «{bajo}» = +{fmt(tot[bajo] * 0.10, 0)} en el período.", "Próximo mes"))
            break
    if seg and seg in df:
        tot = val.groupby(df[seg].astype(str)).sum().sort_values(ascending=False)
        if tot.sum() > 0 and len(tot) >= 6:
            cola = tot[tot / tot.sum() < 0.02]
            if len(cola) >= 3:
                out.append(_r("Baja", "Productos", f"Revisar {len(cola)} grupos de «{seg}» que casi no venden",
                              f"Cada uno aporta menos del 2 % y juntos suman {pct(cola.sum() / tot.sum())}: "
                              + ", ".join(cola.index[:6]) + ("…" if len(cola) > 6 else "") + ".",
                              ["Decide si se promocionan, se agrupan o se dejan de ofrecer.",
                               "Libera stock y espacio para lo que sí se vende."],
                              "", "Próximo año"))

    # 6) Pronóstico y meta del próximo año
    if pron and len(pron.get("pronostico", [])):
        h = pron["historia"]
        p1, ult = float(pron["pronostico"][0]), float(h.iloc[-1])
        if ult and p1 / ult - 1 <= -0.10:
            out.append(_r("Alta", "Próximo mes", f"Anticiparse a la baja esperada en {nombre_mes(pron['futuro'][0])}",
                          f"El pronóstico espera cerca de {fmt(p1, 0)}, {pct(abs(p1 / ult - 1))} menos que el último mes "
                          f"(confiabilidad {pron['confianza']}).",
                          ["Adelanta una campaña o promoción para ese mes.",
                           "Contacta a los clientes que suelen comprar en esa época.",
                           "Ajusta las compras de stock para no quedar con inventario de más."],
                          f"Mantener el nivel del último mes = +{fmt(ult - p1, 0)}.", "Próximo mes"))
        if len(h) >= 12:
            u12 = float(h.iloc[-12:].sum())
            meta = u12 * 1.10
            out.append(_r("Media", "Meta", "Meta para crecer 10 % el próximo año",
                          f"Los últimos 12 meses suman {fmt(u12, 0)}. Crecer 10 % significa llegar a {fmt(meta, 0)}.",
                          [f"Meta mensual promedio: {fmt(meta / 12, 0)} (hoy: {fmt(u12 / 12, 0)}).",
                           "Reparte la meta por mes según la temporada (los meses fuertes llevan más).",
                           "Revisa el avance cada mes en «Cierre de mes»."],
                          f"+{fmt(meta - u12, 0)} en el año.", "Próximo año"))

    # 7) Calidad de datos
    if resumen:
        a = resumen.get("antes", {})
        filas = max(int(a.get("filas", 0) or 0), 1)
        dup = int(a.get("duplicados", 0) or 0)
        if dup / filas >= 0.01:
            out.append(_r("Baja", "Datos", "Mejorar cómo se registran las ventas",
                          f"El archivo traía {fmt(dup)} filas repetidas ({pct(dup / filas)}). Con datos así, las decisiones "
                          "se toman sobre cifras infladas.",
                          ["Revisa con quien exporta el archivo por qué se repiten filas.",
                           "Usa siempre la misma plantilla en DataCleanboard para que se corrija solo cada mes."], "", "Próximo mes"))
    orden = {"Alta": 0, "Media": 1, "Baja": 2}
    out.sort(key=lambda r: orden[r["prioridad"]])
    if not out:
        out.append(_r("Baja", "General", "Todo estable", "No hay bajas, clientes perdidos ni concentraciones fuertes.",
                      ["Fija una meta de crecimiento y revísala cada mes en «Cierre de mes»."]))
    return out[:maximo]


def _cambio_por_segmento(df, per, val, segs, act, base):
    """(mejor, peor): (columna, grupo, diferencia) con el mayor aumento y la mayor baja entre los segmentos."""
    mejor = peor = None
    for s_ in segs:
        g = val.groupby([per, df[s_].astype(str)]).sum()
        a = g[g.index.get_level_values(0).isin(act)].groupby(level=1).sum()
        b = g[g.index.get_level_values(0).isin(base)].groupby(level=1).sum()
        idx = a.index.union(b.index)
        d = a.reindex(idx, fill_value=0) - b.reindex(idx, fill_value=0)
        if d.empty:
            continue
        if mejor is None or d.max() > mejor[2]:
            mejor = (s_, d.idxmax(), float(d.max()))
        if peor is None or d.min() < peor[2]:
            peor = (s_, d.idxmin(), float(d.min()))
    if mejor and mejor[2] <= 0:
        mejor = None
    return mejor, peor


def _clientes_que_bajan(df, per, val, cli, mes) -> pd.Series:
    g = val.groupby([df[cli].astype(str), per]).sum().unstack(fill_value=0)
    u3, a3 = [mes - i for i in range(3)], [mes - i for i in range(3, 6)]
    if not all(p in g.columns for p in u3 + a3):
        return pd.Series(dtype=float)
    a, b = g[u3].sum(axis=1), g[a3].sum(axis=1)
    grandes = b >= b.quantile(0.7)
    baja = (a > 0) & (a <= b * 0.7) & grandes
    return (b - a)[baja].sort_values(ascending=False)


# ─────────────── Descargas ───────────────
def a_markdown(recs: list[dict], titulo: str = "Recomendaciones") -> str:
    lin = [f"# {titulo}", ""]
    for i, r in enumerate(recs, 1):
        lin += [f"## {i}. {r['icono']} {r['titulo']}", f"**Prioridad:** {r['prioridad']} · **Área:** {r['area']} · "
                f"**Cuándo:** {r['plazo']}", "", f"**Por qué:** {r['por_que']}", "", "**Qué hacer:**"]
        lin += [f"- {p}" for p in r["que_hacer"]]
        if r["impacto"]:
            lin += ["", f"**Cuánto podría aportar:** {r['impacto']}"]
        lin.append("")
    lin.append("_Recomendaciones calculadas solo con los datos cargados. No explican causas: muestran dónde mirar._")
    return "\n".join(lin)


def a_word(recs: list[dict], titulo: str, subtitulo: str = "", marca: dict | None = None) -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor, Cm
    from .documentos import _hex_ok, _rgb, logo_png
    marca = marca or {}
    color = RGBColor(*_rgb(_hex_ok(marca.get("color"))))
    doc = Document()
    logo = logo_png(marca.get("logo"))
    if logo:
        doc.add_picture(io.BytesIO(logo), height=Cm(1.6))
    h = doc.add_heading(titulo, 0)
    for r_ in h.runs:
        r_.font.color.rgb = color
    if subtitulo:
        doc.add_paragraph(subtitulo).runs[0].font.size = Pt(9)
    for i, r in enumerate(recs, 1):
        hh = doc.add_heading(f"{i}. {r['titulo']}", 2)
        for x in hh.runs:
            x.font.color.rgb = color
        p = doc.add_paragraph()
        p.add_run(f"Prioridad {r['prioridad']} · {r['area']} · {r['plazo']}").italic = True
        p = doc.add_paragraph()
        p.add_run("Por qué: ").bold = True
        p.add_run(r["por_que"])
        doc.add_paragraph().add_run("Qué hacer:").bold = True
        for x in r["que_hacer"]:
            doc.add_paragraph(x, style="List Bullet")
        if r["impacto"]:
            p = doc.add_paragraph()
            p.add_run("Cuánto podría aportar: ").bold = True
            p.add_run(r["impacto"])
    p = doc.add_paragraph("Recomendaciones calculadas solo con los datos cargados (sin IA). No explican causas: muestran "
                          "dónde mirar. La decisión es de la empresa.")
    p.runs[0].font.size = Pt(8)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def a_pdf(recs: list[dict], titulo: str, subtitulo: str = "", marca: dict | None = None) -> bytes:
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
    from .documentos import _fuente_unicode, _hex_ok, _rgb, _tinte, logo_png
    NL = dict(new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    marca = marca or {}
    hexc = _hex_ok(marca.get("color"))
    color = _rgb(hexc)
    pdf = FPDF(format="A4")
    reg, neg = _fuente_unicode()
    pdf.add_font("dv", "", reg)
    pdf.add_font("dv", "B", neg)
    pdf.set_margins(16, 14, 16)
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()
    ancho = pdf.w - 32
    logo = logo_png(marca.get("logo"))
    if logo:
        pdf.image(io.BytesIO(logo), x=pdf.w - 16 - 30, y=10, h=14)
    pdf.set_font("dv", "B", 18)
    pdf.set_text_color(*color)
    pdf.multi_cell(ancho - 34, 9, titulo, **NL)
    if subtitulo:
        pdf.set_font("dv", "", 9)
        pdf.set_text_color(107, 114, 128)
        pdf.multi_cell(ancho, 5, subtitulo, **NL)
    pdf.ln(3)
    for i, r in enumerate(recs, 1):
        if pdf.get_y() > pdf.h - 50:
            pdf.add_page()
        pdf.set_fill_color(*_tinte(hexc, 0.92))
        pdf.set_font("dv", "B", 11.5)
        pdf.set_text_color(*_rgb(r["color"]))
        pdf.multi_cell(ancho, 7, f"{i}. {r['titulo']}", fill=True, **NL)
        pdf.set_font("dv", "", 8)
        pdf.set_text_color(107, 114, 128)
        pdf.cell(ancho, 5, f"Prioridad {r['prioridad']} · {r['area']} · {r['plazo']}", **NL)
        pdf.set_text_color(31, 41, 55)
        pdf.set_font("dv", "B", 9.5)
        pdf.cell(ancho, 5.5, "Por qué", **NL)
        pdf.set_font("dv", "", 9.5)
        pdf.multi_cell(ancho, 5, r["por_que"], **NL)
        pdf.set_font("dv", "B", 9.5)
        pdf.cell(ancho, 5.5, "Qué hacer", **NL)
        pdf.set_font("dv", "", 9.5)
        for x in r["que_hacer"]:
            pdf.multi_cell(ancho, 5, "•  " + x, **NL)
        if r["impacto"]:
            pdf.set_font("dv", "B", 9.5)
            pdf.multi_cell(ancho, 5, "Cuánto podría aportar: " + r["impacto"], **NL)
        pdf.ln(3)
    pdf.set_font("dv", "", 7.5)
    pdf.set_text_color(107, 114, 128)
    pdf.multi_cell(ancho, 4, "Recomendaciones calculadas solo con los datos cargados (sin IA). No explican causas: muestran "
                             "dónde mirar. Preparado con DataCleanboard.", **NL)
    return bytes(pdf.output())
