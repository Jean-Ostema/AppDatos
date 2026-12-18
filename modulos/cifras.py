"""Sello «cifra verificada»: cada número importante se calcula dos veces por caminos independientes.

1) con pandas (el mismo cálculo que usa la app) y
2) con SQL escrito a mano y ejecutado en DuckDB (solo lectura).
Si los dos dan lo mismo, la cifra lleva ✔ y un código de verificación corto. El código depende de la tabla, del
cálculo y del valor: si alguien cambia el número en el Word o en el Excel, el código deja de calzar.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from . import consultas
from .analisis import fmt

MARCA = "✔"
TOLERANCIA = 1e-6


def _sql_filtro(col_fecha: str | None, desde=None, hasta=None, filtro: dict | None = None) -> str:
    cond = []
    if col_fecha and desde is not None:
        cond.append(f'{consultas.q(col_fecha)} >= TIMESTAMP \'{pd.Timestamp(desde):%Y-%m-%d %H:%M:%S}\'')
    if col_fecha and hasta is not None:
        cond.append(f'{consultas.q(col_fecha)} < TIMESTAMP \'{pd.Timestamp(hasta):%Y-%m-%d %H:%M:%S}\'')
    for c, v in (filtro or {}).items():
        v_ = str(v).replace("'", "''")
        cond.append(f"CAST({consultas.q(c)} AS VARCHAR) = '{v_}'")
    return (" WHERE " + " AND ".join(cond)) if cond else ""


def _pandas(df, calculo, columna, col_fecha, desde, hasta, filtro):
    m = pd.Series(True, index=df.index)
    if col_fecha and (desde is not None or hasta is not None):
        f = pd.to_datetime(df[col_fecha], errors="coerce")
        if desde is not None:
            m &= f >= pd.Timestamp(desde)
        if hasta is not None:
            m &= f < pd.Timestamp(hasta)
    for c, v in (filtro or {}).items():
        m &= df[c].astype(str) == str(v)
    sub = df[m]
    if calculo == "conteo":
        return float(len(sub))
    s = pd.to_numeric(sub[columna], errors="coerce")
    if calculo == "suma":
        return float(s.sum())
    if calculo == "promedio":
        return float(s.mean()) if s.notna().any() else float("nan")
    if calculo == "distintos":
        return float(sub[columna].nunique())
    raise ValueError(calculo)


SQL_AGG = {"conteo": "COUNT(*)", "suma": "COALESCE(SUM({c}), 0)", "promedio": "AVG({c})", "distintos": "COUNT(DISTINCT {c})"}


def verificar(df: pd.DataFrame, tabla: str, etiqueta: str, calculo: str, columna: str | None = None,
              col_fecha: str | None = None, desde=None, hasta=None, filtro: dict | None = None, decimales: int = 0) -> dict:
    """Calcula la cifra por dos caminos y devuelve {etiqueta, valor, texto, ok, sql, codigo}."""
    v1 = _pandas(df, calculo, columna, col_fecha, desde, hasta, filtro)
    agg = SQL_AGG[calculo].format(c=consultas.q(columna) if columna else "*")
    sql = f"SELECT {agg} AS valor FROM {consultas.q(tabla)}{_sql_filtro(col_fecha, desde, hasta, filtro)}"
    try:
        v2 = consultas.ejecutar(sql, {tabla: df}).iloc[0, 0]
        v2 = float(v2) if v2 is not None else float("nan")
    except Exception:  # noqa: BLE001
        v2 = float("nan")
    ambos_nan = np.isnan(v1) and np.isnan(v2)
    ok = bool(ambos_nan or (not np.isnan(v1) and not np.isnan(v2)
                            and abs(v1 - v2) <= TOLERANCIA * max(1.0, abs(v1))))
    texto = fmt(v1, decimales) if not np.isnan(v1) else "—"
    codigo = hashlib.sha256(f"{tabla}|{len(df)}|{sql}|{round(v1, 6) if not np.isnan(v1) else 'nan'}".encode()).hexdigest()[:8].upper()
    return dict(etiqueta=etiqueta, valor=v1, control=v2, texto=texto, ok=ok, sql=sql, codigo=codigo)


def con_sello(c: dict) -> str:
    """Texto para mostrar: «1.234 ✔» si está verificada, «1.234 ⚠» si no."""
    return f"{c['texto']} {MARCA if c['ok'] else '⚠'}"


def tabla(cifras: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{"Cifra": c["etiqueta"], "Valor": c["texto"],
                          "Estado": f"{MARCA} Verificada" if c["ok"] else "⚠ No calza: revisar",
                          "Código": c["codigo"], "Cálculo de control (SQL)": c["sql"]} for c in cifras])


def cifras_tabla(df: pd.DataFrame, tabla_: str, metrica: str | None, col_fecha: str | None = None) -> list[dict]:
    """Cifras básicas de una tabla: registros, total y promedio de la métrica principal, primer y último dato."""
    out = [verificar(df, tabla_, "Registros", "conteo")]
    if metrica and metrica in df:
        out.append(verificar(df, tabla_, f"Total de {metrica}", "suma", metrica, decimales=0))
        out.append(verificar(df, tabla_, f"Promedio de {metrica}", "promedio", metrica, decimales=2))
    return out
