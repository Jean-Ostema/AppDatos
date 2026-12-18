"""Pronóstico automático: cuánto se espera en los próximos meses (por ejemplo, las ventas).

Sin librerías extra (solo numpy). Prueba varios métodos sencillos y conocidos, esconde los últimos meses, mide cuál
acierta mejor y usa ese. Así el pronóstico explica por qué eligió el método y cuánto se equivocó en el pasado.

Métodos:
  · Promedio de los últimos 3 meses (si no hay tendencia ni temporada)
  · Tendencia (Holt con tendencia amortiguada: no se dispara al infinito)
  · Mismo mes del año anterior (temporada simple)
  · Tendencia + temporada (Holt-Winters aditivo, desde 24 meses de historia)
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from .analisis import fmt, pct

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
         "diciembre"]
Z80 = 1.2816          # intervalo del 80 %: «lo más probable es que caiga entre…»
MIN_MESES = 6


def nombre_mes(p: pd.Period) -> str:
    return f"{MESES[p.month - 1]} {p.year}"


# ─────────────── Serie mensual ───────────────
def serie_mensual(df: pd.DataFrame, col_fecha: str, col_valor: str | None, calculo: str = "Suma"):
    """Serie por mes (meses sin datos = 0 si es suma o conteo). Quita el último mes si está incompleto.

    Devuelve (serie, nota) donde nota explica si se dejó fuera un mes incompleto."""
    f = pd.to_datetime(df[col_fecha], errors="coerce")
    ok = f.notna()
    if col_valor is None or calculo == "Cantidad de registros":
        s = pd.Series(1.0, index=df.index)[ok]
        calculo = "Cantidad de registros"
    else:
        s = pd.to_numeric(df[col_valor], errors="coerce")[ok]
    per = f[ok].dt.to_period("M")
    if calculo == "Promedio":
        g = s.groupby(per).mean()
    else:
        g = s.groupby(per).sum()
    if g.empty:
        return pd.Series(dtype=float), ""
    rango = pd.period_range(g.index.min(), g.index.max(), freq="M")
    g = g.reindex(rango)
    g = g.fillna(0.0) if calculo != "Promedio" else g.interpolate().bfill().ffill()
    nota = ""
    ultimo = f[ok].max()
    fin_mes = ultimo.to_period("M").to_timestamp(how="end")
    if len(g) > MIN_MESES and (fin_mes - ultimo).days > 3 and calculo != "Promedio":
        nota = (f"{nombre_mes(g.index[-1]).capitalize()} se dejó fuera porque está incompleto "
                f"(los datos llegan hasta el {ultimo:%d-%m-%Y}).")
        g = g.iloc[:-1]
    return g.astype(float), nota


# ─────────────── Métodos ───────────────
def _promedio(y, h, **_):
    v = float(np.mean(y[-3:]))
    ajuste = np.array([np.mean(y[max(0, i - 3):i]) if i else y[0] for i in range(len(y))])
    return np.full(h, v), ajuste


def _estacional_simple(y, h, m=12, **_):
    pron = np.array([y[len(y) - m + (i % m)] for i in range(h)])
    ajuste = np.concatenate([y[:m], y[:-m]])
    return pron, ajuste


def _holt(y, h, alfa, beta, phi=0.9):
    nivel, tend = y[0], (y[min(3, len(y) - 1)] - y[0]) / max(min(3, len(y) - 1), 1)
    ajuste = np.empty(len(y))
    for t, v in enumerate(y):
        ajuste[t] = nivel + phi * tend
        nuevo = alfa * v + (1 - alfa) * (nivel + phi * tend)
        tend = beta * (nuevo - nivel) + (1 - beta) * phi * tend
        nivel = nuevo
    pasos = np.cumsum(phi ** np.arange(1, h + 1))
    return nivel + pasos * tend, ajuste


def _holt_winters(y, h, alfa, beta, gamma, m=12, phi=0.95):
    nivel = np.mean(y[:m])
    tend = (np.mean(y[m:2 * m]) - nivel) / m
    temp = list(y[:m] - nivel)
    ajuste = np.empty(len(y))
    for t, v in enumerate(y):
        s = temp[t % m] if t >= m else temp[t]
        ajuste[t] = nivel + phi * tend + s
        nuevo = alfa * (v - s) + (1 - alfa) * (nivel + phi * tend)
        tend = beta * (nuevo - nivel) + (1 - beta) * phi * tend
        temp_nuevo = gamma * (v - nuevo) + (1 - gamma) * s
        if t >= m:
            temp[t % m] = temp_nuevo
        else:
            temp[t] = temp_nuevo
        nivel = nuevo
    n = len(y)
    pasos = np.cumsum(phi ** np.arange(1, h + 1))
    pron = np.array([nivel + pasos[i] * tend + temp[(n + i) % m] for i in range(h)])
    return pron, ajuste


def _mejor_holt(y, h):
    mejor = None
    for a, b in itertools.product((0.2, 0.4, 0.6, 0.8), (0.05, 0.2, 0.4)):
        p, aj = _holt(y, h, a, b)
        e = float(np.mean((y[1:] - aj[1:]) ** 2))
        if mejor is None or e < mejor[0]:
            mejor = (e, p, aj)
    return mejor[1], mejor[2]


def _mejor_hw(y, h):
    mejor = None
    for a, b, g in itertools.product((0.1, 0.3, 0.5, 0.7), (0.02, 0.1, 0.25), (0.1, 0.3, 0.5)):
        p, aj = _holt_winters(y, h, a, b, g)
        e = float(np.mean((y[12:] - aj[12:]) ** 2))
        if mejor is None or e < mejor[0]:
            mejor = (e, p, aj)
    return mejor[1], mejor[2]


METODOS = {
    "Promedio de los últimos 3 meses": (_promedio, 4),
    "Tendencia (Holt amortiguado)": (_mejor_holt, 6),
    "Mismo mes del año anterior": (_estacional_simple, 13),
    "Tendencia + temporada (Holt-Winters)": (_mejor_hw, 24),
}
EXPLICA = {
    "Promedio de los últimos 3 meses": "repite el promedio de los últimos 3 meses (los datos no muestran una tendencia clara)",
    "Tendencia (Holt amortiguado)": "sigue la tendencia reciente, suavizada para que no se dispare",
    "Mismo mes del año anterior": "repite lo que pasó el mismo mes del año anterior (los datos tienen temporada)",
    "Tendencia + temporada (Holt-Winters)": "combina la tendencia reciente con la temporada de cada mes del año",
}


def _error_relativo(real, pron) -> float:
    """Error porcentual ponderado (WAPE): cuánto se equivocó en total respecto de lo real."""
    tot = float(np.sum(np.abs(real)))
    return float(np.sum(np.abs(real - pron)) / tot) if tot else float("nan")


def pronosticar(serie: pd.Series, meses: int = 3, metodo: str | None = None) -> dict | None:
    """Elige el método que mejor acierta al esconder los últimos meses y pronostica `meses` hacia adelante."""
    y = serie.to_numpy(dtype=float)
    n = len(y)
    if n < MIN_MESES:
        return None
    prueba = max(2, min(6, n // 4))
    if 27 <= n < 24 + prueba:          # deja al menos 24 meses de entrenamiento para poder probar la temporada
        prueba = max(3, n - 24)
    entreno = y[:-prueba]
    pruebas = []
    for nom, (fn, minimo) in METODOS.items():
        if len(entreno) < minimo:
            continue
        p, _ = fn(entreno, prueba)
        pruebas.append(dict(metodo=nom, error=_error_relativo(y[-prueba:], p), pron_prueba=p))
    if not pruebas:
        return None
    pruebas.sort(key=lambda r: (np.isnan(r["error"]), r["error"]))
    elegido = metodo if metodo in {r["metodo"] for r in pruebas} else pruebas[0]["metodo"]
    fn = METODOS[elegido][0]
    pron, ajuste = fn(y, meses)
    inicio = 12 if "temporada" in elegido.lower() or "año anterior" in elegido else 1
    resid = (y - ajuste)[inicio:]
    sigma = float(np.std(resid, ddof=1)) if len(resid) > 2 else float(np.std(y))
    ancho = Z80 * sigma * np.sqrt(np.arange(1, meses + 1))
    no_negativo = bool((y >= 0).all())
    bajo, alto = pron - ancho, pron + ancho
    if no_negativo:
        pron, bajo = np.maximum(pron, 0), np.maximum(bajo, 0)
    futuro = pd.period_range(serie.index[-1] + 1, periods=meses, freq="M")
    err = next(r["error"] for r in pruebas if r["metodo"] == elegido)
    confianza = ("alta" if err <= 0.10 else "media" if err <= 0.30 else "baja") if not np.isnan(err) else "baja"
    tabla = pd.DataFrame({"Mes": [nombre_mes(p) for p in futuro], "Pronóstico": pron, "Mínimo probable": bajo,
                          "Máximo probable": alto})
    return dict(historia=serie, futuro=futuro, pronostico=pron, bajo=bajo, alto=alto, metodo=elegido, error=err,
                confianza=confianza, pruebas=[{k: v for k, v in r.items() if k != "pron_prueba"} for r in pruebas],
                meses_prueba=prueba, tabla=tabla, prueba_real=y[-prueba:],
                prueba_pron=next(r["pron_prueba"] for r in pruebas if r["metodo"] == elegido))


def texto(res: dict, que: str = "ventas") -> list[str]:
    """Lectura en lenguaje simple (sin jerga)."""
    h = res["historia"]
    pron, fut = res["pronostico"], res["futuro"]
    n = len(pron)
    frases = [f"Si las {que} siguen el comportamiento de los últimos {len(h)} meses, en **{nombre_mes(fut[0])}** se esperan "
              f"alrededor de **{fmt(pron[0], 0)}** (lo más probable, entre {fmt(res['bajo'][0], 0)} y {fmt(res['alto'][0], 0)})."]
    if n > 1:
        total = float(np.sum(pron))
        ult = float(h.iloc[-n:].sum())
        var = total / ult - 1 if ult else None
        frase = f"En los próximos {n} meses ({nombre_mes(fut[0])} a {nombre_mes(fut[-1])}) se esperan **{fmt(total, 0)}** en total"
        if var is not None:
            frase += (f", {pct(abs(var))} {'más' if var >= 0 else 'menos'} que los últimos {n} meses ({fmt(ult, 0)})")
        if len(h) >= 12 + n:
            ant = float(h.iloc[-12:-12 + n].sum()) if -12 + n < 0 else float(h.iloc[-12:].sum())
            if ant:
                v2 = total / ant - 1
                frase += f" y {pct(abs(v2))} {'más' if v2 >= 0 else 'menos'} que los mismos meses del año pasado"
        frases.append(frase + ".")
    err = res["error"]
    frases.append(f"Método elegido: **{res['metodo']}**, que {EXPLICA[res['metodo']]}. Se eligió porque, al esconder los "
                  f"últimos {res['meses_prueba']} meses y pronosticarlos, fue el que menos se equivocó"
                  + (f" (error de {pct(err)})" if not np.isnan(err) else "") + f". Confiabilidad **{res['confianza']}**.")
    if res["confianza"] == "baja":
        frases.append("⚠️ Úsalo como referencia, no como meta: los datos cambian mucho de un mes a otro.")
    return frases


def resumen_corto(res: dict, que: str = "ventas") -> str:
    fut = res["futuro"]
    return (f"Pronóstico de {que} para {nombre_mes(fut[0])}: {fmt(res['pronostico'][0], 0)} "
            f"(entre {fmt(res['bajo'][0], 0)} y {fmt(res['alto'][0], 0)}; confiabilidad {res['confianza']}).")


def figura(res: dict, titulo: str, etiqueta: str = "Valor", alto: int = 380):
    """Gráfico plotly: historia (línea), pronóstico (línea punteada) y banda del 80 %."""
    import plotly.graph_objects as go
    from . import graficos as gr
    h = res["historia"]
    x_h = [p.to_timestamp() for p in h.index]
    x_f = [p.to_timestamp() for p in res["futuro"]]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x_f + x_f[::-1], y=list(res["alto"]) + list(res["bajo"])[::-1], fill="toself",
                             fillcolor="rgba(244,114,48,.18)", line=dict(width=0), hoverinfo="skip",
                             name="Rango probable (80 %)"))
    fig.add_trace(go.Scatter(x=x_h, y=h.values, mode="lines+markers", name="Real", line=dict(color=gr.AZUL, width=2.4),
                             marker=dict(size=5), hovertemplate="%{x|%b %Y}: %{y:,.0f}<extra>Real</extra>"))
    fig.add_trace(go.Scatter(x=[x_h[-1]] + x_f, y=[h.values[-1]] + list(res["pronostico"]), mode="lines+markers",
                             name="Pronóstico", line=dict(color="#f47230", width=2.6, dash="dash"), marker=dict(size=7),
                             hovertemplate="%{x|%b %Y}: %{y:,.0f}<extra>Pronóstico</extra>"))
    gr._base(fig, alto, titulo, leyenda=True)
    fig.update_layout(separators=",.", xaxis_title="Mes", yaxis_title=etiqueta,
                      legend=dict(orientation="h", y=-0.22, x=0))
    return fig
