"""Contactos del formulario de la web: la planilla de Google (simulada), el formulario de la página y la pantalla del panel."""
import io
import json
import shutil
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import panel as P  # noqa: E402

PANEL = str(RAIZ / "herramientas" / "panel_admin.py")
URL = "https://script.google.com/macros/s/ABC/exec"

CONTACTOS = [
    {"id": "C-1", "fecha": "2026-12-31T15:28:00.000Z", "nombre": "Ana Pérez", "empresa": "Ferretería Sur", "correo": "ana@sur.cl",
     "telefono": "9 1234 5678", "motivo": "Quiero comprar", "mensaje": "'=Hola, quiero una demo\nGracias", "idioma": "es",
     "estado": "", "nota": ""},
    {"id": "C-2", "fecha": "2026-12-20T12:00:00.000Z", "nombre": "Luis", "empresa": "", "correo": "luis@x.cl",
     "telefono": "", "motivo": "Tengo una duda", "mensaje": "¿Funciona en Mac?", "idioma": "es", "estado": "Respondido", "nota": "ok"},
]


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def abrir_con(respuesta, pedidos=None):
    def abrir(pedido, timeout=0):
        if pedidos is not None:
            pedidos.append(pedido)
        return Resp(json.dumps(respuesta).encode("utf-8"))
    return abrir


@pytest.fixture
def priv(tmp_path, monkeypatch):
    monkeypatch.setenv("DATALAB_PANEL_PRIVADO", str(tmp_path / "priv"))
    monkeypatch.delenv("DATALAB_GITHUB_TOKEN", raising=False)
    return tmp_path / "priv"


@pytest.fixture
def docs(tmp_path, monkeypatch):
    raiz = tmp_path / "raiz"
    shutil.copytree(RAIZ / "docs", raiz / "docs", ignore=shutil.ignore_patterns("img"))
    monkeypatch.setattr(P, "RAIZ", raiz)
    return raiz


def test_leer_contactos():
    datos = P.leer_planilla(URL, "clave", abrir_con({"ok": True, "cuentas": [], "pagos": [], "contactos": CONTACTOS}))
    c = datos["contactos"]
    assert [x["id"] for x in c] == ["C-1", "C-2"]                  # el más nuevo primero
    assert c[0]["fecha"] == "2026-12-31 12:28"                     # hora de Chile
    assert c[0]["estado"] == "Nuevo"                               # sin estado = nuevo
    assert c[0]["mensaje"].startswith("=Hola") and "\n" in c[0]["mensaje"]   # sin la comilla anti-fórmulas, con saltos
    # Script de una versión anterior: no trae «contactos»
    assert P.leer_planilla(URL, "clave", abrir_con({"ok": True, "cuentas": [], "pagos": []}))["contactos"] is None


def test_cambiar_y_borrar_contacto():
    pedidos = []
    P.cambiar_contacto("C-1", "Respondido", "le escribí", URL, "clave", abrir_con({"ok": True}, pedidos))
    cuerpo = json.loads(pedidos[0].data)
    assert cuerpo == {"accion": "contacto_estado", "clave": "clave", "id": "C-1", "estado": "Respondido", "nota": "le escribí"}
    with pytest.raises(ValueError):
        P.cambiar_contacto("C-1", "Inventado", None, URL, "clave", abrir_con({"ok": True}))
    assert P.borrar_filas_planilla("contactos", ["C-1"], URL, "clave", abrir_con({"ok": True, "borradas": 1}, pedidos)) == 1
    assert json.loads(pedidos[1].data)["hoja"] == "contactos"


def test_whatsapp_cliente_y_csv(priv):
    assert P.enlace_whatsapp("9 1234 5678") == "https://wa.me/56912345678"
    assert P.enlace_whatsapp("+56 9 1234 5678", "Hola Ana").endswith("?text=Hola%20Ana")
    assert P.enlace_whatsapp("") == ""
    c = P._contacto(CONTACTOS[0])
    cli = P.contacto_a_cliente("jean", c)
    assert cli["empresa"] == "Ferretería Sur" and cli["correo"] == "ana@sur.cl" and cli["estado"] == "En prueba"
    assert P.cuenta_ya_es_cliente({"correo": "ana@sur.cl", "empresa": "otra"})
    csv = P.exportar_contactos_csv([c]).decode("utf-8-sig")
    assert csv.splitlines()[0].startswith("fecha;estado;nombre") and "ana@sur.cl" in csv


def test_script_y_formulario_guardan_contactos():
    gs = (RAIZ / "herramientas" / "registro_google.gs").read_text(encoding="utf-8")
    assert 'd.accion === "contacto"' in gs and "contacto_estado" in gs and "contactos: leer_(hojaContactos_())" in gs
    web = (RAIZ / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'accion: "contacto"' in web and "Promise.allSettled" in web
    for archivo in ("docs/producto.json", "docs/index.html"):     # los datos de contacto nunca van en la web
        assert "ana@sur.cl" not in (RAIZ / archivo).read_text(encoding="utf-8")


def _entrar(usuario="jean", clave="Clave2026!"):
    at = AppTest.from_file(PANEL, default_timeout=60).run()
    at.text_input(key="in_usuario").input(usuario)
    at.text_input(key="in_clave").input(clave)
    at.button[0].click().run()
    next(b for b in at.sidebar.button if b.key == "nav_Contactos de la web").click().run()
    return at


def test_pantalla_contactos(priv, docs, monkeypatch):
    P.crear_usuario("jean", "Clave2026!", "Jean")
    P.guardar_clave_registro("clave")
    monkeypatch.setattr(P, "traer_contactos", lambda *a, **k: [P._contacto(x) for x in CONTACTOS])
    at = _entrar()
    assert not at.exception
    assert any("Contactos de la web" in t.value for t in at.title)
    valores = {m.label: m.value for m in at.metric}
    assert valores["📨 Mensajes"] == "2" and valores["🆕 Por responder"] == "1"
    assert len(at.dataframe) >= 1


def test_pantalla_pide_actualizar_script(priv, docs, monkeypatch):
    P.crear_usuario("jean", "Clave2026!", "Jean")
    P.guardar_clave_registro("clave")
    monkeypatch.setattr(P, "traer_contactos", lambda *a, **k: None)
    at = _entrar()
    assert not at.exception
    assert any("actualizar el script" in w.value for w in at.warning)
