"""Alertas escritas en lenguaje simple: qué pasó, por qué importa y qué hacer.

Se calculan solo con los datos (sin IA). Cada alerta dice el número, lo compara con algo conocido (el mes anterior,
el mismo mes del año pasado, el promedio) y termina con una acción concreta. No inventa causas.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .analisis import atipicos_iqr, columnas_fecha, es_id, fmt, metricas, pct, candidatas_segmento, mejor_segmento
from .pronostico import nombre_mes

UMBRAL = 0.10       # cambios de ±10 % o más se avisan
_MONTOS = [re.compile(x, re.I) for x in (r"(venta|ventas|sales|revenue|facturad|ingreso)", r"total", r"neto",
                                          r"(monto|importe|amount)")]
_CLIENTES = [re.compile(x, re.I) for x in (r"(razon_?\s?social|razón_?\s?social|customername|nombre_?cliente)",
                                           r"(cliente|customer|comprador|empresa)", r"rut")]
_DIM = re.compile(r"(product|categor|linea|línea|line|familia|marca|brand|territor|region|región|pais|país|country|ciudad|"
                  r"city|sucursal|tienda|store|canal|channel|vendedor|seller|segment|deal|rubro|zona)", re.I)
_PRIORIDAD = [re.compile(x, re.I) for x in (r"(product|categor|linea|línea|line|familia|marca|brand|rubro)",
                                             r"(canal|channel|vendedor|seller|sucursal|tienda|store|segment|deal)",
                                             r"(region|región|territor|zona|pais|país|country)", r"(ciudad|city)")]
_NO_DIM = re.compile(r"(tipo ?doc|folio|^nro|address|direcci|status|estado|phone|telefono|teléfono|postal|zip|contact|email|correo|nombre|name)", re.I)
NIVELES = {"rojo": ("🔴", "#b42324"), "amarillo": ("🟡", "#946200"), "verde": ("🟢", "#13794a"), "info": ("🔵", "#0f3d91")}


def _a(nivel, titulo, texto, accion=""):
    return dict(nivel=nivel, icono=NIVELES[nivel][0], color=NIVELES[nivel][1], titulo=titulo, texto=texto, accion=accion)


def dimensiones(df: pd.DataFrame, excluir=()) -> list[str]:
    """Columnas para agrupar con sentido de negocio (producto, categoría, región, vendedor…), las más útiles primero."""
    cands = [c for c in candidatas_segmento(df) if c not in excluir and not _NO_DIM.search(str(c))]
    extra = [c for c in df.columns if c not in cands and c not in excluir and _DIM.search(str(c))
             and not _NO_DIM.search(str(c)) and not pd.api.types.is_numeric_dtype(df[c]) and 2 <= df[c].nunique() <= 60
             and not es_id(df, c)]
    def rango(c):
        n = str(c)
        for i, rx in enumerate(_PRIORIDAD):
            if rx.search(n):
                return i
        return len(_PRIORIDAD)
    return sorted(cands + extra, key=lambda c: (rango(c), c not in cands))


def elegir_columnas(df: pd.DataFrame) -> dict:
    """Adivina fecha, monto, segmento y cliente con nombres típicos. Todo puede ser None."""
    fechas = columnas_fecha(df)
    ms = metricas(df)
    monto = next((m for rx in _MONTOS for m in ms if rx.search(str(m))), None)
    if monto is None and fechas and ms:
        monto = ms[0]
    cliente = next((c for rx in _CLIENTES for c in df.columns if rx.search(str(c)) and df[c].nunique() > 1
                    and not pd.api.types.is_numeric_dtype(df[c])), None)
    dims = dimensiones(df, excluir=(cliente,))
    segmento = dims[0] if dims else None
    return dict(fecha=fechas[0] if fechas else None, monto=monto, segmento=segmento, cliente=cliente)


def _mes(df, fecha):
    return pd.to_datetime(df[fecha], errors="coerce").dt.to_period("M")


def ultimo_mes_completo(df: pd.DataFrame, fecha: str) -> pd.Period | None:
    f = pd.to_datetime(df[fecha], errors="coerce").dropna()
    if f.empty:
        return None
    ult = f.max()
    p = ult.to_period("M")
    if (p.to_timestamp(how="end") - ult).days > 3 and f.dt.to_period("M").nunique() > 1:
        p = p - 1
    return p


def generar(df: pd.DataFrame, cols: dict | None = None, resumen: dict | None = None, mes: pd.Period | None = None,
            pron: dict | None = None, maximo: int = 8) -> list[dict]:
    cols = cols or elegir_columnas(df)
    fecha, monto, seg, cli = cols.get("fecha"), cols.get("monto"), cols.get("segmento"), cols.get("cliente")
    out: list[dict] = []
    if fecha and monto and fecha in df and monto in df:
        per = _mes(df, fecha)
        val = pd.to_numeric(df[monto], errors="coerce")
        por_mes = val.groupby(per).sum()
        mes = mes or ultimo_mes_completo(df, fecha)
        if mes is not None and mes in por_mes.index:
            act = float(por_mes.get(mes, 0.0))
            ant = float(por_mes.get(mes - 1, np.nan))
            ano = float(por_mes.get(mes - 12, np.nan))
            nm = nombre_mes(mes)
            # 1. Mes contra mes anterior
            if not np.isnan(ant) and ant:
                v = act / ant - 1
                if v <= -UMBRAL:
                    culpable = _quien_explica(df, per, val, seg, mes, mes - 1, baja=True) if seg else ""
                    out.append(_a("rojo", f"{monto} bajó {pct(abs(v))} en {nm}",
                                  f"Pasó de {fmt(ant, 0)} en {nombre_mes(mes - 1)} a {fmt(act, 0)} en {nm}." + culpable,
                                  "Revisa con el equipo comercial qué pasó en ese grupo antes de cerrar el mes."))
                elif v >= UMBRAL:
                    culpable = _quien_explica(df, per, val, seg, mes, mes - 1, baja=False) if seg else ""
                    out.append(_a("verde", f"{monto} subió {pct(v)} en {nm}",
                                  f"Pasó de {fmt(ant, 0)} en {nombre_mes(mes - 1)} a {fmt(act, 0)} en {nm}." + culpable,
                                  "Confirma si es un alza que se repite o algo puntual (una venta grande, una promoción)."))
            # 2. Contra el mismo mes del año pasado
            if not np.isnan(ano) and ano:
                v = act / ano - 1
                if abs(v) >= UMBRAL:
                    out.append(_a("rojo" if v < 0 else "verde",
                                  f"Frente a {nombre_mes(mes - 12)}: {'−' if v < 0 else '+'}{pct(abs(v))}",
                                  f"{nm.capitalize()} cerró en {fmt(act, 0)}; el mismo mes del año pasado fue {fmt(ano, 0)}. "
                                  "Esta comparación no se confunde con la temporada (compara meses iguales).",
                                  "Úsalo para saber si el negocio crece de verdad, no solo por la época del año."))
            # 3. Clientes que dejaron de comprar
            if cli and cli in df:
                perdidos = _clientes_perdidos(df, per, val, cli, mes)
                if len(perdidos):
                    top = perdidos.head(3)
                    nombres = ", ".join(f"{k} ({fmt(v, 0)})" for k, v in top.items())
                    out.append(_a("amarillo", f"{len(perdidos)} cliente(s) que compraban seguido no compraron en {nm}",
                                  f"Compraban en los 3 meses anteriores y en {nm} no. Los más importantes: {nombres} "
                                  f"(promedio mensual que compraban).",
                                  "Llámalos esta semana: recuperar un cliente cuesta menos que conseguir uno nuevo."))
            # 4. Concentración
            if seg and seg in df:
                part = val.groupby(df[seg].astype(str)).sum()
                tot = part.sum()
                if tot > 0 and len(part) >= 3:
                    top_k, top_v = part.idxmax(), part.max() / tot
                    if top_v >= 0.4:
                        out.append(_a("amarillo", f"Mucha dependencia de «{top_k}»",
                                      f"«{top_k}» explica el {pct(top_v)} del total de {monto} (por {seg}). Si ese grupo "
                                      "falla, se nota en todo el negocio.",
                                      "Define un plan para hacer crecer los otros grupos."))
            if cli and cli in df:
                part = val.groupby(df[cli].astype(str)).sum().sort_values(ascending=False)
                tot = part.sum()
                if tot > 0 and len(part) >= 5:
                    n20 = max(1, int(np.ceil(len(part) * 0.2)))
                    c20 = part.head(n20).sum() / tot
                    if part.iloc[0] / tot >= 0.15:
                        out.append(_a("amarillo", f"Un cliente pesa {pct(part.iloc[0] / tot)} de {monto}",
                                      f"«{part.index[0]}» es el cliente más grande. Los {n20} clientes más grandes "
                                      f"(20 %) suman el {pct(c20)}.",
                                      "Cuida la relación con ese cliente y busca más clientes de tamaño parecido."))
            # 5. Pronóstico
            if pron and pron.get("pronostico") is not None and len(pron["pronostico"]):
                p1 = float(pron["pronostico"][0])
                ult = float(pron["historia"].iloc[-1])
                if ult:
                    v = p1 / ult - 1
                    if v <= -UMBRAL:
                        out.append(_a("amarillo", f"El pronóstico anticipa una baja en {nombre_mes(pron['futuro'][0])}",
                                      f"Se esperan cerca de {fmt(p1, 0)}, {pct(abs(v))} menos que el último mes "
                                      f"({fmt(ult, 0)}). Confiabilidad del pronóstico: {pron['confianza']}.",
                                      "Prepara acciones comerciales con tiempo (promociones, visitas a clientes)."))
            # 6. Montos fuera de lo común en el mes
            sub = val[per == mes].dropna()
            if len(sub) >= 10:
                n_at, lo, hi = atipicos_iqr(val.dropna())
                if not np.isnan(hi):
                    raros = sub[sub > hi]
                    if len(raros) and raros.sum() / max(sub.sum(), 1e-9) >= 0.15:
                        out.append(_a("amarillo", f"{len(raros)} monto(s) muy por sobre lo normal en {nm}",
                                      f"Suman {fmt(raros.sum(), 0)} ({pct(raros.sum() / sub.sum())} del mes). Lo normal "
                                      f"es hasta {fmt(hi, 0)} por registro.",
                                      "Confirma que no sean errores de digitación ni ventas que se repiten."))
        elif mes is not None:
            out.append(_a("info", f"No hay datos de {nombre_mes(mes)}", "El mes elegido no tiene registros.", ""))
    # 7. Calidad de los datos
    if resumen:
        a = resumen.get("antes", {})
        filas = max(int(a.get("filas", 0) or 0), 1)
        dup = int(a.get("duplicados", 0) or 0)
        if dup:
            out.append(_a("amarillo" if dup / filas >= 0.01 else "info", f"Se quitaron {fmt(dup)} filas repetidas",
                          f"Eran el {pct(dup / filas)} del archivo. Si no se quitan, los totales salen inflados.",
                          "Pide a quien genera el archivo que revise por qué se repiten."))
        falt = int(a.get("faltantes", 0) or 0)
        celdas = filas * max(int(a.get("columnas", 1) or 1), 1)
        if falt and falt / celdas >= 0.02:
            out.append(_a("amarillo", f"Faltaban {pct(falt / celdas)} de los datos",
                          f"{fmt(falt)} celdas venían vacías y se completaron según las reglas de Limpieza.",
                          "Revisa en «Limpieza» con qué se completaron, sobre todo en montos."))
    orden = {"rojo": 0, "amarillo": 1, "verde": 2, "info": 3}
    out.sort(key=lambda x: orden[x["nivel"]])
    if not out:
        out.append(_a("verde", "Sin alertas", "No hay cambios grandes ni problemas de calidad en los datos.", ""))
    return out[:maximo]


def _quien_explica(df, per, val, seg, mes, mes_ant, baja=True) -> str:
    g = val.groupby([per, df[seg].astype(str)]).sum()
    try:
        a, b = g.xs(mes, level=0), g.xs(mes_ant, level=0)
    except KeyError:
        return ""
    dif = a.reindex(a.index.union(b.index), fill_value=0) - b.reindex(a.index.union(b.index), fill_value=0)
    if dif.empty:
        return ""
    k = dif.idxmin() if baja else dif.idxmax()
    d = dif[k]
    if (baja and d >= 0) or (not baja and d <= 0):
        return ""
    return f" La mayor parte del cambio viene de **{k}** ({'−' if d < 0 else '+'}{fmt(abs(d), 0)})."


def _clientes_perdidos(df, per, val, cli, mes) -> pd.Series:
    g = val.groupby([df[cli].astype(str), per]).sum()
    g = g[g > 0]
    previos = [mes - 1, mes - 2, mes - 3]
    tabla = g.unstack(fill_value=0)
    if not all(p in tabla.columns for p in previos):
        return pd.Series(dtype=float)
    fieles = tabla[(tabla[previos] > 0).all(axis=1)]
    actual = fieles[mes] if mes in fieles.columns else pd.Series(0, index=fieles.index)
    perdidos = fieles[actual <= 0]
    return perdidos[previos].mean(axis=1).sort_values(ascending=False)


def a_markdown(alertas: list[dict]) -> str:
    return "\n".join(f"- {a['icono']} **{a['titulo']}**. {a['texto']}" + (f" _Qué hacer:_ {a['accion']}" if a['accion'] else "")
                     for a in alertas)


def html(a: dict) -> str:
    """Tarjeta HTML (escapada) para Streamlit y para el dashboard en un archivo."""
    import html as _h
    t = _h.escape(a["texto"])
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    acc = f'<div style="margin-top:4px;font-size:.88em;color:#475569">👉 {_h.escape(a["accion"])}</div>' if a["accion"] else ""
    return (f'<div class="alerta" style="border-left:6px solid {a["color"]};background:rgba(127,127,127,.06);'
            f'border-radius:10px;padding:10px 14px;margin:6px 0">'
            f'<b style="color:{a["color"]}">{a["icono"]} {_h.escape(a["titulo"])}</b><br>{t}{acc}</div>')
