"""Preguntas de verificación: cifra de la IA frente a cifra de control calculada sin IA.

Como en el Lab 3: se comparan los VALORES devueltos, no los nombres de columna; se aceptan columnas extra;
los números se comparan con 2 decimales. Además se hace el experimento A/B:
  A = con modelo semántico (métricas oficiales + diccionario de valores)
  B = sin modelo semántico (solo el esquema de la tabla)
"""
from __future__ import annotations

import datetime as dt
from collections import Counter

import numpy as np
import pandas as pd

from . import consultas, nl


def _norm_valor(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "∅"
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
        return f"{round(float(v), 2):.2f}"
    if isinstance(v, (pd.Timestamp, dt.date)):
        return str(v)[:10]
    return str(v).strip()


def coincide(obtenido: pd.DataFrame, control: pd.DataFrame) -> bool:
    if obtenido is None or control is None or len(obtenido) != len(control):
        return False
    filas_o = [Counter(_norm_valor(v) for v in fila) for fila in obtenido.itertuples(index=False)]
    usadas = set()
    for fila in control.itertuples(index=False):
        c = Counter(_norm_valor(v) for v in fila)
        hallada = next((i for i, fo in enumerate(filas_o) if i not in usadas and not (c - fo)), None)
        if hallada is None:
            return False
        usadas.add(hallada)
    return True


def resumen_valor(df: pd.DataFrame | None, max_filas=3) -> str:
    if df is None:
        return "—"
    if df.shape == (1, 1):
        v = df.iloc[0, 0]
        from .analisis import fmt
        return fmt(v) if isinstance(v, (int, float, np.integer, np.floating)) else str(v)
    from .analisis import fmt

    def _bonito(x):
        return fmt(x) if isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool) else _norm_valor(x)
    filas = ["; ".join(_bonito(v) for v in f) for f in df.head(max_filas).itertuples(index=False)]
    return " | ".join(filas) + (f" … ({len(df)} filas)" if len(df) > max_filas else "")


SIN_RESPUESTA = "SIN RESPUESTA"   # control para preguntas que la app debe rechazar (p. ej. «margen bruto»)
_SIN_RESPUESTA = {SIN_RESPUESTA, "NO ANSWER", "SEM RESPOSTA"}   # como lo indica la página en cada idioma


def es_sin_respuesta(sql_control: str) -> bool:
    """¿El control dice que la app debe negarse? Se acepta en los tres idiomas."""
    return sql_control.strip().upper() in _SIN_RESPUESTA


def _agregados(sql: str) -> list[str]:
    import re
    sel = re.split(r"\bFROM\b", sql or "", maxsplit=1, flags=re.I)[0]
    return sorted(re.sub(r"\s+", "", m.upper()) for m in re.findall(r"(?:SUM|COUNT|AVG|MIN|MAX)\s*\([^)]*\)", sel, flags=re.I))


def _cols_where(sql: str) -> set[str]:
    import re
    partes = re.split(r"\bWHERE\b", sql or "", maxsplit=1, flags=re.I)
    if len(partes) < 2:
        return set()
    w = re.split(r"\b(GROUP|ORDER|LIMIT)\b", partes[1], maxsplit=1, flags=re.I)[0]
    cols = {c.upper() for c in re.findall(r'"([^"]+)"', w)}
    if re.search(r"year\s*\(", w, flags=re.I):   # year(fecha) = 2004 equivale a YEAR_ID = 2004
        cols = {c for c in cols if "DATE" not in c and "FECHA" not in c} | {"AÑO"}
    return {"AÑO" if c in ("YEAR_ID", "ANIO", "AÑO") else c for c in cols}


def tipo_error(sql_app: str | None, sql_control: str) -> str:
    """Clasifica un fallo como en la tabla de resultados del Lab 2: métrica, filtro o cálculo."""
    if not sql_app:
        return "no respondió"
    if es_sin_respuesta(sql_control):
        return "inventó una respuesta"
    if _agregados(sql_app) != _agregados(sql_control):
        return "métrica"
    if _cols_where(sql_app) != _cols_where(sql_control):
        return "filtro"
    return "cálculo"


