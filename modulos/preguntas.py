"""Preguntas clave de negocio: al cargar un dataset, la app propone las preguntas que más valor aportan
para decidir, las responde con los datos limpios y deja elegir cuáles van al informe.

Cada pregunta trae:
- categoria   · Panorama, Dónde está el valor, Concentración y riesgo, Tendencia, Relaciones, Alertas.
- pregunta    · en lenguaje de negocio.
- por_que     · qué decisión ayuda a tomar.
- sql         · la consulta de solo lectura que la responde (se muestra para que se pueda auditar).
- grafico     · "kpi", "barras" o "linea".

Las respuestas se calculan solo con los datos: describen qué pasó, no explican causas.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import consultas
from .analisis import (atipicos_iqr, candidatas_segmento, columnas_fecha, es_id, eta_cuadrado, fmt, mejor_segmento, metricas,
                       pct)
from .limpieza import tipo_columna

_PRINCIPAL = re.compile(r"(venta|ventas|sales|ingreso|revenue|monto|importe|amount|facturaci|utilidad|ganancia|profit|costo|gasto|"
                        r"^total$|^total_|_total$|subtotal)", re.I)
_CANTIDAD = re.compile(r"(cantidad|unidades|qty|quantity|ordered|volumen)", re.I)
_ENTIDAD = re.compile(r"(cliente|customer|producto|product|vendedor|seller|sales_?rep|proveedor|supplier|sucursal|tienda|store|"
                      r"ciudad|city|pais|país|country|marca|brand|item|articulo|artículo|sku|categoria|categoría)", re.I)
_ESTADO = re.compile(r"(estado|status|situacion|situación)", re.I)

CATEGORIAS = ["Panorama", "Dónde está el valor", "Concentración y riesgo", "Tendencia", "Relaciones", "Alertas"]


def _q(c: str) -> str:
    return consultas.q(c)


def metrica_principal(df: pd.DataFrame, ms: list[str], segmento: str | None = None) -> tuple[str | None, bool]:
    """Devuelve (métrica, es_sumable). Sumable = montos o cantidades (ventas, unidades…), donde tiene sentido
    hablar de totales y de cuánto aporta cada grupo. Si no hay, se usa la medida que más diferencia a los segmentos
    y las preguntas hablan de promedios."""
    if not ms:
        return None, False
    for patron in (_PRINCIPAL, _CANTIDAD):
        for m in ms:
            if patron.search(m):
                return m, True
    if segmento:
        eta = {m: eta_cuadrado(df, m, segmento) for m in ms}
        return max(ms, key=lambda m: np.nan_to_num(eta[m])), False
    return ms[0], False


def entidades(df: pd.DataFrame, excluir=()) -> list[str]:
    """Columnas de texto con muchos valores (clientes, productos…): sirven para ver concentración (top 10)."""
    out = []
    for c in df.columns:
        if c in excluir or tipo_columna(df[c]) != "texto":
            continue
        n = df[c].nunique(dropna=True)
        if 13 <= n <= max(14, int(len(df) * 0.6)) and not (es_id(df, c) and not _ENTIDAD.search(c)):
            out.append(c)
    return sorted(out, key=lambda c: (not _ENTIDAD.search(c), df[c].nunique()))


def _p(categoria, pregunta, por_que, sql, grafico, clave, **extra):
    return dict(id=clave, categoria=categoria, pregunta=pregunta, por_que=por_que, sql=sql, grafico=grafico, **extra)


def sugerir(df: pd.DataFrame, tabla: str, maximo: int = 12) -> list[dict]:
    """Propone las preguntas de negocio que este dataset puede responder, de la más general a la más específica."""
    if df is None or df.empty:
        return []
    T = _q(tabla)
    segs = candidatas_segmento(df)
    seg_pref = mejor_segmento(df)
    segs = sorted(segs, key=lambda c: (c != seg_pref, bool(_ESTADO.search(c)), df[c].nunique()))
    ms = metricas(df, excluir=segs)
    m, sumable = metrica_principal(df, ms, seg_pref)
    fechas = columnas_fecha(df)
    f = fechas[0] if fechas else None
    ents = entidades(df, excluir=segs)
    out: list[dict] = []

    # ── Panorama ──
    if m and not sumable:
        M = _q(m)
        out.append(_p("Panorama", f"¿Cuál es el valor típico de {m} y entre qué rangos se mueve?",
                      "Da la línea base: el valor normal contra el que se compara cada grupo o registro.",
                      f"SELECT COUNT(*) AS registros, AVG({M}) AS promedio, MEDIAN({M}) AS mediana, MIN({M}) AS minimo, "
                      f"MAX({M}) AS maximo FROM {T}", "kpi", "panorama_prom", metrica=m))
        for s in segs[:2]:
            S = _q(s)
            out.append(_p("Dónde está el valor", f"¿Qué {s} tiene el promedio de {m} más alto y cuál el más bajo?",
                          f"Muestra en qué se diferencian los grupos de {s}, para tratarlos distinto en vez de igual.",
                          f"SELECT {S} AS {_q(s)}, AVG({M}) AS {_q('promedio_' + m)}, COUNT(*) AS registros FROM {T} "
                          f"WHERE {S} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC", "barras", f"ticket_{s}", dim=s, metrica=m))
        if seg_pref:
            out.append(_p("Dónde está el valor", f"¿Qué variables diferencian más a los grupos de {seg_pref}?",
                          f"Indica qué medir y vigilar para distinguir cada {seg_pref}; las variables con η² alto son las que mejor "
                          "separan los grupos.", "", "barras_eta", "eta", dim="Variable", segmento=seg_pref, metricas=ms))
    elif m:
        M = _q(m)
        out.append(_p("Panorama", f"¿Cuánto suma {m} en total, cuál es su promedio y cuántos registros hay?",
                      "Da la línea base del negocio: el tamaño total contra el que se miden todas las demás decisiones.",
                      f"SELECT COUNT(*) AS registros, SUM({M}) AS total, AVG({M}) AS promedio, MIN({M}) AS minimo, "
                      f"MAX({M}) AS maximo FROM {T}", "kpi", "panorama", metrica=m))
    else:
        out.append(_p("Panorama", "¿Cuántos registros hay y cuántas variables los describen?",
                      "Da la línea base: el tamaño del universo que se está analizando.",
                      f"SELECT COUNT(*) AS registros FROM {T}", "kpi", "panorama", metrica=None))
    segs_sum = [] if (m and not sumable) else segs

    # ── Dónde está el valor ──
    for s in segs_sum[:2]:
        S = _q(s)
        if m:
            M = _q(m)
            out.append(_p("Dónde está el valor", f"¿Qué {s} aporta más {m} y cuánto pesa cada uno en el total?",
                          f"Muestra dónde enfocar inversión, stock o esfuerzo comercial, y qué {s} tiene bajo aporte.",
                          f"SELECT {S} AS {_q(s)}, SUM({M}) AS {_q(m)}, COUNT(*) AS registros, "
                          f"SUM({M}) / SUM(SUM({M})) OVER () AS participacion FROM {T} WHERE {S} IS NOT NULL "
                          f"GROUP BY 1 ORDER BY 2 DESC", "barras", f"aporte_{s}", dim=s, metrica=m))
        else:
            out.append(_p("Dónde está el valor", f"¿Cómo se reparten los registros por {s}?",
                          f"Indica qué {s} concentra la actividad y cuál es marginal.",
                          f"SELECT {S} AS {_q(s)}, COUNT(*) AS registros, COUNT(*) / SUM(COUNT(*)) OVER () AS participacion "
                          f"FROM {T} WHERE {S} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC", "barras", f"aporte_{s}", dim=s, metrica=None))
    if m and sumable and segs:
        s = segs[0]
        S, M = _q(s), _q(m)
        out.append(_p("Dónde está el valor", f"¿En qué {s} es más alto el promedio de {m} por registro (ticket promedio)?",
                      f"Distingue los {s} que venden mucho por volumen de los que venden caro: ayuda a fijar precios y "
                      "metas realistas por grupo.",
                      f"SELECT {S} AS {_q(s)}, AVG({M}) AS {_q('promedio_' + m)}, COUNT(*) AS registros FROM {T} "
                      f"WHERE {S} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC", "barras", f"ticket_{s}", dim=s, metrica=m))
    if m and sumable and len(segs) >= 2:
        s1, s2 = segs[0], segs[1]
        M = _q(m)
        out.append(_p("Dónde está el valor", f"¿Qué combinaciones de {s1} y {s2} generan más {m}?",
                      "Encuentra los cruces ganadores (y los débiles) para armar promociones o asignar recursos con precisión.",
                      f"SELECT {_q(s1)} || ' · ' || {_q(s2)} AS combinacion, SUM({M}) AS {_q(m)}, COUNT(*) AS registros "
                      f"FROM {T} WHERE {_q(s1)} IS NOT NULL AND {_q(s2)} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 10",
                      "barras", f"cruce_{s1}_{s2}", dim="combinacion", metrica=m))

    # ── Concentración y riesgo ──
    for e in ents[:2] if (sumable or not m) else []:
        E = _q(e)
        if m:
            M = _q(m)
            sql = (f"WITH g AS (SELECT {E} AS {_q(e)}, SUM({M}) AS {_q(m)} FROM {T} WHERE {E} IS NOT NULL GROUP BY 1) "
                   f"SELECT *, {_q(m)} / SUM({_q(m)}) OVER () AS participacion FROM g ORDER BY 2 DESC LIMIT 10")
        else:
            sql = (f"WITH g AS (SELECT {E} AS {_q(e)}, COUNT(*) AS registros FROM {T} WHERE {E} IS NOT NULL GROUP BY 1) "
                   f"SELECT *, registros / SUM(registros) OVER () AS participacion FROM g ORDER BY 2 DESC LIMIT 10")
        out.append(_p("Concentración y riesgo", f"¿Qué tan dependiente es el negocio de unos pocos {e}? (los 10 principales)",
                      f"Si pocos {e} explican gran parte del resultado, perder uno es un riesgo alto: conviene "
                      "cuidarlos y diversificar.", sql, "barras", f"top_{e}", dim=e, metrica=m, n_total=int(df[e].nunique())))

    # ── Tendencia ──
    if f:
        F = _q(f)
        fs = df[f].dropna()
        meses = fs.dt.to_period("M").nunique() if not fs.empty else 0
        anios = fs.dt.year.nunique() if not fs.empty else 0
        valor = (f"SUM({_q(m)})" if sumable else f"AVG({_q(m)})") if m else "COUNT(*)"
        etiqueta = m or "registros"
        if meses >= 3:
            out.append(_p("Tendencia", f"¿Cómo evoluciona {etiqueta} mes a mes? ¿Va creciendo o cayendo?",
                          "Muestra si el negocio crece, se estanca o cae, y cuál fue el mejor y el peor mes.",
                          f"SELECT strftime(date_trunc('month', {F}), '%Y-%m') AS periodo, {valor} AS {_q(etiqueta)} "
                          f"FROM {T} WHERE {F} IS NOT NULL GROUP BY 1 ORDER BY 1", "linea", "tendencia_mes",
                          metrica=etiqueta, fecha=f, sumable=sumable))
        if meses >= 12:
            out.append(_p("Tendencia", f"¿Hay temporada alta? ¿Qué meses del año concentran más {etiqueta}?",
                          "Sirve para planificar stock, personal y campañas antes de la temporada alta.",
                          f"SELECT month({F}) AS mes, {valor} AS {_q(etiqueta)} FROM {T} WHERE {F} IS NOT NULL "
                          f"GROUP BY 1 ORDER BY 1", "barras_orden", "estacionalidad", dim="mes", metrica=etiqueta))
        if anios >= 2 and segs and (sumable or not m):
            s = segs[0]
            ultimo = int(fs.dt.year.max())
            previo = ultimo - 1
            S = _q(s)
            v = _q(m) if m else "1"
            out.append(_p("Tendencia", f"¿Qué {s} creció más y cuál cayó entre {previo} y {ultimo}?",
                          f"Identifica qué {s} está ganando o perdiendo terreno para reforzar lo que funciona y corregir a tiempo.",
                          f"SELECT {S} AS {_q(s)}, SUM(CASE WHEN year({F}) = {previo} THEN {v} ELSE 0 END) AS {_q(str(previo))}, "
                          f"SUM(CASE WHEN year({F}) = {ultimo} THEN {v} ELSE 0 END) AS {_q(str(ultimo))}, "
                          f"SUM(CASE WHEN year({F}) = {ultimo} THEN {v} ELSE 0 END) / NULLIF(SUM(CASE WHEN year({F}) = {previo} "
                          f"THEN {v} ELSE 0 END), 0) - 1 AS variacion FROM {T} WHERE {S} IS NOT NULL GROUP BY 1 "
                          f"ORDER BY variacion DESC NULLS LAST", "barras_var", f"crecimiento_{s}", dim=s, metrica=etiqueta,
                          anios=(previo, ultimo)))

    # ── Relaciones ──
    if len(ms) >= 2:
        c = df[ms].corr(numeric_only=True)
        par, r_max = None, 0.0
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                r = c.loc[a, b]
                if pd.notna(r) and abs(r) > abs(r_max) and abs(r) < 0.999:
                    par, r_max = (a, b), float(r)
        if par and abs(r_max) >= 0.3:
            a, b = par
            out.append(_p("Relaciones", f"¿{a} y {b} se mueven juntos? ¿Cuánto influye uno en el otro?",
                          f"Si están relacionados, mover {a} (por ejemplo, con precio o promoción) puede cambiar {b}. "
                          "Es una pista para probar, no una causa demostrada.",
                          f"SELECT corr({_q(a)}, {_q(b)}) AS correlacion, COUNT(*) AS registros FROM {T}", "kpi",
                          "relacion", par=par))

    # ── Alertas ──
    if m:
        n_at, lo, hi = atipicos_iqr(df[m])
        if n_at:
            M = _q(m)
            cols = [c for c in ([seg_pref] if seg_pref else []) + ents[:1] + ([f] if f else []) if c and c != m]
            sel = ", ".join(_q(c) for c in dict.fromkeys(cols)) + (", " if cols else "")
            out.append(_p("Alertas", f"¿Qué registros tienen un {m} fuera de lo normal y deberían revisarse?",
                          "Los valores extremos pueden ser grandes oportunidades (clientes VIP) o errores y fraudes: "
                          "revisarlos evita decidir con cifras distorsionadas.",
                          f"SELECT {sel}{M} FROM {T} WHERE {M} < {float(lo)!r} OR {M} > {float(hi)!r} ORDER BY {M} DESC LIMIT 20",
                          "tabla", "atipicos", metrica=m, n_atipicos=int(n_at), limites=(float(lo), float(hi))))
    estados = [s for s in segs if _ESTADO.search(s)]
    if estados:
        s = estados[0]
        S = _q(s)
        out.append(_p("Alertas", f"¿Qué parte de los registros está en cada {s}? ¿Hay muchos cancelados o pendientes?",
                      f"Un {s} problemático que crece (cancelado, en disputa, pendiente) es una alerta temprana de pérdida.",
                      f"SELECT {S} AS {_q(s)}, COUNT(*) AS registros, COUNT(*) / SUM(COUNT(*)) OVER () AS participacion "
                      f"FROM {T} WHERE {S} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC", "barras", f"estado_{s}", dim=s, metrica=None))

    vistos, unicas = set(), []
    for p in out:
        if p["id"] not in vistos:
            vistos.add(p["id"])
            unicas.append(p)
    return unicas[:maximo]


# ─────────────── Respuestas ───────────────
_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
          "diciembre"]


def _v(x):
    return fmt(float(x)) if x is not None and pd.notna(x) else "—"


def responder(p: dict, df: pd.DataFrame, tabla: str) -> dict:
    """Ejecuta la consulta y redacta la respuesta en una o dos frases. Devuelve {tabla, respuesta, error}."""
    try:
        if p["id"] == "eta":
            res = pd.DataFrame([{"Variable": m_, "η²": eta_cuadrado(df, m_, p["segmento"])} for m_ in p["metricas"]])
            res = res.dropna().sort_values("η²", ascending=False).head(10).reset_index(drop=True)
        else:
            res = consultas.ejecutar(p["sql"], {tabla: df})
    except Exception as e:  # noqa: BLE001
        return dict(tabla=pd.DataFrame(), respuesta="", error=str(e))
    try:
        texto = _redactar(p, res)
    except Exception:  # noqa: BLE001
        texto = ""
    return dict(tabla=res, respuesta=texto, error=None)


def _redactar(p: dict, r: pd.DataFrame) -> str:
    if r.empty:
        return "No hay datos suficientes para responder."
    k = p["id"]
    m = p.get("metrica")
    if k == "panorama":
        f = r.iloc[0]
        if m:
            return (f"Hay **{fmt(int(f['registros']))}** registros que suman **{_v(f['total'])}** de {m}. "
                    f"El promedio por registro es **{_v(f['promedio'])}** (mínimo {_v(f['minimo'])}, máximo {_v(f['maximo'])}).")
        return f"Hay **{fmt(int(f['registros']))}** registros."
    if k == "panorama_prom":
        f = r.iloc[0]
        return (f"En {fmt(int(f['registros']))} registros, {m} promedia **{_v(f['promedio'])}** (mediana {_v(f['mediana'])}) "
                f"y va de {_v(f['minimo'])} a {_v(f['maximo'])}.")
    if k == "eta":
        a = r.iloc[0]
        return (f"La variable que más separa los grupos es **{a['Variable']}** (η² = {fmt(a['η²'])}): explica el "
                f"{pct(a['η²'])} de sus diferencias." + (f" Le sigue **{r.iloc[1]['Variable']}**." if len(r) > 1 else ""))
    if k == "relacion":
        rr = float(r.iloc[0]["correlacion"])
        a, b = p["par"]
        fuerza = "fuerte" if abs(rr) >= 0.7 else ("moderada" if abs(rr) >= 0.4 else "débil")
        sentido = "suben juntos" if rr > 0 else "cuando uno sube, el otro baja"
        return f"La relación entre {a} y {b} es **{fuerza}** (r = {fmt(rr)}): {sentido}."
    if k == "atipicos":
        lo, hi = p["limites"]
        n = p["n_atipicos"]
        rango = f"por sobre {_v(hi)}" if lo < 0 <= r[m].min() else f"fuera del rango normal ({_v(lo)} a {_v(hi)})"
        return (f"**{fmt(n)}** {'registro tiene' if n == 1 else 'registros tienen'} {m} {rango}. "
                f"Se listan los {min(len(r), 20)} más extremos para revisarlos uno a uno.")
    if k == "tendencia_mes":
        col = r.columns[-1]
        s = r.set_index("periodo")[col]
        mejor, peor = s.idxmax(), s.idxmin()
        ult, ant = s.iloc[-1], s.iloc[-2] if len(s) >= 2 else np.nan
        mitad = len(s) // 2
        tend = (s.iloc[mitad:].mean() / s.iloc[:mitad].mean() - 1) if mitad and s.iloc[:mitad].mean() else np.nan
        frase = f"El mejor mes fue **{mejor}** ({_v(s[mejor])}) y el más bajo **{peor}** ({_v(s[peor])}). "
        if pd.notna(ant) and ant:
            frase += f"El último mes ({s.index[-1]}) {'subió' if ult >= ant else 'bajó'} **{pct(abs(ult / ant - 1))}** frente al anterior. "
        if pd.notna(tend):
            frase += (f"La segunda mitad del periodo promedia **{pct(abs(tend))} {'más' if tend >= 0 else 'menos'}** que la primera: "
                      f"tendencia {'al alza' if tend > 0.05 else ('a la baja' if tend < -0.05 else 'estable')}.")
        if s.index[-1] == s.index.max() and len(s) >= 3 and ult < 0.5 * s.iloc[:-1].mean():
            frase += " Ojo: el último mes podría estar incompleto."
        return frase
    if k == "estacionalidad":
        col = r.columns[-1]
        s = r.set_index("mes")[col]
        top = s.sort_values(ascending=False).head(3)
        prom = s.mean()
        return ("La temporada alta es **" + ", ".join(_MESES[int(i) - 1] for i in top.index) + "**: "
                f"el mejor mes ({_MESES[int(top.index[0]) - 1]}) supera en **{pct(top.iloc[0] / prom - 1)}** al promedio mensual. "
                f"El mes más flojo es {_MESES[int(s.idxmin()) - 1]}.")
    if k.startswith("crecimiento_"):
        d = p["dim"]
        v = r.dropna(subset=["variacion"])
        if v.empty:
            return "No hay datos de ambos años para comparar."
        a = v.iloc[0]
        z = v.iloc[-1]
        previo, ultimo = p["anios"]
        def _sg(x):
            return ("+" if x >= 0 else "") + pct(x)
        if a["variacion"] < 0:
            frase = (f"Entre {previo} y {ultimo} todos bajaron: **{a[d]}** fue el que menos cayó (**{_sg(a['variacion'])}**)")
        else:
            frase = f"Entre {previo} y {ultimo}, **{a[d]}** fue el que más creció (**{_sg(a['variacion'])}**)"
        if len(v) > 1:
            frase += f" y **{z[d]}** el de peor evolución (**{_sg(z['variacion'])}**)"
        return frase + ". Revisa si el último año está completo antes de concluir."
    if k.startswith("ticket_"):
        d = p["dim"]
        col = r.columns[1]
        a, z = r.iloc[0], r.iloc[-1]
        return (f"El promedio más alto está en **{a[d]}** ({_v(a[col])} por registro) y el más bajo en **{z[d]}** ({_v(z[col])}): "
                f"una diferencia de **{pct(a[col] / z[col] - 1) if z[col] else '—'}**.")
    if k.startswith("cruce_"):
        col = r.columns[1]
        a = r.iloc[0]
        return (f"La combinación más fuerte es **{a['combinacion']}** con {_v(a[col])}. "
                f"Las 3 primeras suman {_v(r[col].head(3).sum())}.")
    if k.startswith("top_"):
        d = p["dim"]
        cuota = r["participacion"].sum()
        top1 = r.iloc[0]
        riesgo = "alta (riesgo de dependencia)" if cuota >= 0.5 else ("media" if cuota >= 0.25 else "baja (negocio diversificado)")
        return (f"Los 10 principales de {p['n_total']} {d} concentran **{pct(cuota)}** del total: concentración **{riesgo}**. "
                f"El primero, **{top1[d]}**, aporta {pct(top1['participacion'])}.")
    if "participacion" in r.columns:
        d = p["dim"]
        a, z = r.iloc[0], r.iloc[-1]
        top3 = r["participacion"].head(3).sum()
        frase = f"**{a[d]}** lidera con **{pct(a['participacion'])}** del total"
        if len(r) > 3:
            frase += f"; los 3 primeros suman {pct(top3)}"
        if len(r) > 1:
            frase += f". El de menor peso es **{z[d]}** ({pct(z['participacion'])})"
        return frase + "."
    if r.shape == (1, 1):
        v = r.iloc[0, 0]
        return f"El resultado es **{_v(v) if isinstance(v, (int, float, np.number)) else v}** ({r.columns[0]})."
    num = [c for c in r.columns if pd.api.types.is_numeric_dtype(r[c])]
    if num and r.shape[1] >= 2 and not pd.api.types.is_numeric_dtype(r[r.columns[0]]):
        c = num[-1]
        a = r.sort_values(c, ascending=False).iloc[0]
        return f"El valor más alto de {c} corresponde a **{a[r.columns[0]]}** ({_v(a[c])}), entre {fmt(len(r))} filas de resultado."
    return f"La consulta devolvió {fmt(len(r))} filas."


def propia(texto: str, sql: str) -> dict:
    """Una pregunta escrita por la persona, ya traducida a SQL, para sumarla a la lista y al informe."""
    import hashlib
    clave = "propia_" + hashlib.md5(texto.strip().lower().encode()).hexdigest()[:8]
    return _p("Mis preguntas", texto.strip(), "Pregunta agregada por ti.", sql, "auto", clave, propia=True)


def tabla_presentable(res: pd.DataFrame) -> pd.DataFrame:
    """Formatea números y porcentajes para mostrar o imprimir."""
    t = res.copy()
    for c in t.columns:
        if c in ("participacion", "variacion"):
            t[c] = t[c].map(lambda x: pct(x) if pd.notna(x) else "—")
        elif pd.api.types.is_float_dtype(t[c]):
            t[c] = t[c].map(lambda x: fmt(x) if pd.notna(x) else "—")
        elif pd.api.types.is_datetime64_any_dtype(t[c]):
            t[c] = t[c].dt.strftime("%d-%m-%Y")
    t.attrs["cifras_en_texto"] = True              # para que en inglés las cifras lleven coma de miles
    return t.rename(columns={"participacion": "Participación", "variacion": "Variación", "registros": "Registros",
                             "combinacion": "Combinación", "periodo": "Periodo", "mes": "Mes"})


def a_markdown(items: list[dict]) -> str:
    """Sección «Preguntas clave de negocio» para el informe en Markdown."""
    if not items:
        return ""
    out = ["## Preguntas clave de negocio", ""]
    for i, it in enumerate(items, 1):
        out += [f"### {i}. {it['pregunta']}", "", f"*Para qué sirve:* {it['por_que']}", "", f"**Respuesta:** {it['respuesta']}", ""]
    return "\n".join(out)


_NOMBRES = {"combinacion": "Combinación", "periodo": "Mes", "mes": "Mes del año", "registros": "Cantidad de registros",
            "participacion": "Participación", "variacion": "Variación"}


def _nombre(c) -> str:
    c = str(c)
    if c in _NOMBRES:
        return _NOMBRES[c]
    if c.startswith("promedio_"):
        return "Promedio de " + c[len("promedio_"):]
    return c[:1].upper() + c[1:]


def datos_grafico(p: dict, res: pd.DataFrame) -> dict | None:
    """Qué dibujar para una respuesta: {tipo, etiquetas, valores, titulo, eje_cat, eje_val, porcentaje}.
    Siempre trae un título que se entiende solo y el nombre de cada eje."""
    if res is None or res.empty or p.get("grafico") in ("kpi", "tabla"):
        return None
    if p["id"] == "eta":
        return dict(tipo="barras", etiquetas=res["Variable"].tolist(), valores=res["η²"].tolist(),
                    titulo=f"Qué tanto separa cada variable a los grupos de {p['segmento']}", eje_cat="Variable",
                    eje_val="η² (0 = no separa · 1 = separa por completo)", porcentaje=False)
    if p["id"] == "tendencia_mes":
        col = res.columns[-1]
        return dict(tipo="linea", etiquetas=res["periodo"].astype(str).tolist(), valores=res.iloc[:, -1].tolist(),
                    titulo=f"Evolución mensual de {col}", eje_cat="Mes (año-mes)", eje_val=_nombre(col), porcentaje=False)
    if p["id"] == "estacionalidad":
        col = res.columns[-1]
        return dict(tipo="barras_v", etiquetas=[_MESES[int(i) - 1][:3].capitalize() for i in res["mes"]],
                    valores=res.iloc[:, -1].tolist(), titulo=f"{_nombre(col)} según el mes del año (todos los años sumados)",
                    eje_cat="Mes del año", eje_val=_nombre(col), porcentaje=False)
    if p["id"].startswith("crecimiento_"):
        v = res.dropna(subset=["variacion"])
        return dict(tipo="variacion", etiquetas=v.iloc[:, 0].astype(str).tolist(), valores=v["variacion"].tolist(),
                    titulo=f"Variación de {p.get('metrica') or 'registros'} por {p['dim']}: {p['anios'][0]} → {p['anios'][1]}",
                    eje_cat=_nombre(p["dim"]), eje_val=f"Variación % ({p['anios'][1]} vs {p['anios'][0]})", porcentaje=True)
    num = [c for c in res.columns if pd.api.types.is_numeric_dtype(res[c]) and c not in ("participacion", "registros")]
    cat = res.columns[0]
    if res.shape[1] >= 2 and num and not pd.api.types.is_numeric_dtype(res[cat]) and len(res) <= 40:
        c = num[0]
        titulo = f"{_nombre(c)} por {_nombre(cat).lower() if cat == 'combinacion' else cat}"
        if p["id"].startswith("top_"):
            titulo = f"Los 10 {cat} con más {c}"
        return dict(tipo="barras", etiquetas=res[cat].astype(str).tolist(), valores=res[c].tolist(), titulo=titulo,
                    eje_cat=_nombre(cat), eje_val=_nombre(c), porcentaje=False)
    if res.shape[1] >= 2 and "registros" in res.columns and not pd.api.types.is_numeric_dtype(res[cat]):
        return dict(tipo="barras", etiquetas=res[cat].astype(str).tolist(), valores=res["registros"].tolist(),
                    titulo=f"Cantidad de registros por {cat}", eje_cat=_nombre(cat), eje_val="Cantidad de registros",
                    porcentaje=False)
    return None


def lista_rapida(df: pd.DataFrame, maximo: int = 8) -> list[str]:
    """Preguntas cortas en español que el motor de «Preguntar» sabe responder, armadas con las columnas de este dataset."""
    if df is None or df.empty:
        return []
    todos = candidatas_segmento(df)
    segs = [s for s in todos if tipo_columna(df[s]) == "texto"]
    seg_pref = mejor_segmento(df)
    segs = sorted(segs, key=lambda c: (c != seg_pref, df[c].nunique()))
    ms = metricas(df, excluir=todos)
    m, sumable = metrica_principal(df, ms, seg_pref)
    ents = entidades(df, excluir=segs)
    fechas = columnas_fecha(df)
    out = []
    if m:
        grupos = segs or ([seg_pref] if seg_pref else [])
        for s in grupos[:3]:
            out.append(f"Total de {m} por {s}" if sumable else f"Promedio de {m} por {s}")
        for e in ents[:2]:
            out.append(f"Top 5 {e} por {m}")
        if fechas and sumable:
            out.append(f"{m} por mes")
        if not grupos:
            out.append(f"{'Total' if sumable else 'Promedio'} de {m}")
        if grupos:
            out.append(f"Promedio de {m} por {grupos[0]}" if sumable else f"Máximo de {m} por {grupos[0]}")
        otras = [x for x in ms if x != m]
        if otras and grupos:
            out.append(f"Promedio de {otras[0]} por {grupos[0]}")
    for s in segs[:2]:
        out.append(f"¿Cuántos registros hay por {s}?")
    out.append("¿Cuántos registros hay?")
    return list(dict.fromkeys(out))[:maximo]


_TIPO_VISUAL = {"📊 Columnas": "📊 Columnas", "📶 Barras horizontales": "📶 Barras horizontales", "📈 Línea": "📈 Líneas",
                "🏔️ Área": "🏔️ Área", "🍩 Dona": "🍩 Dona", "📋 Solo tabla": "📋 Tabla / matriz",
                "🧩 Mapa de árbol": "🧩 Mapa de árbol", "🔻 Embudo": "🔻 Embudo", "🌊 Cascada": "🌊 Cascada", "📐 Pareto": "📐 Pareto",
                "🕸️ Radar": "🕸️ Radar", "🍭 Paleta (lollipop)": "🍭 Paleta (lollipop)", "🌀 Barras polares": "🌀 Barras polares"}


def a_visual(p: dict, df: pd.DataFrame, tipo: str | None = None) -> dict | None:
    """Campos para llevar la respuesta al Dashboard como gráfico propio (visuales.nuevo). None si no se puede."""
    k = p["id"]
    m = p.get("metrica")
    m = m if m in df.columns else None
    if k == "tendencia_mes" and p.get("fecha"):
        base = dict(tipo="📈 Líneas", eje=p["fecha"], periodo="Mes", valor=m,
                    calculo=("Suma" if p.get("sumable", True) else "Promedio") if m else "Conteo de filas")
    elif p.get("dim") in df.columns and (k.startswith(("aporte_", "ticket_", "top_", "estado_"))):
        base = dict(tipo="📶 Barras horizontales" if k.startswith("top_") else "📊 Columnas", eje=p["dim"], valor=m,
                    calculo="Promedio" if k.startswith("ticket_") else ("Suma" if m else "Conteo de filas"),
                    top=10 if k.startswith("top_") else 12)
    else:
        return None
    if tipo in _TIPO_VISUAL and not (k == "tendencia_mes" and tipo == "🍩 Dona"):
        base["tipo"] = _TIPO_VISUAL[tipo]
    base["titulo"] = p["pregunta"]
    return base
