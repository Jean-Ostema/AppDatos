"""Biblioteca de datasets guardados: cada dataset que una persona carga queda guardado hasta que ella lo elimine.

- Se guarda solo al cargarlo y se vuelve a guardar cada vez que cambia (limpieza, transformación, actualización desde
  la nube o una base de datos).
- No vence y no se borra al actualizar DataCleanboard: vive en la carpeta de datos de DataCleanboard (`%USERPROFILE%\\.datalab` o la
  variable DATALAB_DATOS), fuera de la carpeta donde se instala la aplicación.
- Cada dueño tiene su propia carpeta: una cuenta de usuario («u_…») o, sin cuentas, el identificador de su navegador.
  Una persona nunca ve los datasets de otra. Con una cuenta, los mismos datasets se ven desde cualquier equipo o teléfono.
- Cada dataset es un proyecto de una sola tabla (.appdatos: JSON + Parquet, sin pickle).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
from pathlib import Path

from . import sesion


def _carpeta(dueno: str, crear: bool = True) -> Path | None:
    if not sesion.valido(dueno):
        return None
    from .cuentas import carpeta_datos
    c = carpeta_datos() / "biblioteca" / dueno
    if crear:
        c.mkdir(parents=True, exist_ok=True)
    return c


def id_de(nombre: str) -> str:
    """Identificador fijo del dataset según su nombre: al actualizarlo se reemplaza el mismo, no se duplica."""
    return hashlib.sha256(str(nombre).encode("utf-8")).hexdigest()[:24]


def _indice(c: Path) -> dict:
    try:
        d = json.loads((c / "indice.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _escribir_indice(c: Path, d: dict) -> None:
    tmp = c / "indice.tmp"
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, c / "indice.json")


def guardar(dueno: str, nombre: str, datos: bytes, info: dict | None = None) -> str | None:
    """Guarda (o reemplaza) el dataset `nombre`. `info`: filas, columnas, fuente… para mostrar en la lista."""
    c = _carpeta(dueno)
    if c is None:
        return None
    i = id_de(nombre)
    tmp = c / f"{i}.tmp"
    tmp.write_bytes(datos)
    os.replace(tmp, c / f"{i}.appdatos")
    d = _indice(c)
    ahora = dt.datetime.now().isoformat(timespec="seconds")
    previo = d.get(i) or {}
    d[i] = dict(previo, **(info or {}), nombre=nombre, guardado=previo.get("guardado", ahora), actualizado=ahora)
    _escribir_indice(c, d)
    return i


def listar(dueno: str) -> list[dict]:
    """Datasets guardados, del más reciente al más antiguo."""
    c = _carpeta(dueno, crear=False)
    if c is None or not c.exists():
        return []
    d = _indice(c)
    filas = [dict(v, id=k) for k, v in d.items() if (c / f"{k}.appdatos").exists()]
    return sorted(filas, key=lambda x: x.get("actualizado", ""), reverse=True)


def abrir(dueno: str, id_: str) -> bytes | None:
    c = _carpeta(dueno, crear=False)
    if c is None or not isinstance(id_, str) or not id_.isalnum():
        return None
    r = c / f"{id_}.appdatos"
    return r.read_bytes() if r.exists() else None


def eliminar(dueno: str, id_: str) -> bool:
    c = _carpeta(dueno, crear=False)
    if c is None or not isinstance(id_, str) or not id_.isalnum():
        return False
    d = _indice(c)
    existia = d.pop(id_, None) is not None
    try:
        (c / f"{id_}.appdatos").unlink()
        existia = True
    except FileNotFoundError:
        pass
    if c.exists():
        _escribir_indice(c, d)
    return existia


def eliminar_todo(dueno: str) -> None:
    c = _carpeta(dueno, crear=False)
    if c is not None and c.exists():
        shutil.rmtree(c, ignore_errors=True)


def mover(origen: str, destino: str) -> int:
    """Pasa los datasets de un dueño a otro (p. ej., del navegador a la cuenta recién creada). Devuelve cuántos."""
    co, cd = _carpeta(origen, crear=False), _carpeta(destino)
    if co is None or cd is None or co == cd or not co.exists():
        return 0
    do, dd = _indice(co), _indice(cd)
    n = 0
    for i, v in do.items():
        r = co / f"{i}.appdatos"
        if r.exists() and i not in dd:
            os.replace(r, cd / f"{i}.appdatos")
            dd[i] = v
            n += 1
    _escribir_indice(cd, dd)
    shutil.rmtree(co, ignore_errors=True)
    return n
