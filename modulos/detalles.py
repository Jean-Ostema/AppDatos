"""Detalles del dataset: ficha técnica, diccionario de datos y recorrido (carga → limpieza → transformación).

Parte de los detalles los calcula la app (tamaño, periodo, tipos, faltantes, datos personales) y parte los escribe
el usuario (descripción, fuente, licencia, dueño, descripción de cada columna). Lo escrito se puede guardar en la plantilla.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

from .analisis import columnas_fecha, es_id, fmt, pct
from .limpieza import tipo_columna
from .privacidad import detectar

CAMPOS = [
    ("titulo", "Título", "Ej.: Ventas de modelos a escala 2003-2005"),
    ("descripcion", "Descripción", "Qué contiene, de dónde sale y para qué sirve."),
    ("fuente", "Fuente o enlace", "Ej.: https://www.kaggle.com/datasets/…"),
    ("licencia", "Licencia o permiso de uso", "Ej.: Dominio público, CC BY 4.0, uso interno…"),
    ("dueno", "Dueño de los datos (área o persona)", "Ej.: Gerencia Comercial"),
    ("actualizacion", "Frecuencia de actualización", "Ej.: Mensual, el día 5"),
    ("granularidad", "Qué representa cada fila", "Ej.: una línea de un pedido (producto dentro del pedido)"),
    ("notas", "Limitaciones y notas", "Ej.: PRICEEACH está topado en 100; STATE solo existe en algunos países."),
]


def tamano(n: int | None) -> str:
    """Tamaño de archivo legible: «11,3 kB», «1,2 MB» (o «—» si no se conoce, p. ej. una base de datos)."""
    if not n:
        return "—"
    if n < 1024 * 1024:
        return f"{n / 1024:,.1f} kB".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{n / 1024 / 1024:,.1f} MB".replace(",", "X").replace(".", ",").replace("X", ".")


def hechos(t: dict) -> dict:
    """Datos calculados por la app sobre una tabla cargada."""
    orig, df = t["original"], t["limpia"]
    fechas = columnas_fecha(df)
    periodo = None
    if fechas:
        s = df[fechas[0]].dropna()
        if len(s):
            periodo = f"{s.min():%d-%m-%Y} a {s.max():%d-%m-%Y} (según «{fechas[0]}»)"
    tipos = pd.Series([tipo_columna(df[c]) for c in df.columns]).value_counts().to_dict()
    celdas = orig.shape[0] * orig.shape[1]
    faltantes = t["resumen"]["antes"]["faltantes"]
    pers_o = detectar(orig.rename(columns=lambda c: str(c).strip()))
    pers_f = detectar(df)
    quitadas = [c for c in pers_o if c not in df.columns]
    return dict(
        fuente=t.get("fuente", ""), detalle=t.get("detalle", ""),
        filas_original=len(orig), columnas_original=orig.shape[1], filas=len(df), columnas=df.shape[1],
        bytes=t.get("bytes"), memoria_mb=df.memory_usage(deep=True).sum() / 1e6, periodo=periodo, tipos=tipos,
        completitud=1 - faltantes / celdas if celdas else 1.0, duplicados=t["resumen"]["antes"]["duplicados"],
        personales_origen=pers_o, personales_quitadas=quitadas, personales_actuales=pers_f,
        plantilla=t.get("plantilla"), pasos_limpieza=len(t.get("bitacora") or []), pasos_transformacion=len(t.get("pasos") or []),
    )


def diccionario(t: dict, descripciones: dict | None = None) -> pd.DataFrame:
    """Diccionario de datos: una fila por columna de la tabla lista para analizar."""
    descripciones = descripciones or {}
    orig, base, df = t["original"], t.get("base", t["limpia"]), t["limpia"]
    orig_cols = {str(c).strip(): c for c in orig.columns}
    pers = detectar(df)
    filas = []
    for c in df.columns:
        s = df[c]
        tipo = tipo_columna(s)
        no_nulos = s.dropna()
        if c in orig_cols:
            origen = "archivo"
            falt = orig[orig_cols[c]].isna().mean() if len(orig) else 0
        elif c in base.columns:
            origen, falt = "limpieza", s.isna().mean() if len(s) else 0
        else:
            origen, falt = "transformación", s.isna().mean() if len(s) else 0
        if tipo == "número" and len(no_nulos):
            rango = f"{fmt(no_nulos.min())} a {fmt(no_nulos.max())}"
        elif tipo == "fecha" and len(no_nulos):
            rango = f"{no_nulos.min():%d-%m-%Y} a {no_nulos.max():%d-%m-%Y}"
        elif len(no_nulos):
            vc = no_nulos.astype(str).value_counts()
            rango = f"más frecuente: {vc.index[0]} ({fmt(int(vc.iloc[0]))})"
        else:
            rango = "—"
        ejemplo = str(no_nulos.iloc[0])[:40] if len(no_nulos) else "—"
        if tipo == "fecha" and len(no_nulos):
            ejemplo = f"{no_nulos.iloc[0]:%d-%m-%Y}"
        rol = "dato personal" if c in pers else ("identificador" if es_id(df, c) else
                                                 ("medida" if tipo == "número" else ("fecha" if tipo == "fecha" else "categoría")))
        filas.append({"Columna": c, "Descripción": descripciones.get(c, ""), "Tipo": tipo, "Rol": rol, "Ejemplo": ejemplo,
                      "Valores distintos": int(s.nunique()), "Faltantes en el archivo": pct(falt), "Rango o valor típico": rango,
                      "Origen": origen})
    return pd.DataFrame(filas)


def a_markdown(nombre: str, info: dict, h: dict, dic: pd.DataFrame, bitacora: list, registro_tx: list) -> str:
    """Documento de detalles del dataset (para adjuntar o pegar en la documentación)."""
    L = [f"# {info.get('titulo') or nombre}", ""]
    if info.get("descripcion"):
        L += [info["descripcion"], ""]
    L += ["## Ficha técnica", ""]
    for clave, etiqueta, _ in CAMPOS[2:]:
        if info.get(clave):
            L.append(f"- **{etiqueta}:** {info[clave]}")
    L += [f"- **Tabla en la app:** {nombre} (fuente: {h['fuente']})",
          f"- **Tamaño:** {fmt(h['filas_original'])} filas × {h['columnas_original']} columnas en el archivo; "
          f"{fmt(h['filas'])} × {h['columnas']} listas para analizar",
          f"- **Periodo:** {h['periodo'] or 'sin columna de fecha'}",
          f"- **Completitud del archivo:** {pct(h['completitud'])} · duplicados: {fmt(h['duplicados'])}",
          f"- **Datos personales:** " + (", ".join(f"{c} ({v})" for c, v in h["personales_origen"].items()) if h["personales_origen"] else "no se detectaron")
          + (f" — eliminados en la limpieza: {', '.join(h['personales_quitadas'])}" if h["personales_quitadas"] else ""),
          f"- **Plantilla aplicada:** {h['plantilla'] or 'ninguna'}",
          f"- **Generado:** {dt.datetime.now():%d-%m-%Y %H:%M}", "", "## Diccionario de datos", "",
          "| " + " | ".join(dic.columns) + " |", "|" + "---|" * len(dic.columns)]
    for _, r in dic.iterrows():
        L.append("| " + " | ".join(str(v).replace("|", "/") for v in r.tolist()) + " |")
    L += ["", "## Recorrido de los datos", "", "**Limpieza**", ""]
    L += [f"- {p}: {d}" for p, d, _ in bitacora] or ["- Sin cambios"]
    L += ["", "**Transformación**", ""]
    L += [f"- {r['n']}. {r['paso']}" + ("" if r["ok"] else f" (no se aplicó: {r['detalle']})") for r in registro_tx] or ["- Sin pasos"]
    return "\n".join(L) + "\n"
