"""Gráficos personalizados al estilo Power BI: el usuario elige el tipo de visual, los campos, el cálculo y los filtros.

Cada visual es un dict (JSON) para poder guardarlo en el proyecto:
    {id, tipo, titulo, eje, periodo, valor, calculo, leyenda, top, filtros: [{columna, valores}], ancho}
"""
from __future__ import annotations

import uuid

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from . import graficos as gr
from . import mapas
from .analisis import columnas_fecha, fmt, metricas

CALCULOS = {"Suma": "sum", "Promedio": "mean", "Conteo de filas": "size", "Valores distintos": "nunique",
            "Mínimo": "min", "Máximo": "max", "Mediana": "median"}
PERIODOS = {"Año": "Y", "Trimestre": "Q", "Mes": "M", "Semana": "W", "Día": "D"}

# Qué pide cada tipo: eje (categoría o fecha), valor (número), leyenda (segunda categoría), xy (dos números)
TIPOS = {
    "📊 Columnas":              dict(eje=True, valor=True, leyenda="opcional", ayuda="Compara un valor entre categorías."),
    "📶 Barras horizontales":   dict(eje=True, valor=True, leyenda="opcional", ayuda="Igual que columnas; mejor con nombres largos o rankings."),
    "🧱 Columnas apiladas":     dict(eje=True, valor=True, leyenda="sí", ayuda="Muestra el total y cómo se reparte por una segunda categoría."),
    "📈 Líneas":                dict(eje=True, valor=True, leyenda="opcional", ayuda="Evolución en el tiempo (elige una fecha como eje)."),
    "🏔️ Área":                  dict(eje=True, valor=True, leyenda="opcional", ayuda="Evolución en el tiempo con el volumen relleno."),
    "🍩 Dona":                  dict(eje=True, valor=True, leyenda="no", ayuda="Partes de un total. Úsala con pocas categorías (hasta 6)."),
    "🔵 Dispersión":            dict(xy=True, leyenda="opcional", ayuda="Relación entre dos números (cada punto es una fila)."),
    "📉 Histograma":            dict(valor=True, solo_columna=True, leyenda="no", ayuda="Cómo se distribuye un número."),
    "🟦 Matriz de calor":       dict(eje=True, valor=True, leyenda="sí", ayuda="Cruza dos categorías; el color indica el valor."),
    "🌍 Mapa":                  dict(valor=True, mapa=True, leyenda="no", ayuda="Valor por país o puntos por coordenadas."),
    "🔢 Tarjeta (KPI)":         dict(valor=True, leyenda="no", ayuda="Un solo número grande, como en Power BI."),
    "⏱️ Velocímetro":           dict(valor=True, leyenda="no", gauge=True,
                                     ayuda="Un número contra una meta, como el velocímetro de un auto."),
    "🌊 Cascada":               dict(eje=True, valor=True, leyenda="no",
                                     ayuda="Cómo cada categoría suma (o resta) hasta llegar al total."),
    "📐 Pareto":                dict(eje=True, valor=True, leyenda="no",
                                     ayuda="Barras de mayor a menor y la línea del % acumulado: qué pocos explican la mayoría (80/20)."),
    "🔻 Embudo":                dict(eje=True, valor=True, leyenda="no", ayuda="Etapas que se van achicando (por ejemplo, de visitas a ventas)."),
    "🧩 Mapa de árbol":         dict(eje=True, valor=True, leyenda="opcional",
                                     ayuda="Rectángulos del tamaño de cada valor; con leyenda, agrupados por ella."),
    "☀️ Sunburst":              dict(eje=True, valor=True, leyenda="sí",
                                     ayuda="Anillos: el centro es el eje y el anillo de afuera la leyenda (jerarquía)."),
    "🕸️ Radar":                 dict(eje=True, valor=True, leyenda="opcional",
                                     ayuda="Compara varias categorías en forma de telaraña; con leyenda, una figura por grupo."),
    "🍭 Paleta (lollipop)":     dict(eje=True, valor=True, leyenda="no", ayuda="Como barras, pero más limpio: un punto por categoría."),
    "🌀 Barras polares":        dict(eje=True, valor=True, leyenda="no", ayuda="Barras en círculo: llamativo para pocas categorías."),
    "🔀 Sankey (flujos)":       dict(eje=True, valor=True, leyenda="sí",
                                     ayuda="Flujos desde el eje hacia la leyenda (por ejemplo, de región a producto)."),
    "🫧 Burbujas":              dict(xy=True, leyenda="opcional", burbuja=True,
                                     ayuda="Como dispersión, pero el tamaño de cada punto muestra un tercer número."),
    "📦 Caja y bigotes":        dict(valor=True, solo_columna=True, dist=True, leyenda="no",
                                     ayuda="Mediana, cuartiles y atípicos de un número; puedes compararlo por grupo."),
    "🎻 Violín":                dict(valor=True, solo_columna=True, dist=True, leyenda="no",
                                     ayuda="Como la caja, pero muestra la forma completa de la distribución por grupo."),
    "📋 Tabla / matriz":        dict(eje=True, valor=True, leyenda="opcional", ayuda="Los números en una tabla; con leyenda se arma una matriz."),
}


