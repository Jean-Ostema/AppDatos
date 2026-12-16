"""Archivos en la nube: enlaces de compartir → descarga directa, y recarga automática cuando el archivo cambia."""
import datetime as dt
import http.server
import threading
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from modulos import nube

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.mark.parametrize("url,esperado", [
    ("https://docs.google.com/spreadsheets/d/ABC123/edit#gid=456",
     "https://docs.google.com/spreadsheets/d/ABC123/export?format=csv&gid=456"),
    ("https://docs.google.com/spreadsheets/d/ABC123/edit?usp=sharing",
     "https://docs.google.com/spreadsheets/d/ABC123/export?format=csv"),
    ("https://drive.google.com/file/d/XYZ789/view?usp=sharing", "https://drive.google.com/uc?export=download&id=XYZ789"),
    ("https://www.dropbox.com/s/abc/ventas.csv?dl=0", "https://www.dropbox.com/s/abc/ventas.csv?dl=1"),
    ("https://github.com/org/repo/blob/main/datos/ventas.csv", "https://raw.githubusercontent.com/org/repo/main/datos/ventas.csv"),
    ("https://empresa.sharepoint.com/:x:/s/equipo/EAbc?e=123", "https://empresa.sharepoint.com/:x:/s/equipo/EAbc?e=123&download=1"),
])
def test_enlaces_de_compartir(url, esperado):
    assert nube.enlace_directo(url)[0] == esperado


def test_onedrive_y_errores():
    assert nube.enlace_directo("https://1drv.ms/x/s!AbCd")[0].startswith("https://api.onedrive.com/v1.0/shares/u!")
    with pytest.raises(ValueError):
        nube.enlace_directo("ftp://algo")
    with pytest.raises(ValueError):
        nube._extension(b"<!DOCTYPE html><html>", "https://x", "text/html", "")
    assert nube._extension(b"PK\x03\x04", "https://x", "", "") == "xlsx"


def test_toca_actualizar():
    c = dict(cada_min=5, ultima_revision=dt.datetime(2026, 1, 1, 10, 0))
    assert not nube.toca_actualizar(c, dt.datetime(2026, 1, 1, 10, 4))
    assert nube.toca_actualizar(c, dt.datetime(2026, 1, 1, 10, 5))
    assert not nube.toca_actualizar(dict(cada_min=0, ultima_revision=dt.datetime(2000, 1, 1)))


@pytest.fixture()
def servidor(tmp_path):
    archivo = tmp_path / "ventas.csv"
    archivo.write_text("fecha,region,venta\n2025-01-05,Norte,100\n2025-01-06,Sur,200\n", encoding="utf-8")

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(tmp_path), **k)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield archivo, f"http://127.0.0.1:{srv.server_port}/ventas.csv"
    srv.shutdown()


def test_descargar(servidor):
    _, url = servidor
    d = nube.descargar(url)
    assert d["extension"] == "csv" and d["servicio"] == "Enlace directo" and b"Norte" in d["datos"]


def test_app_conecta_y_se_actualiza(servidor):
    archivo, url = servidor
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.radio(key="modo_carga").set_value("☁️ Un archivo en la nube (se actualiza solo)").run()
    at.text_input(key="nube_url").input(url).run()
    next(b for b in at.button if "Conectar archivo" in b.label).click()
    at.run()
    assert not at.exception
    assert "ventas" in at.session_state["conexiones"]
    assert len(at.session_state["tablas"]["ventas"]["limpia"]) == 2
    # Alguien agrega una fila en el archivo de la nube
    archivo.write_text(archivo.read_text(encoding="utf-8") + "2025-01-07,Norte,300\n", encoding="utf-8")
    at.button(key="act_ventas").click()
    at.run()
    assert not at.exception
    t = at.session_state["tablas"]["ventas"]
    assert len(t["limpia"]) == 3 and t["limpia"]["venta"].sum() == 600
    assert at.session_state["conexiones"]["ventas"]["historial"][-1][2] == "+1 filas"
    # Sin cambios: no recarga
    at.button(key="act_ventas").click()
    at.run()
    assert len(at.session_state["conexiones"]["ventas"]["historial"]) == 2
    # Actualización automática: pasó el tiempo de revisión y el archivo cambió
    archivo.write_text(archivo.read_text(encoding="utf-8") + "2025-01-08,Sur,400\n", encoding="utf-8")
    c = at.session_state["conexiones"]["ventas"]
    c["cada_min"], c["ultima_revision"] = 1, dt.datetime.now() - dt.timedelta(minutes=2)
    at.run()
    assert not at.exception
    assert len(at.session_state["tablas"]["ventas"]["limpia"]) == 4
