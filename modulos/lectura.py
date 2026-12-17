"""Lectura accionable de una respuesta: qué dice la cifra y qué conviene revisar.

La lectura se calcula SOLO con los datos (comparación con el periodo anterior, participación de cada grupo,
el grupo que más cae). No inventa causas: propone dónde mirar y deja la decisión a una persona.
"""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd

from .analisis import fmt, pct

UMBRAL = 0.05   # variaciones menores a ±5 % se consideran estables


def _num(v) -> float | None:
    try:
        f = float(v)
        return None if np.isnan(f) else f
    except (TypeError, ValueError):
        return None


def _var(actual, anterior) -> float | None:
    a, b = _num(actual), _num(anterior)
    if a is None or b in (None, 0):
        return None
    return a / b - 1


def _signo(v: float) -> str:
    return ("+" if v >= 0 else "−") + pct(abs(v))


def _frase_cambios(peor: tuple, mejor: tuple, anio_ant) -> str:
    """Compara contra el año anterior sin decir «cae» de un grupo que en realidad creció (ni al revés)."""
    if peor[1] == mejor[1]:
        return f"Frente a {anio_ant}: **{mejor[1]}** {'crece' if mejor[0] >= 0 else 'cae'} {_signo(mejor[0])}."
    if peor[0] >= 0:
        return (f"Frente a {anio_ant}: todos crecen; el que más crece es **{mejor[1]}** ({_signo(mejor[0])}) "
                f"y el que menos, **{peor[1]}** ({_signo(peor[0])}).")
    if mejor[0] < 0:
        return (f"Frente a {anio_ant}: todos caen; el que más cae es **{peor[1]}** ({_signo(peor[0])}) "
                f"y el que menos, **{mejor[1]}** ({_signo(mejor[0])}).")
    return (f"Frente a {anio_ant}: el que más cae es **{peor[1]}** ({_signo(peor[0])}); "
            f"el que más crece, **{mejor[1]}** ({_signo(mejor[0])}).")


def peticion_anterior(pet: dict) -> dict | None:
    """La misma petición con el año anterior (si la pregunta filtra un año)."""
    if not pet.get("anio"):
        return None
    p2 = copy.deepcopy(pet)
    p2["anio"] = {c: int(v) - 1 for c, v in pet["anio"].items()}
    p2["limite"] = None            # para comparar grupo a grupo, sin cortar el top
    return p2


def leer(res: pd.DataFrame, pet: dict, anterior: pd.DataFrame | None = None, etiqueta: str = "valor") -> dict:
    """Devuelve {frases: [...], accion: str | None}. `anterior` = mismo cálculo para el año anterior (o None)."""
    frases, accion = [], None
    if res is None or res.empty:
        return dict(frases=["La consulta no devolvió filas: revisa los filtros."], accion=None)
    anio = next(iter((pet.get("anio") or {}).values()), None)
    valor = res.columns[-1]
    # 1) Una sola cifra
    if res.shape == (1, 1):
        if anterior is not None and not anterior.empty:
            v = _var(res.iloc[0, 0], anterior.iloc[0, 0])
            if not _num(anterior.iloc[0, 0]):
                frases.append(f"En {anio - 1} no hubo registros con estos mismos filtros: no hay con qué comparar.")
            if v is not None:
                frases.append(f"Frente a {anio - 1} ({fmt(_num(anterior.iloc[0, 0]))}): **{_signo(v)}**.")
                if v <= -UMBRAL:
                    accion = f"Revisar qué explica la caída de {etiqueta} en {anio}: pregunta lo mismo «por territorio» o «por línea» para ver dónde está."
                elif v >= UMBRAL:
                    accion = f"{etiqueta.capitalize()} crece en {anio}: confirma con «por territorio» qué grupos lo impulsan antes de proyectar."
        elif anio is None:
            frases.append("Para saber si la cifra es buena o mala, compárala: agrega un año a la pregunta (por ejemplo «en 2004»).")
        return dict(frases=frases, accion=accion)
    # 2) Serie en el tiempo
    if "periodo" in res.columns and res.shape[1] == 2:
        s = res.dropna()
        if len(s) >= 2:
            pico = s.loc[s[valor].idxmax()]
            v = _var(s[valor].iloc[-1], s[valor].iloc[-2])
            frases.append(f"El valor más alto fue en **{str(pico['periodo'])[:10]}** ({fmt(_num(pico[valor]))}).")
            if v is not None:
                frases.append(f"Último periodo frente al anterior: **{_signo(v)}** (el último periodo puede estar incompleto).")
        return dict(frases=frases, accion=accion)
    # 3) Ranking por grupos
    if res.shape[1] >= 2:
        dim = res.columns[0]
        vals = pd.to_numeric(res[valor], errors="coerce")
        total = vals.sum()
        if total and len(res) >= 2:
            i_max = vals.idxmax()
            frases.append(f"**{res.loc[i_max, dim]}** es el mayor: {pct(vals[i_max] / total)} del total mostrado "
                          f"({len(res)} grupos).")
            i_min = vals.idxmin()
            frases.append(f"**{res.loc[i_min, dim]}** es el menor: {pct(vals[i_min] / total)}.")
        if anterior is not None and not anterior.empty and anterior.shape[1] >= 2 and res.shape[1] == 2:
            ant = anterior.set_index(anterior.columns[0])[anterior.columns[-1]]
            cambios = []
            for _, fila in res.iterrows():
                if fila[dim] in ant.index:
                    v = _var(fila[valor], ant[fila[dim]])
                    if v is not None:
                        cambios.append((v, fila[dim]))
            if cambios:
                peor, mejor = min(cambios), max(cambios)
                frases.append(_frase_cambios(peor, mejor, anio - 1))
                if peor[0] <= -UMBRAL:
                    accion = f"Revisar **{peor[1]}**: es el grupo con la mayor caída de {etiqueta} frente a {anio - 1}."
                elif mejor[0] >= UMBRAL:
                    accion = f"Todos estables o al alza; **{mejor[1]}** es el que más crece frente a {anio - 1}."
        elif anio is None and len(res) >= 2:
            frases.append("Agrega un año a la pregunta para ver qué grupo sube o baja frente al año anterior.")
    return dict(frases=frases, accion=accion)


def linea_base(df: pd.DataFrame, fecha: str) -> tuple[int | None, int | None]:
    """(año de línea base, año actual): los dos últimos años completos (12 meses con datos)."""
    s = pd.to_datetime(df[fecha], errors="coerce").dropna()
    if s.empty:
        return None, None
    meses = s.groupby(s.dt.year).apply(lambda x: x.dt.month.nunique())
    completos = sorted(int(a) for a, n in meses.items() if n == 12)
    if len(completos) >= 2:
        return completos[-2], completos[-1]
    anios = sorted(int(a) for a in meses.index)
    return (anios[-2], anios[-1]) if len(anios) >= 2 else (None, anios[-1])
