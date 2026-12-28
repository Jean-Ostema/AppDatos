"""Traducción automática de lo que publica el Panel (herramientas/traductor), con un traductor simulado."""
import json
import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas" / "traductor"))
import ejemplo  # noqa: E402
import traducir_web as T  # noqa: E402


@pytest.fixture
def web(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    for f in [*(RAIZ / "docs").glob("*.json"), *(RAIZ / "docs").glob("*.md")]:
        shutil.copy(f, docs)
    memoria = tmp_path / "memoria.json"
    shutil.copy(RAIZ / "herramientas" / "traductor" / "memoria.json", memoria)
    pasar(docs, memoria)
    return docs, memoria


def pasar(docs, memoria, pedir=lambda p: {i: f"{i}: {p['texto']}" for i in p["idiomas"]}):
    """Una publicación completa. Devuelve (lo que se mandó a traducir, archivos cambiados, fallas)."""
    mem = T.Memoria(T.leer(memoria))
    necesita, actuales = T.revisar(docs, mem)
    faltan = T.por_traducir(docs, mem, necesita)
    fallas = T.traducir(faltan, mem, pedir)
    return faltan, T.guardar(docs, memoria, mem, necesita, actuales), fallas


def editar(ruta, cambio):
    d = json.loads(ruta.read_text(encoding="utf-8"))
    cambio(d)
    ruta.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def test_sin_cambios_no_traduce_ni_toca_nada(web):
    faltan, cambiados, _ = pasar(*web)
    assert not faltan and not cambiados


def test_lo_que_publica_el_panel_queda_en_los_tres_idiomas(web):
    docs, memoria = web
    antes = (docs / "nosotros.json").read_text(encoding="utf-8")
    ejemplo.cambiar(docs)
    panel = {f: (docs / f).read_text(encoding="utf-8") for f in ("producto.json", "portada.json", "articulos.json")}
    faltan, cambiados, fallas = pasar(docs, memoria)
    assert not fallas and set(cambiados) == {"traducciones.json", "memoria.json"}
    tx = T.leer(docs / "traducciones.json")
    articulo = T.leer(docs / "articulos.json")["articulos"][0]["es"]
    for i in T.IDIOMAS:
        assert tx[i]["¿Puedo pagar con transferencia?"] == f"{i}: ¿Puedo pagar con transferencia?"
        assert tx[i][T.leer(docs / "portada.json")["es"]["bajada"]].startswith(f"{i}: ")
        assert f"\n\n## {i}: Los errores\n\n1. {i}: Filas repetidas.\n2. " in tx[i][articulo["cuerpo"]]
    # los archivos del Panel no cambian: si no, el Panel los vería distintos de lo publicado
    assert panel == {f: (docs / f).read_text(encoding="utf-8") for f in panel}
    assert antes == (docs / "nosotros.json").read_text(encoding="utf-8")
    assert not pasar(docs, memoria)[0]


def test_lo_que_escribe_una_persona_manda(web):
    docs, memoria = web
    editar(docs / "portada.json", lambda p: p["es"].update(boton="Empieza hoy mismo"))
    pasar(docs, memoria)
    assert T.leer(docs / "traducciones.json")["en"]["Empieza hoy mismo"] == "en: Empieza hoy mismo"
    editar(docs / "portada.json", lambda p: p["en"].update(boton="Start today"))
    faltan, _, _ = pasar(docs, memoria)
    tx = T.leer(docs / "traducciones.json")
    assert not faltan and "Empieza hoy mismo" not in tx["en"] and "Empieza hoy mismo" in tx["pt"]


def test_agregar_una_fila_arriba_no_mezcla_las_traducciones(web):
    docs, memoria = web
    segunda = T.leer(docs / "portada.json")
    editar(docs / "portada.json", lambda p: p["es"]["preguntas"].insert(0, {"pregunta": "¿Qué día vendo más?", "respuesta": "Los viernes"}))
    faltan, _, _ = pasar(docs, memoria)
    assert set(faltan) == {"¿Qué día vendo más?", "Los viernes"}
    primera = segunda["es"]["preguntas"][0]["pregunta"]
    assert T.leer(docs / "traducciones.json")["en"][primera] == segunda["en"]["preguntas"][0]["pregunta"]


@pytest.mark.parametrize("activo", [False, True])
def test_textos_legales(web, monkeypatch, activo):
    """Apagado no se tocan; encendido, solo cambia el punto editado."""
    monkeypatch.setattr(T, "TRADUCIR_LEGALES", activo)
    docs, memoria = web
    antes = T.trozos((docs / "terminos.en.md").read_text(encoding="utf-8"))
    md = (docs / "terminos.md").read_text(encoding="utf-8")
    (docs / "terminos.md").write_text(md.replace("No se puede revender", "No se puede vender"), encoding="utf-8")
    faltan, cambiados, _ = pasar(docs, memoria)
    despues = T.trozos((docs / "terminos.en.md").read_text(encoding="utf-8"))
    assert len(faltan) == activo and ("terminos.en.md" in cambiados) == activo
    assert [i for i, (a, b) in enumerate(zip(antes, despues)) if a[2] != b[2]] == ([1] if activo else [])


@pytest.mark.parametrize("es, x", [
    ("20% de descuento", "25% off"), ("Mira **esto**", "See this"), ("Lee [el blog](blog.html)", "Read [the blog](https://otro.com)"),
    ("DataCleanboard los limpia", "It cleans them"), ("Hola", ""), ("Hola", "Hello " * 20)])
def test_una_traduccion_mala_se_rechaza(es, x):
    assert T.problema(es, x)


def test_si_no_se_puede_traducir_avisa_y_la_web_queda_en_espanol(web):
    docs, memoria = web
    editar(docs / "producto.json", lambda p: p["avisos"].update(web="20% de descuento"))
    _, _, fallas = pasar(docs, memoria, lambda p: {i: "cheap" for i in p["idiomas"]})
    assert fallas and "20% de descuento" not in T.leer(docs / "traducciones.json")["en"]
    assert list(pasar(docs, memoria)[0]) == ["20% de descuento"]      # la próxima vez se intenta de nuevo
