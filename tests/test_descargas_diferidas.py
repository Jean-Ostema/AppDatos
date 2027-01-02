"""Las descargas que se arman al pulsar el botón funcionan de verdad.

Streamlit las arma en otro hilo, donde `st.session_state` ya no existe: si la función lo usa, el botón no descarga nada
y la página no muestra ningún error. Por eso aquí se ejecuta cada una en un hilo aparte, como lo hace Streamlit."""
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pypdf import PdfReader
from streamlit.runtime.media_file_manager import MediaFileManager
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
VENTAS = "sales_data_sample"
PEDIDO = "Total de SALES por PRODUCTLINE\nTotal de SALES por COUNTRY"


@pytest.fixture
def diferidas(monkeypatch):
    """{archivo: función} de los botones de descarga que dibujó la última página."""
    vistas, original = {}, MediaFileManager.add_deferred

    def anotar(self, data_callable, mimetype, coordinates, file_name=None, **kw):
        vistas[file_name] = data_callable
        return original(self, data_callable, mimetype, coordinates, file_name=file_name, **kw)

    monkeypatch.setattr(MediaFileManager, "add_deferred", anotar)
    return vistas


def abrir(pagina, idioma="es", **estado):
    at = AppTest.from_file(APP, default_timeout=240)
    at.run()
    at.button(key=f"ej_{VENTAS}.csv").click()
    at.run()
    at.text_input(key="marca_empresa").input("Comercial Prueba")
    for k, v in estado.items():
        at.session_state[k] = v
    at.session_state["pagina"], at.session_state["idioma"] = pagina, idioma
    at.run()
    assert not at.exception
    return at


def descargar(fn) -> bytes:
    with ThreadPoolExecutor(1) as hilo:
        return hilo.submit(fn).result()


def texto_pdf(datos: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(datos)).pages)


def archivo(diferidas, inicio, fin):
    return next(f for n, f in diferidas.items() if n.startswith(inicio) and n.endswith(fin))


def test_cierre_de_mes(diferidas):
    abrir("📅  Cierre de mes")
    assert "Comercial Prueba" in texto_pdf(descargar(archivo(diferidas, "cierre_", ".pdf")))
    assert descargar(archivo(diferidas, "cierre_", ".xlsx"))[:2] == b"PK"
    with zipfile.ZipFile(io.BytesIO(descargar(archivo(diferidas, "cierre_", ".zip")))) as z:
        nombres = z.namelist()
        assert [n.split("_")[-1] for n in nombres[2:]] == ["dashboard.html", "recomendaciones.pdf"] and len(nombres) == 4
        assert all(len(z.read(n)) > 1000 for n in nombres)
        assert "Comercial Prueba" in texto_pdf(z.read(nombres[0]))


def test_informe_del_requerimiento(diferidas):
    abrir("📝  Requerimiento", requerimientos={VENTAS: {"texto": PEDIDO, "archivo": "", "modo": "req"}})
    assert "Comercial Prueba" in texto_pdf(descargar(archivo(diferidas, "requerimiento_", ".pdf")))
    for fin in (".docx", ".pptx"):
        assert descargar(archivo(diferidas, "requerimiento_", fin))[:2] == b"PK"
    assert descargar(archivo(diferidas, "datos_", ".xlsx"))[:2] == b"PK"


def test_salen_en_el_idioma_elegido(diferidas):
    abrir("📅  Cierre de mes", idioma="en")
    texto = texto_pdf(descargar(archivo(diferidas, "cierre_", ".pdf")))
    assert "Close of May 2005" in texto and "Cierre" not in texto


@pytest.mark.parametrize("pagina, fines", [("🎯  Recomendaciones", (".pdf", ".docx")), ("📊  Dashboard", (".html",))])
def test_las_demas_paginas(diferidas, pagina, fines):
    abrir(pagina)
    for fin in fines:
        assert len(descargar(archivo(diferidas, "", fin))) > 1000
