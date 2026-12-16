"""Validaciones antes de entregar un informe.

Cada regla devuelve un resultado con nivel:
  "error"        → hay que revisar antes de entregar (el informe podría estar mal)
  "advertencia"  → se puede entregar, pero hay que mencionarlo
  "ok"           → la regla se revisó y pasó
El veredicto final es: No apto / Apto con observaciones / Apto.
"""
from __future__ import annotations

import datetime as dt
import re

import numpy as np
import pandas as pd

from .privacidad import detectar as detectar_personales
from .analisis import atipicos_iqr, calidad, es_id, fmt, metricas, pct
from .limpieza import tipo_columna

_MONTO = re.compile(r"(venta|ventas|monto|importe|total|precio|price|sales|amount|costo|cost|ingreso|valor|cantidad|qty|quantity|unidades|stock)", re.I)
_CANT = re.compile(r"(cantidad|qty|quantity|unidades|units|quantityordered)", re.I)
_PRECIO = re.compile(r"(precio|price|priceeach|valor_unitario|unit_price|p_unit)", re.I)
_TOTAL = re.compile(r"(venta|ventas|total|monto|importe|sales|amount|subtotal)", re.I)


def _r(nivel, regla, detalle, n=0):
    return dict(nivel=nivel, regla=regla, detalle=detalle, n=int(n))


def validar(df: pd.DataFrame, original: pd.DataFrame, resumen: dict, requeridas=(), hoy=None,
            conocidas: dict | None = None) -> list[dict]:
    """conocidas = {regla: motivo}: observaciones ya revisadas y aceptadas (vienen de la plantilla).
    Un error conocido baja a advertencia y muestra el motivo, pero nunca se oculta."""
    res = _validar(df, original, resumen, requeridas, hoy)
    for r in res:
        motivo = (conocidas or {}).get(r["regla"])
        if motivo and r["nivel"] != "ok":
            r["nivel"] = "advertencia"
            r["detalle"] += f" ✔ Revisado y aceptado en la plantilla: {motivo}"
    return res


