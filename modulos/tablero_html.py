"""Dashboard en un solo archivo HTML: se comparte por correo o WhatsApp y se abre en cualquier navegador.

No necesita licencias, cuentas, internet ni DataCleanboard: el archivo lleva adentro los gráficos interactivos (Plotly),
los KPIs, las alertas y el sello de las cifras. Los datos van ya resumidos (no se incluyen las filas originales).
"""
from __future__ import annotations

import base64
import datetime as dt
import html
import json

import plotly.io as pio
from plotly.offline import get_plotlyjs

from . import alertas as al
from . import idioma


def _e(t) -> str:
    return html.escape(str(t))


def armar(titulo: str, subtitulo: str, kpis: list[tuple], figuras: list[tuple], alertas_: list[dict] | None = None,
          textos: list[str] | None = None, marca: dict | None = None, sello: str = "", cifras: list[dict] | None = None) -> str:
    """kpis = [(valor, etiqueta[, detalle])] · figuras = [(título, figura plotly)]."""
    marca = marca or {}
    color = marca.get("color") or "#0F3D91"
    if not isinstance(color, str) or not color.startswith("#") or len(color) not in (4, 7):
        color = "#0F3D91"
    logo = ""
    if marca.get("logo"):
        b = marca["logo"] if isinstance(marca["logo"], str) else base64.b64encode(marca["logo"]).decode()
        logo = f'<img class="logo" src="data:image/png;base64,{b}" alt="logo">'
    empresa = _e(marca.get("empresa") or "")
    area = _e(marca.get("area") or "")
    k_html = "".join(f'<div class="kpi"><div class="v">{_e(k[0])}</div><div class="l">{_e(k[1])}</div>'
                     + (f'<div class="d">{_e(k[2])}</div>' if len(k) > 2 and k[2] else "") + "</div>" for k in kpis)
    a_html = "".join(al.html(a) for a in (alertas_ or []))
    t_html = "".join(f"<p>{_e(x).replace('**', '')}</p>" for x in (textos or []))
    divs, scripts = [], []
    for i, (tit, fig) in enumerate(figuras):
        if fig is None:
            continue
        f = fig.to_dict()
        f["layout"]["paper_bgcolor"] = "white"
        f["layout"]["plot_bgcolor"] = "white"
        f["layout"].setdefault("font", {})["color"] = "#1f2937"
        ancho = "full" if (f["layout"].get("height") or 0) >= 430 else ""
        divs.append(f'<div class="card {ancho}"><div id="g{i}" class="g"></div></div>')
        js = pio.to_json(f, validate=False).replace("</", "<\\/")
        scripts.append("(function(){var f=" + js + ";Plotly.newPlot('g%d', f.data, f.layout, "
                       "{responsive:true, displaylogo:false});})();" % i)
    c_html = ""
    if cifras:
        filas = "".join(f"<tr><td>{_e(c['etiqueta'])}</td><td class='num'>{_e(c['texto'])}</td>"
                        f"<td>{'✔ Verificada' if c['ok'] else '⚠ Revisar'}</td><td><code>{_e(c['codigo'])}</code></td></tr>"
                        for c in cifras)
        c_html = ("<section><h2>Cifras verificadas</h2><p class='nota'>✔ = calculada dos veces por caminos independientes "
                  "(la app y una consulta SQL de control) con el mismo resultado.</p><table><tr><th>Cifra</th><th>Valor</th>"
                  f"<th>Estado</th><th>Código</th></tr>{filas}</table></section>")
    ahora = dt.datetime.now().strftime("%d-%m-%Y %H:%M")
    return f"""<!DOCTYPE html>
<html lang="{idioma.actual()}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(titulo)}</title>
<style>
:root {{ --c:{color}; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family: Inter, 'Segoe UI', Helvetica, Arial, sans-serif; background:#f4f6fb; color:#0f172a; }}
header {{ background: linear-gradient(120deg, var(--c), #2563eb); color:#fff; padding:22px 32px; display:flex; gap:18px;
         align-items:center; justify-content:space-between; flex-wrap:wrap; }}
header h1 {{ margin:0; font-size:1.6rem; }} header p {{ margin:4px 0 0; opacity:.85; font-size:.92rem; }}
.logo {{ max-height:54px; background:#fff; border-radius:10px; padding:6px; }}
main {{ max-width:1320px; margin:0 auto; padding:22px 24px 40px; }}
.kpis {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap:12px; margin-bottom:18px; }}
.kpi {{ background:#fff; border-radius:14px; padding:14px 16px; border-left:5px solid var(--c);
        box-shadow:0 1px 2px rgba(16,24,40,.05), 0 6px 18px rgba(16,24,40,.06); }}
.kpi .v {{ font-size:1.45rem; font-weight:800; }} .kpi .l {{ color:#64748b; font-size:.82rem; margin-top:2px; }}
.kpi .d {{ color:#94a3b8; font-size:.74rem; }}
.grid {{ display:grid; grid-template-columns: 1fr 1fr; gap:14px; }}
.card {{ background:#fff; border-radius:14px; padding:10px; box-shadow:0 1px 2px rgba(16,24,40,.05), 0 6px 18px rgba(16,24,40,.06);
         min-width:0; }}
.card.full {{ grid-column: 1 / -1; }}
@media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}
section {{ background:#fff; border-radius:14px; padding:14px 18px; margin:16px 0;
           box-shadow:0 1px 2px rgba(16,24,40,.05), 0 6px 18px rgba(16,24,40,.06); }}
h2 {{ font-size:1.1rem; margin:4px 0 10px; color:var(--c); }}
table {{ border-collapse:collapse; width:100%; font-size:.88rem; }} th, td {{ padding:6px 8px; border-bottom:1px solid #e3e8f1;
        text-align:left; }} td.num {{ text-align:right; font-variant-numeric: tabular-nums; }}
.nota, footer {{ color:#64748b; font-size:.8rem; }}
footer {{ text-align:center; padding:12px; }}
@media print {{ header {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }} .card, section {{ break-inside: avoid; }} }}
</style>
<script>{get_plotlyjs()}</script>
</head><body>
<header><div><h1>{_e(titulo)}</h1><p>{_e(subtitulo)}</p><p>{empresa}{' · ' if empresa and area else ''}{area}</p></div>{logo}</header>
<main>
<div class="kpis">{k_html}</div>
{f'<section><h2>Resumen</h2>{t_html}</section>' if t_html else ''}
{f'<section><h2>Alertas</h2>{a_html}</section>' if a_html else ''}
<div class="grid">{''.join(divs)}</div>
{c_html}
<p class="nota">{_e(sello)}</p>
</main>
<footer>Generado con DataCleanboard el {ahora}. Este archivo funciona sin internet y sin licencias: ábrelo con cualquier navegador.
Los gráficos son interactivos (pasa el mouse, haz zoom, descarga como imagen).</footer>
<script>{''.join(scripts)}</script>
</body></html>"""
