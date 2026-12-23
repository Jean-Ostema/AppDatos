"""Mantiene los datos al recargar la página (F5): guarda la sesión de cada navegador y la recupera sola.

Cada navegador recibe un identificador aleatorio (una cookie «datalab_sesion», no va en la dirección, así que compartir
el enlace no comparte los datos). Después de cada cambio, la sesión se guarda como un proyecto (.appdatos) en una carpeta
de DataCleanboard (no temporal: no se pierde al actualizar la app). Al recargar, si la sesión está vacía y hay un archivo
para esa cookie, se abre. Las sesiones de navegador sin uso se borran después de 90 días, o al pulsar «Cerrar y olvidar
mis datos». Los datasets cargados además quedan en la biblioteca (biblioteca.py), que no vence nunca.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path

COOKIE = "datalab_sesion"
DIAS = 90
_ID = re.compile(r"^(u_)?[0-9a-f]{32}$")   # «u_…»: datos de una cuenta de usuario (ver cuentas.py)


def carpeta() -> Path:
    if os.environ.get("DATALAB_SESIONES"):
        c = Path(os.environ["DATALAB_SESIONES"])
    else:                               # en la carpeta de datos de DataCleanboard, fuera de la carpeta de la app
        from .cuentas import carpeta_datos
        c = carpeta_datos() / "sesiones"
    c.mkdir(parents=True, exist_ok=True)
    return c


def nuevo_id() -> str:
    return secrets.token_hex(16)


def valido(sid) -> bool:
    return isinstance(sid, str) and bool(_ID.match(sid))


def _rutas(sid: str) -> tuple[Path, Path]:
    if sid.startswith("u_"):          # las cuentas guardan sus datos en la carpeta de DataCleanboard y no vencen
        from .cuentas import carpeta_datos
        c = carpeta_datos() / "datos_usuarios"
        c.mkdir(parents=True, exist_ok=True)
    else:
        c = carpeta()
    return c / f"{sid}.appdatos", c / f"{sid}.json"


def guardar(sid: str, datos: bytes | None, extra: dict) -> None:
    """Escribe el proyecto (si `datos` no es None) y el estado de la pantalla (página, tabla activa…)."""
    if not valido(sid):
        return
    proy, meta = _rutas(sid)
    if datos is not None:
        tmp = proy.with_suffix(".tmp")
        tmp.write_bytes(datos)
        os.replace(tmp, proy)
    meta.write_text(json.dumps(extra, ensure_ascii=False, default=str), encoding="utf-8")


def cargar(sid: str) -> tuple[bytes | None, dict]:
    if not valido(sid):
        return None, {}
    proy, meta = _rutas(sid)
    if not proy.exists() and not sid.startswith("u_") and not os.environ.get("DATALAB_SESIONES"):
        viejo = Path(tempfile.gettempdir()) / "datalab_sesiones"          # versiones anteriores guardaban aquí
        if (viejo / proy.name).exists():
            proy, meta = viejo / proy.name, viejo / meta.name
    datos = proy.read_bytes() if proy.exists() else None
    try:
        extra = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
    except (OSError, ValueError):
        extra = {}
    return datos, extra


def borrar(sid: str) -> None:
    if not valido(sid):
        return
    for r in _rutas(sid):
        try:
            r.unlink()
        except FileNotFoundError:
            pass


def limpiar_viejos(dias: float = DIAS) -> int:
    limite = time.time() - dias * 86400
    n = 0
    for r in carpeta().glob("*"):
        try:
            if r.stat().st_mtime < limite:
                r.unlink()
                n += 1
        except OSError:
            pass
    return n


def _contenido(df) -> str:
    """Huella rápida del contenido (para notar una actualización con la misma cantidad de filas)."""
    try:
        import pandas as pd
        return str(int(pd.util.hash_pandas_object(df, index=False).sum()))
    except Exception:  # noqa: BLE001
        return ""


def firma(tablas: dict, sesion: dict) -> str:
    """Huella de lo que se guarda: si no cambió, no se vuelve a escribir el proyecto."""
    h = hashlib.sha256()
    for n, t in tablas.items():
        o = t.get("original")
        h.update(f"{n}|{getattr(o, 'shape', '')}|{list(map(str, getattr(o, 'columns', [])))}|".encode())
        h.update(_contenido(o).encode())
        h.update(json.dumps(t.get("pasos") or [], sort_keys=True, default=str).encode())
        h.update(repr(t.get("opciones")).encode())
        h.update(str(t.get("plantilla")).encode())
    h.update(json.dumps(sesion, sort_keys=True, default=str).encode())
    return h.hexdigest()
