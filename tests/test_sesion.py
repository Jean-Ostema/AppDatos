"""Guardar y recuperar la sesión al recargar la página (F5)."""
import pandas as pd

from modulos import sesion


def test_guardar_cargar_borrar(tmp_path, monkeypatch):
    monkeypatch.setenv("DATALAB_SESIONES", str(tmp_path))
    sid = sesion.nuevo_id()
    assert sesion.valido(sid) and not sesion.valido("../etc/passwd") and not sesion.valido(None)
    sesion.guardar(sid, b"proyecto", {"pagina": "x"})
    assert sesion.cargar(sid) == (b"proyecto", {"pagina": "x"})
    sesion.guardar(sid, None, {"pagina": "y"})          # sólo cambia la pantalla
    assert sesion.cargar(sid) == (b"proyecto", {"pagina": "y"})
    sesion.borrar(sid)
    assert sesion.cargar(sid) == (None, {})
    assert sesion.cargar("../../algo") == (None, {})


def test_firma_nota_cambios_de_contenido():
    a = {"t": {"original": pd.DataFrame({"x": [1, 2]}), "pasos": []}}
    b = {"t": {"original": pd.DataFrame({"x": [1, 3]}), "pasos": []}}
    assert sesion.firma(a, {}) == sesion.firma(a, {})
    assert sesion.firma(a, {}) != sesion.firma(b, {})
    assert sesion.firma(a, {}) != sesion.firma(a, {"metricas": [1]})
