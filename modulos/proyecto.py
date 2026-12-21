"""Guardar y abrir un proyecto completo en un solo archivo (.appdatos, que es un ZIP).

Contiene los datos originales de cada tabla (Parquet), las reglas de limpieza, los pasos de transformación y todo el
trabajo de la sesión: modelo semántico, términos de negocio, diccionario, ficha de detalles, preguntas y baterías de
verificación, aprobaciones y registro de auditoría. Al abrirlo se vuelve a ejecutar carga → limpieza → transformación,
así el resultado es el mismo que cuando se guardó.

No usa pickle: el archivo solo tiene JSON y Parquet, así abrir un proyecto de otra persona no ejecuta código.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import zipfile
from dataclasses import asdict, fields

import pandas as pd

from .limpieza import Opciones

VERSION = 1
EXTENSION = "appdatos"
# Claves de la sesión que se guardan tal cual (tabla -> …). Todas son JSON.
CLAVES_SESION = ("metricas", "terminos", "contexto", "segmento_pref", "comparables", "diccionario", "verificaciones",
                 "detalles", "auditoria", "aprobacion", "baterias", "visuales", "preguntas_sel", "preguntas_propias", "pq_graficos", "marca",
                 "negocio", "requerimientos")
CLAVES_TABLA = ("fuente", "detalle", "requeridas", "plantilla", "pasos", "bytes", "conocidas")


def _json(o):
    if isinstance(o, (dt.datetime, dt.date)):
        return o.isoformat()
    if isinstance(o, set):
        return sorted(o)
    if hasattr(o, "item"):          # números de numpy
        return o.item()
    return str(o)


def guardar(tablas: dict, sesion: dict, activa: str | None = None, nombre: str = "") -> bytes:
    """tablas = ss.tablas; sesion = dict con las CLAVES_SESION (y opcionalmente aclaraciones). Devuelve los bytes del ZIP."""
    meta = dict(app="AppDatos", version=VERSION, guardado=dt.datetime.now().isoformat(timespec="seconds"),
                nombre=nombre, activa=activa, tablas={}, sesion={k: sesion.get(k) for k in CLAVES_SESION})
    # aclaraciones usa tuplas (tabla, pregunta) como clave: se guardan como lista.
    meta["sesion"]["aclaraciones"] = [[list(k), v] for k, v in (sesion.get("aclaraciones") or {}).items()]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, (n, t) in enumerate(tablas.items()):
            archivo = f"datos/tabla_{i + 1}.parquet"
            df = t["original"].copy()
            df.columns = [str(c) for c in df.columns]
            orden = list(df.columns)
            # Parquet necesita nombres únicos y tipos homogéneos por columna; lo mixto se guarda como texto.
            df.columns = [f"c{j}" for j in range(len(orden))]
            for c in df.columns:
                if df[c].dtype == object:
                    df[c] = df[c].map(lambda v: v if v is None or isinstance(v, str) or pd.isna(v) else str(v))
            z.writestr(archivo, df.to_parquet(index=False))
            meta["tablas"][n] = dict(archivo=archivo, columnas=orden, opciones=asdict(t["opciones"]),
                                     **{k: t.get(k) for k in CLAVES_TABLA})
        z.writestr("proyecto.json", json.dumps(meta, ensure_ascii=False, indent=1, default=_json))
    return buf.getvalue()


def abrir(datos: bytes) -> dict:
    """Lee un archivo de proyecto. Devuelve dict(meta, tablas={nombre: {original, opciones, …}}, sesion={…})."""
    try:
        z = zipfile.ZipFile(io.BytesIO(datos))
        meta = json.loads(z.read("proyecto.json"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as e:
        raise ValueError("El archivo no es un proyecto de AppDatos.") from e
    if meta.get("app") != "AppDatos":
        raise ValueError("El archivo no es un proyecto de AppDatos.")
    if int(meta.get("version", 0)) > VERSION:
        raise ValueError("El proyecto se guardó con una versión más nueva de la aplicación.")
    validas = {f.name for f in fields(Opciones)}
    tablas = {}
    for n, info in meta["tablas"].items():
        df = pd.read_parquet(io.BytesIO(z.read(info["archivo"])))
        df.columns = info["columnas"]
        op = Opciones(**{k: v for k, v in (info.get("opciones") or {}).items() if k in validas})
        tablas[n] = dict(original=df, opciones=op, **{k: info.get(k) for k in CLAVES_TABLA})
        tablas[n]["pasos"] = tablas[n]["pasos"] or []
        tablas[n]["requeridas"] = tablas[n]["requeridas"] or []
    sesion = {k: meta["sesion"].get(k) for k in CLAVES_SESION if meta["sesion"].get(k) is not None}
    sesion["aclaraciones"] = {tuple(k): v for k, v in meta["sesion"].get("aclaraciones") or []}
    return dict(meta=meta, tablas=tablas, sesion=sesion)
