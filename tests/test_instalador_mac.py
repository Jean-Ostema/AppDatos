"""Revisa los archivos del instalador de Mac (la prueba completa corre en Macs reales con GitHub Actions)."""
import json
import os
import plistlib
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
MAC = RAIZ / "instalador" / "mac"


def test_scripts_validos_y_ejecutables():
    for f in ("DataCleanboard", "preparar_mac.sh"):
        ruta = MAC / f
        assert os.access(ruta, os.X_OK), f"{f} debe ser ejecutable"
        subprocess.run(["bash", "-n", str(ruta)], check=True)


def test_info_plist():
    datos = plistlib.loads((MAC / "Info.plist").read_text(encoding="utf-8").replace("__VERSION__", "1.0.0").encode())
    assert datos["CFBundleExecutable"] == "DataCleanboard"
    assert datos["CFBundlePackageType"] == "APPL"
    assert datos["CFBundleShortVersionString"] == "1.0.0"


def test_web_ofrece_descarga_para_mac():
    html = (RAIZ / "docs" / "index.html").read_text(encoding="utf-8")
    for f in ("DataCleanboard_Mac_AppleSilicon.dmg", "DataCleanboard_Mac_Intel.dmg", 'id="mac"'):
        assert f in html


@pytest.mark.skipif(not shutil.which("bash"), reason="necesita bash")
def test_lanzador_copia_la_app_y_conserva_lo_guardado(tmp_path):
    """Simula DataCleanboard.app: la app se copia a Application Support y una versión nueva no borra las plantillas."""
    app = tmp_path / "DataCleanboard.app" / "Contents"
    (app / "MacOS").mkdir(parents=True)
    (app / "Resources" / "python" / "bin").mkdir(parents=True)
    (app / "Resources" / "app").mkdir(parents=True)
    shutil.copy(MAC / "DataCleanboard", app / "MacOS" / "DataCleanboard")
    py = app / "Resources" / "python" / "bin" / "python3"
    py.write_text('#!/bin/bash\necho "ARGS $*"\necho "EDICION $DATALAB_EDICION"\npwd\n')
    py.chmod(0o755)
    (app / "Resources" / "app" / "app.py").write_text("v1")
    (app / "Resources" / "app" / ".version").write_text("1")
    env = {**os.environ, "HOME": str(tmp_path / "casa"), "DATALAB_SIN_NAVEGADOR": "1"}

    def abrir():
        r = subprocess.run([str(app / "MacOS" / "DataCleanboard"), "--servidor"], env=env, capture_output=True, text=True, check=True)
        return r.stdout

    destino = tmp_path / "casa" / "Library" / "Application Support" / "DataLab" / "app"
    salida = abrir()
    assert "streamlit run app.py" in salida and "--server.headless true" in salida
    assert "EDICION escritorio" in salida and str(destino) in salida
    (destino / "plantillas").mkdir()
    (destino / "plantillas" / "mia.json").write_text(json.dumps({"a": 1}))
    (app / "Resources" / "app" / "app.py").write_text("v2")
    (app / "Resources" / "app" / ".version").write_text("2")
    abrir()
    assert (destino / "app.py").read_text() == "v2"
    assert (destino / "plantillas" / "mia.json").exists()
    # sin esto Streamlit se queda esperando un correo la primera vez
    assert 'email = ""' in (tmp_path / "casa" / ".streamlit" / "credentials.toml").read_text()