def familia(tipo: str) -> str:
    """Grupo de tipos que usan los mismos campos (para cambiar de tipo sin volver a elegir campos)."""
    t = TIPOS[tipo]
    if t.get("mapa"):
        return "mapa"
    if t.get("xy"):
        return "xy"
    if t.get("solo_columna"):
        return "distribucion"
    if t.get("eje"):
        return "eje"
    return "numero"


def compatibles(df: pd.DataFrame, v: dict) -> list[str]:
    """Tipos a los que se puede cambiar este gráfico manteniendo sus campos."""
    fam = familia(v["tipo"])
    destino = {"eje": ("eje", "numero"), "xy": ("xy",), "distribucion": ("distribucion",), "numero": ("numero",),
               "mapa": ("mapa", "numero")}[fam]
    if fam == "numero" and v.get("eje"):
        destino = ("eje", "numero")
    out = []
    for t in TIPOS:
        if familia(t) not in destino:
            continue
        w = dict(v, tipo=t)
        if TIPOS[t].get("leyenda") == "no":
            w["leyenda"] = None
        if valido(df, w) is None:
            out.append(t)
    return out or [v["tipo"]]


def nuevo(tipo: str, **campos) -> dict:
    v = dict(id=uuid.uuid4().hex[:8], tipo=tipo, titulo="", eje=None, periodo="Mes", valor=None, calculo="Suma",
             leyenda=None, top=10, filtros=[], ancho="Mitad")
    v.update(campos)
    return v


def campos(df: pd.DataFrame) -> dict:
    """Columnas que sirven para cada rol."""
    fechas = columnas_fecha(df)
    nums = metricas(df)
    cats = [c for c in df.columns if c not in fechas and c not in nums and 1 < df[c].nunique(dropna=True) <= 500]
    # números con pocos valores (año, trimestre) también sirven como categoría
    cats += [c for c in nums if df[c].nunique() <= 30 and c not in cats]
    return dict(fechas=fechas, numeros=nums, categorias=cats, ejes=fechas + cats,
                filtrables=[c for c in df.columns if c not in fechas and 1 < df[c].nunique(dropna=True) <= 300])


def aplicar_filtros(df: pd.DataFrame, filtros: list[dict]) -> pd.DataFrame:
    for f in filtros or []:
        if f.get("columna") in df.columns and f.get("valores"):
            df = df[df[f["columna"]].astype(str).isin([str(x) for x in f["valores"]])]
    return df


