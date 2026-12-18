"""Biblioteca de datasets guardados: quedan hasta que la persona los elimine y cada dueño ve solo los suyos."""
from modulos import biblioteca, cuentas, sesion


def test_guardar_listar_abrir_eliminar(tmp_path, monkeypatch):
    monkeypatch.setenv("DATALAB_DATOS", str(tmp_path))
    a, b = sesion.nuevo_id(), sesion.nuevo_id()
    i = biblioteca.guardar(a, "ventas", b"uno", dict(filas=10, columnas=3))
    assert biblioteca.guardar(a, "ventas", b"dos", dict(filas=12, columnas=3)) == i     # actualizar no duplica
    biblioteca.guardar(a, "clientes", b"tres")
    lista = biblioteca.listar(a)
    assert {x["nombre"] for x in lista} == {"ventas", "clientes"}
    assert next(x for x in lista if x["nombre"] == "ventas")["filas"] == 12
    assert biblioteca.abrir(a, i) == b"dos"
    assert biblioteca.listar(b) == [] and biblioteca.abrir(b, i) is None             # otro dueño no lo ve
    assert biblioteca.listar("../x") == [] and biblioteca.abrir(a, "../../x") is None
    assert biblioteca.eliminar(a, i)
    assert [x["nombre"] for x in biblioteca.listar(a)] == ["clientes"]
    # al crear la cuenta, los datasets del navegador pasan a la cuenta
    u = cuentas.id_sesion("jean")
    assert biblioteca.mover(a, u) == 1
    assert biblioteca.listar(a) == [] and [x["nombre"] for x in biblioteca.listar(u)] == ["clientes"]
    biblioteca.eliminar_todo(u)
    assert biblioteca.listar(u) == []


def test_sesiones_no_van_a_carpeta_temporal(tmp_path, monkeypatch):
    monkeypatch.delenv("DATALAB_SESIONES", raising=False)
    monkeypatch.setenv("DATALAB_DATOS", str(tmp_path))
    assert sesion.carpeta() == tmp_path / "sesiones"


def test_app_guarda_y_reabre_dataset_tras_actualizar(tmp_path, monkeypatch):
    """Carga un ejemplo, simula una actualización de la app (sin la copia de la sesión) y el dataset vuelve a aparecer."""
    from pathlib import Path

    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("DATALAB_DATOS", str(tmp_path))
    monkeypatch.delenv("DATALAB_SESIONES", raising=False)
    app = str(Path(__file__).resolve().parent.parent / "app.py")
    sid = sesion.nuevo_id()
    at = AppTest.from_file(app, default_timeout=240)
    at.session_state["_sid"], at.session_state["_sid_cookie"] = sid, True
    at.run()
    at.button(key="ej_Wine dataset.csv").click()
    at.run()
    assert not at.exception
    assert [x["nombre"] for x in biblioteca.listar(sid)] == ["wine_dataset"]
    sesion.borrar(sid)                                      # como si la app se hubiera reinstalado
    at2 = AppTest.from_file(app, default_timeout=240)
    at2.session_state["_sid"], at2.session_state["_sid_cookie"] = sid, True
    at2.run()
    assert not at2.exception
    assert list(at2.session_state["tablas"]) == ["wine_dataset"]
    assert any("Tus datasets guardados" in m.value for m in at2.markdown)
    # Eliminar: deja de estar guardado y se cierra
    i = biblioteca.id_de("wine_dataset")
    at2.button(key=f"bib_borrar_{i}").click()
    at2.run()
    assert not at2.exception
    assert biblioteca.listar(sid) == [] and "wine_dataset" not in at2.session_state["tablas"]
