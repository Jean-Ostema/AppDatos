"""Funciones para empresas: cuentas de usuario, bases de datos que se actualizan solas, unir varias tablas y
envío automático del informe por correo."""
import datetime as dt
import sqlite3
import threading
from email import message_from_bytes
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from modulos import carga, consultas, correo, cuentas, sesion, transformacion as tx

RAIZ = Path(__file__).resolve().parent.parent
APP = str(RAIZ / "app.py")


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setenv("DATALAB_DATOS", str(tmp_path / "datalab"))
    monkeypatch.setenv("DATALAB_SESIONES", str(tmp_path / "sesiones"))
    return tmp_path


# ─────────────────────────── cuentas ───────────────────────────
def test_cuentas_alta_ingreso_y_bloqueo(carpeta):
    assert not cuentas.hay_cuentas()
    with pytest.raises(ValueError):
        cuentas.crear("ana", "corta")
    a = cuentas.crear("Ana", "clave1234", "Ana Pérez", rol="usuario")
    assert a["usuario"] == "ana" and a["rol"] == "admin"           # la primera cuenta siempre es administrador
    cuentas.crear("luis", "otra5678", "Luis")
    assert not cuentas.es_admin("luis")
    texto = (carpeta / "datalab" / "usuarios.json").read_text(encoding="utf-8")
    assert "clave1234" not in texto                                  # la contraseña nunca se guarda
    assert cuentas.verificar("ANA ", "clave1234")[0]
    assert not cuentas.verificar("ana", "mala")[0]
    assert not cuentas.verificar("nadie", "clave1234")[0]
    for _ in range(cuentas.MAX_INTENTOS):
        cuentas.verificar("luis", "mala")
    ok, msg = cuentas.verificar("luis", "otra5678")
    assert not ok and "bloqueada" in msg
    # llaves de ingreso
    llave = cuentas.abrir_ingreso("ana")
    assert cuentas.usuario_de_llave(llave) == "ana" and llave not in (carpeta / "datalab" / "usuarios.json").read_text()
    cuentas.cerrar_ingreso(llave)
    assert cuentas.usuario_de_llave(llave) is None
    # siempre queda un administrador
    with pytest.raises(ValueError):
        cuentas.eliminar("ana")
    with pytest.raises(ValueError):
        cuentas.actualizar("ana", rol="usuario")
    # datos separados por cuenta
    sa, sl = cuentas.id_sesion("ana"), cuentas.id_sesion("luis")
    assert sa != sl and sesion.valido(sa)
    sesion.guardar(sa, b"datos de ana", {})
    assert sesion.cargar(sa)[0] == b"datos de ana" and sesion.cargar(sl)[0] is None
    assert (carpeta / "datalab" / "datos_usuarios").exists()


def test_app_pide_contrasena_y_separa_los_datos(carpeta):
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    assert not at.exception and not at.session_state["usuario"]          # sin cuentas, entra directo
    at.button(key="ej_tienda.db").click().run()
    at.session_state["pagina"] = "👥  Usuarios y accesos"
    at.run()
    f = at.get("form")
    at.text_input[0].input("jean")
    at.text_input[1].input("Jean")
    at.text_input[2].input("clave1234")
    at.text_input[3].input("clave1234")
    next(b for b in at.button if "Crear administrador" in b.label).click().run()
    assert not at.exception, [e.message for e in at.exception]
    assert at.session_state["usuario"] == "jean" and cuentas.es_admin("jean")
    assert "clientes" in at.session_state["tablas"]                     # lo abierto queda en la cuenta
    cuentas.crear("maria", "clave5678", "María")
    # Otro navegador: pide contraseña
    at2 = AppTest.from_file(APP, default_timeout=180)
    at2.run()
    assert not at2.exception and at2.session_state["tablas"] == {}
    assert any("Ingresa a tu cuenta" in m.value for m in at2.markdown)
    at2.text_input(key="ing_usuario").input("maria")
    at2.text_input(key="ing_clave").input("mala1234")
    at2.button[0].click().run()
    assert not at2.session_state["usuario"] and at2.error
    at2.text_input(key="ing_clave").input("clave5678")
    at2.button[0].click().run()
    assert not at2.exception
    assert at2.session_state["usuario"] == "maria" and at2.session_state["tablas"] == {}   # María no ve los datos de Jean
    # Jean vuelve a entrar en otro navegador: recupera sus datos
    at3 = AppTest.from_file(APP, default_timeout=180)
    at3.run()
    at3.text_input(key="ing_usuario").input("jean")
    at3.text_input(key="ing_clave").input("clave1234")
    at3.button[0].click().run()
    assert not at3.exception
    assert "pedidos" in at3.session_state["tablas"]
    at3.button(key="btn_salir").click().run()
    assert not at3.exception and not at3.session_state["usuario"] and at3.session_state["tablas"] == {}


