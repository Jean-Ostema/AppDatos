"""Dashboard de la página web: contador de visitas (GoatCounter, simulado), descargas de GitHub (simulado) y pantallas."""
import datetime as dt
import io
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import analitica as A  # noqa: E402
import panel as P  # noqa: E402

PANEL = str(RAIZ / "herramientas" / "panel_admin.py")
HOY = dt.date(2026, 12, 19)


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


VERSIONES = [{"tag_name": "v2.0.0", "published_at": "2026-12-01T10:00:00Z", "assets": [
    {"name": "DataLab_Instalador.exe", "download_count": 120},
    {"name": "DataLab_Mac_AppleSilicon.dmg", "download_count": 30},
    {"name": "DataLab_Mac_Intel.dmg", "download_count": 5}]},
    {"tag_name": "v1.0.0", "published_at": "2026-10-01T10:00:00Z", "assets": [{"name": "DataLab_Instalador.exe", "download_count": 45}]},
    {"tag_name": "v2.1.0-borrador", "draft": True, "assets": [{"name": "x.exe", "download_count": 99}]}]


def gc_falso(ruta, params=None, **_):
    """Respuestas con la misma forma que la API de GoatCounter."""
    if ruta == "stats/total":
        # Con «include_paths» (solo páginas) no vienen clics; sin él, GoatCounter los suma al total
        paginas = params.get("include_paths") == ["1", "2", "3"]
        return {"total": 300 if paginas else 250, "total_events": 0 if paginas else 50,
                "stats": [{"day": "2026-12-18", "daily": 20, "hourly": [0] * 10 + [5, 10] + [0] * 12},
                          {"day": "2026-12-19", "daily": 10, "hourly": [0] * 20 + [10] + [0] * 3}]}
    if ruta == "stats/hits":
        return {"more": False, "hits": [
            {"path_id": 1, "path": "/AppDatos/", "count": 150, "event": False},
            {"path_id": 2, "path": "/AppDatos/blog.html?a=kpis-para-pymes", "count": 40, "event": False},
            {"path_id": 3, "path": "/AppDatos/nosotros.html", "count": 20, "event": False},
            {"path_id": 4, "path": "descarga-windows", "count": 25, "event": True},
            {"path_id": 5, "path": "descarga-mac-apple", "count": 5, "event": True},
            {"path_id": 6, "path": "vio-planes", "count": 90, "event": True},
            {"path_id": 7, "path": "vio-descargar", "count": 60, "event": True},
            {"path_id": 8, "path": "contacto-whatsapp", "count": 4, "event": True},
            {"path_id": 9, "path": "contratar-pyme", "count": 2, "event": True},
            {"path_id": 10, "path": "registro-prueba", "count": 40, "event": True},
            {"path_id": 11, "path": "registro-pyme", "count": 3, "event": True},
            {"path_id": 12, "path": "registro-confirmado", "count": 35, "event": True}]}
    tipo = ruta.split("/")[1]
    assert params["include_paths"] == ["1", "2", "3"]                     # los clics no se mezclan con las visitas
    datos = {"toprefs": [{"name": "", "count": 100}, {"name": "www.google.com", "count": 80, "ref_scheme": "g"},
                         {"name": "linkedin.com", "count": 40}],
             "locations": [{"id": "CL", "name": "Chile", "count": 200}, {"id": "PE", "name": "Peru", "count": 30}],
             "browsers": [{"name": "Chrome", "count": 150}], "systems": [{"name": "Windows", "count": 120}, {"name": "Android", "count": 60}],
             "sizes": [{"name": "Phones", "count": 70}, {"name": "Computer monitors", "count": 130}],
             "languages": [{"name": "Spanish", "count": 190}], "campaigns": []}
    return {"more": False, "stats": datos[tipo]}


@pytest.fixture
def conectado(priv, docs, monkeypatch):
    A.guardar_codigo("jean", "datalab")
    A.guardar_clave_api("clave-secreta")
    monkeypatch.setattr(A, "_gc", gc_falso)
    monkeypatch.setattr(A, "_github", lambda ruta, **_: VERSIONES if "releases" in ruta else {})
    monkeypatch.setattr(A.time, "sleep", lambda *_: None)


