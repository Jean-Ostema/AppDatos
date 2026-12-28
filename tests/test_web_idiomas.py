"""La página web completa debe existir en español, inglés y portugués."""
import json
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"
IDIOMAS = ("es", "en", "pt")


def _json(ruta):
    return json.loads((DOCS / ruta).read_text(encoding="utf-8"))


def _textos_del_producto():
    p = _json("producto.json")
    for plan in p["planes"]:
        yield plan["nombre"]
        yield from plan["incluye"]
    for paso in p["detalle"]:
        yield paso["titulo"]
        yield paso["texto"]
        yield from paso["puntos"]
    for fila in p["preguntas_frecuentes"]:
        yield fila["pregunta"]
        yield fila["respuesta"]
    yield p["contacto"]["texto"]
    yield from p["contacto"]["motivos"]
    yield p["avisos"]["web"]


@pytest.mark.parametrize("idioma", ["en", "pt"])
def test_textos_del_producto_traducidos(idioma):
    traducidos = _json("traducciones.json")[idioma]
    faltan = [t for t in _textos_del_producto() if t and not traducidos.get(t)]
    assert not faltan, f"Sin traducción ({idioma}) en docs/traducciones.json: {faltan}"


@pytest.mark.parametrize("idioma", IDIOMAS)
def test_demo_con_voz_en_cada_idioma(idioma):
    for extension in ("mp4", "jpg", "vtt"):
        assert (DOCS / "img" / f"demo_{idioma}.{extension}").stat().st_size > 0
    frases = _json("img/demo.json")
    assert [f["paso"] for f in frases[idioma]] == [f["paso"] for f in frases["es"]]
    subtitulos = (DOCS / "img" / f"demo_{idioma}.vtt").read_text(encoding="utf-8")
    assert subtitulos.startswith("WEBVTT")


@pytest.mark.parametrize("idioma", ["en", "pt"])
def test_capturas_en_cada_idioma(idioma):
    for nombre in ("dashboard_por_pais", "preguntale_a_tus_datos", "preguntas_clave",
                   "modo_noche_dashboard", "informe"):
        assert (DOCS / "img" / f"{nombre}_{idioma}.jpg").exists()


@pytest.mark.parametrize("pagina", ["index", "blog", "nosotros", "registro", "privacidad", "terminos"])
def test_paginas_cargan_las_traducciones(pagina):
    assert "idiomas.js" in (DOCS / f"{pagina}.html").read_text(encoding="utf-8")