# ─────────────────────────── unir varias tablas ───────────────────────────
def test_unir_varias_tablas_y_sugerir_claves():
    ventas = pd.DataFrame({"pedido": [1, 2, 3, 4], "cod_cliente": ["C1", "C2", "C1", "C9"], "venta": [10, 20, 30, 40]})
    clientes = pd.DataFrame({"id_cliente": ["C1", "C2", "C3"], "nombre": ["Ana", "Luis", "Eva"], "region": ["R1", "R2", "R1"]})
    regiones = pd.DataFrame({"region": ["R1", "R2"], "gerente": ["Sol", "Leo"], "nombre": ["Norte", "Sur"]})
    sug = tx.sugerir_claves(ventas, clientes)
    assert sug[0]["clave_base"] == "cod_cliente" and sug[0]["clave"] == "id_cliente"
    tablas = dict(ventas=ventas, clientes=clientes, regiones=regiones)
    sql = tx.sql_unir_varias("ventas", [
        dict(tabla="clientes", clave_base="cod_cliente", clave="id_cliente", tipo="Todas las filas de la primera tabla",
             columnas=["nombre", "region"]),
        dict(tabla="regiones", clave_base="region", clave="region", tipo="Todas las filas de la primera tabla",
             columnas=["gerente", "nombre"]),
    ], list(ventas.columns))
    r = consultas.ejecutar(sql, tablas)
    assert len(r) == 4 and list(r.columns) == ["pedido", "cod_cliente", "venta", "nombre", "region", "gerente", "nombre (regiones)"]
    assert r.set_index("pedido").loc[1, "gerente"] == "Sol" and pd.isna(r.set_index("pedido").loc[4, "nombre"])
    solo = consultas.ejecutar(tx.sql_unir_varias("ventas", [dict(tabla="clientes", clave_base="cod_cliente", clave="id_cliente",
                                                                 tipo="Solo las filas que coinciden", columnas=["nombre"])]), tablas)
    assert len(solo) == 3
    ambas = consultas.ejecutar(tx.sql_unir_varias("ventas", [dict(tabla="clientes", clave_base="cod_cliente", clave="id_cliente",
                                                                  tipo="Todas las filas de ambas tablas", columnas=["nombre"])]), tablas)
    assert len(ambas) == 5                                              # Eva no compró, igual aparece
    # 1 = 1.0 = " 1 " al comparar claves
    a = pd.DataFrame({"k": ["1", "2"]})
    b = pd.DataFrame({"k2": [1.0, 2.0], "x": ["uno", "dos"]})
    r2 = consultas.ejecutar(tx.sql_unir_varias("a", [dict(tabla="b", clave_base="k", clave="k2", tipo="Solo las filas que coinciden",
                                                          columnas=["x"])]), dict(a=a, b=b))
    assert sorted(r2["x"]) == ["dos", "uno"]


