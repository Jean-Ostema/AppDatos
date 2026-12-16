"""Transformación de datos (después de limpiar): columnas calculadas, filtros, partes de fecha, rangos,
agrupar categorías, texto, renombrar, quitar columnas, dividir columnas y cambiar tipo.

Cada paso es un diccionario simple, así se puede guardar en una plantilla y repetir igual cada mes.
Además hay operaciones que crean una TABLA NUEVA: resumir (agrupar), unir dos tablas y apilar archivos.
Todo lo que usa SQL pasa por el validador de solo lectura.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from . import consultas
from .limpieza import a_fecha, a_numero

q = consultas.q

TIPOS = {
    "calcular": "➕ Columna calculada",
    "filtrar": "🔍 Filtrar filas",
    "partes_fecha": "📅 Partes de una fecha",
    "rangos": "📏 Rangos (tramos) de un número",
    "reemplazar": "🔁 Agrupar o renombrar categorías",
    "texto": "🔠 Mayúsculas / minúsculas / tildes",
    "dividir": "✂️ Dividir una columna",
    "renombrar": "🏷️ Renombrar columnas",
    "quitar": "🗑️ Quitar columnas",
    "tipo": "🔄 Cambiar tipo de dato",
}
PARTES_FECHA = ["año", "trimestre", "mes", "nombre del mes", "año-mes", "día", "día de la semana", "semana del año"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
OPERADORES = ["=", "≠", ">", "≥", "<", "≤", "contiene", "está en la lista", "está vacío", "no está vacío"]
AGREGACIONES = {"Suma": "SUM", "Promedio": "AVG", "Mediana": "MEDIAN", "Mínimo": "MIN", "Máximo": "MAX",
                "Conteo": "COUNT", "Conteo de distintos": "COUNT_DISTINCT"}


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _expr_segura(expresion: str) -> str:
    """Una expresión SQL de columna (sin ; ni palabras de escritura)."""
    e = (expresion or "").strip()
    if not e:
        raise ValueError("Escribe la fórmula.")
    if ";" in e:
        raise ValueError("La fórmula no puede tener «;».")
    ok, msg = consultas.validar_sql(f"SELECT {e} FROM t")
    if not ok:
        raise ValueError(msg)
    return e


def _literal(v) -> str:
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
        return repr(float(v)) if isinstance(v, float) else str(int(v))
    return "'" + str(v).replace("'", "''") + "'"


def condicion(columna: str, operador: str, valor="", es_numero=False) -> str:
    """Arma la condición SQL de un filtro sin código."""
    c = q(columna)
    if operador == "está vacío":
        return f"{c} IS NULL"
    if operador == "no está vacío":
        return f"{c} IS NOT NULL"
    if operador == "contiene":
        return f"CAST({c} AS VARCHAR) ILIKE {_literal('%' + str(valor) + '%')}"
    if operador == "está en la lista":
        vals = valor if isinstance(valor, (list, tuple)) else [v.strip() for v in str(valor).split(",") if v.strip()]
        return f"CAST({c} AS VARCHAR) IN ({', '.join(_literal(v) for v in vals)})"
    op = {"=": "=", "≠": "<>", ">": ">", "≥": ">=", "<": "<", "≤": "<="}[operador]
    if es_numero:
        try:
            return f"{c} {op} {float(str(valor).replace(',', '.'))}"
        except ValueError as e:
            raise ValueError(f"«{valor}» no es un número.") from e
    return f"CAST({c} AS VARCHAR) {op} {_literal(valor)}"


def describir(p: dict) -> str:
    t = p["tipo"]
    if t == "calcular":
        return f"Nueva columna «{p['nombre']}» = {p['formula']}"
    if t == "filtrar":
        return f"{'Quedarse solo con' if p.get('mantener', True) else 'Quitar'} las filas donde {p['condicion']}"
    if t == "partes_fecha":
        return f"De «{p['columna']}» sacar: {', '.join(p['partes'])}"
    if t == "rangos":
        return f"«{p['nombre']}» = tramos de «{p['columna']}» ({', '.join(map(str, p['cortes']))})"
    if t == "reemplazar":
        return f"En «{p['columna']}»: " + "; ".join(f"{a} → {b}" for a, b in p["mapa"].items()) + \
            (f" (en nueva columna «{p['destino']}»)" if p.get("destino") else "")
    if t == "texto":
        return f"«{p['columna']}» en {p['accion']}"
    if t == "dividir":
        return f"Dividir «{p['columna']}» por «{p['separador']}» en {', '.join(p['nombres'])}"
    if t == "renombrar":
        return "Renombrar " + ", ".join(f"{a} → {b}" for a, b in p["mapa"].items())
    if t == "quitar":
        return "Quitar " + ", ".join(p["columnas"])
    if t == "tipo":
        return f"«{p['columna']}» a {p['a']}"
    return str(p)


def aplicar_paso(df: pd.DataFrame, p: dict) -> pd.DataFrame:
    t = p["tipo"]
    if t == "calcular":
        nombre = p["nombre"].strip()
        if not nombre:
            raise ValueError("La columna nueva necesita nombre.")
        e = _expr_segura(p["formula"])
        sql = f"SELECT *, ({e}) AS {q(nombre)} FROM datos" if nombre not in df.columns else \
              f"SELECT * REPLACE (({e}) AS {q(nombre)}) FROM datos"
        return consultas.ejecutar(sql, {"datos": df})
    if t == "filtrar":
        cond = _expr_segura(p["condicion"])
        mantener = p.get("mantener", True)
        sql = f"SELECT * FROM datos WHERE {'' if mantener else 'NOT '}COALESCE(({cond}), FALSE)"
        return consultas.ejecutar(sql, {"datos": df})
    out = df.copy()
    if t == "partes_fecha":
        s = out[p["columna"]]
        if not pd.api.types.is_datetime64_any_dtype(s):
            s = pd.to_datetime(s, errors="coerce")
        base = p.get("prefijo") or p["columna"]
        for parte in p["partes"]:
            col = f"{base}_{parte.replace(' ', '_').replace('-', '_')}"
            if parte == "año":
                out[col] = s.dt.year.astype("Int64")
            elif parte == "trimestre":
                out[col] = ("T" + s.dt.quarter.astype("Int64").astype(str)).where(s.notna())
            elif parte == "mes":
                out[col] = s.dt.month.astype("Int64")
            elif parte == "nombre del mes":
                out[col] = s.dt.month.map(lambda m: MESES[int(m) - 1] if pd.notna(m) else None)
            elif parte == "año-mes":
                out[col] = s.dt.strftime("%Y-%m").where(s.notna())
            elif parte == "día":
                out[col] = s.dt.day.astype("Int64")
            elif parte == "día de la semana":
                out[col] = s.dt.dayofweek.map(lambda d: DIAS[int(d)] if pd.notna(d) else None)
            elif parte == "semana del año":
                out[col] = s.dt.isocalendar().week.astype("Int64")
        return out
    if t == "rangos":
        cortes = sorted(float(c) for c in p["cortes"])
        if not cortes:
            raise ValueError("Indica al menos un corte.")
        bordes = [-np.inf] + cortes + [np.inf]
        etiquetas = p.get("etiquetas") or []
        if len(etiquetas) != len(bordes) - 1:
            from .analisis import fmt
            etiquetas = [f"menos de {fmt(cortes[0])}"] + \
                        [f"{fmt(a)} a {fmt(b)}" for a, b in zip(cortes[:-1], cortes[1:])] + [f"{fmt(cortes[-1])} o más"]
        out[p["nombre"]] = pd.cut(pd.to_numeric(out[p["columna"]], errors="coerce"), bordes, labels=etiquetas,
                                  right=False).astype(object)
        return out
    if t == "reemplazar":
        destino = p.get("destino") or p["columna"]
        s = out[p["columna"]].astype(object)
        out[destino] = s.map(lambda v: p["mapa"].get(str(v), v) if pd.notna(v) else v)
        return out
    if t == "texto":
        s = out[p["columna"]]
        m = s.notna()
        txt = s[m].astype(str)
        txt = {"MAYÚSCULAS": txt.str.upper(), "minúsculas": txt.str.lower(), "Tipo Título": txt.str.title(),
               "sin tildes": txt.map(_sin_tildes)}[p["accion"]]
        out[p["columna"]] = s.astype(object)
        out.loc[m, p["columna"]] = txt
        return out
    if t == "dividir":
        partes = out[p["columna"]].astype("string").str.split(p["separador"], n=len(p["nombres"]) - 1, expand=True, regex=False)
        for i, n in enumerate(p["nombres"]):
            out[n] = partes[i].str.strip() if i in partes.columns else None
        return out
    if t == "renombrar":
        choque = [b for a, b in p["mapa"].items() if b in out.columns and b != a]
        if choque:
            raise ValueError("Ya existe una columna llamada " + ", ".join(choque))
        return out.rename(columns=p["mapa"])
    if t == "quitar":
        return out.drop(columns=[c for c in p["columnas"] if c in out.columns])
    if t == "tipo":
        s = out[p["columna"]]
        if p["a"] == "número":
            out[p["columna"]] = a_numero(s.astype(object))[0]
        elif p["a"] == "fecha":
            r = a_fecha(s.astype(object).astype(str).where(s.notna()), p.get("dia_primero", True))
            out[p["columna"]] = r[0] if isinstance(r, tuple) else r
        else:
            out[p["columna"]] = s.map(lambda v: None if pd.isna(v) else (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)))
        return out
    raise ValueError(f"Paso desconocido: {t}")


def aplicar(df: pd.DataFrame, pasos: list[dict]) -> tuple[pd.DataFrame, list[dict]]:
    """Aplica los pasos en orden. Un paso que falla (por ejemplo, porque cambió el archivo) se salta y se informa."""
    registro = []
    for i, p in enumerate(pasos or []):
        filas_antes, cols_antes = df.shape
        try:
            df = aplicar_paso(df, p)
            registro.append(dict(n=i + 1, paso=describir(p), ok=True, filas=df.shape[0], columnas=df.shape[1],
                                 detalle=f"{filas_antes - df.shape[0]} filas quitadas" if df.shape[0] != filas_antes else
                                 (f"{df.shape[1] - cols_antes:+d} columnas" if df.shape[1] != cols_antes else "")))
        except Exception as e:  # noqa: BLE001
            registro.append(dict(n=i + 1, paso=describir(p), ok=False, filas=filas_antes, columnas=cols_antes, detalle=str(e)))
    return df, registro


# ─────────────── Operaciones que crean una tabla nueva ───────────────
def sql_resumir(tabla: str, dimensiones: list[str], calculos: list[tuple[str, str, str]]) -> str:
    """calculos = [(agregación, columna, nombre)]."""
    sel = [q(d) for d in dimensiones]
    for agg, col, nombre in calculos:
        f = AGREGACIONES[agg]
        expr = "COUNT(*)" if f == "COUNT" and not col else (f"COUNT(DISTINCT {q(col)})" if f == "COUNT_DISTINCT" else f"{f}({q(col)})")
        sel.append(f"{expr} AS {q(nombre)}")
    if not sel:
        raise ValueError("Elige al menos un cálculo.")
    sql = f"SELECT {', '.join(sel)}\nFROM {q(tabla)}"
    if dimensiones:
        sql += "\nGROUP BY " + ", ".join(q(d) for d in dimensiones) + "\nORDER BY " + ", ".join(q(d) for d in dimensiones)
    return sql


def sql_unir(izq: str, der: str, claves: list[tuple[str, str]], tipo: str, cols_der: list[str]) -> str:
    """Une dos tablas. tipo: 'Solo las que coinciden' (INNER) o 'Todas las de la izquierda' (LEFT)."""
    if not claves:
        raise ValueError("Elige la columna en común.")
    join = {"Solo las filas que coinciden": "INNER JOIN", "Todas las filas de la primera tabla": "LEFT JOIN"}[tipo]
    on = " AND ".join(f"CAST(a.{q(a)} AS VARCHAR) = CAST(b.{q(b)} AS VARCHAR)" for a, b in claves)
    claves_b = {b for _, b in claves}
    extra = [f"b.{q(c)}" for c in cols_der if c not in claves_b]
    return f"SELECT a.*{', ' if extra else ''}{', '.join(extra)}\nFROM {q(izq)} a\n{join} {q(der)} b ON {on}"


def apilar(tablas: dict[str, pd.DataFrame], nombres: list[str], columna_origen: bool = True) -> pd.DataFrame:
    """Pone una tabla debajo de otra (por ejemplo, los archivos de cada mes). Une por nombre de columna."""
    if len(nombres) < 2:
        raise ValueError("Elige al menos dos tablas.")
    partes = []
    for n in nombres:
        d = tablas[n].copy()
        if columna_origen:
            d["origen"] = n
        partes.append(d)
    return pd.concat(partes, ignore_index=True, sort=False)


def nombre_valido(nombre: str) -> str:
    n = re.sub(r"\s+", " ", str(nombre or "")).strip()
    if not n:
        raise ValueError("Falta el nombre.")
    return n