def _eje_serie(df: pd.DataFrame, v: dict) -> pd.Series:
    s = df[v["eje"]]
    if pd.api.types.is_datetime64_any_dtype(s):
        per = s.dt.to_period(PERIODOS.get(v.get("periodo") or "Mes", "M"))
        return per.astype(str).where(s.notna())
    return s.astype(str).where(s.notna())


def _agregar(df: pd.DataFrame, por: list, v: dict) -> pd.DataFrame:
    calc = CALCULOS.get(v.get("calculo") or "Suma", "sum")
    if calc == "size" or not v.get("valor"):
        out = df.groupby(por, dropna=True).size().reset_index(name="valor")
    else:
        out = df.groupby(por, dropna=True)[v["valor"]].agg(calc).reset_index(name="valor")
    return out


def etiqueta_valor(v: dict) -> str:
    if (v.get("calculo") == "Conteo de filas") or not v.get("valor"):
        return "Filas"
    return f"{v['calculo']} de {v['valor']}"


def titulo_auto(v: dict) -> str:
    if v.get("titulo"):
        return v["titulo"]
    t = TIPOS.get(v["tipo"], {})
    base = etiqueta_valor(v)
    if t.get("xy"):
        return f"{v.get('valor')} frente a {v.get('eje')}"
    if t.get("solo_columna"):
        return f"Distribución de {v.get('valor')}"
    if v.get("eje"):
        base += f" por {v['eje']}"
    if v.get("leyenda"):
        base += f" y {v['leyenda']}"
    return base


def calcular(df: pd.DataFrame, v: dict) -> pd.DataFrame:
    """Datos agregados del visual (lo que se dibuja y lo que se descarga)."""
    d = aplicar_filtros(df, v.get("filtros"))
    t = TIPOS[v["tipo"]]
    if t.get("xy"):
        cols = list(dict.fromkeys(c for c in (v.get("eje"), v.get("valor"), v.get("leyenda"), v.get("tamano")) if c))
        return d[cols].dropna(subset=[v["eje"], v["valor"]])
    if t.get("solo_columna") or not t.get("eje") and not t.get("mapa"):
        if t.get("solo_columna"):
            cols = list(dict.fromkeys(c for c in (v.get("grupo") if t.get("dist") else None, v["valor"]) if c))
            return d[cols].dropna()
        calc = CALCULOS.get(v.get("calculo") or "Suma", "sum")
        val = len(d) if calc == "size" or not v.get("valor") else d[v["valor"]].agg(calc)
        return pd.DataFrame({"valor": [val], "filas": [len(d)]})
    if t.get("mapa"):
        geo = mapas.detectar(d)
        if geo.get("pais"):
            col = v.get("valor")
            dd = d.assign(_v=1 if not col or v.get("calculo") == "Conteo de filas" else d[col])
            dd["iso3"] = dd[geo["pais"]].map(mapas.iso3)
            calc = CALCULOS.get(v.get("calculo") or "Suma", "sum")
            calc = "sum" if calc == "size" else calc
            g = dd.dropna(subset=["iso3"]).groupby("iso3").agg(pais=(geo["pais"], "first"), valor=("_v", calc)).reset_index()
            return g.sort_values("valor", ascending=False)
        if geo.get("lat") and geo.get("lon"):
            cols = [geo["lat"], geo["lon"]] + [c for c in (v.get("valor"), geo.get("ciudad")) if c]
            return d[list(dict.fromkeys(cols))]
        return pd.DataFrame()
    dd = d.assign(_eje=_eje_serie(d, v))
    por = ["_eje"] + ([v["leyenda"]] if v.get("leyenda") and t.get("leyenda") != "no" else [])
    if len(por) > 1:
        dd[v["leyenda"]] = dd[v["leyenda"]].astype(str)
    g = _agregar(dd, por, v).rename(columns={"_eje": v["eje"]})
    es_tiempo = v["eje"] in columnas_fecha(df) or v["tipo"] in ("📈 Líneas", "🏔️ Área")
    if es_tiempo:
        g = g.sort_values(v["eje"])
    else:
        # Top N categorías del eje según el total
        tot = g.groupby(v["eje"])["valor"].sum().sort_values(ascending=False)
        top = int(v.get("top") or 0)
        if top and len(tot) > top:
            g = g[g[v["eje"]].isin(tot.index[:top])]
        orden = {k: i for i, k in enumerate(tot.index)}
        g = g.sort_values(v["eje"], key=lambda s: s.map(orden))
    return g.reset_index(drop=True)


