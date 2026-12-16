"""Consultas: SQL de solo lectura sobre todas las tablas cargadas, y un modelo semántico ligero.

- El validador acepta solo SELECT / WITH (como en el Lab 3): rechaza INSERT, UPDATE, DELETE, DROP...
- El modelo semántico guarda cada métrica UNA vez: fórmula, filtro, dueño y versión (Lab 2).
  El constructor de consultas arma el SQL a partir de la métrica; nadie reescribe la fórmula.
"""
from __future__ import annotations

import datetime as dt
import re

import duckdb
import pandas as pd

PROHIBIDAS = ["insert", "update", "delete", "drop", "alter", "create", "truncate", "attach", "detach",
              "copy", "install", "pragma", "grant", "revoke", "vacuum", "checkpoint"]


def _sin_comentarios_ni_textos(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def validar_sql(sql: str) -> tuple[bool, str]:
    """Devuelve (es_válida, mensaje). Solo se permite una consulta de lectura."""
    limpio = _sin_comentarios_ni_textos(sql).strip().rstrip(";").strip()
    if not limpio:
        return False, "La consulta está vacía."
    if ";" in limpio:
        return False, "Bloqueado: solo se permite una consulta a la vez."
    primera = limpio.split(None, 1)[0].lower()
    if primera not in ("select", "with", "from", "describe", "show", "summarize"):
        return False, f"Bloqueado: esta app es de solo lectura. «{primera.upper()}» no está permitido; usa SELECT."
    for p in PROHIBIDAS:
        if re.search(rf"\b{p}\b", limpio, flags=re.I):
            return False, f"Bloqueado: la instrucción «{p.upper()}» modificaría datos. Esta app es de solo lectura."
    if re.search(r"\bread_\w+\s*\(|\bglob\s*\(", limpio, flags=re.I):
        return False, "Bloqueado: la consulta solo puede usar las tablas cargadas en la app."
    return True, "Consulta de solo lectura."


def ejecutar(sql: str, tablas: dict[str, pd.DataFrame]) -> pd.DataFrame:
    ok, msg = validar_sql(sql)
    if not ok:
        raise PermissionError(msg)
    con = duckdb.connect(":memory:")
    try:
        for nombre, df in tablas.items():
            con.register(nombre, df)
        return con.execute(sql.strip().rstrip(";")).df()
    finally:
        con.close()


def q(nombre: str) -> str:
    """Cita un identificador para SQL: "Precio unitario"."""
    return '"' + str(nombre).replace('"', '""') + '"'


AGREGACIONES = {
    "Conteo de filas": "COUNT(*)",
    "Suma": "SUM({c})",
    "Promedio": "AVG({c})",
    "Mediana": "MEDIAN({c})",
    "Mínimo": "MIN({c})",
    "Máximo": "MAX({c})",
    "Conteo de distintos": "COUNT(DISTINCT {c})",
}


def nuevo_termino(nombre, tabla, condicion, descripcion, dueno, sinonimos=""):
    """Término de negocio = filtro con nombre (ej.: «zona costa» = ciudad IN (…)), con dueño y versión."""
    return dict(nombre=nombre, tabla=tabla, condicion=condicion, descripcion=descripcion, dueno=dueno, sinonimos=sinonimos,
                version=1, fecha=dt.date.today().isoformat())


def nueva_metrica(nombre, tabla, sql, filtro, descripcion, dueno, sinonimos=""):
    return dict(nombre=nombre, tabla=tabla, sql=sql, filtro=filtro or "", descripcion=descripcion,
                dueno=dueno, sinonimos=sinonimos, version=1, fecha=dt.date.today().isoformat())


def compilar(tabla: str, expresion: str, filtro_metrica: str = "", dimensiones=(), filtros=None,
             orden_desc=True, limite=None, alias="valor", agrupar_fecha=None, anios=None, condiciones=None,
             listar=None) -> str:
    """Arma el SQL. filtros = {columna: [valores]}. agrupar_fecha = (columna, 'mes'|'año'|'trimestre').
    listar = ([columnas], columna_orden): lista filas («muestra los clientes…») en vez de agregar."""
    sel, grp = [], []
    if listar:
        dimensiones, agrupar_fecha, filtro_metrica = (), None, ""
    for d in dimensiones:
        sel.append(q(d))
        grp.append(q(d))
    if agrupar_fecha:
        col, nivel = agrupar_fecha
        expr = {"año": f"year({q(col)})", "trimestre": f"strftime({q(col)}, '%Y') || '-T' || quarter({q(col)})",
                "mes": f"strftime({q(col)}, '%Y-%m')"}[nivel]
        sel.append(f"{expr} AS periodo")
        grp.append(expr)
    if listar:
        sel = [q(c) for c in listar[0]]
    else:
        sel.append(f"{expresion} AS {q(alias)}")
    where = []
    if filtro_metrica:
        where.append(f"({filtro_metrica})")
    for cond in condiciones or []:          # términos de negocio («zona costa», «mercado Japón»)
        where.append(f"({cond})")
    for col, valor in (anios or {}).items():   # {columna_fecha: 2025}
        where.append(f"year({q(col)}) = {int(valor)}")
    for col, valores in (filtros or {}).items():
        if not valores:
            continue
        lista = ", ".join("'" + str(v).replace("'", "''") + "'" for v in valores)
        where.append(f"CAST({q(col)} AS VARCHAR) IN ({lista})")
    sql = f"SELECT {', '.join(sel)}\nFROM {q(tabla)}"
    if where:
        sql += "\nWHERE " + "\n  AND ".join(where)
    if listar and listar[1]:
        sql += f"\nORDER BY {q(listar[1])} {'DESC' if orden_desc else 'ASC'}"
    if grp:
        sql += "\nGROUP BY " + ", ".join(grp)
        if agrupar_fecha:
            sql += "\nORDER BY periodo"
        else:
            sql += f"\nORDER BY {q(alias)} {'DESC' if orden_desc else 'ASC'}"
    if limite:
        sql += f"\nLIMIT {int(limite)}"
    return sql


def sello(fuente: str, tabla: str, descripcion: str, filtros=None, dueno=None, version=None, n=None) -> str:
    """Sello de fuente: toda cifra dice de dónde sale (ancla de verdad)."""
    partes = [f"Fuente: {fuente}", f"tabla «{tabla}» (datos limpios)"]
    if n is not None:
        partes.append(f"{n:,} filas".replace(",", "."))
    partes.append(f"cálculo: {descripcion}")
    f = [f"{k} ∈ {{{', '.join(map(str, v))}}}" for k, v in (filtros or {}).items() if v]
    if f:
        partes.append("filtros: " + "; ".join(f))
    if dueno:
        partes.append(f"dueño: {dueno}")
    if version:
        partes.append(f"versión {version}")
    return " · ".join(partes)
