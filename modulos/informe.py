"""Informe ejecutivo en Markdown y en HTML imprimible (Imprimir → Guardar como PDF)."""
from __future__ import annotations

import datetime as dt
import html
import re

import pandas as pd

from . import idioma
from .analisis import fmt, pct


def _md_tabla(df: pd.DataFrame) -> str:
    if df is None or df.empty:
        return "_Sin datos_\n"
    cols = list(df.columns)
    out = "| " + " | ".join(map(str, cols)) + " |\n|" + "---|" * len(cols) + "\n"
    for _, r in df.iterrows():
        out += "| " + " | ".join(_celda(v) for v in r.tolist()) + " |\n"
    return out


def _celda(v):
    if isinstance(v, float):
        return fmt(v)
    return str(v)


def tabla_metricas_fmt(tm: pd.DataFrame) -> pd.DataFrame:
    if tm.empty:
        return tm
    t = tm.copy()
    t["Mín – Máx"] = t.apply(lambda r: f"{fmt(r['Mínimo'])} – {fmt(r['Máximo'])}", axis=1)
    t["CV"] = t["CV %"].map(lambda v: "—" if pd.isna(v) else fmt(v, 1) + "%")
    t["η²"] = t["η²"].map(lambda v: "—" if pd.isna(v) else fmt(v))
    for c in ["Promedio", "Mediana", "Desv. estándar"]:
        t[c] = t[c].map(fmt)
    t["Atípicos"] = t["Atípicos"].astype(int).astype(str)
    return t[["Métrica", "Promedio", "Mediana", "Mín – Máx", "Desv. estándar", "CV", "Atípicos", "η²"]]


def perfil_fmt(perfil):
    if not perfil:
        return None
    base, dif, _ = perfil
    t = base.copy()
    t.attrs["cifras_en_texto"] = True              # para que en inglés las cifras lleven coma de miles
    t["% del total"] = t["% del total"].map(pct)
    for m in base.columns[3:]:
        t[m] = [f"{fmt(v)} ({'+' if d >= 0 else ''}{fmt(d * 100, 1)}%)" for v, d in zip(base[m], dif[m])]
    return t


def generar_markdown(nombre, fuente, a, bitacora, resumen, contexto="", titulo=None):
    q = a["calidad"]
    fecha = dt.datetime.now().strftime("%d-%m-%Y %H:%M")
    ant, des = resumen["antes"], resumen["despues"]
    md = f"# {titulo or 'Informe ejecutivo · ' + nombre}\n\n_Generado el {fecha} · Fuente: {fuente} · tabla «{nombre}»_\n\n"
    if contexto.strip():
        md += f"> **Contexto de negocio:** {contexto.strip()}\n\n"
    md += "## Métricas principales\n\n"
    md += f"- **Registros:** {fmt(des['filas'])} (originales: {fmt(ant['filas'])})\n"
    md += f"- **Variables:** {fmt(des['columnas'])}\n"
    md += f"- **Completitud original:** {pct(q['completitud'])}\n"
    md += f"- **Índice de calidad:** {fmt(q['indice'], 0)} / 100\n"
    if a["segmento"]:
        md += f"- **Segmentos ({a['segmento']}):** {len(a['composicion'])}\n"
    md += f"- **Pares con |r| ≥ 0,7:** {len(a['fuertes'])}\n"
    md += f"- **Valores atípicos (IQR):** {fmt(q['n_atipicos'])} ({pct(q['p_atipicos'])})\n\n"
    md += "## Hallazgos clave\n\n"
    for et, tx in a["hallazgos"]:
        md += f"- **[{et}]** {tx}\n"
    md += "\n## Tabla de métricas\n\n" + _md_tabla(tabla_metricas_fmt(a["tabla"]))
    pf = perfil_fmt(a["perfil"])
    if pf is not None:
        md += f"\n## Perfil de segmentos ({a['segmento']})\n\nPromedio de las 4 métricas con mayor η² y diferencia frente al promedio global.\n\n" + _md_tabla(pf)
    md += "\n## Calidad de datos y limpieza aplicada\n\n"
    md += f"Antes: {fmt(ant['filas'])} filas, {fmt(ant['faltantes'])} celdas faltantes, {fmt(ant['duplicados'])} filas duplicadas. "
    md += f"Después: {fmt(des['filas'])} filas, {fmt(des['faltantes'])} faltantes, {fmt(des['duplicados'])} duplicados.\n\n"
    for paso, det, n in bitacora:
        if paso != "Tipos":
            md += f"- {paso}: {det}" + (f" ({fmt(n)})" if n else "") + "\n"
    md += "\n## Conclusiones y recomendaciones\n\n"
    for i, r in enumerate(a["recomendaciones"], 1):
        md += f"{i}. {r}\n"
    md += ("\n---\n_Cifras calculadas por la app sobre los datos limpios (desviación estándar muestral, regla IQR, "
           "η², Pearson). Verifica las cifras clave con una fuente independiente antes de decidir._\n")
    return md


def _md_inline(t: str) -> str:
    t = html.escape(t)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


def _barras_svg(etiquetas, valores, ancho=520, formato=lambda v: fmt(v)):
    if not valores:
        return ""
    mx = max(valores) or 1
    alto = 26 * len(valores) + 6
    out = [f'<svg width="{ancho}" height="{alto}" role="img">']
    for i, (e, v) in enumerate(zip(etiquetas, valores)):
        y = 4 + i * 26
        w = (ancho - 260) * v / mx
        out.append(f'<text x="0" y="{y + 15}" font-size="12">{html.escape(str(e))[:30]}</text>'
                   f'<rect x="190" y="{y + 3}" width="{w:.1f}" height="16" rx="3" fill="#2a6fdb"/>'
                   f'<text x="{196 + w:.1f}" y="{y + 15}" font-size="12">{formato(v)}</text>')
    out.append("</svg>")
    return "".join(out)