def figura(df: pd.DataFrame, v: dict, alto: int = 360):
    """Devuelve ("plotly", fig), ("tarjeta", dict), ("tabla", DataFrame) o ("vacio", mensaje)."""
    t = TIPOS[v["tipo"]]
    try:
        g = calcular(df, v)
    except Exception as e:  # noqa: BLE001
        return "vacio", f"No se pudo calcular este gráfico: {e}"
    titulo = titulo_auto(v)
    if g.empty:
        return "vacio", "No hay datos con estos filtros."
    etq = etiqueta_valor(v)
    tipo = v["tipo"]
    ley = v.get("leyenda") if t.get("leyenda") != "no" else None

    if tipo == "🔢 Tarjeta (KPI)":
        return "tarjeta", dict(valor=g["valor"].iloc[0], filas=int(g["filas"].iloc[0]), etiqueta=titulo)
    especial = _figura_extra(df, v, g, titulo, etq, alto)
    if especial is not None:
        return "plotly", especial
    if tipo == "📋 Tabla / matriz":
        if ley:
            m = g.pivot_table(index=v["eje"], columns=ley, values="valor", aggfunc="sum", sort=False)
            m["Total"] = m.sum(axis=1)
            return "tabla", m.reset_index()
        return "tabla", g.rename(columns={"valor": etq})

    fig = go.Figure()
    if tipo in ("📊 Columnas", "📶 Barras horizontales", "🧱 Columnas apiladas"):
        horiz = tipo == "📶 Barras horizontales"
        grupos = [(None, g)] if not ley else list(g.groupby(ley, sort=False))
        colores = gr.colores_para(g[ley]) if ley else {}
        for nombre_g, sub in grupos:
            x, y = (sub["valor"], sub[v["eje"]].astype(str)) if horiz else (sub[v["eje"]].astype(str), sub["valor"])
            fig.add_bar(x=x, y=y, orientation="h" if horiz else "v", name=str(nombre_g) if ley else etq,
                        marker_color=colores.get(str(nombre_g), gr.AZUL) if ley else gr.AZUL,
                        hovertemplate=(f"{nombre_g}<br>" if ley else "") + ("%{y}<br>%{x:,.2f}" if horiz else "%{x}<br>%{y:,.2f}")
                        + "<extra></extra>")
        fig.update_layout(barmode="stack" if tipo == "🧱 Columnas apiladas" else "group")
        if horiz:
            fig.update_yaxes(autorange="reversed")
        if not ley and len(g) <= 15:
            fig.update_traces(text=[gr._n(x) for x in g["valor"]], textposition="outside", cliponaxis=False)
    elif tipo in ("📈 Líneas", "🏔️ Área"):
        grupos = [(None, g)] if not ley else list(g.groupby(ley, sort=False))
        colores = gr.colores_para(g[ley]) if ley else {}
        for nombre_g, sub in grupos:
            col = colores.get(str(nombre_g), gr.AZUL) if ley else gr.AZUL
            fig.add_scatter(x=sub[v["eje"]].astype(str), y=sub["valor"], mode="lines+markers", name=str(nombre_g) if ley else etq,
                            line=dict(color=col, width=2), marker=dict(size=8, color=col, line=dict(color=gr.SEPARADOR, width=1)),
                            fill=("tozeroy" if not ley else "tonexty") if tipo == "🏔️ Área" else None,
                            stackgroup="a" if (tipo == "🏔️ Área" and ley) else None,
                            hovertemplate=(f"{nombre_g}<br>" if ley else "") + "%{x}<br>%{y:,.2f}<extra></extra>")
    elif tipo == "🍩 Dona":
        colores = gr.colores_para(g[v["eje"]])
        fig = go.Figure(go.Pie(labels=g[v["eje"]].astype(str), values=g["valor"], hole=0.55, sort=False,
                               marker=dict(colors=[colores.get(str(e), gr.GRIS) for e in g[v["eje"]]],
                                           line=dict(color=gr.SEPARADOR, width=2)),
                               textinfo="percent", hovertemplate="%{label}<br>%{value:,.2f} (%{percent})<extra></extra>"))
        tot = g["valor"].sum()
        fig.add_annotation(text=f"<b>{fmt(tot, 0) if abs(tot) >= 100 else fmt(tot)}</b><br>total", showarrow=False, font=dict(size=14))
        gr._base(fig, alto, titulo, leyenda=True)
        fig.update_layout(legend=dict(orientation="v", x=1, y=0.5))
        return "plotly", fig
    elif tipo == "🔵 Dispersión":
        d = g if len(g) <= 5000 else g.sample(5000, random_state=0)
        if ley:
            colores = gr.colores_para(d[ley].astype(str))
            for nombre_g, sub in d.groupby(d[ley].astype(str)):
                fig.add_scatter(x=sub[v["eje"]], y=sub[v["valor"]], mode="markers", name=nombre_g,
                                marker=dict(size=8, color=colores.get(nombre_g, gr.GRIS), opacity=0.8,
                                            line=dict(color=gr.SEPARADOR, width=1)))
        else:
            fig.add_scatter(x=d[v["eje"]], y=d[v["valor"]], mode="markers", name="filas",
                            marker=dict(size=8, color=gr.AZUL, opacity=0.7, line=dict(color=gr.SEPARADOR, width=1)))
        fig.update_xaxes(title_text=v["eje"])
        fig.update_yaxes(title_text=v["valor"])
    elif tipo == "📉 Histograma":
        return "plotly", gr.histograma(g[v["valor"]], titulo, alto=alto)
    elif tipo == "🟦 Matriz de calor":
        m = g.pivot_table(index=ley, columns=v["eje"], values="valor", aggfunc="sum", sort=False)
        fig = go.Figure(go.Heatmap(z=m.values, x=[str(c) for c in m.columns], y=[str(i) for i in m.index], xgap=2, ygap=2,
                                   colorscale=[[i / 4, c] for i, c in enumerate(gr.SECUENCIAL)],
                                   colorbar=dict(thickness=10, len=0.7, tickformat="~s"),
                                   hovertemplate="%{y} × %{x}<br>%{z:,.2f}<extra></extra>"))
    elif tipo == "🌍 Mapa":
        if "iso3" in g.columns:
            return "plotly", gr.mapa_paises(g, etq, titulo, alto=alto + 40)
        geo = mapas.detectar(g)
        return "plotly", gr.mapa_puntos(g, geo["lat"], geo["lon"], v.get("valor"), geo.get("ciudad"), titulo, alto=alto + 40)
    gr._base(fig, alto, titulo, leyenda=bool(ley))
    eje_n = f"{v['eje']} (por {v.get('periodo', 'Mes').lower()})" if v.get("eje") in columnas_fecha(df) else v.get("eje")
    if tipo == "📶 Barras horizontales":
        fig.update_xaxes(title_text=etq)
        fig.update_yaxes(title_text=eje_n)
    elif tipo in ("📊 Columnas", "🧱 Columnas apiladas", "📈 Líneas", "🏔️ Área"):
        fig.update_xaxes(title_text=eje_n)
        fig.update_yaxes(title_text=etq)
    elif tipo == "🟦 Matriz de calor":
        fig.update_xaxes(title_text=eje_n)
        fig.update_yaxes(title_text=ley)
    return "plotly", fig


