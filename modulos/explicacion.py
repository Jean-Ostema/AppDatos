"""Explicación en texto de cualquier dataset: de qué se trata, qué tiene y para qué sirve.

Se arma sola con los nombres y valores de las columnas (sin IA ni internet), para que una persona que no conoce
los datos entienda qué cargó antes de analizarlo.
"""
from __future__ import annotations

import re

import pandas as pd

from .analisis import candidatas_segmento, columnas_fecha, es_id, fmt, mejor_segmento, metricas, pct
from .limpieza import tipo_columna
from .preguntas import entidades, metrica_principal

# (tema, patrón de columnas, qué es cada fila)
TEMAS = [
    ("ventas o pedidos", r"venta|sales|pedido|order|factura|invoice|precio|price|ticket|ingreso|revenue|cantidad|quantity|qty",
     "una venta o una línea de un pedido"),
    ("clientes", r"cliente|customer|segmento|segment|email|correo|edad|age|genero|gender|fidel",
     "un cliente"),
    ("recursos humanos", r"empleado|employee|salario|salary|sueldo|cargo|puesto|departamento|department|contrat|antig",
     "una persona de la empresa"),
    ("finanzas o contabilidad", r"cuenta|account|debe|haber|saldo|balance|gasto|expense|costo|cost|presupuesto|budget",
     "un movimiento o una partida financiera"),
    ("salud", r"paciente|patient|diagn|sintoma|síntoma|hospital|clinic|medic|presion|glucosa|bmi|imc",
     "un paciente o una atención"),
    ("educación", r"alumno|estudiante|student|nota|grade|curso|course|asignatura|colegio|school|profesor",
     "un estudiante o una evaluación"),
    ("inventario o productos", r"stock|inventario|inventory|producto|product|sku|bodega|warehouse|proveedor|supplier",
     "un producto o un movimiento de inventario"),
    ("sucursales o ubicaciones", r"sucursal|tienda|store|branch|latitud|longitud|^lat$|^lon$|region|región|ciudad|city|comuna",
     "un lugar o una sucursal"),
    ("mediciones o análisis de laboratorio", r"alcohol|phenol|acid|ph$|densidad|density|sulfat|magnes|proline|hue|color_?int|"
     r"medici|muestra|sample_?id|temperatura",
     "una muestra medida en laboratorio"),
    ("marketing o campañas", r"campa|campaign|click|impres|conversion|lead|canal|channel|ctr|cpc",
     "una campaña, un contacto o una interacción"),
]


def tema(df: pd.DataFrame, nombre: str = "") -> tuple[str | None, str | None]:
    """Adivina de qué trata el dataset por los nombres de sus columnas (y el del archivo, que vale doble).
    Devuelve (tema, qué es cada fila)."""
    cols = [str(c).lower() for c in df.columns] + [str(nombre).lower()] * 2
    puntajes = []
    for nombre, patron, fila in TEMAS:
        n = sum(bool(re.search(patron, c)) for c in cols)
        if n:
            puntajes.append((n, nombre, fila))
    if not puntajes:
        return None, None
    puntajes.sort(key=lambda x: -x[0])
    return puntajes[0][1], puntajes[0][2]


def _lista(xs, n=4) -> str:
    xs = [str(x) for x in xs]
    if len(xs) <= 1:
        return "".join(xs)
    xs = xs[:n]
    return ", ".join(xs[:-1]) + " y " + xs[-1]


