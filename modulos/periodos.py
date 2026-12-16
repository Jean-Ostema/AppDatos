"""Comparación entre periodos (mes, trimestre o año) con la variación explicada por segmento."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .analisis import fmt, pct

AGREGACIONES = ["Suma", "Promedio", "Conteo de filas"]
NIVELES = ["mes", "trimestre", "año"]


def clave_periodo(s: pd.Series, nivel: str) -> pd.Series:
    if nivel == "año":
        return s.dt.year.astype("Int64").astype(str)
    if nivel == "trimestre":
        return s.dt.year.astype("Int64").astype(str) + "-T" + s.dt.quarter.astype("Int64").astype(str)
    return s.dt.strftime("%Y-%m")


def _agregar(g, metrica, agg):
    if agg == "Conteo de filas":
        return g.size()
    if agg == "Promedio":
        return g[metrica].mean()
    return g[metrica].sum()


def _total(sub, metrica, agg) -> float:
    if not len(sub):
        return 0.0
    if agg == "Conteo de filas":
        return float(len(sub))
    return float(sub[metrica].mean() if agg == "Promedio" else sub[metrica].sum())


def serie(df, fecha, metrica, agg="Suma", nivel="mes") -> pd.DataFrame:
    d = df.dropna(subset=[fecha]).copy()
    d["_periodo"] = clave_periodo(d[fecha], nivel)
    s = _agregar(d.groupby("_periodo"), metrica, agg)
    return s.rename("valor").reset_index().rename(columns={"_periodo": "periodo"}).sort_values("periodo")


def periodos_disponibles(df, fecha, nivel):
    return sorted(clave_periodo(df[fecha].dropna(), nivel).unique().tolist())


def periodo_anio_anterior(p: str, nivel: str):
    if nivel == "año":
        return str(int(p) - 1)
    anio, resto = p.split("-", 1)
    return f"{int(anio) - 1}-{resto}"


def comparar(df, fecha, metrica, agg, nivel, actual, anterior, dimension=None) -> dict:
    d = df.dropna(subset=[fecha]).copy()
    d["_periodo"] = clave_periodo(d[fecha], nivel)
    a, b = d[d["_periodo"] == actual], d[d["_periodo"] == anterior]
    va, vb = _total(a, metrica, agg), _total(b, metrica, agg)
    delta = va - vb
    var = (delta / abs(vb)) if vb else np.nan
    nombre = {"Conteo de filas": "El número de registros", "Promedio": f"El promedio de {metrica}",
              "Suma": f"La suma de {metrica}"}[agg]
    direccion = "subió" if delta > 0 else ("bajó" if delta < 0 else "se mantuvo")
    texto = f"{nombre} {direccion}"
    if delta:
        texto += f" {pct(abs(var)) if pd.notna(var) else ''} (de {fmt(vb)} en {anterior} a {fmt(va)} en {actual}; diferencia {'+' if delta > 0 else '−'}{fmt(abs(delta))})."
    else:
        texto += f" en {fmt(va)}."
    tabla = None
    if dimension:
        ga = _agregar(a.groupby(dimension), metrica, agg).rename(actual)
        gb = _agregar(b.groupby(dimension), metrica, agg).rename(anterior)
        tabla = pd.concat([gb, ga], axis=1).fillna(0)
        tabla["Diferencia"] = tabla[actual] - tabla[anterior]
        tabla["Variación %"] = np.where(tabla[anterior] != 0, tabla["Diferencia"] / tabla[anterior].abs(), np.nan)
        if agg != "Promedio" and delta:
            tabla["Aporte a la variación"] = tabla["Diferencia"] / delta
        tabla = tabla.reindex(tabla["Diferencia"].abs().sort_values(ascending=False).index).reset_index()
        tabla = tabla.rename(columns={"index": dimension})
        top = tabla.head(2)
        if delta and len(top):
            partes = []
            for _, r in top.iterrows():
                verbo = "la subida" if r["Diferencia"] >= 0 else "la caída"
                partes.append(f"{verbo} de «{r[dimension]}» ({'+' if r['Diferencia'] >= 0 else '−'}{fmt(abs(r['Diferencia']))})")
            texto += " Lo que más explica el cambio es " + " y ".join(partes) + "."
    return dict(actual=actual, anterior=anterior, valor_actual=va, valor_anterior=vb, diferencia=delta, variacion=var,
                texto=texto, tabla=tabla, n_actual=len(a), n_anterior=len(b))


def comparacion_automatica(df, fecha, metrica, dimension=None, agg="Suma"):
    """Último periodo completo disponible vs. el anterior, al nivel más útil (mes si hay 2+ meses)."""
    for nivel in ("mes", "trimestre", "año"):
        ps = periodos_disponibles(df, fecha, nivel)
        if len(ps) >= 2:
            return nivel, comparar(df, fecha, metrica, agg, nivel, ps[-1], ps[-2], dimension)
    return None, None