EXTRA = ("⏱️ Velocímetro", "🌊 Cascada", "📐 Pareto", "🔻 Embudo", "🧩 Mapa de árbol", "☀️ Sunburst", "🕸️ Radar",
         "🍭 Paleta (lollipop)", "🌀 Barras polares", "🔀 Sankey (flujos)", "🫧 Burbujas", "📦 Caja y bigotes", "🎻 Violín")


def _figura_extra(df: pd.DataFrame, v: dict, g: pd.DataFrame, titulo: str, etq: str, alto: int):
    """Tipos de gráfico avanzados. Devuelve la figura o None si el tipo no es de esta lista."""
    tipo = v["tipo"]
    if tipo not in EXTRA:
        return None
    eje, ley = v.get("eje"), v.get("leyenda")
    colores = gr.SERIES

    def ejes(fig, x, y):
        fig.update_xaxes(title_text=x)
        fig.update_yaxes(title_text=y)
        return fig

    if tipo == "⏱️ Velocímetro":
        val = float(g["valor"].iloc[0])
        meta = v.get("meta")
        if not meta:
            col = v.get("valor")
            meta = float(df[col].max()) if (col and v.get("calculo") in ("Promedio", "Mediana", "Mínimo", "Máximo")) else abs(val) * 1.25 or 1
        fig = go.Figure(go.Indicator(mode="gauge+number+delta", value=val, number=dict(valueformat=",.2f"),
                                     delta=dict(reference=float(meta), valueformat=",.2f"),
                                     gauge=dict(axis=dict(range=[0, max(float(meta), val) * 1.05]), bar=dict(color=gr.AZUL),
                                                steps=[dict(range=[0, float(meta) * 0.6], color="#fde2e1"),
                                                       dict(range=[float(meta) * 0.6, float(meta) * 0.9], color="#fef3c7"),
                                                       dict(range=[float(meta) * 0.9, max(float(meta), val) * 1.05], color="#dcfce7")],
                                                threshold=dict(line=dict(color="#c53030", width=3), value=float(meta)))))
        return gr._base(fig, alto, f"{titulo}<br><sup>Meta: {fmt(float(meta))}</sup>")
    if tipo == "🫧 Burbujas":
        d = g if len(g) <= 3000 else g.sample(3000, random_state=0)
        tam = v.get("tamano")
        size = (d[tam].abs() / max(d[tam].abs().max(), 1e-9) * 45 + 6) if tam and tam in d else 12
        fig = go.Figure()
        grupos = [(None, d)] if not ley else list(d.groupby(d[ley].astype(str)))
        for i, (n_, sub) in enumerate(grupos):
            sz = size if isinstance(size, int) else size.loc[sub.index]
            fig.add_scatter(x=sub[eje], y=sub[v["valor"]], mode="markers", name=str(n_) if ley else "filas",
                            marker=dict(size=sz, color=colores[i % len(colores)], opacity=0.6, line=dict(color=gr.SEPARADOR, width=1)),
                            hovertemplate=f"{eje}: %{{x:,.2f}}<br>{v['valor']}: %{{y:,.2f}}<extra></extra>")
        gr._base(fig, alto, titulo + (f"<br><sup>Tamaño de la burbuja: {tam}</sup>" if tam else ""), leyenda=bool(ley))
        return ejes(fig, eje, v["valor"])
    if tipo in ("📦 Caja y bigotes", "🎻 Violín"):
        col, grupo = v["valor"], v.get("grupo")
        fig = go.Figure()
        grupos = [(col, g)] if not grupo else list(g.groupby(g[grupo].astype(str)))
        for i, (n_, sub) in enumerate(grupos):
            c_ = colores[i % len(colores)]
            if tipo == "📦 Caja y bigotes":
                fig.add_box(y=sub[col], name=str(n_), marker_color=c_, boxmean=True)
            else:
                fig.add_violin(y=sub[col], name=str(n_), line_color=c_, box_visible=True, meanline_visible=True)
        gr._base(fig, alto, titulo)
        return ejes(fig, grupo or "", col)
    if g.empty or not eje:
        return None
    et, va = g[eje].astype(str).tolist(), g["valor"].tolist()
    txt = [gr._n(x) for x in va]
    if tipo == "🌊 Cascada":
        fig = go.Figure(go.Waterfall(x=et + ["Total"], y=va + [None], measure=["relative"] * len(va) + ["total"],
                                     text=txt + [gr._n(sum(va))], textposition="outside",
                                     connector=dict(line=dict(color=gr.LINEA_EJE)),
                                     increasing=dict(marker=dict(color="#1a8f5a")), decreasing=dict(marker=dict(color="#c53030")),
                                     totals=dict(marker=dict(color=gr.AZUL_OSCURO))))
        gr._base(fig, alto, titulo)
        return ejes(fig, eje, etq)
    if tipo == "📐 Pareto":
        o = g.sort_values("valor", ascending=False)
        acum = o["valor"].cumsum() / o["valor"].sum() * 100
        fig = go.Figure()
        fig.add_bar(x=o[eje].astype(str), y=o["valor"], name=etq, marker_color=gr.AZUL, text=[gr._n(x) for x in o["valor"]],
                    textposition="outside", cliponaxis=False)
        fig.add_scatter(x=o[eje].astype(str), y=acum, name="% acumulado", yaxis="y2", mode="lines+markers+text",
                        text=[f"{x:.0f}%" for x in acum], textposition="top center", line=dict(color="#f47230", width=2))
        fig.add_hline(y=80, line_dash="dot", line_color="#c53030", yref="y2")
        gr._base(fig, alto, titulo, leyenda=True)
        fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105], ticksuffix="%", showgrid=False,
                                      title_text="% acumulado"))
        return ejes(fig, eje, etq)
    if tipo == "🔻 Embudo":
        o = g.sort_values("valor", ascending=False)
        fig = go.Figure(go.Funnel(y=o[eje].astype(str), x=o["valor"], textinfo="value+percent initial",
                                  marker=dict(color=[colores[i % len(colores)] for i in range(len(o))])))
        gr._base(fig, alto, titulo)
        fig.update_yaxes(title_text=eje)
        return fig
    if tipo in ("🧩 Mapa de árbol", "☀️ Sunburst"):
        gg = g[g["valor"] > 0]
        if ley and ley in gg:
            padres = gg.groupby(ley)["valor"].sum()
            ids = [f"{a}|{b}" for a, b in zip(gg[ley].astype(str), gg[eje].astype(str))] + [str(x) for x in padres.index]
            labels = gg[eje].astype(str).tolist() + [str(x) for x in padres.index]
            parents = gg[ley].astype(str).tolist() + [""] * len(padres)
            vals = gg["valor"].tolist() + padres.tolist()
            kw = dict(ids=ids, labels=labels, parents=parents, values=vals, branchvalues="total")
        else:
            kw = dict(labels=gg[eje].astype(str), parents=[""] * len(gg), values=gg["valor"])
        traza = go.Treemap if tipo == "🧩 Mapa de árbol" else go.Sunburst
        fig = go.Figure(traza(**kw, texttemplate="<b>%{label}</b><br>%{value:,.0f}<br>%{percentRoot:.1%}",
                              marker=dict(colors=[colores[i % len(colores)] for i in range(len(kw["labels"]))]),
                              hovertemplate="%{label}<br>%{value:,.2f}<extra></extra>"))
        return gr._base(fig, alto + 40, f"{titulo}<br><sup>Tamaño: {etq}</sup>")
    if tipo == "🕸️ Radar":
        fig = go.Figure()
        grupos = [(None, g)] if not ley else list(g.groupby(ley, sort=False))
        for i, (n_, sub) in enumerate(grupos):
            r = sub["valor"].tolist()
            th = sub[eje].astype(str).tolist()
            fig.add_scatterpolar(r=r + r[:1], theta=th + th[:1], fill="toself", name=str(n_) if ley else etq,
                                 line=dict(color=colores[i % len(colores)]), opacity=0.75)
        gr._base(fig, alto + 40, f"{titulo}<br><sup>Cada punta: {eje} · distancia al centro: {etq}</sup>", leyenda=bool(ley))
        fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(gridcolor=gr.GRILLA)))
        return fig
    if tipo == "🍭 Paleta (lollipop)":
        fig = go.Figure()
        for e_, v_ in zip(et, va):
            fig.add_shape(type="line", x0=0, x1=v_, y0=e_, y1=e_, line=dict(color=gr.GRIS, width=2))
        fig.add_scatter(x=va, y=et, mode="markers+text", text=txt, textposition="middle right",
                        marker=dict(size=14, color=gr.AZUL), hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>")
        gr._base(fig, max(alto, 26 * len(et) + 80), titulo)
        fig.update_yaxes(autorange="reversed")
        return ejes(fig, etq, eje)
    if tipo == "🌀 Barras polares":
        fig = go.Figure(go.Barpolar(r=va, theta=et, marker_color=[colores[i % len(colores)] for i in range(len(et))],
                                    hovertemplate="%{theta}<br>%{r:,.2f}<extra></extra>"))
        gr._base(fig, alto + 40, f"{titulo}<br><sup>Largo de cada barra: {etq}</sup>")
        fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)"))
        return fig
    if tipo == "🔀 Sankey (flujos)":
        gg = g[g["valor"] > 0]
        izq = gg[eje].astype(str).unique().tolist()
        der = gg[ley].astype(str).unique().tolist()
        nodos = [f"{x}" for x in izq] + [f"{x} " for x in der]
        idx = {n_: i for i, n_ in enumerate(nodos)}
        fig = go.Figure(go.Sankey(node=dict(label=nodos, pad=14, thickness=16,
                                            color=[colores[i % len(colores)] for i in range(len(nodos))]),
                                  link=dict(source=[idx[str(a)] for a in gg[eje]], target=[idx[f"{b} "] for b in gg[ley]],
                                            value=gg["valor"].tolist(), color="rgba(37,125,224,.25)")))
        return gr._base(fig, alto + 60, f"{titulo}<br><sup>Izquierda: {eje} · derecha: {ley} · grosor: {etq}</sup>")
    return None


def valido(df: pd.DataFrame, v: dict) -> str | None:
    """Mensaje si al visual le falta un campo (None si está completo)."""
    t = TIPOS.get(v.get("tipo"))
    if not t:
        return "Tipo de gráfico desconocido."
    if t.get("mapa") and not mapas.hay_mapa(mapas.detectar(df)):
        return "Esta tabla no tiene país ni latitud/longitud para dibujar un mapa."
    if t.get("xy") and not (v.get("eje") and v.get("valor")):
        return "Elige los dos números (eje X y eje Y)."
    if t.get("eje") and not v.get("eje"):
        return "Elige el campo del eje (categoría o fecha)."
    if t.get("valor") and not v.get("valor") and (v.get("calculo") != "Conteo de filas" or t.get("solo_columna")):
        return "Elige el valor numérico o usa «Conteo de filas»."
    if t.get("leyenda") == "sí" and not v.get("leyenda"):
        return "Este tipo necesita una leyenda (segunda categoría)."
    for c in (v.get("eje"), v.get("valor"), v.get("leyenda")):
        if c and c not in df.columns:
            return f"La columna «{c}» ya no existe en la tabla."
    return None


def formato_tarjeta(valor) -> str:
    return fmt(valor)