def test_app_une_tablas():
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    at.button(key="ej_tienda.db").click().run()
    at.button(key="ej_Ventas tienda (con errores).csv").click().run()
    at.session_state["activa"] = "pedidos"
    at.session_state["menu_completo"] = True
    at.run()
    at.session_state["pagina"] = "🔧  Preparar columnas"
    at.run()
    at.radio(key="tx_nueva").set_value("🔗 Unir tablas (relaciones)").run()
    assert not at.exception, [e.message for e in at.exception]
    at.selectbox(key="txn_der_pedidos_0").set_value("clientes").run()
    assert at.selectbox(key="txn_ka_pedidos_0").value == "cliente"     # la columna en común se sugiere sola
    at.number_input(key="txn_nu_pedidos").set_value(2).run()           # una segunda tabla, unida a la anterior
    assert not at.exception, [e.message for e in at.exception]
    assert "ciudad" in at.selectbox(key="txn_ka_pedidos_1").options    # puede usar columnas de la tabla ya unida
    at.number_input(key="txn_nu_pedidos").set_value(1).run()
    at.button(key="txn_crear_pedidos").click().run()
    assert not at.exception
    nueva = next(n for n in at.session_state["tablas"] if n.startswith("pedidos_con_clientes"))
    assert {"ciudad", "territorio"} <= set(at.session_state["tablas"][nueva]["limpia"].columns)


# ─────────────────────────── base de datos que se actualiza sola ───────────────────────────
def test_base_de_datos_se_actualiza_sola(tmp_path):
    db = tmp_path / "empresa.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE ventas (fecha TEXT, sucursal TEXT, venta REAL)")
    con.executemany("INSERT INTO ventas VALUES (?,?,?)", [("2025-01-01", "Norte", 100), ("2025-01-02", "Sur", 200)])
    con.commit()
    url = f"sqlite:///{db}"
    df, h = carga.leer_base_conexion(url, tabla="ventas")
    assert len(df) == 2 and carga.motor_legible(url) == "SQLite"
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    exp = next(e for e in at.expander if "base de datos" in e.label)
    exp.text_input[0].input(url).run()
    next(b for b in at.button if b.label == "Ver tablas").click().run()
    at.multiselect[0].set_value(["ventas"]).run()
    next(b for b in at.button if b.label == "Cargar").click().run()
    assert not at.exception, [e.message for e in at.exception]
    c = at.session_state["conexiones"]["ventas"]
    assert c["tipo"] == "base" and c["cada_min"] == 1440 and c["servicio"] == "Base SQLite"
    con.execute("INSERT INTO ventas VALUES ('2025-01-03','Norte',300)")
    con.commit()
    con.close()
    c["ultima_revision"] = dt.datetime.now() - dt.timedelta(days=1, minutes=1)   # pasó un día
    at.run()
    assert not at.exception
    assert len(at.session_state["tablas"]["ventas"]["limpia"]) == 3
    assert at.session_state["conexiones"]["ventas"]["historial"][-1][2] == "+1 filas"


def test_conexiones_se_guardan_con_la_sesion():
    ahora = dt.datetime(2026, 1, 1, 9, 0)
    c = {"ventas": dict(tipo="base", url="sqlite:///x.db", tabla_origen="ventas", cada_min=1440, huella="h",
                        ultima_revision=ahora, ultima_actualizacion=ahora, historial=[(ahora, 2, "conectado")], error=None)}
    import json
    from modulos import nube
    vuelta = nube.conexiones_desde_json(json.loads(json.dumps(nube.conexiones_a_json(c))))
    assert vuelta == c


