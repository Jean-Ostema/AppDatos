"""Motor de análisis: perfil de columnas, estadísticas y hallazgos para el informe y el dashboard.

Fórmulas (las mismas del Lab 1, Etapa 2):
- Desviación estándar muestral (n-1) y percentiles con interpolación lineal.
- Atípicos con la regla IQR: fuera de Q1 - 1,5·IQR y Q3 + 1,5·IQR.
- Eta cuadrado (η²) = suma de cuadrados entre segmentos / suma de cuadrados total.
- Correlación de Pearson; pares fuertes cuando |r| >= 0,7.
- Coeficiente de variación (CV) = desviación estándar / promedio.
- Asimetría (skewness) ajustada de pandas; asimétrica cuando |asimetría| > 1.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .limpieza import tipo_columna

_ID = re.compile(r"(^id$|^id_|_id$|\bid\b|codigo|código|^cod_|^nro|^num_|pedido|order(number)?$|rut|dni|telefono|teléfono|email|correo|postal|zip|phone|orderlinenumber|linea_?pedido|^lat$|^lon$|^lng$|latitud|longitud|latitude|longitude)", re.I)


def es_id(df: pd.DataFrame, c: str) -> bool:
    s = df[c]
    if _ID.search(c):
        return True
    if pd.api.types.is_integer_dtype(s) and len(s) > 20 and s.nunique() == len(s):
        return True
    if tipo_columna(s) == "texto" and len(s) > 20 and s.nunique() == len(s):
        return True
    return False


def columnas_numericas(df):
    return [c for c in df.columns if tipo_columna(df[c]) == "número"]


def metricas(df, excluir=()):
    return [c for c in columnas_numericas(df) if c not in excluir and not es_id(df, c) and df[c].nunique() > 1]


def columnas_fecha(df):
    return [c for c in df.columns if tipo_columna(df[c]) == "fecha"]


def candidatas_segmento(df):
    """Texto o enteros con 2 a 12 valores distintos que no sean un ID."""
    out = []
    for c in df.columns:
        t = tipo_columna(df[c])
        n = df[c].nunique(dropna=True)
        if not 2 <= n <= 12 or es_id(df, c):
            continue
        if t == "texto" or (t == "número" and pd.api.types.is_integer_dtype(df[c])):
            out.append(c)
    return out


def eta_cuadrado(df, metrica, segmento):
    d = df[[metrica, segmento]].dropna()
    if d.empty or d[segmento].nunique() < 2:
        return np.nan
    media = d[metrica].mean()
    ss_tot = ((d[metrica] - media) ** 2).sum()
    if ss_tot == 0:
        return np.nan
    g = d.groupby(segmento, observed=True)[metrica]
    ss_ent = (g.count() * (g.mean() - media) ** 2).sum()
    return float(ss_ent / ss_tot)


def mejor_segmento(df):
    cands = candidatas_segmento(df)
    if not cands:
        return None
    ms = metricas(df, excluir=cands)
    if not ms:
        return cands[0]
    puntaje = {c: np.nanmean([eta_cuadrado(df, m, c) for m in ms] or [0]) for c in cands}
    return max(cands, key=lambda c: (np.nan_to_num(puntaje[c]), -df[c].nunique()))


def atipicos_iqr(s: pd.Series):
    s = s.dropna()
    if s.empty:
        return 0, np.nan, np.nan
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return int(((s < lo) | (s > hi)).sum()), lo, hi


def tabla_metricas(df, segmento=None, ms=None):
    ms = ms if ms is not None else metricas(df, excluir=[segmento] if segmento else [])
    filas = []
    for m in ms:
        s = df[m].dropna()
        if s.empty:
            continue
        media, sd = s.mean(), s.std(ddof=1)
        n_at, _, _ = atipicos_iqr(s)
        filas.append({
            "Métrica": m, "Promedio": media, "Mediana": s.median(), "Mínimo": s.min(), "Máximo": s.max(),
            "Desv. estándar": sd, "CV %": (sd / media * 100) if media else np.nan,
            "Atípicos": n_at, "Asimetría": s.skew(),
            "η²": eta_cuadrado(df, m, segmento) if segmento else np.nan,
        })
    t = pd.DataFrame(filas)
    if not t.empty and segmento:
        t = t.sort_values("η²", ascending=False, na_position="last")
    return t.reset_index(drop=True)


def correlaciones(df, ms):
    if len(ms) < 2:
        return pd.DataFrame(), []
    r = df[ms].corr(method="pearson")
    pares = []
    for i, a in enumerate(ms):
        for b in ms[i + 1:]:
            v = r.loc[a, b]
            if pd.notna(v):
                pares.append((a, b, float(v)))
    pares.sort(key=lambda x: -abs(x[2]))
    return r, pares


def perfil_columnas(df):
    """Resumen tipo Kaggle 'Compact': tipo, no nulos, únicos, mínimo, máximo."""
    filas = []
    for c in df.columns:
        s = df[c]
        t = tipo_columna(s)
        nn = s.dropna()
        mn = mx = ""
        if t in ("número", "fecha") and not nn.empty:
            mn, mx = nn.min(), nn.max()
            if t == "fecha":
                mn, mx = mn.date().isoformat(), mx.date().isoformat()
        filas.append({"Columna": c, "Tipo": t, "No nulos": int(s.notna().sum()), "Faltantes": int(s.isna().sum()),
                      "Únicos": int(s.nunique()), "Mínimo": mn, "Máximo": mx})
    return pd.DataFrame(filas).astype({"Mínimo": str, "Máximo": str})


def estadisticas_columna(s: pd.Series):
    s = s.dropna()
    if tipo_columna(s) != "número":
        vc = s.astype(str).value_counts()
        return pd.DataFrame({"Estadística": ["conteo", "únicos", "más frecuente", "frecuencia"],
                             "Valor": [len(s), s.nunique(), vc.index[0] if len(vc) else "", vc.iloc[0] if len(vc) else 0]})
    return pd.DataFrame({
        "Estadística": ["conteo", "promedio", "desv. estándar", "mínimo", "25%", "50%", "75%", "máximo"],
        "Valor": [len(s), s.mean(), s.std(ddof=1), s.min(), s.quantile(.25), s.median(), s.quantile(.75), s.max()],
    })


def calidad(resumen_limpieza, df_limpio, ms):
    """Índice de calidad 0-100 sobre los datos ORIGINALES (antes de limpiar).

    índice = 100 × (0,5·completitud + 0,25·(1 − % duplicados) + 0,25·(1 − % atípicos))
    """
    a = resumen_limpieza["antes"]
    celdas = max(a["filas"] * a["columnas"], 1)
    completitud = 1 - a["faltantes"] / celdas
    p_dup = a["duplicados"] / max(a["filas"], 1)
    n_at = sum(atipicos_iqr(df_limpio[m])[0] for m in ms)
    celdas_num = max(sum(df_limpio[m].notna().sum() for m in ms), 1)
    p_at = n_at / celdas_num if ms else 0.0
    indice = 100 * (0.5 * completitud + 0.25 * (1 - p_dup) + 0.25 * (1 - p_at))
    return dict(completitud=completitud, p_duplicados=p_dup, n_duplicados=a["duplicados"],
                n_atipicos=n_at, p_atipicos=p_at, indice=indice)


def fmt(v, dec=2):
    """Formato con miles y decimales al estilo latino: 4.578.386,04"""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "—"
    if isinstance(v, (int, np.integer)) or (isinstance(v, float) and abs(v) >= 1000 and float(v).is_integer()):
        return f"{int(round(v)):,}".replace(",", ".")
    txt = f"{v:,.{dec}f}"
    return txt.replace(",", "§").replace(".", ",").replace("§", ".")


def pct(v, dec=1):
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else fmt(v * 100, dec) + "%"


def analizar(df, resumen_limpieza, segmento="__auto__", segmentos_comparables=False):
    """Calcula todo lo que necesitan el informe y el dashboard. Devuelve un diccionario.

    segmento: nombre de columna, None (sin segmentar) o "__auto__" (elige la mejor candidata).
    """
    if segmento == "__auto__":
        segmento = mejor_segmento(df)
    ms = metricas(df, excluir=[segmento] if segmento else [])
    tm = tabla_metricas(df, segmento, ms)
    r, pares = correlaciones(df, ms)
    q = calidad(resumen_limpieza, df, ms)
    fuertes = [p for p in pares if abs(p[2]) >= 0.7]

    comp = None
    if segmento:
        comp = df[segmento].value_counts(dropna=False).rename_axis(segmento).reset_index(name="Registros")
        comp["%"] = comp["Registros"] / comp["Registros"].sum()
        comp = comp.sort_values("Registros", ascending=False).reset_index(drop=True)

    hallazgos = []  # (etiqueta, texto)
    if comp is not None and len(comp) >= 2:
        gn, pn = comp[segmento].iloc[0], comp[segmento].iloc[-1]
        gr, pr = int(comp["Registros"].iloc[0]), int(comp["Registros"].iloc[-1])
        gp, pp = comp["%"].iloc[0], comp["%"].iloc[-1]
        hallazgos.append(("Contexto", f"El segmento más grande de «{segmento}» es **{gn}** con {fmt(gr)} registros "
                                      f"({pct(gp)}); el más pequeño es **{pn}** con {fmt(pr)} ({pct(pp)})."))
    if segmento and not tm.empty and tm["η²"].notna().any():
        top = tm.dropna(subset=["η²"]).head(3)
        lista = ", ".join(f"{r_['Métrica']} (η² = {fmt(r_['η²'])})" for _, r_ in top.iterrows())
        hallazgos.append(("Fortaleza", f"Las variables que más diferencian los segmentos son {lista}. "
                                       f"Un η² de {fmt(top.iloc[0]['η²'])} significa que el {pct(top.iloc[0]['η²'], 0)} de las diferencias en "
                                       f"{top.iloc[0]['Métrica']} se explica por el segmento."))
    if pares:
        a, b, v = pares[0]
        hallazgos.append(("Contexto", f"La correlación más fuerte es entre **{a}** y **{b}** (r = {fmt(v)}). " +
                                      (f"Hay {len(fuertes)} par con |r| ≥ 0,7. " if len(fuertes) == 1 else f"Hay {len(fuertes)} pares con |r| ≥ 0,7. ") + "La correlación no prueba causalidad."))
    cv = tm.dropna(subset=["CV %"]) if not tm.empty else tm
    cv = cv[cv["Promedio"] > 0] if not cv.empty else cv
    if len(cv) >= 2:
        vol, est = cv.loc[cv["CV %"].idxmax()], cv.loc[cv["CV %"].idxmin()]
        hallazgos.append(("Oportunidad", f"La métrica más volátil es **{vol['Métrica']}** (CV {fmt(vol['CV %'], 1)}%) y la más estable es "
                                         f"**{est['Métrica']}** (CV {fmt(est['CV %'], 1)}%). Con CV sobre 30% el promedio describe mal a la mayoría."))
    if not tm.empty:
        con_at = tm[tm["Atípicos"] > 0].sort_values("Atípicos", ascending=False)
        if len(con_at):
            top_at = ", ".join(f"{r_['Métrica']} ({int(r_['Atípicos'])})" for _, r_ in con_at.head(3).iterrows())
            hallazgos.append(("Riesgo", f"Hay valores atípicos (regla IQR) en {len(con_at)} de {len(tm)} métricas, "
                                        f"{fmt(q['n_atipicos'])} valores en total ({pct(q['p_atipicos'])}). Los que más tienen: {top_at}."))
        asim = tm[tm["Asimetría"].abs() > 1]["Métrica"].tolist()
        if asim:
            hallazgos.append(("Riesgo", "Distribuciones asimétricas (|asimetría| > 1): " + ", ".join(asim) + ". Para ellas conviene reportar la mediana."))

    # Perfil de segmentos: promedio de las 4 métricas con mayor η² y diferencia vs. global
    perfil = None
    if segmento and not tm.empty:
        top4 = tm.dropna(subset=["η²"]).head(4)["Métrica"].tolist()
        if top4:
            g = df.groupby(segmento, observed=True)
            perfil = g.size().rename("Registros").to_frame()
            perfil["% del total"] = perfil["Registros"] / len(df)
            for m in top4:
                perfil[m] = g[m].mean()
            perfil = perfil.sort_values("Registros", ascending=False)
            globales = {m: df[m].mean() for m in top4}
            perfil_dif = perfil.copy()
            for m in top4:
                perfil_dif[m] = (perfil[m] / globales[m] - 1) if globales[m] else np.nan
            perfil = (perfil.reset_index(), perfil_dif.reset_index(), globales)

    # Recomendaciones (3 a 5), en lenguaje de negocio y sin inventar contexto
    recs = []
    if segmento and not tm.empty and tm["η²"].notna().any():
        top = tm.dropna(subset=["η²"]).head(3)["Métrica"].tolist()
        recs.append(f"Usar {', '.join(top)} como las variables principales para describir y distinguir los segmentos de «{segmento}».")
    if fuertes:
        a, b, v = fuertes[0]
        recs.append(f"{a} y {b} cuentan casi la misma historia (r = {fmt(v)}): en un indicador o modelo conviene usar solo una de ellas.")
    if not tm.empty:
        asim = tm[tm["Asimetría"].abs() > 1]["Métrica"].tolist()
        if asim:
            recs.append("Reportar la mediana, no el promedio, para " + ", ".join(asim) + ".")
        con_at = tm[tm["Atípicos"] > 0]
        if len(con_at):
            recs.append(f"Revisar con el área dueña de los datos los {fmt(q['n_atipicos'])} valores atípicos antes de decidir: pueden ser errores de digitación o los casos más interesantes.")
    if q["completitud"] < 0.95 or q["n_duplicados"]:
        recs.append(f"Corregir la calidad en el origen: completitud original {pct(q['completitud'])} y {fmt(q['n_duplicados'])} filas duplicadas. La limpieza de esta app lo resuelve para el análisis, pero no en el sistema fuente.")
    if segmentos_comparables and segmento and not tm.empty and tm["η²"].notna().any():
        m0 = tm.dropna(subset=["η²"]).iloc[0]["Métrica"]
        mejor = df.groupby(segmento, observed=True)[m0].mean().idxmax()
        recs.append(f"Usar el segmento «{mejor}», con el mayor promedio de {m0}, como referencia para fijar metas en los demás.")
    if not recs:
        recs.append("Cargar más filas o columnas numéricas para obtener hallazgos estadísticos útiles.")

    return dict(segmento=segmento, metricas=ms, tabla=tm, corr=r, pares=pares, fuertes=fuertes, calidad=q,
                composicion=comp, hallazgos=hallazgos, perfil=perfil, recomendaciones=recs[:5])