def explicar(df: pd.DataFrame, nombre: str, resumen: dict | None = None, info: dict | None = None,
             preguntas: list[str] | None = None) -> dict:
    """Devuelve {titulo, parrafos: [markdown], datos: [(etiqueta, valor)]} con la explicación del dataset."""
    info = info or {}
    parrafos: list[str] = []
    if df is None or df.empty:
        return dict(titulo=f"De qué se trata «{nombre}»", parrafos=["El archivo no tiene filas para analizar."], datos=[])
    t, fila = tema(df, nombre)
    fechas = columnas_fecha(df)
    segs = candidatas_segmento(df)
    seg_pref = mejor_segmento(df)
    ms = metricas(df, excluir=segs)
    m, sumable = metrica_principal(df, ms, seg_pref)
    ents = entidades(df, excluir=segs)
    n, k = len(df), df.shape[1]

    # 1. De qué se trata
    if info.get("descripcion"):
        parrafos.append(info["descripcion"].strip())
    if t:
        parrafos.append(f"**Este dataset trata de {t}.** Tiene **{fmt(n)} filas** y **{k} columnas**; cada fila parece ser "
                        f"{fila}.")
    else:
        parrafos.append(f"Este dataset tiene **{fmt(n)} filas** y **{k} columnas**. Por los nombres de sus columnas no se "
                        "reconoce un tema típico; abajo se describe qué contiene cada parte.")

    # 2. Período
    if fechas:
        f = fechas[0]
        s = df[f].dropna()
        if not s.empty:
            ini, fin = s.min(), s.max()
            meses = s.dt.to_period("M").nunique()
            parrafos.append(f"**Período:** los registros van del **{ini:%d-%m-%Y}** al **{fin:%d-%m-%Y}** "
                            f"(columna «{f}», {meses} {'mes' if meses == 1 else 'meses'} con datos).")

    # 3. Medida principal
    if m:
        s = df[m].dropna()
        if sumable:
            parrafos.append(f"**Lo que se mide:** la cifra principal es **{m}**. En total suma **{fmt(float(s.sum()))}**, "
                            f"con un promedio de **{fmt(float(s.mean()))}** por fila (va de {fmt(float(s.min()))} a "
                            f"{fmt(float(s.max()))}).")
        else:
            parrafos.append(f"**Lo que se mide:** la medida que más diferencia los grupos es **{m}** (promedio "
                            f"**{fmt(float(s.mean()))}**, de {fmt(float(s.min()))} a {fmt(float(s.max()))}).")
        otras = [x for x in ms if x != m]
        if otras:
            parrafos.append(f"Otras medidas numéricas: {_lista(otras, 6)}" + (" y otras" if len(otras) > 6 else "") + ".")

    # 4. Cómo se agrupa
    if segs:
        partes = []
        for c in sorted(segs, key=lambda c: c != seg_pref)[:3]:
            vals = df[c].value_counts().index.tolist()
            partes.append(f"**{c}** ({df[c].nunique()} valores, por ejemplo {_lista(vals, 3)})")
        parrafos.append("**Cómo se puede agrupar:** por " + _lista(partes, 3) + ".")
    if ents:
        parrafos.append("**Quiénes o qué aparecen:** " + _lista([f"**{fmt(int(df[e].nunique()))}** {e} distintos" for e in ents[:3]], 3)
                        + ".")
    ids = [c for c in df.columns if es_id(df, c) and tipo_columna(df[c]) != "fecha"]
    if ids:
        parrafos.append(f"Columnas de identificación (códigos que no se suman ni promedian): {_lista(ids, 5)}.")

    # 5. Calidad
    if resumen:
        a, d = resumen.get("antes", {}), resumen.get("despues", {})
        celdas = max(1, a.get("filas", n) * a.get("columnas", k))
        parrafos.append(f"**Calidad:** al cargarlo, la app encontró {fmt(a.get('faltantes', 0))} celdas vacías "
                        f"({pct(a.get('faltantes', 0) / celdas)} del total) y {fmt(a.get('duplicados', 0))} filas duplicadas; "
                        f"ya se limpiaron. Quedan {fmt(d.get('filas', n))} filas listas para analizar.")

    # 6. Para qué sirve
    if preguntas:
        parrafos.append("**Para qué sirve:** con estos datos puedes responder, por ejemplo: "
                        + " · ".join(f"«{q}»" for q in preguntas[:3]) + ". Las encuentras todas en «Preguntas clave».")

    tipos = pd.Series([tipo_columna(df[c]) for c in df.columns]).value_counts()
    datos = [(fmt(n), "Filas"), (str(k), "Columnas"), (str(int(tipos.get("número", 0))), "Numéricas"),
             (str(int(tipos.get("texto", 0))), "Texto / categorías"), (str(int(tipos.get("fecha", 0))), "Fechas")]
    return dict(titulo=f"De qué se trata «{nombre}»", tema=t, parrafos=parrafos, datos=datos)