# ─────────────────────────── correo programado ───────────────────────────
def test_calendario_de_envios():
    e = correo.nuevo_envio("ventas", ["a@b.cl"], "Cada semana", "08:30", dia_semana=0)      # lunes 08:30
    jueves = dt.datetime(2026, 12, 17, 10, 0)
    assert correo.proximo(e, jueves) == dt.datetime(2026, 12, 21, 8, 30)
    e["creado"] = jueves.isoformat()
    assert not correo.toca(e, dt.datetime(2026, 12, 21, 8, 29)) and correo.toca(e, dt.datetime(2026, 12, 21, 8, 30))
    correo.anotar(e, True, "ok", dt.datetime(2026, 12, 21, 8, 30))
    assert not correo.toca(e, dt.datetime(2026, 12, 27, 9, 0)) and correo.toca(e, dt.datetime(2026, 12, 28, 8, 31))
    m = correo.nuevo_envio("ventas", ["a@b.cl"], "Cada mes", "07:00", dia_mes=31)
    assert correo.proximo(m, dt.datetime(2027, 2, 1)) == dt.datetime(2027, 2, 28, 7, 0)       # febrero es más corto
    ultimo = correo.nuevo_envio("ventas", ["a@b.cl"], "Cada mes", "07:00", dia_mes=0)
    assert correo.proximo(ultimo, dt.datetime(2027, 4, 30, 8)) == dt.datetime(2027, 5, 31, 7, 0)
    d = correo.nuevo_envio("ventas", ["a@b.cl"], "Cada día", "18:00")
    assert correo.proximo(d, dt.datetime(2026, 12, 18, 18, 0)) == dt.datetime(2026, 12, 19, 18, 0)
    # un error no se reintenta en cada revisión, sino en una hora
    correo.anotar(d, False, "sin internet", dt.datetime(2026, 12, 20, 18, 0))
    assert not correo.toca(d, dt.datetime(2026, 12, 20, 18, 30)) and correo.toca(d, dt.datetime(2026, 12, 20, 19, 1))
    assert correo.destinatarios("a@b.cl; c@d.com, e@f.org") == ["a@b.cl", "c@d.com", "e@f.org"]
    with pytest.raises(ValueError):
        correo.destinatarios("a@b.cl, no-es-correo")
    with pytest.raises(ValueError):
        correo.nuevo_envio("ventas", ["a@b.cl"], "Cada día", "25:00")


class _SMTPFalso:
    """Servidor de correo de mentira: guarda lo que se «envía»."""
    enviados = []

    def __init__(self, servidor, puerto, timeout=None):
        self.servidor = servidor

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, context=None):
        pass

    def login(self, u, k):
        if k != "app-pass-123":
            import smtplib
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")

    def send_message(self, msg):
        _SMTPFalso.enviados.append(msg)


def test_app_envia_el_informe_programado(carpeta, monkeypatch):
    monkeypatch.setattr(correo.smtplib, "SMTP", _SMTPFalso)
    _SMTPFalso.enviados = []
    at = AppTest.from_file(APP, default_timeout=240)
    at.run()
    at.button(key="ej_Ventas tienda (con errores).csv").click().run()
    nombre = at.session_state["activa"]
    conf = correo.cargar(None)
    conf["smtp"] = dict(servidor="smtp.gmail.com", puerto=587, usuario="informes@empresa.cl", clave="app-pass-123", nombre="Empresa")
    envio = correo.nuevo_envio(nombre, ["gerente@empresa.cl"], "Cada semana", "08:00", formatos=["PDF", "Excel (datos limpios)"])
    envio["creado"] = (dt.datetime.now() - dt.timedelta(days=8)).isoformat()          # ya le tocaba
    conf["envios"].append(envio)
    correo.guardar(None, conf)
    at.session_state["pagina"] = "📬  Envío automático"
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    assert len(_SMTPFalso.enviados) == 1
    msg = message_from_bytes(_SMTPFalso.enviados[0].as_bytes())
    assert msg["To"] == "gerente@empresa.cl"
    adj = [p.get_filename() for p in msg.walk() if p.get_filename()]
    assert any(a.endswith(".pdf") for a in adj) and any(a.endswith(".xlsx") for a in adj)
    e = correo.cargar(None)["envios"][0]
    assert e["ultimo_envio"] and not e["ultimo_error"]
    at.run()
    assert len(_SMTPFalso.enviados) == 1                       # no se repite
    # clave mala: queda el error explicado y no rompe la app
    conf = correo.cargar(None)
    conf["smtp"]["clave"] = "mala"
    correo.guardar(None, conf)
    at.button(key=f"env_ya_{e['id']}").click().run()
    assert not at.exception
    assert "contraseña de aplicación" in correo.cargar(None)["envios"][0]["ultimo_error"]
