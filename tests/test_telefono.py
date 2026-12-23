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
