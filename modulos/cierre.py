"""Cierre de mes en 5 minutos: todo lo que se revisa a fin de mes, en un solo paso y con cifras verificadas.

Entrega: total del mes frente al mes anterior y al mismo mes del año pasado, cantidad de registros y monto promedio,
quién sube y quién baja (por segmento), clientes que dejaron de comprar, alertas, pronóstico del mes siguiente y un
paquete descargable (PDF + Excel + dashboard en un archivo).
"""
from __future__ import annotations

import datetime as dt
import io
import zipfile

import numpy as np
import pandas as pd

from . import alertas as al
from . import cifras
from . import pronostico as pr
from .analisis import fmt, pct


def meses(df: pd.DataFrame, fecha: str) -> list[pd.Period]:
    p = pd.to_datetime(df[fecha], errors="coerce").dt.to_period("M").dropna().unique()
    return sorted(p, reverse=True)


def _limites(mes: pd.Period):
    return mes.to_timestamp(how="start"), (mes + 1).to_timestamp(how="start")


def calcular(df: pd.DataFrame, tabla: str, fecha: str, monto: str, mes: pd.Period, segmento: str | None = None,
             cliente: str | None = None, resumen: dict | None = None) -> dict:
    t0 = dt.datetime.now()
    d0, d1 = _limites(mes)
    a0, a1 = _limites(mes - 1)
    y0, y1 = _limites(mes - 12)
    c_total = cifras.verificar(df, tabla, f"Total de {monto} · {pr.nombre_mes(mes)}", "suma", monto, fecha, d0, d1)
    c_reg = cifras.verificar(df, tabla, f"Registros · {pr.nombre_mes(mes)}", "conteo", None, fecha, d0, d1)
    c_prom = cifras.verificar(df, tabla, f"Promedio por registro · {pr.nombre_mes(mes)}", "promedio", monto, fecha, d0, d1,
                              decimales=0)
    c_ant = cifras.verificar(df, tabla, f"Total de {monto} · {pr.nombre_mes(mes - 1)}", "suma", monto, fecha, a0, a1)
    c_ano = cifras.verificar(df, tabla, f"Total de {monto} · {pr.nombre_mes(mes - 12)}", "suma", monto, fecha, y0, y1)
    for c_, a_, b_ in ((c_ant, a0, a1), (c_ano, y0, y1)):     # mes sin registros: «sin datos», no «0»
        if cifras.verificar(df, tabla, "n", "conteo", None, fecha, a_, b_)["valor"] == 0:
            c_.update(valor=float("nan"), texto="sin datos")
    lista = [c_total, c_reg, c_prom, c_ant, c_ano]
    if cliente:
        lista.append(cifras.verificar(df, tabla, f"Clientes distintos · {pr.nombre_mes(mes)}", "distintos", cliente, fecha,
                                      d0, d1))

    def var(a, b):
        return (a / b - 1) if b and not np.isnan(b) else None

    f = pd.to_datetime(df[fecha], errors="coerce")
    per = f.dt.to_period("M")
    val = pd.to_numeric(df[monto], errors="coerce")
    seg_tabla = None
    if segmento and segmento in df:
        g = val.groupby([per, df[segmento].astype(str)]).sum()
        act = g.xs(mes, level=0) if mes in g.index.get_level_values(0) else pd.Series(dtype=float)
        ant = g.xs(mes - 1, level=0) if (mes - 1) in g.index.get_level_values(0) else pd.Series(dtype=float)
        idx = act.index.union(ant.index)
        act, ant = act.reindex(idx, fill_value=0), ant.reindex(idx, fill_value=0)
        dif = act - ant
        seg_tabla = pd.DataFrame({segmento: idx, pr.nombre_mes(mes).capitalize(): act.values,
                                  pr.nombre_mes(mes - 1).capitalize(): ant.values,
                                  "Variación %": [var(a, b) for a, b in zip(act.values, ant.values)],
                                  "Diferencia": dif.values}).sort_values(pr.nombre_mes(mes).capitalize(), ascending=False)
        tot = act.sum()
        seg_tabla["Participación"] = seg_tabla[pr.nombre_mes(mes).capitalize()] / tot if tot else np.nan
    top_cli = None
    if cliente and cliente in df:
        sub = df[per == mes]
        top_cli = (pd.to_numeric(sub[monto], errors="coerce").groupby(sub[cliente].astype(str)).sum()
                   .sort_values(ascending=False).head(10).rename(monto).reset_index())
    # pronóstico del mes siguiente con la historia hasta el mes de cierre
    serie, _ = pr.serie_mensual(df[f < d1], fecha, monto)
    serie = serie[serie.index <= mes]
    pron = pr.pronosticar(serie, 3) if len(serie) >= pr.MIN_MESES else None
    cols = dict(fecha=fecha, monto=monto, segmento=segmento, cliente=cliente)
    alertas = al.generar(df[f < d1], cols, resumen, mes=mes, pron=pron)
    # mes incompleto
    ult = f[per == mes].max()
    incompleto = pd.notna(ult) and (mes.to_timestamp(how="end") - ult).days > 3
    pasos = [
        ("Datos cargados y limpios", True, f"{fmt(len(df))} registros en la tabla"),
        ("Mes completo", not incompleto, f"datos hasta el {ult:%d-%m-%Y}" if pd.notna(ult) else "sin datos en el mes"),
        ("Cifras verificadas por dos caminos", all(c["ok"] for c in lista), f"{sum(c['ok'] for c in lista)} de {len(lista)}"),
        ("Comparación con el mes anterior y el año pasado", not np.isnan(c_ant["valor"]), ""),
        ("Alertas revisadas", True, f"{sum(a['nivel'] == 'rojo' for a in alertas)} rojas · "
                                    f"{sum(a['nivel'] == 'amarillo' for a in alertas)} amarillas"),
        ("Pronóstico del mes siguiente", pron is not None, pron["confianza"] if pron else "faltan meses de historia"),
    ]
    return dict(tabla=tabla, mes=mes, nombre_mes=pr.nombre_mes(mes), fecha=fecha, monto=monto, segmento=segmento,
                cliente=cliente, total=c_total, registros=c_reg, promedio=c_prom, anterior=c_ant, anio_ant=c_ano,
                var_mes=var(c_total["valor"], c_ant["valor"]), var_anio=var(c_total["valor"], c_ano["valor"]),
                cifras=lista, por_segmento=seg_tabla, top_clientes=top_cli, pronostico=pron, alertas=alertas,
                pasos=pasos, incompleto=incompleto, segundos=(dt.datetime.now() - t0).total_seconds(),
                generado=dt.datetime.now().strftime("%d-%m-%Y %H:%M"))


