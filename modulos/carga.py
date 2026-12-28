"""Carga de datos: archivos (CSV, Excel, JSON, Parquet, SQLite) y bases de datos externas.

Todo se procesa en este computador: los datos no se envían a ningún servidor.
Los archivos se leen como texto para que la limpieza decida los tipos con reglas claras.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import sqlite3
import tempfile

import pandas as pd

# Valores que se consideran "dato faltante". "NA" NO está en la lista a propósito:
# en Sample Sales "NA" es North America (lección del modelo semántico).
FALTANTES_DEFECTO = ["", "null", "NULL", "Null", "None", "none", "nan", "NaN", "NAN",
                     "N/A", "n/a", "#N/A", "-", "--", "?", "s/d", "S/D"]

EXTENSIONES = ["csv", "txt", "tsv", "xlsx", "xls", "json", "parquet", "db", "sqlite", "sqlite3"]


def nombre_tabla(nombre: str, existentes=()) -> str:
    """Convierte un nombre de archivo en un nombre de tabla válido para SQL (sin tildes ni espacios)."""
    base = os.path.splitext(nombre)[0]
    tr = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    base = re.sub(r"[^0-9a-zA-Z_]+", "_", base.translate(tr)).strip("_").lower() or "tabla"
    if base[0].isdigit():
        base = "t_" + base
    nombre_final, i = base, 2
    while nombre_final in existentes:
        nombre_final, i = f"{base}_{i}", i + 1
    return nombre_final


def _decodificar(datos: bytes) -> tuple[str, str]:
    """Intenta UTF-8 (con o sin BOM) y si falla usa latin-1."""
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return datos.decode(cod), cod
        except UnicodeDecodeError:
            continue
    return datos.decode("latin-1", errors="replace"), "latin-1"


def _detectar_separador(texto: str) -> str:
    """Detecta coma, punto y coma, tabulador o barra vertical mirando las primeras líneas."""
    muestra = "\n".join(texto.splitlines()[:50])
    try:
        return csv.Sniffer().sniff(muestra, delimiters=",;\t|").delimiter
    except csv.Error:
        conteos = {s: muestra.count(s) for s in [",", ";", "\t", "|"]}
        return max(conteos, key=conteos.get)


def _como_texto(df: pd.DataFrame) -> pd.DataFrame:
    """Deja todas las celdas como texto (o vacío) para que la limpieza infiera los tipos."""
    df = df.copy()
    for c in df.columns:
        df[c] = df[c].map(lambda v: None if v is None or (isinstance(v, float) and pd.isna(v)) else str(v))
    df.columns = [str(c) for c in df.columns]
    return df


LIMITE_GRANDE = 20 * 1024 * 1024   # sobre 20 MB se usa el lector rápido de DuckDB


def leer_csv_grande(datos: bytes, faltantes) -> tuple[pd.DataFrame, str]:
    """Lector rápido para archivos grandes (millones de filas): DuckDB detecta separador y tipos."""
    import duckdb

    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        tmp.write(datos)
        ruta = tmp.name
    try:
        con = duckdb.connect(":memory:")
        nulos = [v for v in faltantes if v != ""]
        ultimo_error = None
        for cod in ("utf-8", "latin-1"):
            try:
                rel = con.execute(
                    "SELECT * FROM read_csv(?, auto_detect=true, header=true, encoding=?, nullstr=?, "
                    "sample_size=-1, ignore_errors=false)", [ruta, cod, [""] + nulos])
                df = rel.df()
                con.close()
                return df, f"lector rápido DuckDB, codificación {cod}"
            except Exception as e:  # noqa: BLE001
                ultimo_error = e
        con.close()
        raise ValueError(f"No se pudo leer el archivo grande: {ultimo_error}")
    finally:
        try:
            os.remove(ruta)
        except OSError:
            pass


def leer_csv(datos: bytes, faltantes) -> tuple[pd.DataFrame, str]:
    if len(datos) > LIMITE_GRANDE:
        try:
            return leer_csv_grande(datos, faltantes)
        except Exception:  # noqa: BLE001  si DuckDB no puede, se usa el lector normal
            pass
    texto, cod = _decodificar(datos)
    sep = _detectar_separador(texto)
    df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, keep_default_na=False,
                     na_values=list(faltantes), skipinitialspace=False, engine="python")
    nombre_sep = {",": "coma", ";": "punto y coma", "\t": "tabulador", "|": "barra vertical"}[sep]
    return df, f"separador {nombre_sep}, codificación {cod}"


def leer_archivo(nombre: str, datos: bytes, faltantes=FALTANTES_DEFECTO) -> list[dict]:
    """Lee un archivo y devuelve una lista de tablas: [{nombre, df, fuente, detalle}].

    Un Excel con varias hojas o una base SQLite con varias tablas devuelven varias tablas.
    """
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    tablas = []
    if ext in ("csv", "txt", "tsv"):
        df, detalle = leer_csv(datos, faltantes)
        tablas.append(dict(nombre=nombre, df=df, fuente=nombre, detalle=detalle))
    elif ext in ("xlsx", "xls"):
        hojas = pd.read_excel(io.BytesIO(datos), sheet_name=None, dtype=str,
                              keep_default_na=False, na_values=list(faltantes))
        for hoja, df in hojas.items():
            if df.dropna(how="all").empty:
                continue
            etiqueta = nombre if len(hojas) == 1 else f"{os.path.splitext(nombre)[0]}_{hoja}"
            tablas.append(dict(nombre=etiqueta, df=df, fuente=f"{nombre} · hoja {hoja}", detalle="Excel"))
    elif ext == "json":
        texto, _ = _decodificar(datos)
        try:
            df = pd.read_json(io.StringIO(texto))
        except ValueError:
            df = pd.read_json(io.StringIO(texto), lines=True)
        if any(isinstance(v, (dict, list)) for v in df.iloc[:20].to_numpy().ravel()):
            import json
            df = pd.json_normalize(json.loads(texto))
        tablas.append(dict(nombre=nombre, df=_como_texto(df), fuente=nombre, detalle="JSON"))
    elif ext == "parquet":
        df = pd.read_parquet(io.BytesIO(datos))
        tablas.append(dict(nombre=nombre, df=_como_texto(df), fuente=nombre, detalle="Parquet"))
    elif ext in ("db", "sqlite", "sqlite3"):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as tmp:
            tmp.write(datos)
            ruta = tmp.name
        try:
            con = sqlite3.connect(ruta)
            nombres = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
            for t in nombres:
                df = pd.read_sql_query(f'SELECT * FROM "{t}"', con)
                tablas.append(dict(nombre=t, df=_como_texto(df), fuente=f"{nombre} · tabla {t}",
                                   detalle="base SQLite"))
            con.close()
        finally:
            try:
                os.remove(ruta)
            except OSError:
                pass
    else:
        raise ValueError(f"Formato no soportado: .{ext}. Usa CSV, Excel, JSON, Parquet o SQLite.")
    for t in tablas:
        t["bytes"] = len(datos)   # tamaño del archivo (el Lab 1 lo muestra en kB)
    return tablas


# Conector que trae la app para cada motor (requirements.txt). Permite escribir la dirección sin nombrarlo: «mysql://…»
_CONECTORES = {"postgresql": "postgresql+psycopg2", "postgres": "postgresql+psycopg2", "mysql": "mysql+pymysql",
               "mariadb": "mariadb+pymysql", "mssql": "mssql+pymssql", "sqlserver": "mssql+pymssql"}


def _motor(url: str):
    """Motor de SQLAlchemy para la dirección escrita por la persona, con un mensaje claro si no se puede usar."""
    from sqlalchemy import create_engine
    from sqlalchemy.exc import ArgumentError, NoSuchModuleError

    esquema, sep, resto = url.strip().partition("://")
    try:
        return create_engine(_CONECTORES.get(esquema.lower(), esquema) + sep + resto)
    except NoSuchModuleError:
        raise ValueError("ese tipo de base no está disponible. Usa PostgreSQL, MySQL, SQL Server o SQLite.") from None
    except ImportError:
        raise ValueError(f"falta el conector de {motor_legible(url)} en este computador. Instala la última versión de "
                         "DataCleanboard. En Mac, SQL Server necesita macOS 14 o superior (macOS 13 si es Intel).") from None
    except (ArgumentError, ValueError):   # sin repetir la dirección: lleva la clave
        raise ValueError("la dirección no es válida. Si la clave tiene símbolos, escríbelos así: @ es %40, # es %23, "
                         "/ es %2F y : es %3A.") from None


def leer_base_externa(url: str, consulta_o_tablas) -> list[dict]:
    """Lee de una base de datos externa con SQLAlchemy (PostgreSQL, MySQL, SQL Server, SQLite...).

    consulta_o_tablas: una consulta SELECT (texto) o una lista de nombres de tabla.
    """
    from sqlalchemy import text

    motor = _motor(url)
    tablas = []
    with motor.connect() as con:
        if isinstance(consulta_o_tablas, str):
            df = pd.read_sql_query(text(consulta_o_tablas), con)
            tablas.append(dict(nombre="consulta_base", df=_como_texto(df), fuente="consulta a base externa",
                               detalle=motor.dialect.name))
        else:
            for t in consulta_o_tablas:
                df = pd.read_sql_table(t, con)
                tablas.append(dict(nombre=t, df=_como_texto(df), fuente=f"base {motor.dialect.name} · tabla {t}",
                                   detalle=motor.dialect.name))
    motor.dispose()
    return tablas


def listar_tablas_externas(url: str) -> list[str]:
    from sqlalchemy import inspect

    motor = _motor(url)
    try:
        return inspect(motor).get_table_names()
    finally:
        motor.dispose()


def huella_df(df: pd.DataFrame) -> str:
    """Huella del contenido de una tabla (para saber si la base cambió desde la última lectura)."""
    h = hashlib.sha256(f"{df.shape}|{list(map(str, df.columns))}".encode())
    h.update(str(int(pd.util.hash_pandas_object(df.astype(str), index=False).sum())).encode())
    return h.hexdigest()


def motor_legible(url: str) -> str:
    """«postgresql+psycopg2://…» -> «PostgreSQL» (para mostrar sin la contraseña)."""
    d = url.strip().split(":", 1)[0].split("+", 1)[0].lower()
    return {"postgresql": "PostgreSQL", "postgres": "PostgreSQL", "mysql": "MySQL", "mariadb": "MariaDB", "mssql": "SQL Server", "sqlserver": "SQL Server",
            "sqlite": "SQLite", "oracle": "Oracle"}.get(d, d or "base de datos")


def leer_base_conexion(url: str, consulta: str | None = None, tabla: str | None = None) -> tuple[pd.DataFrame, str]:
    """Vuelve a leer una tabla o una consulta de una base conectada. Devuelve (datos como texto, huella)."""
    from sqlalchemy import text

    motor = _motor(url)
    try:
        with motor.connect() as con:
            df = pd.read_sql_query(text(consulta), con) if consulta else pd.read_sql_table(tabla, con)
    finally:
        motor.dispose()
    df = _como_texto(df)
    return df, huella_df(df)