def texto_peticion(r: dict) -> str:
    """«métrica · filtros · año · términos»: cómo entendió la pregunta, en una línea."""
    pet = r.get("peticion") or {}
    partes = [pet.get("metrica_oficial") or (f"{pet.get('calculo')} de {pet['columna']}" if pet.get("calculo") and pet.get("columna")
                                          else "conteo de filas" if pet.get("calculo") else "")]
    partes += [f"{c} = {', '.join(map(str, v))}" for c, v in (pet.get("filtros") or {}).items()]
    if pet.get("listar"):
        partes[0] = f"lista de {pet['listar']['columna']}"
    partes += [f"año {v}" for v in (pet.get("anio") or {}).values()]
    partes += [f"{u['columna']} {u['op']} {u['valor']:,.0f}".replace(",", ".") for u in (pet.get("umbrales") or [])]
    partes += [(" o ".join(pet["terminos"]) if pet.get("terminos_o") else " · ".join(pet["terminos"]))] if pet.get("terminos") else []
    if pet.get("dimensiones"):
        partes.append("por " + ", ".join(pet["dimensiones"]))
    return " · ".join(p for p in partes if p) or "—"


def ejecutar(v: dict, tablas: dict, tabla: str, metricas: list, diccionario: dict | None, usar_ia=True, fuente="",
             terminos: list | None = None, cfg_ia: dict | None = None, solo_a: bool = False) -> dict:
    """v = {pregunta, sql_control}. Devuelve el resultado de A (con semántica), B (sin semántica) y el control.

    Si sql_control es «SIN RESPUESTA», lo correcto es que la app se niegue (no hay métrica definida)."""
    df = tablas[tabla]
    sin_resp = es_sin_respuesta(v["sql_control"])
    out = dict(pregunta=v["pregunta"], sql_control=v["sql_control"], fecha=dt.datetime.now().isoformat(timespec="seconds"),
               sin_respuesta=sin_resp)
    control = None
    if sin_resp:
        out["control"], out["error_control"] = None, None
    else:
        try:
            control = consultas.ejecutar(v["sql_control"], tablas)
            out["control"], out["error_control"] = control, None
        except Exception as e:  # noqa: BLE001
            out["control"], out["error_control"] = None, str(e)
    condiciones = (("A", metricas, diccionario, terminos),) + (() if solo_a else (("B", [], None, None),))
    for clave, mets, dic, ter in condiciones:
        try:
            r = nl.responder(v["pregunta"], df, tabla, mets, usar_ia, dic, ter, cfg_ia=cfg_ia)
            res = consultas.ejecutar(r["sql"], tablas) if r["sql"] else None
            ok = (r["sql"] is None and bool(r.get("bloqueo"))) if sin_resp else coincide(res, control)
            met = r["metrica"]
            out[clave] = dict(sql=r["sql"], resultado=res, motor=r["motor"], ok=ok, peticion=texto_peticion(r),
                              terminos=list((r.get("peticion") or {}).get("terminos") or []),
                              error=None if ok else tipo_error(r["sql"], v["sql_control"]),
                              sello=consultas.sello(fuente, tabla, r["descripcion"] or "", r["peticion"].get("filtros"),
                                                    met["dueno"] if met else None, met["version"] if met else None, len(df)),
                              aviso=r["aviso"])
        except Exception as e:  # noqa: BLE001
            out[clave] = dict(sql=None, resultado=None, motor="—", ok=False, peticion="—", error="no respondió", sello="",
                              aviso=str(e))
    return out


