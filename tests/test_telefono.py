"""DataCleanboard en el teléfono: la web es instalable (manifiesto, íconos, service worker) y tiene la sección del teléfono."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def test_manifiesto_instalable():
    m = json.loads((DOCS / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert m["display"] == "standalone" and m["short_name"] == "DataCleanboard"
    assert (DOCS / m["start_url"].split("?")[0] / "index.html").exists()
    tamanos = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= tamanos and any(i.get("purpose") == "maskable" for i in m["icons"])
    for i in m["icons"]:
        assert (DOCS / i["src"]).exists()


def test_web_enlaza_telefono():
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    assert 'rel="manifest"' in html and 'id="telefono"' in html and 'src="telefono.js"' in html
    assert (DOCS / "sw.js").exists() and (DOCS / "telefono.js").exists()
    app = (DOCS / "app" / "index.html").read_text(encoding="utf-8")
    assert "app_en_linea" in app and "apple-mobile-web-app-capable" in app


def test_panel_del_telefono_sin_datos_ni_claves():
    """docs/panel/ es público: solo pide la clave; no guarda nada ni carga código de otros sitios."""
    html = (DOCS / "panel" / "index.html").read_text(encoding="utf-8")
    js = (DOCS / "panel" / "panel.js").read_text(encoding="utf-8")
    assert "Content-Security-Policy" in html and "noindex" in html and 'autocomplete="current-password"' in html
    assert 'src="http' not in html and "analitica.js" not in html
    for prohibido in ("localStorage", "sessionStorage", "document.cookie", "innerHTML", "script.google.com/macros/s/AK"):
        assert prohibido not in js
    m = json.loads((DOCS / "panel" / "panel.webmanifest").read_text(encoding="utf-8"))
    for i in m["icons"]:
        assert (DOCS / "panel" / i["src"]).resolve().exists()