def _validar(df, original, resumen, requeridas=(), hoy=None) -> list[dict]:
    hoy = pd.Timestamp(hoy or dt.date.today())
    res = []
    n = len(df)

    # 1. Columnas requeridas (vienen de la plantilla)
    if requeridas:
        faltan = [c for c in requeridas if c not in df.columns]
        if faltan:
            res.append(_r("error", "Columnas requeridas", "Faltan columnas que la plantilla exige: " + ", ".join(faltan), len(faltan)))
        else:
            res.append(_r("ok", "Columnas requeridas", f"Están las {len(requeridas)} columnas que exige la plantilla."))

    # 2. Volumen
    if n == 0:
        res.append(_r("error", "Volumen", "La tabla quedó vacía después de limpiar."))
        return res
    if n < 30:
        res.append(_r("advertencia", "Volumen", f"Solo hay {n} filas: las estadísticas pueden ser poco estables.", n))
    else:
        res.append(_r("ok", "Volumen", f"{fmt(n)} filas para analizar."))

    # 3. Fechas imposibles o futuras
    for c in df.columns:
        if tipo_columna(df[c]) != "fecha":
            continue
        s = df[c].dropna()
        imposibles = int(((s.dt.year < 1900) | (s > hoy + pd.Timedelta(days=366))).sum())
        futuras = int(((s > hoy) & (s <= hoy + pd.Timedelta(days=366))).sum())
        if imposibles:
            res.append(_r("error", "Fechas imposibles", f"«{c}» tiene {fmt(imposibles)} fechas antes de 1900 o más de un año en el futuro.", imposibles))
        if futuras:
            res.append(_r("advertencia", "Fechas futuras", f"«{c}» tiene {fmt(futuras)} fechas posteriores a hoy.", futuras))
        if not imposibles and not futuras and len(s):
            res.append(_r("ok", "Fechas", f"«{c}» va de {s.min():%d-%m-%Y} a {s.max():%d-%m-%Y}."))

    # 4. Montos o cantidades negativas
    for c in [c for c in df.columns if tipo_columna(df[c]) == "número" and not es_id(df, c)]:
        if _MONTO.search(c):
            neg = int((df[c] < 0).sum())
            if neg:
                res.append(_r("advertencia", "Valores negativos", f"«{c}» tiene {fmt(neg)} valores negativos (¿devoluciones o errores?).", neg))

    # 5. Totales que no cuadran: cantidad × precio ≈ total
    nums = metricas(df)
    todas_num = [c for c in df.columns if tipo_columna(df[c]) == "número" and not es_id(df, c)]
    cants = [c for c in todas_num if _CANT.search(c)]
    precios = [c for c in todas_num if _PRECIO.search(c)]
    totales = [c for c in todas_num if _TOTAL.search(c) and c not in precios and c not in cants]
    for q in cants[:1]:
        for p in precios[:1]:
            for t in totales[:1]:
                calc = df[q] * df[p]
                base = df[t].abs().replace(0, np.nan)
                dif = ((calc - df[t]).abs() / base) > 0.01
                malos = int(dif.sum())
                if malos:
                    nivel = "error" if malos / n > 0.05 else "advertencia"
                    res.append(_r(nivel, "Totales que no cuadran",
                                  f"En {fmt(malos)} filas ({pct(malos / n)}) «{q}» × «{p}» no coincide con «{t}» (diferencia > 1%). "
                                  f"Puede ser un precio truncado, descuentos o faltantes reemplazados: define qué columna es la oficial.", malos))
                else:
                    res.append(_r("ok", "Totales", f"«{q}» × «{p}» coincide con «{t}» en todas las filas."))

    # 6. Claves duplicadas
    for c in df.columns:
        if re.search(r"(^id$|_id$|^id_)", c, re.I):
            d = int(df[c].duplicated().sum())
            if d and df[c].nunique() > 0.5 * n:   # solo si de verdad parece una clave (QTR_ID o YEAR_ID no lo son)
                res.append(_r("advertencia", "Claves repetidas", f"«{c}» parece una clave única pero tiene {fmt(d)} valores repetidos.", d))

    # 7. Faltantes en los datos originales e imputaciones
    for c in original.columns:
        p = original[c].isna().mean() if len(original) else 0
        nombre = str(c).strip()
        if nombre not in df.columns:     # la columna se quitó a propósito en la limpieza
            continue
        if p > 0.5:
            res.append(_r("error", "Columna muy incompleta", f"«{nombre}» venía con {pct(p)} de faltantes: no la uses para conclusiones.", int(original[c].isna().sum())))
        elif p > 0.2:
            res.append(_r("advertencia", "Columna incompleta", f"«{nombre}» venía con {pct(p)} de faltantes.", int(original[c].isna().sum())))
    for c, k in (resumen.get("imputados") or {}).items():
        if n and k / n > 0.10:
            res.append(_r("advertencia", "Muchos valores reemplazados", f"En «{c}» se reemplazaron {fmt(k)} faltantes ({pct(k / n)}): las cifras dependen de esa regla.", k))
    for c, k in (resumen.get("no_convertidos") or {}).items():
        res.append(_r("advertencia", "Valores inválidos", f"«{c}» tenía {fmt(k)} valores que no eran números o fechas válidas; pasaron a faltante.", k))

    # 8. Atípicos extremos (más allá de 3 × IQR)
    for c in nums:
        s = df[c].dropna()
        if len(s) < 10:
            continue
        q1, q3 = s.quantile(.25), s.quantile(.75)
        iqr = q3 - q1
        if iqr <= 0:
            continue
        ext = int(((s < q1 - 3 * iqr) | (s > q3 + 3 * iqr)).sum())
        if ext:
            res.append(_r("advertencia", "Valores extremos", f"«{c}» tiene {fmt(ext)} valores muy extremos (más de 3 IQR). Revisa si son errores de digitación.", ext))

    # 9. Columnas constantes
    const = [c for c in df.columns if df[c].nunique(dropna=True) <= 1]
    if const:
        res.append(_r("advertencia", "Columnas sin variación", "No aportan al análisis: " + ", ".join(map(str, const)), len(const)))

    # 10. Datos personales (riesgo 1 de la guía del caso)
    pers = detectar_personales(df)
    if pers:
        res.append(_r("advertencia", "Datos personales",
                      "Columnas con datos de personas: " + ", ".join(f"{c} ({t})" for c, t in pers.items())
                      + ". No se envían a la IA; quítalas en Limpieza si no las necesitas.", len(pers)))
    else:
        res.append(_r("ok", "Datos personales", "No se detectaron columnas con datos de personas."))

    # 11. Duplicados (informativo)
    d0 = resumen["antes"]["duplicados"]
    if d0:
        res.append(_r("advertencia", "Duplicados en el origen", f"El archivo traía {fmt(d0)} filas duplicadas (ya eliminadas). Corrígelo en el sistema fuente.", d0))
    else:
        res.append(_r("ok", "Duplicados", "El archivo no traía filas duplicadas."))
    return res


def veredicto(resultados: list[dict], resumen: dict, df: pd.DataFrame) -> dict:
    errores = sum(r["nivel"] == "error" for r in resultados)
    adv = sum(r["nivel"] == "advertencia" for r in resultados)
    q = calidad(resumen, df, metricas(df))
    # El puntaje combina el índice de calidad con las validaciones
    puntaje = max(0.0, min(100.0, q["indice"] - 15 * errores - 3 * adv))
    if errores:
        estado, color, texto = "No apto", "#b42324", "Hay errores que pueden cambiar las cifras. Revísalos antes de entregar el informe."
    elif adv:
        estado, color, texto = "Apto con observaciones", "#946200", "Se puede entregar, mencionando las observaciones."
    else:
        estado, color, texto = "Apto", "#13794a", "Los datos pasaron todas las validaciones."
    return dict(estado=estado, color=color, texto=texto, puntaje=puntaje, errores=errores, advertencias=adv, indice=q["indice"])


def tabla(resultados) -> pd.DataFrame:
    icono = {"error": "⛔ Error", "advertencia": "⚠️ Advertencia", "ok": "✅ OK"}
    orden = {"error": 0, "advertencia": 1, "ok": 2}
    filas = sorted(resultados, key=lambda r: orden[r["nivel"]])
    return pd.DataFrame([{"Estado": icono[r["nivel"]], "Regla": r["regla"], "Detalle": r["detalle"]} for r in filas])