def comparar_modelos(preguntas: list[dict], tablas: dict, tabla: str, metricas: list, diccionario: dict | None,
                     terminos: list | None, modelos: list[dict]) -> list[dict]:
    """Corre la misma batería (condición A, con modelo semántico) con cada modelo y mide acierto y tiempo.

    modelos = [{"nombre": ..., "cfg": {LLM_API_KEY, LLM_BASE_URL, LLM_MODEL} o None para el motor de reglas}].
    Si la IA falla y la app responde con reglas, esa pregunta NO cuenta como acierto del modelo (se informa aparte)."""
    import time
    out = []
    for m in modelos:
        t0 = time.perf_counter()
        res = [ejecutar(p, tablas, tabla, metricas, diccionario, usar_ia=m["cfg"] is not None, terminos=terminos,
                        cfg_ia=m["cfg"], solo_a=True) for p in preguntas]
        seg = time.perf_counter() - t0
        con_ia = m["cfg"] is not None

        def fallo_ia(r):  # la IA se intentó y no respondió (los bloqueos locales —escritura, fuera del modelo— no cuentan)
            return con_ia and (r["A"]["motor"] == "—" or str(r["A"].get("aviso") or "").startswith("No se pudo usar la IA"))
        fallas = sum(1 for r in res if fallo_ia(r))
        ok = sum(1 for r in res if r["A"]["ok"] and not fallo_ia(r))
        out.append(dict(modelo=m["nombre"], aciertos=ok, total=len(res), porcentaje=100 * ok / len(res) if res else 0.0,
                        segundos=seg, por_pregunta=seg / len(res) if res else 0.0, fallas_ia=fallas,
                        detalle=[dict(pregunta=r["pregunta"], ok=r["A"]["ok"] and not fallo_ia(r),
                                      motor=r["A"]["motor"], cifra=resumen_valor(r["A"]["resultado"]),
                                      error=r["A"].get("error")) for r in res]))
    return out


def porcentaje(resultados: list[dict], clave="A") -> float:
    return 100 * sum(r[clave]["ok"] for r in resultados) / len(resultados) if resultados else 0.0


def evidencia_json(resultados: list[dict], tabla: str, fuente: str) -> dict:
    """Registro exportable (como el archivo de evidencia del Lab 3)."""
    return dict(
        generado=dt.datetime.now().isoformat(timespec="seconds"), tabla=tabla, fuente=fuente,
        aciertos_A=sum(r["A"]["ok"] for r in resultados), aciertos_B=sum(r["B"]["ok"] for r in resultados), total=len(resultados),
        porcentaje_A=round(porcentaje(resultados, "A"), 1), porcentaje_B=round(porcentaje(resultados, "B"), 1),
        preguntas=[dict(pregunta=r["pregunta"], sql_control=r["sql_control"], cifra_control="(la app debe negarse)" if r.get("sin_respuesta") else resumen_valor(r["control"]),
                        A=dict(sql=r["A"]["sql"], cifra=resumen_valor(r["A"]["resultado"]), acierta=r["A"]["ok"], motor=r["A"]["motor"],
                                 peticion=r["A"].get("peticion"), tipo_error=r["A"].get("error")),
                        B=dict(sql=r["B"]["sql"], cifra=resumen_valor(r["B"]["resultado"]), acierta=r["B"]["ok"]))
                   for r in resultados])


def sugeridas(df: pd.DataFrame, tabla: str, metricas: list) -> list[dict]:
    """Tres preguntas de partida con su SQL de control escrito a mano (el grupo debe revisarlas)."""
    from .analisis import mejor_segmento, metricas as cols_metricas
    q = consultas.q
    seg = mejor_segmento(df)
    out = []
    if metricas:
        m = metricas[0]
        where = f"\nWHERE {m['filtro']}" if m.get("filtro") else ""
        out.append(dict(pregunta=f"¿Cuál es el total de {m['nombre']}?", sql_control=f"SELECT {m['sql']} AS control\nFROM {q(tabla)}{where}"))
        if seg:
            out.append(dict(pregunta=f"{m['nombre']} por {seg}",
                            sql_control=f"SELECT {q(seg)}, {m['sql']} AS control\nFROM {q(tabla)}{where}\nGROUP BY {q(seg)}"))
    else:
        nums = cols_metricas(df)
        if nums:
            out.append(dict(pregunta=f"Total de {nums[0]}", sql_control=f"SELECT SUM({q(nums[0])}) AS control\nFROM {q(tabla)}"))
            if seg:
                out.append(dict(pregunta=f"Promedio de {nums[0]} por {seg}",
                                sql_control=f"SELECT {q(seg)}, AVG({q(nums[0])}) AS control\nFROM {q(tabla)}\nGROUP BY {q(seg)}"))
    out.append(dict(pregunta="¿Cuántos registros hay?", sql_control=f"SELECT COUNT(*) AS control\nFROM {q(tabla)}"))
    return out[:3]
