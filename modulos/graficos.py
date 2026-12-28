"""Gráficos Plotly con una paleta única, accesible y consistente en toda la app."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from . import idioma

# Paleta categórica en orden fijo (validada para daltonismo en pares adyacentes)
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
AZUL = "#257de0"
AZUL_OSCURO = "#0f4a96"
GRIS = "#8a8f98"
SECUENCIAL = ["#cce3fd", "#84b9f3", "#338ced", "#2370cd", "#0f4a96"]
DIVERGENTE = [[0, "#1757ac"], [0.25, "#6aabf1"], [0.5, "#efefef"], [0.75, "#f08a8b"], [1, "#b42324"]]
TEXTO = "#1f2937"


def _n(v) -> str:
    """Número con formato chileno: 1.234.567,89 (los conteos enteros, sin decimales: 1.004)."""
    return (f"{v:,.0f}" if isinstance(v, (int, np.integer)) else f"{v:,.2f}").replace(",", "X").replace(".", ",").replace("X", ".")
TEXTO_2 = "#6b7280"
LINEA_EJE = "#e3e8f1"
GRILLA = "#eef0f3"
TIERRA = "#eef2f8"
SEPARADOR = "#ffffff"      # bordes blancos entre porciones, países y estados
FONDO_HOVER = "white"
OSCURO = False


def modo(oscuro: bool):
    """Cambia los colores de texto, ejes y mapas para el modo día o el modo noche."""
    global TEXTO, TEXTO_2, LINEA_EJE, GRILLA, TIERRA, SEPARADOR, FONDO_HOVER, OSCURO
    OSCURO = bool(oscuro)
    if OSCURO:
        TEXTO, TEXTO_2, LINEA_EJE, GRILLA, TIERRA, SEPARADOR, FONDO_HOVER = (
            "#e2e8f0", "#a3b1c6", "#2a3a58", "#1f2b44", "#1c2942", "#0d1526", "#16213a")
    else:
        TEXTO, TEXTO_2, LINEA_EJE, GRILLA, TIERRA, SEPARADOR, FONDO_HOVER = (
            "#1f2937", "#6b7280", "#e3e8f1", "#eef0f3", "#eef2f8", "#ffffff", "white")


def _partir_titulo(titulo: str, ancho: int = 52) -> str:
    """Parte en varias líneas un título largo para que no quede cortado en gráficos angostos."""
    if not titulo:
        return titulo
    titulo = idioma.t(titulo)            # antes de partirlo: por trozos ya no se reconocería la frase
    principal, sep, resto = titulo.partition("<br>")
    if len(principal) > ancho and "<" not in principal:
        lineas, actual = [], ""
        for palabra in principal.split():
            if actual and len(actual) + 1 + len(palabra) > ancho:
                lineas.append(actual)
                actual = palabra
            else:
                actual = f"{actual} {palabra}".strip()
        lineas.append(actual)
        principal = "<br>".join(lineas)
    return principal + sep + resto


def _base(fig: go.Figure, alto=320, titulo=None, leyenda=False):
    titulo = _partir_titulo(titulo)
    lineas = titulo.count("<br>") if titulo else 0
    fig.update_layout(
        height=alto + 20 * max(lineas - 1, 0), margin=dict(l=8, r=8, t=(44 + 22 * lineas) if titulo else 12, b=8),
        title=dict(text=titulo, font=dict(size=15, color=TEXTO), x=0, xanchor="left") if titulo else None,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, Helvetica, Arial, sans-serif", color=TEXTO, size=12),
        showlegend=leyenda, legend=dict(orientation="h", y=-0.18, x=0),
        hoverlabel=dict(bgcolor=FONDO_HOVER, font_size=12, font_color=TEXTO),
        bargap=0.25,
        separators=",.",          # formato chileno: 1.234.567,89
        barcornerradius=4,
        modebar=dict(bgcolor="rgba(0,0,0,0)", color=TEXTO_2, activecolor=AZUL),
    )
    fig.update_xaxes(showgrid=False, linecolor=LINEA_EJE, tickfont=dict(color=TEXTO_2), title_font=dict(color=TEXTO_2))
    fig.update_yaxes(gridcolor=GRILLA, zeroline=False, tickfont=dict(color=TEXTO_2), title_font=dict(color=TEXTO_2))
    return fig


def colores_para(valores) -> dict:
    """Color fijo por entidad (no por ranking): ordenado alfabéticamente."""
    unicos = sorted(pd.Series(list(valores)).astype(str).unique())
    return {v: (SERIES[i] if i < len(SERIES) else GRIS) for i, v in enumerate(unicos)}


def mini_histograma(s: pd.Series, tipo: str, alto=130):
    s = s.dropna()
    fig = go.Figure()
    if tipo == "número" and len(s):
        cuentas, bordes = np.histogram(s, bins=10)
        centros = (bordes[:-1] + bordes[1:]) / 2
        fig.add_bar(x=centros, y=cuentas, marker_color=AZUL, width=(bordes[1] - bordes[0]) * 0.85,
                    hovertemplate="%{customdata}<br>%{y} filas<extra></extra>",
                    customdata=[f"{a:.4g} – {b:.4g}" for a, b in zip(bordes[:-1], bordes[1:])])
    elif tipo == "fecha" and len(s):
        m = s.dt.to_period("M").astype(str).value_counts().sort_index()
        fig.add_bar(x=m.index, y=m.values, marker_color=AZUL, hovertemplate="%{x}<br>%{y} filas<extra></extra>")
    else:
        vc = s.astype(str).value_counts().head(10)[::-1]
        fig.add_bar(y=vc.index, x=vc.values, orientation="h", marker_color=AZUL,
                    hovertemplate="%{y}<br>%{x} filas<extra></extra>")
    _base(fig, alto)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    fig.update_xaxes(showticklabels=tipo != "número" and tipo != "fecha" or False, visible=tipo == "texto")
    fig.update_yaxes(visible=tipo == "texto", showgrid=False)
    return fig


def histograma(s: pd.Series, titulo=None, bins=20, alto=340, marcar=True):
    s = s.dropna()
    fig = go.Figure()
    if len(s):  # los intervalos se calculan aquí: el navegador recibe 20 barras, no millones de puntos
        cuentas, bordes = np.histogram(s, bins=bins)
        fig.add_bar(x=(bordes[:-1] + bordes[1:]) / 2, y=cuentas, width=(bordes[1] - bordes[0]) * 0.92,
                    marker_color=AZUL, name=str(s.name),
                    customdata=[f"{_n(a)} – {_n(b)}" for a, b in zip(bordes[:-1], bordes[1:])],
                    hovertemplate="%{customdata}<br>%{y:,} filas<extra></extra>")
    if marcar and len(s):
        fig.add_vline(x=s.mean(), line=dict(color=TEXTO, width=2))
        fig.add_vline(x=s.median(), line=dict(color="#f47230", width=2, dash="dash"))
        nota = (f"<span style='font-size:12px;color:{TEXTO_2}'>── promedio {_n(s.mean())}   "
                f"<span style='color:#f47230'>- - mediana {_n(s.median())}</span></span>")
        titulo = (titulo + "<br>" + nota) if titulo else nota
    return _base(fig, alto + 20, titulo)


def dona(valores: pd.Series, etiquetas, titulo=None, colores=None, alto=340):
    colores = colores or colores_para(etiquetas)
    fig = go.Figure(go.Pie(labels=[str(e) for e in etiquetas], values=valores, hole=0.6, sort=False,
                           marker=dict(colors=[colores.get(str(e), GRIS) for e in etiquetas], line=dict(color=SEPARADOR, width=2)),
                           textinfo="percent", hovertemplate="%{label}<br>%{value} registros (%{percent})<extra></extra>"))
    fig.add_annotation(text=f"<b>{int(sum(valores)):,}</b><br>registros".replace(",", "."), showarrow=False, font=dict(size=14))
    return _base(fig, alto, titulo, leyenda=True)


def barras_segmento(df_g: pd.DataFrame, x, y, global_v, titulo=None, colores=None, alto=340):
    colores = colores or colores_para(df_g[x])
    fig = go.Figure(go.Bar(x=df_g[x].astype(str), y=df_g[y], marker_color=[colores.get(str(v), GRIS) for v in df_g[x]],
                           hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>",
                           text=[f"{_n(v)}" for v in df_g[y]], textposition="outside", cliponaxis=False))
    fig.add_hline(y=global_v, line=dict(color=TEXTO, width=1.5, dash="dash"))
    fig.update_xaxes(type="category")
    fig.update_yaxes(range=[0, max(df_g[y].max(), global_v) * 1.15])
    nota = f"<span style='font-size:12px;color:{TEXTO_2}'>- - promedio global {_n(global_v)}</span>"
    return _base(fig, alto + 20, (titulo + "<br>" + nota) if titulo else nota)


def barras_h(etiquetas, valores, titulo=None, alto=None, formato="%{x:.2f}", resaltar=None):
    alto = alto or max(220, 26 * len(valores) + 60)
    colores = [AZUL_OSCURO if e == resaltar else AZUL for e in etiquetas]
    fig = go.Figure(go.Bar(y=list(etiquetas)[::-1], x=list(valores)[::-1], orientation="h", marker_color=colores[::-1],
                           hovertemplate="%{y}<br>" + formato + "<extra></extra>",
                           text=[f"{_n(v)}" for v in list(valores)[::-1]], textposition="outside", cliponaxis=False))
    mx = max([v for v in valores if pd.notna(v)] or [1])
    largo = max([len(_n(v)) for v in valores if pd.notna(v)] or [4])
    fig.update_xaxes(range=[0, mx * (1.1 + 0.03 * largo)])      # deja espacio para la etiqueta del valor
    return _base(fig, alto, titulo)


def heatmap_corr(r: pd.DataFrame, titulo=None, alto=440):
    etiquetas = [c if len(c) <= 18 else c[:16] + "…" for c in r.columns]
    fig = go.Figure(go.Heatmap(z=r.values, x=etiquetas, y=etiquetas, zmin=-1, zmax=1, colorscale=DIVERGENTE,
                               text=np.round(r.values, 2), texttemplate="%{text}" if len(r) <= 12 else None,
                               hovertemplate="%{y} × %{x}<br>r = %{z:.2f}<extra></extra>", xgap=2, ygap=2,
                               colorbar=dict(title="r", thickness=10)))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return _base(fig, alto, titulo)


def dispersion(df, x, y, color=None, titulo=None, alto=420):
    d = df[[x, y] + ([color] if color else [])].dropna()
    muestra = len(d) > 5000
    if muestra:  # con archivos grandes se dibuja una muestra aleatoria; r y la tendencia usan todos los datos
        r_total = d[x].corr(d[y])
        coef = np.polyfit(d[x], d[y], 1) if d[x].std() > 0 else None
        xmin, xmax = d[x].min(), d[x].max()
        d = d.sample(5000, random_state=1)
    fig = go.Figure()
    if color:
        cols = colores_para(d[color])
        grupos = list(cols)
        for g in grupos:
            sub = d[d[color].astype(str) == g]
            fig.add_scatter(x=sub[x], y=sub[y], mode="markers", name=g,
                            marker=dict(size=8, color=cols[g], opacity=0.8, line=dict(color=SEPARADOR, width=1)),
                            hovertemplate=f"{color}: {g}<br>{x}: %{{x}}<br>{y}: %{{y}}<extra></extra>")
    else:
        fig.add_scatter(x=d[x], y=d[y], mode="markers", name="datos",
                        marker=dict(size=8, color=AZUL, opacity=0.7, line=dict(color=SEPARADOR, width=1)))
    r = np.nan
    if muestra and coef is not None:
        m, b = coef
        xs = np.linspace(xmin, xmax, 50)
        fig.add_scatter(x=xs, y=m * xs + b, mode="lines", name="tendencia", line=dict(color=TEXTO, width=2, dash="dash"),
                        hoverinfo="skip")
        r = r_total
    elif len(d) > 2 and d[x].std() > 0:
        m, b = np.polyfit(d[x], d[y], 1)
        xs = np.linspace(d[x].min(), d[x].max(), 50)
        fig.add_scatter(x=xs, y=m * xs + b, mode="lines", name="tendencia", line=dict(color=TEXTO, width=2, dash="dash"),
                        hoverinfo="skip")
        r = d[x].corr(d[y])
    fig.update_xaxes(title=x)
    fig.update_yaxes(title=y)
    t = (titulo or f"{y} vs. {x}") + (f"  ·  r = {r:.2f}" if pd.notna(r) else "") + ("  ·  muestra de 5.000 puntos" if muestra else "")
    return _base(fig, alto, t, leyenda=bool(color))


def linea_tiempo(df_t: pd.DataFrame, x, y, titulo=None, alto=320):
    fig = go.Figure(go.Scatter(x=df_t[x].astype(str), y=df_t[y], mode="lines+markers", line=dict(color=AZUL, width=2),
                               marker=dict(size=7, color=AZUL, line=dict(color=SEPARADOR, width=1)),
                               hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>"))
    return _base(fig, alto, titulo)


def barras_completitud(perfil: pd.DataFrame, total: int, titulo=None):
    p = perfil.copy()
    p["comp"] = p["No nulos"] / max(total, 1)
    colores = ["#0ca30c" if v >= 0.95 else ("#f2a600" if v >= 0.8 else "#d03b3b") for v in p["comp"]]
    fig = go.Figure(go.Bar(y=p["Columna"][::-1], x=p["comp"][::-1] * 100, orientation="h", marker_color=colores[::-1],
                           text=[f"{v:.0%}" for v in p["comp"][::-1]], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}<br>%{x:.1f}% con dato<extra></extra>"))
    fig.update_xaxes(range=[0, 118], title="% de celdas con dato")
    return _base(fig, max(220, 24 * len(p) + 70), titulo)


# ─────────────── Mapas (contornos incluidos en static/topojson: funcionan sin internet) ───────────────
def _geo(fig, alcance="world"):
    fig.update_geos(scope=alcance, projection_type="natural earth" if alcance == "world" else None,
                    showframe=False, showcoastlines=False, showland=True, landcolor=TIERRA, showcountries=True,
                    countrycolor=SEPARADOR, showocean=False, bgcolor="rgba(0,0,0,0)", lakecolor=SEPARADOR,
                    showsubunits=alcance == "usa", subunitcolor=SEPARADOR)
    return fig


def mapa_paises(agg: pd.DataFrame, etiqueta: str, titulo=None, alto=440):
    """agg: columnas iso3, pais, valor. Escala secuencial de un solo tono (más oscuro = más valor)."""
    fig = go.Figure(go.Choropleth(
        locations=agg["iso3"], z=agg["valor"], text=agg["pais"], colorscale=[[i / 4, c] for i, c in enumerate(SECUENCIAL)],
        marker_line_color=SEPARADOR, marker_line_width=0.6,
        colorbar=dict(title=dict(text=etiqueta, font=dict(size=11)), thickness=10, len=0.6, tickformat="~s"),
        hovertemplate="<b>%{text}</b><br>" + etiqueta + ": %{z:,.2f}<extra></extra>"))
    _base(fig, alto, titulo)
    _geo(fig)
    if len(agg) <= 25:
        fig.update_geos(fitbounds="locations")
    fig.update_layout(margin=dict(l=0, r=0, t=44 if titulo else 0, b=0))
    return fig


def mapa_estados_usa(agg: pd.DataFrame, etiqueta: str, titulo=None, alto=440):
    fig = go.Figure(go.Choropleth(
        locations=agg["estado"], z=agg["valor"], locationmode="USA-states",
        colorscale=[[i / 4, c] for i, c in enumerate(SECUENCIAL)], marker_line_color=SEPARADOR,
        colorbar=dict(title=dict(text=etiqueta, font=dict(size=11)), thickness=10, len=0.6, tickformat="~s"),
        hovertemplate="<b>%{location}</b><br>" + etiqueta + ": %{z:,.2f}<extra></extra>"))
    _base(fig, alto, titulo)
    _geo(fig, "usa")
    fig.update_layout(margin=dict(l=0, r=0, t=44 if titulo else 0, b=0))
    return fig


def mapa_puntos(df: pd.DataFrame, lat: str, lon: str, valor: str | None = None, nombre: str | None = None, titulo=None,
                alto=440, maximo=5000):
    """Un punto por fila (hasta `maximo`), tamaño según el valor. Anillo blanco para separar puntos que se tapan."""
    d = df.dropna(subset=[lat, lon])
    if len(d) > maximo:
        d = d.sample(maximo, random_state=0)
    if valor and d[valor].notna().any() and d[valor].max() > 0:
        v = d[valor].clip(lower=0).fillna(0)
        tam = 6 + 22 * np.sqrt(v / v.max())
    else:
        tam = 8
    texto = d[nombre].astype(str) if nombre else None
    fig = go.Figure(go.Scattergeo(
        lat=d[lat], lon=d[lon], mode="markers", text=texto,
        marker=dict(size=tam, color=AZUL, opacity=0.75, line=dict(color=SEPARADOR, width=1)),
        customdata=d[valor] if valor else None,
        hovertemplate=("<b>%{text}</b><br>" if nombre else "") + "%{lat:.3f}, %{lon:.3f}"
                      + (f"<br>{valor}: %{{customdata:,.2f}}" if valor else "") + "<extra></extra>"))
    _base(fig, alto, titulo)
    _geo(fig)
    fig.update_geos(fitbounds="locations")
    fig.update_layout(margin=dict(l=0, r=0, t=44 if titulo else 0, b=0))
    return fig


def grafico_pregunta(g: dict | None, alto=None):
    """Gráfico de una pregunta clave (ver preguntas.datos_grafico)."""
    if not g:
        return None
    if g["tipo"] == "linea":
        return linea_tiempo(pd.DataFrame({"x": g["etiquetas"], "y": g["valores"]}), "x", "y", g["titulo"])
    if g["tipo"] == "barras_v":
        fig = go.Figure(go.Bar(x=g["etiquetas"], y=g["valores"], marker_color=AZUL, hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>"))
        return _base(fig, alto or 300, g["titulo"])
    if g["tipo"] == "variacion":
        v = g["valores"]
        fig = go.Figure(go.Bar(y=g["etiquetas"][::-1], x=[x * 100 for x in v][::-1], orientation="h",
                               marker_color=["#1a8f5a" if x >= 0 else "#c53030" for x in v][::-1],
                               text=[f"{x * 100:+.1f}%".replace(".", ",") for x in v][::-1], textposition="outside",
                               cliponaxis=False, hovertemplate="%{y}<br>%{x:.1f}%<extra></extra>"))
        return _base(fig, alto or max(220, 26 * len(v) + 60), g["titulo"])
    return barras_h(g["etiquetas"], g["valores"], g["titulo"], alto=alto, formato="%{x:,.2f}")


TIPOS_RESPUESTA = ["✨ Automático", "📊 Columnas", "📶 Barras horizontales", "📈 Línea", "🏔️ Área", "🍩 Dona", "🧩 Mapa de árbol",
                   "☀️ Sunburst", "🔻 Embudo", "🌊 Cascada", "📐 Pareto", "🕸️ Radar", "🍭 Paleta (lollipop)", "🌀 Barras polares",
                   "📋 Solo tabla"]


def tipo_auto(g: dict | None) -> str:
    if not g:
        return "📋 Solo tabla"
    return {"linea": "📈 Línea", "barras_v": "📊 Columnas", "variacion": "📶 Barras horizontales"}.get(g["tipo"], "📶 Barras horizontales")


def _con_ejes(fig, g: dict, tipo: str):
    """Pone el nombre de cada eje según la orientación del gráfico (para que se entienda sin conocer los datos)."""
    if fig is None:
        return None
    cat, val = g.get("eje_cat", ""), g.get("eje_val", "")
    if tipo in ("📶 Barras horizontales", "🍭 Paleta (lollipop)"):
        fig.update_xaxes(title_text=val)
        fig.update_yaxes(title_text=cat)
    elif tipo in ("📊 Columnas", "📈 Línea", "🏔️ Área", "🌊 Cascada", "📐 Pareto"):
        fig.update_xaxes(title_text=cat)
        fig.update_yaxes(title_text=val)
    elif tipo == "🔻 Embudo":
        fig.update_yaxes(title_text=cat)
    elif tipo in ("🍩 Dona", "🧩 Mapa de árbol", "☀️ Sunburst", "🕸️ Radar", "🌀 Barras polares"):
        fig.update_layout(title_text=f"{g['titulo']}<br><sup>Cada parte: {cat} · tamaño: {val}</sup>")
    return fig


def grafico_respuesta(g: dict | None, tipo: str = "✨ Automático", alto=None):
    """Gráfico de una respuesta en el tipo que elija la persona, con título, nombre de ejes y etiquetas de datos."""
    if not g or tipo == "📋 Solo tabla":
        return None
    real = tipo_auto(g) if tipo == "✨ Automático" else tipo
    if g["tipo"] == "variacion" and real in ("📶 Barras horizontales", "📈 Línea", "🏔️ Área"):
        real = "📶 Barras horizontales" if real == "📶 Barras horizontales" else real
    return _con_ejes(_grafico_respuesta(g, tipo, alto), g, "📶 Barras horizontales" if tipo == "✨ Automático"
                     and g["tipo"] in ("barras", "variacion") else real)


def _grafico_respuesta(g: dict, tipo: str, alto=None):
    if tipo == "✨ Automático":
        return grafico_pregunta(g, alto)
    et, va = [str(e) for e in g["etiquetas"]], list(g["valores"])
    pct_ = g["tipo"] == "variacion"
    txt = [(f"{v * 100:+.1f}%".replace(".", ",") if pct_ else _n(v)) if pd.notna(v) else "" for v in va]
    if tipo == "📊 Columnas":
        fig = go.Figure(go.Bar(x=et, y=va, text=txt, textposition="outside", cliponaxis=False,
                               marker_color=[("#1a8f5a" if v >= 0 else "#c53030") for v in va] if pct_ else AZUL,
                               hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>"))
        return _base(fig, alto or 340, g["titulo"])
    if tipo == "🌊 Cascada":
        fig = go.Figure(go.Waterfall(x=et + ([] if pct_ else ["Total"]), y=va + ([] if pct_ else [None]),
                                     measure=["relative"] * len(va) + ([] if pct_ else ["total"]),
                                     text=txt + ([] if pct_ else [_n(sum(v for v in va if pd.notna(v)))]), textposition="outside",
                                     increasing=dict(marker=dict(color="#1a8f5a")), decreasing=dict(marker=dict(color="#c53030")),
                                     totals=dict(marker=dict(color=AZUL_OSCURO)), connector=dict(line=dict(color=LINEA_EJE))))
        return _base(fig, alto or 360, g["titulo"])
    if tipo == "📐 Pareto" and not pct_:
        orden = sorted([(e, v) for e, v in zip(et, va) if pd.notna(v)], key=lambda x: -x[1])
        tot = sum(v for _, v in orden) or 1
        acum, a = [], 0
        for _, v in orden:
            a += v
            acum.append(a / tot * 100)
        fig = go.Figure()
        fig.add_bar(x=[e for e, _ in orden], y=[v for _, v in orden], name=g.get("eje_val", "valor"), marker_color=AZUL,
                    text=[_n(v) for _, v in orden], textposition="outside", cliponaxis=False)
        fig.add_scatter(x=[e for e, _ in orden], y=acum, yaxis="y2", name="% acumulado", mode="lines+markers+text",
                        text=[f"{x:.0f}%" for x in acum], textposition="top center", line=dict(color="#f47230", width=2))
        fig.add_hline(y=80, line_dash="dot", line_color="#c53030", yref="y2")
        _base(fig, alto or 380, g["titulo"], leyenda=True)
        fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105], ticksuffix="%", showgrid=False,
                                      title_text="% acumulado"))
        return fig
    if tipo == "🍭 Paleta (lollipop)":
        fig = go.Figure()
        for e_, v_ in zip(et, va):
            fig.add_shape(type="line", x0=0, x1=v_, y0=e_, y1=e_, line=dict(color=GRIS, width=2))
        fig.add_scatter(x=va, y=et, mode="markers+text", text=txt, textposition="middle right",
                        marker=dict(size=14, color=AZUL), hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>", cliponaxis=False)
        _base(fig, alto or max(240, 28 * len(et) + 80), g["titulo"])
        fig.update_yaxes(autorange="reversed")
        return fig
    if tipo == "📶 Barras horizontales":
        if pct_:
            return grafico_pregunta(g, alto)
        return barras_h(et, va, g["titulo"], alto=alto, formato="%{x:,.2f}")
    if tipo in ("📈 Línea", "🏔️ Área"):
        fig = go.Figure(go.Scatter(x=et, y=va, mode="lines+markers+text", text=txt if len(va) <= 24 else None,
                                   textposition="top center", line=dict(color=AZUL, width=2.5, shape="spline", smoothing=0.6),
                                   fill="tozeroy" if tipo == "🏔️ Área" else None, fillcolor="rgba(37,125,224,.15)",
                                   marker=dict(size=7, color=AZUL), hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>"))
        return _base(fig, alto or 340, g["titulo"])
    positivos = [(e, v) for e, v in zip(et, va) if pd.notna(v) and v > 0]
    if not positivos:
        return grafico_pregunta(g, alto)
    e2, v2 = [e for e, _ in positivos], [v for _, v in positivos]
    colores = [SERIES[i % len(SERIES)] for i in range(len(e2))]
    if tipo == "🍩 Dona":
        fig = go.Figure(go.Pie(labels=e2, values=v2, hole=0.55, sort=False, textinfo="label+percent",
                               marker=dict(colors=colores, line=dict(color=SEPARADOR, width=2)),
                               hovertemplate="%{label}<br>%{value:,.2f} (%{percent})<extra></extra>"))
        return _base(fig, alto or 380, g["titulo"], leyenda=len(e2) <= 8)
    if tipo == "🕸️ Radar":
        fig = go.Figure(go.Scatterpolar(r=v2 + v2[:1], theta=e2 + e2[:1], fill="toself", line=dict(color=AZUL),
                                        text=[_n(v) for v in v2 + v2[:1]], hovertemplate="%{theta}<br>%{r:,.2f}<extra></extra>"))
        _base(fig, alto or 400, g["titulo"])
        fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(gridcolor=GRILLA)))
        return fig
    if tipo == "🌀 Barras polares":
        fig = go.Figure(go.Barpolar(r=v2, theta=e2, marker_color=colores, hovertemplate="%{theta}<br>%{r:,.2f}<extra></extra>"))
        _base(fig, alto or 400, g["titulo"])
        fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)"))
        return fig
    if tipo == "☀️ Sunburst":
        fig = go.Figure(go.Sunburst(labels=e2, parents=[""] * len(e2), values=v2, marker=dict(colors=colores),
                                    texttemplate="<b>%{label}</b><br>%{percentRoot:.1%}",
                                    hovertemplate="%{label}<br>%{value:,.2f}<extra></extra>"))
        return _base(fig, alto or 400, g["titulo"])
    if tipo == "🧩 Mapa de árbol":
        fig = go.Figure(go.Treemap(labels=e2, parents=[""] * len(e2), values=v2, marker=dict(colors=colores),
                                   texttemplate="<b>%{label}</b><br>%{value:,.0f}<br>%{percentRoot:.1%}",
                                   hovertemplate="%{label}<br>%{value:,.2f}<extra></extra>"))
        return _base(fig, alto or 380, g["titulo"])
    if tipo == "🔻 Embudo":
        orden = sorted(zip(e2, v2), key=lambda x: -x[1])
        fig = go.Figure(go.Funnel(y=[e for e, _ in orden], x=[v for _, v in orden], textinfo="value+percent initial",
                                  marker=dict(color=[SERIES[i % len(SERIES)] for i in range(len(orden))])))
        return _base(fig, alto or max(300, 34 * len(orden) + 60), g["titulo"])
    return grafico_pregunta(g, alto)


# ── Cambiar el tipo de los gráficos automáticos del Dashboard ──────────────────────────────────────────────
TIPOS_CATEGORIA = TIPOS_RESPUESTA[:-1]          # todos menos «Solo tabla»
TIPOS_DISTRIBUCION = ["✨ Automático", "📦 Caja y bigotes", "🎻 Violín", "📈 Curva acumulada"]
TIPOS_DISPERSION = ["✨ Automático", "🌡️ Mapa de densidad"]
TIPOS_CORRELACION = ["✨ Automático", "📶 Pares más relacionados"]


def grafico_distribucion(s: pd.Series, tipo: str, titulo=None, alto=340):
    """Otra forma de ver la distribución de una columna numérica (el histograma es la automática)."""
    s = s.dropna()
    nombre = str(s.name)
    if tipo == "📦 Caja y bigotes":
        fig = go.Figure(go.Box(x=s, name=nombre, marker_color=AZUL, boxmean=True, orientation="h"))
        fig.update_xaxes(title_text=nombre)
        fig.update_yaxes(showticklabels=False)
    elif tipo == "🎻 Violín":
        fig = go.Figure(go.Violin(x=s, name=nombre, line_color=AZUL, box_visible=True, meanline_visible=True,
                                  orientation="h", points=False))
        fig.update_xaxes(title_text=nombre)
        fig.update_yaxes(showticklabels=False)
    else:  # curva acumulada: qué parte de los registros queda bajo cada valor
        v = np.sort(s.to_numpy())
        if len(v) > 2000:
            v = v[np.linspace(0, len(v) - 1, 2000).astype(int)]
        fig = go.Figure(go.Scatter(x=v, y=np.linspace(0, 100, len(v)), mode="lines", line=dict(color=AZUL, width=2.5),
                                   hovertemplate="%{x:,.2f}<br>%{y:.0f}% de los registros<extra></extra>"))
        fig.update_xaxes(title_text=nombre)
        fig.update_yaxes(title_text="% de registros (acumulado)", range=[0, 102])
    return _base(fig, alto, titulo)


def densidad_xy(df: pd.DataFrame, x, y, titulo=None, alto=420):
    """Mapa de densidad: dónde se juntan más registros al cruzar dos columnas numéricas."""
    d = df[[x, y]].dropna()
    fig = go.Figure(go.Histogram2d(x=d[x], y=d[y], nbinsx=30, nbinsy=30, colorscale="Blues",
                                   colorbar=dict(title=dict(text="Registros", font=dict(size=11)), thickness=10),
                                   hovertemplate=f"{x}: %{{x}}<br>{y}: %{{y}}<br>%{{z}} registros<extra></extra>"))
    fig.update_xaxes(title_text=x)
    fig.update_yaxes(title_text=y)
    return _base(fig, alto, titulo or f"Dónde se concentran los registros: {x} vs {y}")


def pares_correlacion(pares, titulo=None, maximo=10):
    """Barras con los pares de columnas más relacionados (r de Pearson, verde si suben juntas, rojo si no)."""
    pares = list(pares)[:maximo]
    et = [f"{a} ↔ {b}" for a, b, _ in pares][::-1]
    va = [r for _, _, r in pares][::-1]
    fig = go.Figure(go.Bar(y=et, x=va, orientation="h", marker_color=["#1a8f5a" if r >= 0 else "#c53030" for r in va],
                           text=[f"{r:+.2f}".replace(".", ",") for r in va], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}<br>r = %{x:.2f}<extra></extra>"))
    fig.update_xaxes(range=[-1.15, 1.15], title_text="Correlación (r)")
    return _base(fig, max(240, 30 * len(et) + 90), titulo or "Pares de columnas más relacionados")