def test_nombres_claros():
    tit = {"kpis-para-pymes": "KPIs para pymes"}
    assert A.nombre_pagina("/AppDatos/", tit) == "Portada"
    assert A.nombre_pagina("/AppDatos/index.html", tit) == "Portada"
    assert A.nombre_pagina("/AppDatos/blog.html?a=kpis-para-pymes", tit) == "Artículo: KPIs para pymes"
    assert A.nombre_pagina("/AppDatos/a/kpis-para-pymes.html", tit) == "Artículo: KPIs para pymes"
    assert A.nombre_pagina("/AppDatos/app/", tit) == "App en línea (teléfono)"
    assert A.nombre_evento("descarga-windows").endswith("Windows")
    assert "pyme" in A.nombre_evento("contratar-pyme")
    assert A.nombre_evento("red-linkedin") == "🔗 Fue a Linkedin"
    assert A.canal("") == "Directo"
    assert A.canal("www.google.com") == "Buscadores"
    assert A.canal("lnkd.in") == "Redes sociales"
    assert A.nombre_sitio("lnkd.in") == "LinkedIn"
    assert A.tipo_pantalla("Phones") == "Teléfono"
    assert A.tipo_pantalla("Computer monitors larger than HD") == "Computador"
    assert A.plataforma("DataLab_Mac_AppleSilicon.dmg") == "Mac (chip Apple)"
    assert A.plataforma("DataLab_Instalador.exe") == "Windows"


def test_codigo_y_clave(priv, docs):
    assert not A.configurado()
    with pytest.raises(ValueError):
        A.guardar_codigo("jean", "mi contador!")
    assert A.guardar_codigo("jean", "https://DataLab.goatcounter.com/") == "datalab"
    assert P.producto()["analitica"]["goatcounter"] == "datalab"       # el código es público: va en la web
    A.guardar_clave_api("secreta")
    assert A.configurado()
    assert "secreta" not in (docs / "docs" / "producto.json").read_text(encoding="utf-8")   # la clave no va a la web


def test_resumen_con_datos(conectado):
    r = A.resumen(30, hoy=HOY)
    assert not r["errores"]
    assert r["visitas"] == 300 and r["visitas_anterior"] == 200 and round(r["variacion"]) == 50
    assert r["paginas"]["pagina"][0] == "Portada" and r["paginas"]["pagina"][1].startswith("Artículo: ")
    assert r["clics_descarga"] == 30 and r["clics_contacto"] == 6
    assert r["conversion"] == pytest.approx(10.0)
    assert r["cuentas"] == 43                                             # sin los pasos de cuentas que ya existen
    assert r["descargas_nuevas_total"] == 0 and r["descargas_inicio"] == "2026-12-19"   # la primera vez marca el inicio
    assert r["descargas_total"] == 200                                    # el borrador no cuenta
    assert set(r["origen"]["canal"]) == {"Directo", "Buscadores", "Redes sociales"}
    assert r["pct_telefono"] == pytest.approx(35.0)
    assert list(r["embudo"]["personas"]) == [300, 90, 60, 43, 30, 6]
    assert len(r["por_dia"]) == 30 and r["por_dia"]["visitas"].sum() == 30
    assert r["calor"]["visitas"].sum() == 25
    xlsx = A.exportar_excel(r)
    hojas = pd.read_excel(io.BytesIO(xlsx), sheet_name=None)
    assert {"Resumen", "Páginas", "Embudo", "Descargas por versión"} <= set(hojas)


def test_descargas_por_dia(priv):
    df = A.descargas_por_archivo(VERSIONES)
    A.guardar_foto_descargas(df, dt.date(2026, 12, 17))
    df.loc[df["archivo"] == "DataLab_Instalador.exe", "descargas"] += 3
    A.guardar_foto_descargas(df, dt.date(2026, 12, 18))
    A.guardar_foto_descargas(df, dt.date(2026, 12, 18))                 # el mismo día se reemplaza, no se suma
    d = A.descargas_por_dia()
    assert d.groupby("fecha")["descargas"].sum().to_dict() == {"2026-12-18": 6}


def test_contar_desde_no_mezcla_pruebas(priv):
    versiones = [{"tag_name": "v2.1.0", "published_at": "2026-12-21T10:00:00Z", "assets": [
        {"name": "DataLab_Instalador.exe", "download_count": 27}, {"name": "DataLab_Mac_Intel.dmg", "download_count": 2}]},
        {"tag_name": "v2.2.5", "published_at": "2026-12-28T10:00:00Z", "assets": [
            {"name": "DataCleanboard_Instalador.exe", "download_count": 6}]}]
    antes = A.descargas_por_archivo(versiones)
    A.marcar_inicio_descargas(antes, dt.date(2026, 12, 28))
    assert A.descargas_desde_inicio(antes)["descargas"].sum() == 0
    versiones[0]["assets"][0]["download_count"] = 40                     # pruebas automáticas del instalador: no cuentan
    versiones[0]["assets"][1]["download_count"] = 3
    versiones[1]["assets"][0]["download_count"] = 4                      # se volvió a subir: GitHub empezó de cero
    versiones.append({"tag_name": "v2.2.6", "assets": [{"name": "DataCleanboard_Instalador.exe", "download_count": 2}]})
    despues = A.descargas_por_archivo(versiones)
    assert A.descargas_desde_inicio(despues)["descargas"].tolist() == [1, 4, 2]
    assert despues["descargas"].sum() == 49                              # el historial completo sigue ahí