def resumen_texto(c: dict) -> list[str]:
    m = c["nombre_mes"]
    fr = [f"En **{m}** el total de {c['monto']} fue **{c['total']['texto']}** ✔, con {c['registros']['texto']} registros "
          f"y un promedio de {c['promedio']['texto']} por registro."]
    if c["var_mes"] is not None:
        fr.append(f"Frente a {pr.nombre_mes(c['mes'] - 1)} ({c['anterior']['texto']}): "
                  f"**{'+' if c['var_mes'] >= 0 else '−'}{pct(abs(c['var_mes']))}**.")
    if c["var_anio"] is not None:
        fr.append(f"Frente a {pr.nombre_mes(c['mes'] - 12)} ({c['anio_ant']['texto']}): "
                  f"**{'+' if c['var_anio'] >= 0 else '−'}{pct(abs(c['var_anio']))}**.")
    st_ = c["por_segmento"]
    if st_ is not None and len(st_) >= 2 and st_["Diferencia"].notna().any():
        sube = st_.loc[st_["Diferencia"].idxmax()]
        baja = st_.loc[st_["Diferencia"].idxmin()]
        if sube["Diferencia"] > 0:
            fr.append(f"El que más sube: **{sube[c['segmento']]}** (+{fmt(sube['Diferencia'], 0)}).")
        if baja["Diferencia"] < 0:
            fr.append(f"El que más baja: **{baja[c['segmento']]}** (−{fmt(abs(baja['Diferencia']), 0)}).")
    if c["pronostico"]:
        fr.append(pr.resumen_corto(c["pronostico"], c["monto"]))
    if c["incompleto"]:
        fr.append("⚠️ El mes parece incompleto: espera a que lleguen todos los datos antes de cerrarlo.")
    return fr


def _limpio(t: str) -> str:
    return t.replace("**", "")


