"""Plantillas: guardan cómo se trata (limpia y transforma) un tipo de archivo para que el mismo informe salga igual cada mes.

Una plantilla guarda: columnas esperadas y obligatorias, reglas de limpieza, segmento, contexto de negocio,
si los segmentos son comparables, y las métricas oficiales del modelo semántico.
Se guardan como archivos .json en la carpeta «plantillas» junto a la app.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import asdict, fields
from functools import lru_cache
from pathlib import Path

from .limpieza import Opciones

CARPETA = Path(__file__).resolve().parent.parent / "plantillas"
BASE = Path(__file__).resolve().parent.parent / "plantillas_base"   # plantillas incluidas con la app (solo lectura)


def _archivo(nombre: str) -> Path:
    seguro = re.sub(r"[^0-9A-Za-z_\-áéíóúñÁÉÍÓÚÑ ]+", "_", nombre).strip() or "plantilla"
    return CARPETA / f"{seguro}.json"


def crear(nombre, columnas, requeridas, opciones: Opciones, segmento, comparables, contexto, metricas, tabla,
          diccionario=None, verificaciones=None, conocidas=None, pasos=None, detalles=None,
          terminos=None, baterias=None):
    """Arma el diccionario de la plantilla. Las métricas guardan la tabla como «{tabla}» para reutilizarlas."""
    mets = []
    for m in metricas:
        if m.get("tabla") == tabla:
            m2 = dict(m)
            m2["tabla"] = "{tabla}"
            mets.append(m2)
    return dict(nombre=nombre, creada=dt.datetime.now().isoformat(timespec="seconds"), columnas=list(map(str, columnas)),
                requeridas=list(requeridas), opciones=asdict(opciones), segmento=segmento, comparables=bool(comparables),
                contexto=contexto or "", metricas=mets, version=1, diccionario=diccionario or {},
                conocidas=dict(conocidas or {}), pasos=[dict(x) for x in (pasos or [])], detalles=dict(detalles or {}),
                verificaciones=[dict(pregunta=v["pregunta"], sql_control=v["sql_control"].replace(f'"{tabla}"', '"{tabla}"'))
                                for v in (verificaciones or [])],
                terminos=[{**x, "tabla": "{tabla}"} for x in (terminos or []) if x.get("tabla") == tabla],
                baterias={n: [dict(pregunta=v["pregunta"], sql_control=v["sql_control"].replace(f'"{tabla}"', '"{tabla}"'))
                              for v in vs] for n, vs in (baterias or {}).items()})


def guardar(p: dict) -> Path:
    CARPETA.mkdir(exist_ok=True)
    ruta = _archivo(p["nombre"])
    if ruta.exists():
        try:
            p["version"] = json.loads(ruta.read_text(encoding="utf-8")).get("version", 1) + 1
        except (ValueError, OSError):
            pass
    ruta.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def listar() -> list[dict]:
    """Plantillas del usuario + plantillas incluidas (las del usuario ganan si tienen el mismo nombre)."""
    out, nombres = [], set()
    for carpeta, incluida in ((CARPETA, False), (BASE, True)):
        if not carpeta.exists():
            continue
        for f in sorted(carpeta.glob("*.json")):
            try:
                p = json.loads(f.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                continue
            if p.get("nombre") in nombres:
                continue
            p["incluida"] = incluida
            nombres.add(p.get("nombre"))
            out.append(p)
    return out


@lru_cache(maxsize=1)
def _incluidas() -> tuple[dict, ...]:
    return tuple(json.loads(f.read_text(encoding="utf-8")) for f in sorted(BASE.glob("*.json")))


@lru_cache(maxsize=1)
def textos_incluidos() -> frozenset[str]:
    """Textos escritos por la app en sus plantillas (contexto, decisión, descripciones, dueños, preguntas): se muestran en el
    idioma elegido. Los de las plantillas del usuario no están aquí, porque son suyos."""
    out = set()
    for p in _incluidas():
        d = p.get("detalles") or {}
        out.add(p.get("contexto"))
        out.update(v for k, v in d.items() if k != "columnas" and isinstance(v, str))
        out.update((d.get("columnas") or {}).values())
        for x in (p.get("metricas") or []) + (p.get("terminos") or []):
            out.update((x.get("descripcion"), x.get("dueno"), x.get("sinonimos")))
        for vs in [p.get("verificaciones") or [], *(p.get("baterias") or {}).values()]:
            out.update(v["pregunta"] for v in vs)
    return frozenset(x for x in out if x)


def _formas(nombre: str) -> set[str]:
    """«venta_bruta» también se muestra como «venta bruta» y «Venta bruta»."""
    con_espacios = nombre.replace("_", " ")
    return {nombre, con_espacios, con_espacios.capitalize()}


def nombres_del_usuario(metricas, terminos) -> set[str]:
    """Nombres de métricas y términos que no se traducen: los que creó el usuario, y los de las plantillas de la app mientras
    no estén en uso (así un «venta» o «pedidos» que venga en los datos de otra persona se muestra tal cual)."""
    de_la_app, en_uso, suyos = set(), set(), set()
    for clave, formula, actuales in (("metricas", "sql", metricas), ("terminos", "condicion", terminos)):
        incluidos = [x for p in _incluidas() for x in p.get(clave) or []]
        de_la_app.update(x["nombre"] for x in incluidos)
        for m in actuales or []:
            igual = any(m["nombre"] == x["nombre"] and (m.get(formula) == x[formula] or m.get("descripcion") == x["descripcion"])
                        for x in incluidos)
            (en_uso if igual else suyos).add(m["nombre"])
    return {f for n in (de_la_app - en_uso) | suyos for f in _formas(n)}


def borrar(nombre: str):
    ruta = _archivo(nombre)
    if ruta.exists():
        ruta.unlink()


def opciones_de(p: dict, columnas_tabla) -> Opciones:
    validos = {f.name for f in fields(Opciones)}
    d = {k: v for k, v in (p.get("opciones") or {}).items() if k in validos}
    op = Opciones(**d)
    cols = set(map(str, columnas_tabla))
    op.reglas_columna = {c: r for c, r in (op.reglas_columna or {}).items() if c in cols}
    op.columnas_clave_duplicados = [c for c in (op.columnas_clave_duplicados or []) if c in cols]
    return op


def similitud(p: dict, columnas) -> float:
    """Proporción de columnas en común (Jaccard), sin importar mayúsculas ni espacios."""
    norm = lambda xs: {re.sub(r"\s+", " ", str(x)).strip().lower() for x in xs}  # noqa: E731
    a, b = norm(p.get("columnas", [])), norm(columnas)
    return len(a & b) / len(a | b) if a | b else 0.0


def mejor(columnas, plantillas=None, minimo=0.8):
    plantillas = plantillas if plantillas is not None else listar()
    puntajes = [(similitud(p, columnas), p) for p in plantillas]
    puntajes = [x for x in puntajes if x[0] >= minimo]
    return max(puntajes, key=lambda x: x[0])[1] if puntajes else None


def metricas_para(p: dict, tabla: str) -> list[dict]:
    out = []
    for m in p.get("metricas", []):
        m2 = dict(m)
        m2["tabla"] = tabla
        out.append(m2)
    return out


def verificaciones_para(p: dict, tabla: str) -> list[dict]:
    return [dict(pregunta=v["pregunta"], sql_control=v["sql_control"].replace("{tabla}", tabla))
            for v in p.get("verificaciones", [])]


def terminos_para(p: dict, tabla: str) -> list[dict]:
    """Términos de negocio (filtros con nombre, dueño y versión) de la plantilla, asignados a la tabla."""
    return [{**t, "tabla": tabla} for t in p.get("terminos", [])]


def baterias_para(p: dict, tabla: str) -> dict[str, list[dict]]:
    """Baterías de preguntas de verificación (como las de los Labs 2 y 3): {nombre: [{pregunta, sql_control}]}.

    En el JSON pueden venir como {nombre: [preguntas]} o como [{nombre, preguntas}]."""
    crudo = p.get("baterias") or {}
    if isinstance(crudo, list):
        crudo = {b["nombre"]: b.get("preguntas", []) for b in crudo}
    return {n: [dict(pregunta=v["pregunta"], sql_control=v["sql_control"].replace("{tabla}", tabla)) for v in vs]
            for n, vs in crudo.items()}
