"""Licencia por empresa, prueba gratis, página de ayuda y privacidad."""
import datetime as dt
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from modulos import licencia as L

APP = str(Path(__file__).resolve().parent.parent / "app.py")
LLAVE = bytes(range(32))           # llave de prueba (no es la de DataCleanboard)


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setenv("DATALAB_DATOS", str(tmp_path))
    return tmp_path


def test_ed25519_vector_rfc8032():
    sk = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    pk = L.publica_de(sk)
    assert pk.hex() == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
    firma = L.firmar(sk, b"")
    assert firma.hex().startswith("e5564300c360ac729086e2cc806e828a")
    assert L.verificar_firma(pk, b"", firma)
    assert not L.verificar_firma(pk, b"otro", firma)


def test_clave_valida_y_alterada():
    pub = L.publica_de(LLAVE).hex()
    clave = L.emitir(LLAVE, "Ferretería Ñuñoa SpA", "Pyme", "2030-01-31", 3)
    d = L.leer_clave(clave, pub)
    assert d["empresa"] == "Ferretería Ñuñoa SpA" and d["vence"] == "2030-01-31" and d["usuarios"] == 3
    alterada = clave[:-2] + ("AA" if clave[-2:] != "AA" else "BB")
    with pytest.raises(ValueError):
        L.leer_clave(alterada, pub)
    with pytest.raises(ValueError):
        L.leer_clave("hola", pub)
    with pytest.raises(ValueError):          # firmada con otra llave: la app de DataCleanboard no la acepta
        L.leer_clave(clave)


def test_prueba_gratis_y_activacion(carpeta, monkeypatch):
    hoy = dt.date(2027, 1, 1)
    e = L.estado(hoy)
    assert e["tipo"] == "prueba" and e["dias"] == L.producto()["prueba_dias"]
    assert L.estado(hoy + dt.timedelta(days=5))["dias"] == L.producto()["prueba_dias"] - 5
    assert L.estado(hoy + dt.timedelta(days=60))["tipo"] == "vencida"
    monkeypatch.setattr(L, "LLAVE_PUBLICA", L.publica_de(LLAVE).hex())
    L.activar(L.emitir(LLAVE, "Mi Pyme", "Empresa", "2099-12-31"))
    e = L.estado(hoy + dt.timedelta(days=60))
    assert e["tipo"] == "licencia" and e["datos"]["empresa"] == "Mi Pyme"
    assert json.loads((carpeta / "licencia.json").read_text(encoding="utf-8"))["clave"].startswith("DL2-")
    assert L.estado(dt.date(2100, 1, 1))["tipo"] == "vencida"
    with pytest.raises(ValueError):
        L.activar(L.emitir(LLAVE, "Mi Pyme", "Empresa", "2001-01-01"))


def test_licencia_solo_se_exige_instalada_y_con_cobro(monkeypatch):
    monkeypatch.delenv("DATALAB_EDICION", raising=False)
    assert not L.exigida()
    monkeypatch.setenv("DATALAB_EDICION", "escritorio")
    monkeypatch.setattr(L, "producto", lambda: {"cobro_activo": False})
    assert not L.exigida()
    monkeypatch.setattr(L, "producto", lambda: {"cobro_activo": True, "prueba_dias": 14})
    assert L.exigida()


def test_whatsapp_y_precio():
    assert L.enlace_whatsapp("+56 9 1234 5678", "Hola") == "https://wa.me/56912345678?text=Hola"
    assert L.enlace_whatsapp("") == ""
    assert L.precio(29990) == "$29.990 CLP"
    assert L.precio(None) == "A convenir"


def test_producto_json_coherente():
    p = L.producto()
    assert p["version"] == "2.2.1" and p["planes"] and "descarga" in p
    assert p["descarga"].endswith("/releases/latest/download/DataCleanboard_Instalador.exe")


def test_pagina_ayuda_y_privacidad_en_la_app(carpeta, monkeypatch):
    monkeypatch.delenv("DATALAB_EDICION", raising=False)
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert "🛟  Ayuda y privacidad" in at.sidebar.radio[0].options
    at.session_state["pagina"] = "🛟  Ayuda y privacidad"
    at.run()
    assert not at.exception
    texto = " ".join(m.value for m in at.markdown)
    assert "Política de privacidad" in texto and "Nunca se envían" in texto


def test_app_bloqueada_al_terminar_la_prueba(carpeta, monkeypatch):
    monkeypatch.setenv("DATALAB_EDICION", "escritorio")
    original = L.producto()
    monkeypatch.setattr(L, "producto", lambda: {**original, "cobro_activo": True})
    (carpeta / "licencia.json").write_text(json.dumps({"inicio_prueba": "2000-01-01"}), encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert not at.exception
    assert any("Activa DataCleanboard" in t.value for t in at.title)
    assert at.button(key="btn_activar_lic") is not None
    assert not any("Analiza tus datos" in m.value for m in at.markdown)


def test_enlace_contratar(monkeypatch):
    base = {"soporte": {"whatsapp": "+56 9 1111 2222", "correo": "hola@datalab.cl"}, "web": "https://x.github.io/AppDatos/"}
    monkeypatch.setattr(L, "producto", lambda: base)
    pl = {"nombre": "Pyme", "pago_mes": "https://mpago.la/mes", "pago_anio": "https://mpago.la/anio"}
    assert L.enlace_contratar(pl, "mes") == "https://mpago.la/mes"
    assert L.enlace_contratar(pl, "anio") == "https://mpago.la/anio"
    assert L.enlace_contratar({"nombre": "Pyme", "pago_mes": "https://mpago.la/mes"}, "anio") == "https://mpago.la/mes"
    assert L.enlace_contratar({"nombre": "Pyme", "pago_mes": "javascript:alert(1)"}).startswith("https://wa.me/56911112222")
    monkeypatch.setattr(L, "producto", lambda: {**base, "soporte": {"correo": "hola@datalab.cl"}})
    assert L.enlace_contratar({"nombre": "Pyme"}).startswith("mailto:hola@datalab.cl")
    monkeypatch.setattr(L, "producto", lambda: {**base, "soporte": {}})
    assert L.enlace_contratar({"nombre": "Pyme"}) == "https://x.github.io/AppDatos/#planes"


def test_aviso_ultimos_dias_de_prueba(carpeta, monkeypatch):
    import datetime as dt
    monkeypatch.setenv("DATALAB_EDICION", "escritorio")
    original = L.producto()
    monkeypatch.setattr(L, "producto", lambda: {**original, "cobro_activo": True, "prueba_dias": 14})
    inicio = (dt.date.today() - dt.timedelta(days=10)).isoformat()      # quedan 4 días
    (carpeta / "licencia.json").write_text(json.dumps({"inicio_prueba": inicio}), encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    assert not at.exception
    assert any("4 días" in w.value for w in at.warning)
    at.button(key="btn_banner_contratar").click().run()
    assert not at.exception
    assert at.session_state["pagina"] == "🔑  Licencia y planes"
    assert any(b.proto.label.startswith("Contratar") for b in at.get("link_button"))