def _tabla_html(df):
    if df is None or df.empty:
        return "<p><i>Sin datos</i></p>"
    h = "<table><thead><tr>" + "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns) + "</tr></thead><tbody>"
    for _, r in df.iterrows():
        h += "<tr>" + "".join(f"<td>{html.escape(_celda(v))}</td>" for v in r.tolist()) + "</tr>"
    return h + "</tbody></table>"


def generar_html(nombre, fuente, a, bitacora, resumen, contexto=""):
    q = a["calidad"]
    fecha = dt.datetime.now().strftime("%d-%m-%Y %H:%M")
    ant, des = resumen["antes"], resumen["despues"]
    kpis = [("Registros", fmt(des["filas"])), ("Variables", fmt(des["columnas"])),
            ("Completitud original", pct(q["completitud"])), ("Índice de calidad", fmt(q["indice"], 0) + "/100"),
            ("Segmentos", str(len(a["composicion"])) if a["segmento"] else "—"),
            ("Pares |r| ≥ 0,7", str(len(a["fuertes"]))), ("Atípicos", pct(q["p_atipicos"]))]
    colores = {"Contexto": "#5b6b84", "Fortaleza": "#1a8f5a", "Oportunidad": "#b7791f", "Riesgo": "#c53030"}
    h = f"""<!DOCTYPE html><html lang="{idioma.actual()}"><head><meta charset="utf-8"><title>Informe · {html.escape(nombre)}</title>
<style>
body{{font-family:Segoe UI,Helvetica,Arial,sans-serif;color:#1f2937;max-width:980px;margin:32px auto;padding:0 24px}}
h1{{color:#0f3d91;margin-bottom:4px}} h2{{color:#0f3d91;border-bottom:2px solid #e5e7eb;padding-bottom:4px;margin-top:32px}}
.sub{{color:#6b7280}} .ctx{{background:#eef4ff;border-left:4px solid #2a6fdb;padding:10px 14px;border-radius:6px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}} .kpi{{border:1px solid #e5e7eb;border-radius:10px;padding:10px 12px}}
.kpi .v{{font-size:22px;font-weight:700;color:#0f3d91}} .kpi .l{{font-size:12px;color:#6b7280}}
.tag{{display:inline-block;color:#fff;font-size:11px;font-weight:700;padding:2px 8px;border-radius:10px;margin-right:6px}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border-bottom:1px solid #e5e7eb;padding:6px 8px;text-align:left}}
th{{background:#f3f6fb}} li{{margin:6px 0}} .pie{{color:#6b7280;font-size:12px;margin-top:32px}}
.boton{{background:#2a6fdb;color:#fff;border:0;border-radius:8px;padding:8px 14px;cursor:pointer}}
@media print{{.boton{{display:none}} body{{margin:0}}}}
</style></head><body>
<button class="boton" onclick="window.print()">Imprimir / Guardar PDF</button>
<h1>Informe ejecutivo · {html.escape(nombre)}</h1>
<div class="sub">Generado el {fecha} · Fuente: {html.escape(fuente)}</div>
"""
    if contexto.strip():
        h += f'<p class="ctx"><b>Contexto de negocio:</b> {html.escape(contexto.strip())}</p>'
    h += '<h2>Métricas principales</h2><div class="kpis">' + "".join(
        f'<div class="kpi"><div class="v">{v}</div><div class="l">{l}</div></div>' for l, v in kpis) + "</div>"
    h += "<h2>Hallazgos clave</h2><ul>" + "".join(
        f'<li><span class="tag" style="background:{colores.get(e, "#555")}">{e}</span>{_md_inline(t)}</li>' for e, t in a["hallazgos"]) + "</ul>"
    if a["composicion"] is not None:
        c = a["composicion"]
        h += f"<h2>Composición por segmento ({html.escape(a['segmento'])})</h2>"
        h += _barras_svg(c[a["segmento"]].tolist(), c["Registros"].tolist(), formato=lambda v: fmt(int(v)))
    tm = a["tabla"]
    if not tm.empty and tm["η²"].notna().any():
        t2 = tm.dropna(subset=["η²"]).head(10)
        h += "<h2>Variables que más diferencian los segmentos (η²)</h2>" + _barras_svg(t2["Métrica"].tolist(), t2["η²"].tolist())
    h += "<h2>Tabla de métricas</h2>" + _tabla_html(tabla_metricas_fmt(tm))
    pf = perfil_fmt(a["perfil"])
    if pf is not None:
        h += f"<h2>Perfil de segmentos</h2><p class='sub'>Promedio y diferencia frente al promedio global.</p>" + _tabla_html(pf)
    h += "<h2>Calidad de datos y limpieza aplicada</h2>"
    h += (f"<p>Antes: {fmt(ant['filas'])} filas, {fmt(ant['faltantes'])} celdas faltantes, {fmt(ant['duplicados'])} duplicados. "
          f"Después: {fmt(des['filas'])} filas, {fmt(des['faltantes'])} faltantes, {fmt(des['duplicados'])} duplicados.</p><ul>")
    h += "".join(f"<li><b>{html.escape(p)}:</b> {html.escape(d)}</li>" for p, d, n in bitacora if p != "Tipos") + "</ul>"
    h += "<h2>Conclusiones y recomendaciones</h2><ol>" + "".join(f"<li>{_md_inline(r)}</li>" for r in a["recomendaciones"]) + "</ol>"
    h += ('<p class="pie">Cifras calculadas sobre los datos limpios (desviación estándar muestral, regla IQR, η², Pearson). '
          "Verifica las cifras clave con una fuente independiente antes de decidir.</p></body></html>")
    return h