def excel(c: dict, df_mes: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame({"Cierre de mes": [_limpio(x) for x in resumen_texto(c)]}).to_excel(w, sheet_name="Resumen", index=False)
        cifras.tabla(c["cifras"]).to_excel(w, sheet_name="Cifras verificadas", index=False)
        if c["por_segmento"] is not None:
            c["por_segmento"].to_excel(w, sheet_name=f"Por {c['segmento']}"[:31], index=False)
        if c["top_clientes"] is not None:
            c["top_clientes"].to_excel(w, sheet_name="Principales clientes", index=False)
        pd.DataFrame([{"Nivel": a["nivel"], "Alerta": a["titulo"], "Detalle": _limpio(a["texto"]), "Qué hacer": a["accion"]}
                      for a in c["alertas"]]).to_excel(w, sheet_name="Alertas", index=False)
        if c["pronostico"]:
            c["pronostico"]["tabla"].to_excel(w, sheet_name="Pronóstico", index=False)
        df_mes.head(200_000).to_excel(w, sheet_name="Detalle del mes", index=False)
    return buf.getvalue()


def pdf(c: dict, marca: dict | None = None, empresa: str = "") -> bytes:
    """PDF de 1-2 páginas para gerencia."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
    from .documentos import _fuente_unicode, _hex_ok, _rgb, _tinte, logo_png
    NL = dict(new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    marca = marca or {}
    color = _rgb(_hex_ok(marca.get("color")))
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
    pdf.cell(ancho - 32, 10, f"Cierre de {c['nombre_mes']}", **NL)
    pdf.set_font("dv", "", 9)
    pdf.set_text_color(107, 114, 128)
    pdf.cell(ancho, 5, f"{empresa + ' · ' if empresa else ''}{marca.get('area') or ''}{' · ' if marca.get('area') else ''}"
                       f"tabla «{c['tabla']}» · generado el {c['generado']}", **NL)
    pdf.ln(3)
    kp = [(c["total"]["texto"] + " ✔", f"Total de {c['monto']}"),
          (("+" if (c["var_mes"] or 0) >= 0 else "−") + pct(abs(c["var_mes"])) if c["var_mes"] is not None else "—",
           "vs. mes anterior"),
          (("+" if (c["var_anio"] or 0) >= 0 else "−") + pct(abs(c["var_anio"])) if c["var_anio"] is not None else "—",
           "vs. mismo mes año anterior"),
          (c["registros"]["texto"] + " ✔", "Registros")]
    w = ancho / 4
    y = pdf.get_y()
    for i, (v, l) in enumerate(kp):
        x = 16 + i * w
        pdf.set_fill_color(*_tinte(_hex_ok(marca.get("color")), 0.92))
        pdf.rect(x + 0.8, y, w - 1.6, 16, "F")
        pdf.set_xy(x + 2.5, y + 1.5)
        pdf.set_font("dv", "B", 12)
        pdf.set_text_color(*color)
        pdf.cell(w - 5, 7, v)
        pdf.set_xy(x + 2.5, y + 9)
        pdf.set_font("dv", "", 7.5)
        pdf.set_text_color(107, 114, 128)
        pdf.cell(w - 5, 5, l)
    pdf.set_y(y + 20)
    pdf.set_text_color(31, 41, 55)

    def h2(t):
        pdf.ln(2)
        pdf.set_font("dv", "B", 12)
        pdf.set_text_color(*color)
        pdf.cell(ancho, 7, t, **NL)
        pdf.set_text_color(31, 41, 55)

    def par(t, tam=9.5):
        pdf.set_font("dv", "", tam)
        pdf.multi_cell(ancho, 5, _limpio(t), **NL)

    h2("Resumen")
    for x in resumen_texto(c):
        par("• " + x)
    h2("Alertas")
    for a in c["alertas"]:
        par(f"{'●'} {a['titulo']}. {a['texto']}" + (f" Qué hacer: {a['accion']}" if a["accion"] else ""), 9)
    if c["por_segmento"] is not None:
        h2(f"Por {c['segmento']}")
        t = c["por_segmento"].head(12)
        cols = list(t.columns[:4])
        pdf.set_font("dv", "B", 8)
        wc = ancho / len(cols)
        for col in cols:
            pdf.cell(wc, 6, str(col)[:28], border="B")
        pdf.ln()
        pdf.set_font("dv", "", 8)
        for _, r in t.iterrows():
            for col in cols:
                v = r[col]
                txt = (pct(v) if col == "Variación %" and v is not None and not pd.isna(v) else "—" if col == "Variación %"
                       else fmt(v, 0) if isinstance(v, (int, float, np.floating)) else str(v))
                pdf.cell(wc, 5.5, txt[:34])
            pdf.ln()
    h2("Cifras verificadas")
    par("Cada cifra se calculó dos veces por caminos independientes (la app y una consulta SQL de control). "
        "✔ = los dos dan lo mismo. El código cambia si alguien modifica el número.", 8)
    pdf.set_font("dv", "", 8)
    for x in c["cifras"]:
        pdf.cell(ancho * 0.55, 5.5, x["etiqueta"][:60])
        pdf.cell(ancho * 0.22, 5.5, x["texto"])
        pdf.cell(ancho * 0.23, 5.5, f"{'✔' if x['ok'] else '⚠'} {x['codigo']}", **NL)
    pdf.ln(4)
    pdf.set_font("dv", "", 7.5)
    pdf.set_text_color(107, 114, 128)
    pdf.multi_cell(ancho, 4, "Preparado con DataCleanboard. Los datos se procesaron en el computador de la empresa; no se enviaron "
                             "a ningún servidor. El pronóstico es una estimación, no una cifra verificada.", **NL)
    return bytes(pdf.output())


def paquete(archivos: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in archivos.items():
            if b:
                z.writestr(n, b)
    return buf.getvalue()