def test_sin_internet_no_se_cae(priv, docs, monkeypatch):
    def falla(*_, **__):
        raise ValueError("No hay conexión con GitHub. Revisa tu internet.")
    monkeypatch.setattr(A, "_github", falla)
    r = A.resumen(7, hoy=HOY)
    assert r["visitas"] == 0 and r["descargas_total"] == 0
    assert any("conexión" in e for e in r["errores"])


def test_ejemplo_marcado():
    r = A.datos_ejemplo(30, hoy=HOY)
    assert r["ejemplo"] and r["visitas"] > 0 and r["descargas_total"] > 0
    assert "EJEMPLO" in pd.read_excel(io.BytesIO(A.exportar_excel(r)), sheet_name="Resumen")["Valor"][0]


def test_web_cuenta_visitas():
    js = (RAIZ / "docs" / "analitica.js").read_text(encoding="utf-8")
    assert "goatcounter" in js and "doNotTrack" in js and "descarga-windows" in js
    for pagina in ("index.html", "blog.html", "nosotros.html", "privacidad.html", "terminos.html", "app/index.html"):
        assert "analitica.js" in (RAIZ / "docs" / pagina).read_text(encoding="utf-8"), pagina
    for idioma in ("", ".en", ".pt"):
        assert "GoatCounter" in (RAIZ / "docs" / f"privacidad{idioma}.md").read_text(encoding="utf-8")


def _entrar():
    P.crear_usuario("jean", "Clave2026!", "Jean")
    at = AppTest.from_file(PANEL, default_timeout=60).run()
    at.text_input(key="in_usuario").input("jean")
    at.text_input(key="in_clave").input("Clave2026!")
    at.button[0].click().run()
    next(b for b in at.sidebar.button if b.key == "nav_Dashboard de la web").click().run()
    return at


def test_pantalla_dashboard_web_ejemplo(priv, docs, monkeypatch):
    monkeypatch.setattr(A, "_github", lambda *_, **__: [])
    at = _entrar()
    assert not at.exception
    assert any("Dashboard de la página web" in t.value for t in at.title)
    assert any("datos de ejemplo" in w.value for w in at.warning)       # sin contador: avisa que son de ejemplo
    assert len(at.metric) >= 9 and len(at.tabs) >= 7


def test_pantalla_dashboard_web_real(conectado):
    at = _entrar()
    assert not at.exception
    assert not any("datos de ejemplo" in w.value for w in at.warning)
    valores = {m.label: m.value for m in at.metric}
    assert valores["👥 Visitas"] == "300"
    assert valores["⬇️ Descargas"] == "30" and valores["🆕 Cuentas"] == "43"
    assert valores["📦 Total"] == "0"                                     # desde el punto de partida
    at.radio(key="web_desc_ver").set_value("todas").run()
    assert {m.label: m.value for m in at.metric}["📦 Total"] == "200"
    at.button(key="web_desc_inicio").click().run()
    assert not at.exception and A.inicio_descargas()["fecha"] == dt.date.today().isoformat()


def _gc_que_responde(monkeypatch, *respuestas):
    """GoatCounter simulado: entrega cada respuesta en orden (un número es un error HTTP)."""
    import urllib.error
    cola = list(respuestas)

    def abrir(req, timeout=0):
        codigo, cuerpo = cola.pop(0)
        if codigo != 200:
            raise urllib.error.HTTPError(req.full_url, codigo, "", {}, io.BytesIO(cuerpo))
        return io.BytesIO(cuerpo)
    monkeypatch.setattr(A.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(A.time, "sleep", lambda s: None)
    return cola


def test_primer_uso_de_la_clave_reintenta(monkeypatch):
    """GoatCounter responde 404 la primera vez que se usa una clave, aunque el contador exista."""
    cola = _gc_que_responde(monkeypatch, (404, b'{"error":"not found"}'), (200, b'{"total": 7}'))
    assert A.probar_conexion("datacleanboard", "clave") == 7 and not cola


def test_contador_que_no_existe(monkeypatch):
    _gc_que_responde(monkeypatch, (400, b'{"error":"no site at this domain"}'))
    with pytest.raises(ValueError, match="No existe el contador"):
        A.probar_conexion("otro", "clave")
