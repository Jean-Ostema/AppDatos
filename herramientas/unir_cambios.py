"""Une dos versiones de un mismo archivo de la web a partir de la versión de la que salieron las dos.

Sirve cuando Jean cambió algo en el Panel y, mientras tanto, también cambió lo publicado (por ejemplo, al salir una versión
nueva). Lo que cambió un solo lado se conserva; lo que cambiaron los dos queda como «choque» y decide la persona.
"""
from __future__ import annotations

import json

_NADA = object()                                                # el dato no existe en esa versión


def unir(base, mio, web, prefiero: str = "mio", lugar: str = "") -> tuple[object, list[str]]:
    """(resultado, lugares donde los dos lados cambiaron distinto). En un choque queda el lado de `prefiero`."""
    if mio == web or web == base:
        return mio, []
    if mio == base:
        return web, []
    if isinstance(mio, dict) and isinstance(web, dict):
        return _unir_claves(base if isinstance(base, dict) else {}, mio, web, prefiero, lugar)
    if _con_id(mio) and _con_id(web) and (_con_id(base) or base in (_NADA, [])):
        por_id = lambda x: {i["id"]: i for i in (x if isinstance(x, list) else [])}  # noqa: E731
        r, choques = _unir_claves(por_id(base), por_id(mio), por_id(web), prefiero, lugar)
        return list(r.values()), choques
    return (mio if prefiero == "mio" else web), [lugar or "todo el texto"]


def _con_id(x) -> bool:
    """Lista de elementos con «id» propio (planes, artículos): se comparan uno a uno aunque cambie el orden."""
    return isinstance(x, list) and bool(x) and all(isinstance(i, dict) and i.get("id") for i in x) \
        and len({i["id"] for i in x}) == len(x)


def _unir_claves(base: dict, mio: dict, web: dict, prefiero: str, lugar: str) -> tuple[dict, list[str]]:
    r, choques = {}, []
    for k in [*mio, *(k for k in web if k not in mio)]:
        v, c = unir(base.get(k, _NADA), mio.get(k, _NADA), web.get(k, _NADA), prefiero, f"{lugar} › {k}" if lugar else str(k))
        choques += c
        if v is not _NADA:
            r[k] = v
    return r, choques


def unir_archivo(rel: str, base: str | None, mio: str, web: str, prefiero: str = "mio") -> tuple[str, list[str]]:
    """Lo mismo con el texto completo de un archivo: los .json se unen dato por dato; los demás, enteros."""
    if not rel.endswith(".json"):
        return unir(base, mio, web, prefiero)
    a, b, c = (json.loads(t) if t else _NADA for t in (base, mio, web))
    r, choques = unir(a, b, c, prefiero)
    return json.dumps(r, ensure_ascii=False, indent=2) + "\n", choques
