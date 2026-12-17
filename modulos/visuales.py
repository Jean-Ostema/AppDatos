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
    "📋 Tabla / matriz":        dict(eje=True, valor=True, leyenda="opcional", ayuda="Los números en una tabla; con leyenda se arma una matriz."),
}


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
        cols = [c for c in (v.get("eje"), v.get("valor"), v.get("leyenda")) if c]
        return d[cols].dropna(subset=[v["eje"], v["valor"]])
    if t.get("solo_columna") or not t.get("eje") and not t.get("mapa"):
        if t.get("solo_columna"):
            return d[[v["valor"]]].dropna()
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
