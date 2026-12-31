"""Panel de administración: usuarios con contraseña, bloqueo, publicar en GitHub (simulado) y licencias."""
import base64
import hashlib
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import panel as P  # noqa: E402
from unir_cambios import unir  # noqa: E402

PANEL = str(RAIZ / "herramientas" / "panel_admin.py")
LLAVE = bytes(range(32))


@pytest.fixture
def priv(tmp_path, monkeypatch):
    monkeypatch.setenv("DATALAB_PANEL_PRIVADO", str(tmp_path / "priv"))
    monkeypatch.delenv("DATALAB_GITHUB_TOKEN", raising=False)
    return tmp_path / "priv"


@pytest.fixture
def docs(tmp_path, monkeypatch):
    """Copia de docs/ para que las pruebas no cambien los archivos reales."""
    raiz = tmp_path / "raiz"
    shutil.copytree(RAIZ / "docs", raiz / "docs", ignore=shutil.ignore_patterns("img"))
    monkeypatch.setattr(P, "RAIZ", raiz)
    return raiz


def paginas_del_menu(at) -> list[str]:
    """Las páginas que el menú lateral muestra a este usuario (cada una es un botón «nav_<página>»)."""
    return [b.label for b in at.sidebar.button if b.key and b.key.startswith("nav_")]


def abrir(at, pagina: str) -> None:
    next(b for b in at.sidebar.button if b.key == f"nav_{pagina}").click().run()


def test_usuario_y_contrasena(priv):
    assert not P.hay_usuarios()
    with pytest.raises(ValueError):
        P.crear_usuario("jean", "corta", "Jean")
    with pytest.raises(ValueError):
        P.crear_usuario("jean", "solamenteletras", "Jean")
    P.crear_usuario("Jean", "Clave2026!", "Jean")
    guardado = (priv / "panel_usuarios.json").read_text(encoding="utf-8")
    assert "Clave2026" not in guardado                      # la contraseña no se guarda
    assert P.ingresar("JEAN ", "Clave2026!")["rol"] == "admin"
    with pytest.raises(ValueError, match="incorrectos"):
        P.ingresar("jean", "otra12345")
    with pytest.raises(ValueError, match="incorrectos"):
        P.ingresar("nadie", "Clave2026!")
    with pytest.raises(ValueError, match="Ya existe"):
        P.crear_usuario("jean", "Clave2026!")


def test_bloqueo_tras_5_intentos(priv):
    P.crear_usuario("jean", "Clave2026!")
    for _ in range(5):
        with pytest.raises(ValueError):
            P.ingresar("jean", "mala12345", ahora=1000)
    with pytest.raises(ValueError, match="Espera"):
        P.ingresar("jean", "Clave2026!", ahora=1000 + 60)    # bloqueado aunque la contraseña sea buena
    assert P.ingresar("jean", "Clave2026!", ahora=1000 + 11 * 60)


def test_roles_y_ultimo_admin(priv):
    P.crear_usuario("jean", "Clave2026!")
    P.crear_usuario("ana", "Editora2026", rol="editor")
    with pytest.raises(ValueError, match="al menos un administrador"):
        P.cambiar_rol("jean", "editor")
    with pytest.raises(ValueError, match="propio"):
        P.borrar_usuario("jean", "jean")
    P.restablecer_clave("ana", "NuevaAna99")
    assert P.ingresar("ana", "NuevaAna99")["rol"] == "editor"
    P.cambiar_clave("jean", "Clave2026!", "OtraClave77")
    assert P.ingresar("jean", "OtraClave77")
    P.borrar_usuario("ana", "jean")
    assert list(P.usuarios()) == ["jean"]


class GitHubFalso:
    def __init__(self, archivos):
        self.archivos = {k: (v, f"sha{i}") for i, (k, v) in enumerate(archivos.items())}
        self.historia = list(archivos.values())
        self.puts = []

    def subir(self, rel, texto):
        """Cambia lo publicado por fuera del Panel, por ejemplo al salir una versión nueva."""
        self.historia.append(texto)
        self.archivos[rel] = (texto, f"sha-{len(self.historia)}")

    def __call__(self, metodo, ruta, datos=None, tok=None):
        if "/git/blobs/" in ruta:
            huellas = [hashlib.sha1(b"blob %d\0" % len(t.encode()) + t.encode()).hexdigest() for t in self.historia]
            if ruta.split("/")[-1] not in huellas:
                raise FileNotFoundError(ruta)
            return {}
        if metodo == "GET" and "/contents/" in ruta:
            rel = ruta.split("/contents/")[1].split("?")[0]
            if rel not in self.archivos:
                raise FileNotFoundError(rel)
            texto, sha = self.archivos[rel]
            return {"content": base64.b64encode(texto.encode()).decode(), "sha": sha}
        if metodo == "PUT":
            rel = ruta.split("/contents/")[1]
            assert datos["branch"] == "main" and datos.get("sha") == self.archivos[rel][1]
            self.subir(rel, base64.b64decode(datos["content"]).decode())
            self.puts.append(rel)
            return {}
        raise AssertionError(ruta)


def test_publicar_solo_lo_cambiado(priv, docs, monkeypatch):
    gh = GitHubFalso({rel: (docs / rel).read_text(encoding="utf-8") for rel in P.archivos_web()})
    monkeypatch.setattr(P, "_api", gh)
    assert P.pendientes() == []
    prod = P.producto()
    prod["soporte"]["correo"] = "ventas@ejemplo.cl"
    prod["planes"][0]["precio_mes"] = 0                       # 0 = a convenir → se guarda como null
    P.guardar_producto(prod)
    assert json.loads((docs / "docs/producto.json").read_text(encoding="utf-8"))["planes"][0]["precio_mes"] is None
    assert [p["archivo"] for p in P.pendientes()] == ["docs/producto.json"]
    assert P.publicar("jean") == ["docs/producto.json"]
    assert gh.puts == ["docs/producto.json"] and "ventas@ejemplo.cl" in gh.archivos["docs/producto.json"][0]
    assert P.pendientes() == []
    assert "Publicó en la web" in P.bitacora()[0]["accion"]


@pytest.fixture
def gh(priv, docs, monkeypatch):
    g = GitHubFalso({rel: (docs / rel).read_text(encoding="utf-8") for rel in P.archivos_web()})
    monkeypatch.setattr(P, "_api", g)
    return g


def _sale_version(gh, docs, **cambios):
    """Sale una versión nueva: cambia producto.json en la web y no en este computador."""
    d = {**json.loads(gh.archivos["docs/producto.json"][0]), "version": "9.9.9", **cambios}
    gh.subir("docs/producto.json", json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def _editar_correo(correo="ventas@ejemplo.cl"):
    prod = P.producto()
    prod["soporte"]["correo"] = correo
    P.guardar_producto(prod)


def test_copia_atrasada_no_se_publica(gh, docs):
    _sale_version(gh, docs)
    assert [(p["archivo"], p["estado"]) for p in P.pendientes()] == [("docs/producto.json", P.ATRASADO)]
    assert P.publicar("jean") == [] and not gh.puts
    assert P.actualizar_copia("jean") == ["docs/producto.json"]
    assert P.producto()["version"] == "9.9.9" and P.pendientes() == []


def test_se_unen_mi_cambio_y_el_de_la_web(gh, docs):
    _editar_correo()
    _sale_version(gh, docs)
    assert [p["estado"] for p in P.pendientes()] == [P.UNIDO]
    assert P.actualizar_copia("jean") == [] and P.producto()["soporte"]["correo"] == "ventas@ejemplo.cl"
    assert P.publicar("jean") == ["docs/producto.json"]
    for d in (json.loads(gh.archivos["docs/producto.json"][0]), P.producto()):
        assert d["version"] == "9.9.9" and d["soporte"]["correo"] == "ventas@ejemplo.cl"
    assert P.pendientes() == []
    _sale_version(gh, docs, lema="Otro lema")                  # la edición ya publicada no cuenta como cambio pendiente
    assert [p["estado"] for p in P.pendientes()] == [P.ATRASADO]


@pytest.mark.parametrize("queda, correo", [("mio", "ventas@ejemplo.cl"), ("web", "web@ejemplo.cl")])
def test_choque_lo_decide_la_persona(gh, docs, queda, correo):
    _editar_correo()
    _sale_version(gh, docs, soporte={**P.producto()["soporte"], "correo": "web@ejemplo.cl"})
    p, = P.pendientes()
    assert p["estado"] == P.CHOQUE and p["choques"] == ["soporte › correo"]
    with pytest.raises(ValueError, match="Cambió también en la web"):
        P.publicar("jean")
    assert not gh.puts
    P.publicar("jean", prefiero={"docs/producto.json": queda})
    d = json.loads(gh.archivos["docs/producto.json"][0])
    assert d["soporte"]["correo"] == correo and d["version"] == "9.9.9" and P.pendientes() == []


def test_editado_fuera_del_panel_pregunta(gh, docs):
    """Un archivo cambiado a mano y que nunca estuvo publicado no se toma por copia vieja: no se borra ni se sube solo."""
    f = docs / "docs/novedades.md"
    f.write_text("## Escrito a mano\n", encoding="utf-8")
    assert [p["estado"] for p in P.pendientes()] == [P.CHOQUE]
    assert P.actualizar_copia("jean") == [] and f.read_text(encoding="utf-8") == "## Escrito a mano\n"


def test_unir_articulos_de_los_dos_lados():
    base = [{"id": "a", "t": 1}, {"id": "b", "t": 1}, {"id": "c", "t": 1}]
    mio = [{"id": "nuevo", "t": 1}, {"id": "a", "t": 2}, {"id": "b", "t": 1}, {"id": "c", "t": 1}]
    web = [{"id": "a", "t": 1}, {"id": "c", "t": 1}, {"id": "de-la-web", "t": 1}]
    r, choques = unir(base, mio, web)
    assert not choques and [(i["id"], i["t"]) for i in r] == [("nuevo", 1), ("a", 2), ("c", 1), ("de-la-web", 1)]


def test_pantalla_publicar(gh, docs, monkeypatch):
    monkeypatch.setattr(P, "token", lambda: "x")
    P.crear_usuario("jean", "Clave2026!", "Jean")
    _editar_correo()
    _sale_version(gh, docs, soporte={**P.producto()["soporte"], "correo": "web@ejemplo.cl"})
    gh.subir("docs/novedades.md", "## DataCleanboard 9.9.9\n")
    at = AppTest.from_file(PANEL, default_timeout=60).run()
    at.text_input[0].input("jean")
    at.text_input[1].input("Clave2026!")
    next(b for b in at.button if "Entrar" in b.label or "Ingresar" in b.label).click().run()
    abrir(at, "Publicar")
    assert not at.exception and any("Tu copia está atrasada" in w.value for w in at.warning)
    boton = lambda t: next(b for b in at.button if t in b.label)  # noqa: E731
    assert boton("Publicar ahora").disabled
    at.radio(key="choque_docs/producto.json").set_value("mio").run()
    assert not boton("Publicar ahora").disabled
    boton("Publicar ahora").click().run()
    assert not at.exception and gh.puts == ["docs/producto.json"]
    boton("Actualizar mi copia").click().run()
    assert not at.exception and any("Todo está publicado" in s.value for s in at.success)


def test_traer_publicado(priv, docs, monkeypatch):
    gh = GitHubFalso({"docs/novedades.md": "## DataCleanboard 9.9.9\nNuevo\n"})
    monkeypatch.setattr(P, "_api", gh)
    assert P.traer_publicado("jean") == ["docs/novedades.md"]
    assert "9.9.9" in (docs / "docs/novedades.md").read_text(encoding="utf-8")


def test_version_mal_escrita(priv):
    with pytest.raises(ValueError, match="2.1.0"):
        P.publicar_version("jean", "2.1", "")


def test_licencias(priv, docs, monkeypatch):
    monkeypatch.setattr(P.L, "LLAVE_PUBLICA", P.L.publica_de(LLAVE).hex())
    P.carpeta_privada()
    (priv / "llave_privada.txt").write_text(LLAVE.hex(), encoding="utf-8")
    assert P.hay_llave()
    r = P.emitir_licencia("jean", "Ferretería Ñuñoa", "pyme", 1, "a@b.cl")
    assert P.L.leer_clave(r["clave"])["empresa"] == "Ferretería Ñuñoa"
    filas = P.licencias_emitidas()
    assert filas[0]["empresa"] == "Ferretería Ñuñoa" and 28 <= filas[0]["dias"] <= 31 and filas[0]["estado"] in ("Vigente", "Vence pronto")
    with pytest.raises(ValueError):
        P.emitir_licencia("jean", "  ", "pyme", 12)


def test_pantallas(priv, docs):
    at = AppTest.from_file(PANEL, default_timeout=60).run()
    assert "primera vez" in at.info[0].value                 # primer uso: crear administrador
    at.text_input(key="pu_nombre").input("Jean")
    at.text_input(key="pu_usuario").input("jean")
    at.text_input(key="pu_c1").input("Clave2026!")
    at.text_input(key="pu_c2").input("Clave2026!")
    at.button[0].click().run()
    assert not at.exception
    assert any("Hola, Jean" in t.value for t in at.title)
    assert len(paginas_del_menu(at)) == 16
    assert any("Listo para vender" in x.value for x in at.subheader)
    for pagina in paginas_del_menu(at):
        abrir(at, pagina)
        assert not at.exception, pagina
    # Otra sesión: pide usuario y contraseña
    at2 = AppTest.from_file(PANEL, default_timeout=60).run()
    assert at2.title[0].value == "Panel de administración"
    at2.text_input(key="in_usuario").input("jean")
    at2.text_input(key="in_clave").input("equivocada1")
    at2.button[0].click().run()
    assert "incorrectos" in at2.error[0].value
    at2.text_input(key="in_clave").input("Clave2026!")
    at2.button[0].click().run()
    assert any("Hola, Jean" in t.value for t in at2.title)


def test_clientes_y_pagos(priv):
    import datetime as dt
    hoy = dt.date(2026, 12, 18)
    a = P.guardar_cliente("jean", {"empresa": "Ferretería Sur", "plan": "Pyme", "ciclo": "mensual", "precio": 30000,
                                   "inicio": "2026-09-01", "telefono": "+56 9 1111 2222"})
    b = P.guardar_cliente("jean", {"empresa": "Minera Norte", "plan": "Empresa", "ciclo": "anual", "precio": 1200000,
                                   "inicio": "2026-06-10"})
    P.guardar_cliente("jean", {"empresa": "Café Lindo", "ciclo": "mensual", "precio": 20000, "inicio": "2026-12-01", "estado": "En prueba"})
    with pytest.raises(ValueError, match="Ya existe"):
        P.guardar_cliente("jean", {"empresa": "ferretería sur"})
    # Ferretería pagó 2 meses (sep y oct): venció el 1 de noviembre, debe noviembre y diciembre
    P.registrar_pago("jean", a["id"], 60000, "2026-09-02", 2)
    e = P.estado_de_pago(P.cliente(a["id"]), hoy)
    assert e["pagado_hasta"] == "2026-11-01" and e["situacion"] == "Atrasado"
    assert e["periodos_debe"] == 2 and e["deuda"] == 60000
    # Minera pagó el año: al día
    P.registrar_pago("jean", b["id"], 1200000, "2026-06-10", 1)
    assert P.estado_de_pago(P.cliente(b["id"]), hoy)["situacion"] == "Al día"
    k = P.indicadores(hoy)
    assert k["activos"] == 2 and k["atrasados"] == 1 and k["al_dia"] == 1 and k["en_prueba"] == 1
    assert k["ingreso_mensual"] == 30000 + 100000 and k["deuda"] == 60000 and k["cobrado_anio"] == 1260000
    ing = P.ingresos_por_mes(12, hoy)
    assert len(ing) == 12 and ing[-1]["mes"] == "2026-12" and sum(x["monto"] for x in ing) == 1260000
    assert "venció el 01-11-2026" in P.mensaje_cobro({**P.cliente(a["id"]), **e})
    assert b"Ferreter" in P.exportar_clientes_csv()
    pid = P.pagos()[0]["id"]
    P.borrar_pago("jean", pid)
    assert len(P.pagos()) == 1
    P.borrar_cliente("jean", b["id"])
    assert len(P.clientes()) == 2 and P.pagos() == []


def test_pantallas_con_clientes(priv, docs):
    P.crear_usuario("jean", "Clave2026!", "Jean")
    c = P.guardar_cliente("jean", {"empresa": "Ferretería Sur", "plan": "Pyme", "precio": 30000, "inicio": "2026-01-01",
                                   "telefono": "+56911112222", "correo": "a@b.cl"})
    P.registrar_pago("jean", c["id"], 30000, "2026-01-05", 1)
    P.crear_usuario("cobra", "Cobra2026x", "Cobranza", rol="cobranza")
    for usuario, clave in (("jean", "Clave2026!"), ("cobra", "Cobra2026x")):
        at = AppTest.from_file(PANEL, default_timeout=60).run()
        at.text_input(key="in_usuario").input(usuario)
        at.text_input(key="in_clave").input(clave)
        at.button[0].click().run()
        opciones = paginas_del_menu(at)
        assert len(opciones) == (16 if usuario == "jean" else 5)
        if usuario == "cobra":
            assert not any(o in ("Datos, precios y contacto", "Publicar", "Licencias") for o in opciones)
        for pagina in opciones:
            abrir(at, pagina)
            assert not at.exception, pagina


def test_web_tiene_contacto_y_redes():
    html = (RAIZ / "docs" / "index.html").read_text(encoding="utf-8")
    for k in ("form-contacto", "redes-pie", "lista-detalle", "lista-preguntas", "tiktok", "instagram", "youtube", "facebook"):
        assert k in html
    prod = json.loads((RAIZ / "docs" / "producto.json").read_text(encoding="utf-8"))
    assert set(prod["redes"]) >= {"facebook", "instagram", "youtube", "tiktok"}
    assert len(prod["detalle"]) >= 5 and len(prod["preguntas_frecuentes"]) >= 4


def test_aviso_dentro_de_la_app(monkeypatch):
    from modulos import licencia as LIC
    monkeypatch.setattr(LIC, "producto", LIC.producto)      # se restaura al terminar la prueba

    def app():
        from modulos import comercial, licencia
        licencia.producto = lambda: {"avisos": {"app": "Mantención el sábado", "app_tipo": "warning"}}
        comercial.aviso_del_dueno()
    at = AppTest.from_function(app).run()
    assert not at.exception
    assert at.warning[0].value == "Mantención el sábado"
    assert "comercial.aviso_del_dueno()" in (RAIZ / "app.py").read_text(encoding="utf-8")


def test_lista_para_vender(priv, monkeypatch):
    monkeypatch.setattr(P, "hay_llave", lambda: True)
    monkeypatch.setattr(P, "token", lambda: "x")
    prod = {"planes": [{"nombre": "Pyme", "precio_mes": None}], "soporte": {}, "redes": {}, "contacto": {}}
    faltan = {x["tarea"] for x in P.lista_para_vender(prod) if not x["ok"]}
    assert "Poner precio a cada plan" in faltan and "Pegar el enlace de pago de cada plan" in faltan
    prod = {"planes": [{"nombre": "Pyme", "precio_mes": 19990, "pago_mes": "https://mpago.la/abc"}],
            "soporte": {"whatsapp": "+56911112222"}, "redes": {"instagram": "https://instagram.com/datalab"},
            "contacto": {"formulario": "https://formspree.io/f/xyz"}, "cobro_activo": True,
            "registro": {"destino": "https://script.google.com/macros/s/abc/exec"}}
    assert all(x["ok"] for x in P.lista_para_vender(prod))
    assert not P.enlace_valido("http://inseguro.cl") and not P.enlace_valido("javascript:alert(1)")


def test_perfil_y_foto(priv):
    import io
    from PIL import Image
    P.crear_usuario("jean", "Clave2026!", "Jean", cargo="Dueño", correo="jean@datalab.cl")
    pf = P.perfil("jean")
    assert pf["cargo"] == "Dueño" and pf["correo"] == "jean@datalab.cl" and not pf["foto"]
    assert "hash" not in pf and "sal" not in pf
    with pytest.raises(ValueError):
        P.actualizar_perfil("jean", correo="sin-arroba")
    with pytest.raises(ValueError):
        P.actualizar_perfil("jean", nombre="  ")
    P.actualizar_perfil("jean", nombre="Jean Ostema", telefono="+56 9 1111 2222")
    assert P.perfil("jean")["nombre"] == "Jean Ostema"
    buf = io.BytesIO()
    Image.new("RGB", (800, 500), "red").save(buf, "PNG")
    ruta = P.guardar_foto("jean", buf.getvalue())
    assert Image.open(ruta).size == (P.FOTO_LADO, P.FOTO_LADO)        # recortada cuadrada y achicada
    assert P.perfil("jean")["foto"] and P.foto_base64("jean")
    assert str(ruta).startswith(str(P.carpeta_privada()))             # queda en la carpeta privada
    with pytest.raises(ValueError):
        P.guardar_foto("jean", b"esto no es una imagen")
    P.crear_usuario("ana", "Clave2026!", "Ana")
    P.guardar_foto("ana", buf.getvalue())
    P.borrar_usuario("ana", "jean")
    assert P.foto("ana") is None                                       # al borrar a la persona se borra su foto
    P.quitar_foto("jean")
    assert not P.perfil("jean")["foto"]


def test_articulos_crear_editar_borrar(priv, docs):
    inicial = len(P.blog()["articulos"])
    with pytest.raises(ValueError, match="español"):
        P.guardar_articulo("jean", {"tipo": "articulo", "es": {"titulo": "", "cuerpo": "x"}})
    with pytest.raises(ValueError, match="https"):
        P.guardar_articulo("jean", {"tipo": "articulo", "imagen": "javascript:alert(1)", "es": {"titulo": "A", "cuerpo": "x"}})
    a = P.guardar_articulo("jean", {"tipo": "noticia", "fecha": "2030-01-02", "categoria": "novedades", "destacado": True,
                                    "es": {"titulo": "¿Qué hay de nuevo en DataCleanboard?", "resumen": "R", "cuerpo": "## Hola\nTexto"}})
    assert a["id"] == "que-hay-de-nuevo-en-datacleanboard" and a["en"]["titulo"] == ""
    d = P.blog()
    assert len(d["articulos"]) == inicial + 1 and d["articulos"][0]["id"] == a["id"]        # el más reciente primero
    assert sum(1 for x in d["articulos"] if x.get("destacado")) == 1                         # un solo destacado
    # Mismo título: otra dirección; al editar, la dirección no cambia
    b = P.guardar_articulo("jean", {"tipo": "articulo", "es": {"titulo": "¿Qué hay de nuevo en DataCleanboard?", "cuerpo": "x"}})
    assert b["id"] == "que-hay-de-nuevo-en-datacleanboard-2"
    e = P.guardar_articulo("jean", {"tipo": "articulo", "publicado": False, "es": {"titulo": "Otro título", "cuerpo": "y"}}, a["id"])
    assert e["id"] == a["id"] and e["publicado"] is False and len(P.blog()["articulos"]) == inicial + 2
    P.borrar_articulo("jean", a["id"])
    assert all(x["id"] != a["id"] for x in P.blog()["articulos"])
    with pytest.raises(ValueError):
        P.borrar_articulo("jean", a["id"])
    P.guardar_categorias("jean", {"Big Data": {"es": "Big data", "en": "Big data"}, "vacio": {"es": ""}})
    assert list(P.blog()["categorias"]) == ["big-data"]
    assert "docs/articulos.json" in P.ARCHIVOS_WEB


def test_pantalla_articulos(priv, docs):
    P.crear_usuario("ana", "Editora2026", "Ana", rol="editor")
    at = AppTest.from_file(PANEL, default_timeout=60)
    at.session_state["usuario"] = {"usuario": "ana", "nombre": "Ana", "rol": "editor"}
    at.run()
    assert "Artículos y noticias" in paginas_del_menu(at)
    abrir(at, "Artículos y noticias")
    assert not at.exception
    k = "ar_nuevo_"
    at.text_input(key=k + "est").input("Nueva guía de datos")
    at.text_area(key=k + "esc").input("## Paso 1\nLimpia tus datos.")
    next(b for b in at.button if b.label == "💾 Guardar").click().run()
    assert not at.exception
    arts = P.blog()["articulos"]
    assert any(a["id"] == "nueva-guia-de-datos" and a["es"]["cuerpo"].startswith("## Paso 1") for a in arts)
    assert at.session_state["ar_elegido"] == "nueva-guia-de-datos"


def test_web_tiene_blog():
    html = (RAIZ / "docs" / "index.html").read_text(encoding="utf-8")
    assert "blog.html" in html and "lista-blog" in html and "articulos.json" in html and "menu-boton" in html
    blog = (RAIZ / "docs" / "blog.html").read_text(encoding="utf-8")
    assert "articulos.json" in blog and 'data-idioma="pt"' in blog
    d = json.loads((RAIZ / "docs" / "articulos.json").read_text(encoding="utf-8"))
    ids = [a["id"] for a in d["articulos"]]
    assert len(ids) == len(set(ids)) >= 6
    assert {a["tipo"] for a in d["articulos"]} == {"articulo", "noticia"}
    for a in d["articulos"]:
        assert a["categoria"] in d["categorias"]
        for i in ("es", "en", "pt"):
            assert a[i]["titulo"] and a[i]["resumen"] and a[i]["cuerpo"], (a["id"], i)


def test_web_modo_noche():
    for f in ("index.html", "blog.html", "privacidad.html", "terminos.html"):
        html = (RAIZ / "docs" / f).read_text(encoding="utf-8")
        assert 'href="tema.css' in html and 'src="tema.js"' in html and "boton-tema" in html, f
    js = (RAIZ / "docs" / "tema.js").read_text(encoding="utf-8")
    assert "prefers-color-scheme" in js and "datalab_tema" in js


def test_articulos_llevan_a_datalab_y_se_comparten(priv, docs):
    d = json.loads((RAIZ / "docs" / "articulos.json").read_text(encoding="utf-8"))
    for a in d["articulos"]:
        for i in ("es", "en", "pt"):
            assert "](./#" in a[i]["cuerpo"], (a["id"], i)           # enlace a DataCleanboard dentro del texto
        assert (RAIZ / "docs" / "a" / f"{a['id']}.html").exists(), a["id"]
    blog = (RAIZ / "docs" / "blog.html").read_text(encoding="utf-8")
    assert 'id="a-cta"' in blog and 'id="barra-cta"' in blog and '"a/" + encodeURIComponent(a.id)' in blog
    # Al crear un artículo se crea su página para compartir (con la vista previa) y al borrarlo se quita
    a = P.guardar_articulo("jean", {"tipo": "articulo", "es": {"titulo": "Guía <rápida> & simple", "resumen": "Hola \"mundo\"",
                                                             "cuerpo": "x"}})
    f = docs / "docs" / "a" / f"{a['id']}.html"
    html = f.read_text(encoding="utf-8")
    assert '<meta property="og:title" content="Guía &lt;rápida&gt; &amp; simple">' in html
    assert f"../blog.html?a={a['id']}" in html and "og:image" in html
    assert f"docs/a/{a['id']}.html" in P.archivos_web()
    P.guardar_articulo("jean", {"tipo": "articulo", "publicado": False, "es": a["es"]}, a["id"])
    assert not f.exists()                                            # borrador: no se comparte
    P.borrar_articulo("jean", a["id"])
    assert f"docs/a/{a['id']}.html" not in P.archivos_web()


def test_quienes_somos(priv, docs):
    d = json.loads((RAIZ / "docs" / "nosotros.json").read_text(encoding="utf-8"))
    for i in ("es", "en", "pt"):
        x = d[i]
        assert x["quienes_texto"] and x["mision"] and x["vision"] and x["cuando_otros"], i
        assert len(x["diferencias"]) >= 4 and len(x["servicios"]) >= 4 and len(x["valores"]) >= 3, i
        assert x["columnas"][1:4] == ["DataCleanboard", "Power BI", "Tableau"], i
        assert all(len(f) == 5 and all(f) for f in x["comparacion"]), i
    assert all(u.startswith("https://") for u in d["fuentes"])
    assert "docs/nosotros.json" in P.ARCHIVOS_WEB
    for f in ("index.html", "blog.html", "nosotros.html"):
        assert 'href="nosotros.html"' in (RAIZ / "docs" / f).read_text(encoding="utf-8"), f
    with pytest.raises(ValueError):
        P.guardar_nosotros("jean", "es", {"quienes_texto": " "})
    P.guardar_nosotros("jean", "en", {"quienes_texto": "We are", "valores": [{"icono": "✅", "titulo": "A", "texto": "b"},
                                                                               {"titulo": ""}],
                                      "columnas": ["", "DataCleanboard", "X"], "comparacion": [["Price", "Low"], ["", "nada"]]})
    en = P.nosotros()["en"]
    assert en["quienes_texto"] == "We are" and len(en["valores"]) == 1
    assert en["columnas"] == ["", "DataCleanboard", "X", "", ""] and en["comparacion"] == [["Price", "Low", "", "", ""]]
    assert P.nosotros()["es"]["quienes_texto"]                       # el español no se tocó


def test_pantalla_quienes_somos(priv, docs):
    P.crear_usuario("ana", "Editora2026", "Ana", rol="editor")
    at = AppTest.from_file(PANEL, default_timeout=60)
    at.session_state["usuario"] = {"usuario": "ana", "nombre": "Ana", "rol": "editor"}
    at.run()
    abrir(at, "Quiénes somos y diferencias")
    assert not at.exception
    at.text_area(key="nos_es_m").input("Nueva misión de prueba")
    next(b for b in at.button if b.label == "💾 Guardar").click().run()
    assert not at.exception
    assert P.nosotros()["es"]["mision"] == "Nueva misión de prueba"
    assert len(P.nosotros()["es"]["comparacion"]) >= 8               # la tabla se conserva al guardar


def test_portada_y_consultor(priv, docs):
    d = json.loads((RAIZ / "docs" / "portada.json").read_text(encoding="utf-8"))
    for i in ("es", "en", "pt"):
        x = d[i]
        assert x["titulo"] and x["bajada"] and x["boton"] and len(x["preguntas"]) >= 3 and len(x["demo_pasos"]) == 3, i
        c = x["consultor"]
        assert c["alerta"] and c["causa"] and c["pronostico"] and len(c["consejos"]) >= 2 and c["nota"], i
    assert d["es"]["titulo"].startswith("Sube tus datos")
    assert all("CSV" in d[i]["formatos"] and "Excel" in d[i]["formatos"] for i in ("es", "en", "pt"))
    html = (RAIZ / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'id="consultor"' in html and "portada.json" in html and 'data-p="titulo"' in html and 'id="demo"' in html
    assert "docs/portada.json" in P.ARCHIVOS_WEB
    with pytest.raises(ValueError):
        P.guardar_portada("jean", "es", {"titulo": " "})
    P.guardar_portada("jean", "pt", {"titulo": "Olá", "preguntas": [{"pregunta": "A?", "respuesta": "B"}, {"pregunta": ""}],
                                     "consultor": {"consejos": ["um", " ", "dois"]}})
    pt = P.portada()["pt"]
    assert pt["titulo"] == "Olá" and len(pt["preguntas"]) == 1 and pt["consultor"]["consejos"] == ["um", "dois"]
    assert P.portada()["es"]["titulo"].startswith("Sube tus datos")


def test_pantalla_portada(priv, docs):
    P.crear_usuario("ana", "Editora2026", "Ana", rol="editor")
    at = AppTest.from_file(PANEL, default_timeout=60)
    at.session_state["usuario"] = {"usuario": "ana", "nombre": "Ana", "rol": "editor"}
    at.run()
    abrir(at, "Portada y consultor")
    assert not at.exception
    at.text_input(key="po_es_ca").input("Tus ventas bajaron 10% en abril.")
    next(b for b in at.button if b.label == "💾 Guardar").click().run()
    assert not at.exception
    es = P.portada()["es"]
    assert es["consultor"]["alerta"] == "Tus ventas bajaron 10% en abril." and len(es["preguntas"]) >= 3


def test_perfil_completo_y_preferencias(priv):
    P.crear_usuario("jean", "Clave2026!", "Jean")
    pct, faltan = P.completitud(P.perfil("jean"))
    assert pct == 0 and "Foto" in faltan and "LinkedIn" in faltan
    P.actualizar_perfil("jean", cargo="Dueño", area="Gerencia", correo="jean@datalab.cl", telefono="+56 9 1",
                        ciudad="Santiago, Chile", linkedin="linkedin.com/in/jean", bio="Hola" * 200,
                        cumpleanos="1990-05-04", modo="noche", inicio="Licencias", idioma="es")
    pf = P.perfil("jean")
    assert pf["linkedin"] == "https://linkedin.com/in/jean"             # se completa el https://
    assert len(pf["bio"]) == P.LARGO["bio"] and pf["modo"] == "noche" and pf["inicio"] == "Licencias"
    assert P.completitud(pf) == (88, ["Foto"])
    for malo in ({"linkedin": "javascript:alert(1)"}, {"sitio": "http://inseguro.cl"}, {"cumpleanos": "31-31-2000"},
                 {"modo": "rosado"}, {"idioma": "xx"}):
        with pytest.raises(ValueError):
            P.actualizar_perfil("jean", **malo)


def test_pantalla_mi_perfil(priv, docs):
    P.crear_usuario("jean", "Clave2026!", "Jean", inicio="Licencias")
    at = AppTest.from_file(PANEL, default_timeout=60)
    at.session_state["usuario"] = {"usuario": "jean", "nombre": "Jean", "rol": "admin"}
    at.run()
    assert at.session_state["pagina"] == "Licencias"                   # abre la página que eligió al entrar
    next(b for b in at.sidebar.button if b.key == "side_editar").click().run()   # «Editar mi perfil» bajo el nombre
    assert not at.exception and at.title[0].value == "Mi perfil"
    at.text_input(key="mi_cargo").input("Dueño")
    at.text_input(key="mi_in").input("linkedin.com/in/jean")
    at.text_area(key="mi_bio").input("Creo DataCleanboard <script>")
    next(b for b in at.button if b.label == "💾 Guardar mis datos").click().run()
    assert not at.exception
    pf = P.perfil("jean")
    assert pf["cargo"] == "Dueño" and pf["linkedin"] == "https://linkedin.com/in/jean"
    hero = next(m.value for m in at.markdown if 'class="hero"' in m.value)
    assert "&lt;script&gt;" in hero and "<script>" not in hero          # lo que escribe la persona se muestra como texto
    at.radio(key="pref_modo").set_value("noche")
    next(b for b in at.button if b.label == "💾 Guardar preferencias").click().run()
    assert P.perfil("jean")["modo"] == "noche"
    at.button(key="rerun_tema_light").click().run()                    # el interruptor ☀️ Día guarda la elección
    assert P.perfil("jean")["modo"] == "dia"


class _Resp:
    def __init__(self, datos):
        self.datos = json.dumps(datos).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self.datos


def test_cuentas_de_la_web(priv):
    """Cuentas creadas en registro.html: se leen de la planilla de Google y pasan a «Clientes y pagos»."""
    url = "https://script.google.com/macros/s/abc/exec"
    assert P.enlace_registro_valido(url) and P.enlace_registro_valido("https://formspree.io/f/xyz")
    assert not P.enlace_registro_valido("https://otro.cl/x") and not P.enlace_registro_valido("http://script.google.com/x")
    with pytest.raises(ValueError, match="clave del panel"):
        P.traer_cuentas(url, "")
    with pytest.raises(ValueError, match="planilla de Google"):
        P.traer_cuentas("https://formspree.io/f/xyz", "frase")
    pedidos = []

    def abrir(u, timeout=0):
        pedidos.append(u)
        if "clave=mala" in u:
            return _Resp({"ok": False, "error": "clave_panel"})
        return _Resp({"ok": True, "cuentas": [
            {"id": "DL-1", "fecha": "2026-12-20T15:00:00.000Z", "plan": "pyme", "ciclo": "anual", "empresa": "Ferretería Sur",
             "rut": "76.123.456-7", "rubro": "Comercio o tienda", "tamano": "2 a 10", "pais": "Chile", "ciudad": "Temuco",
             "nombre": "Ana Pérez", "correo": "ana@sur.cl", "telefono": "+56 9 1111 2222", "cobro_automatico": "TRUE",
             "clave": "sal$hash"},
            {"id": "DL-2", "fecha": "2026-12-21T10:00:00.000Z", "plan": "prueba", "ciclo": "", "empresa": "Café Lindo",
             "nombre": "Luis", "correo": "luis@cafe.cl", "telefono": "+56922223333", "cobro_automatico": False}]})

    with pytest.raises(ValueError, match="no aceptó la clave"):
        P.traer_cuentas(url, "mala", abrir=abrir)
    P.guardar_clave_registro("frase secreta")
    assert P.clave_registro() == "frase secreta"
    cuentas = P.traer_cuentas(url, abrir=abrir)
    assert "accion=listar" in pedidos[-1] and "clave=frase+secreta" in pedidos[-1]
    assert [c["empresa"] for c in cuentas] == ["Café Lindo", "Ferretería Sur"]       # la más nueva primero
    assert all("clave" not in c for c in cuentas) and cuentas[1]["cobro_automatico"] is True and cuentas[1]["fecha"] == "2026-12-20"
    prod = {"planes": [{"id": "pyme", "nombre": "Pyme", "precio_mes": 29990, "precio_anio": 299900}]}
    cli = P.cuenta_a_cliente("jean", cuentas[1], prod)
    assert cli["plan"] == "Pyme" and cli["ciclo"] == "anual" and cli["precio"] == 299900 and cli["estado"] == "En prueba"
    assert cli["contacto"] == "Ana Pérez" and cli["inicio"] == "2026-12-20" and "cobro automático" in cli["notas"]
    assert P.cuenta_ya_es_cliente(cuentas[1]) and not P.cuenta_ya_es_cliente(cuentas[0])
    sin_plan = P.cuenta_a_cliente("jean", cuentas[0], prod)
    assert sin_plan["plan"] == "" and sin_plan["precio"] == 0
    assert b"Ferreter" in P.exportar_cuentas_csv(cuentas) and b"sal$hash" not in P.exportar_cuentas_csv(cuentas)


def test_situacion_de_las_cuentas_web(priv, docs, monkeypatch):
    """Una cuenta con plan elegido sigue en prueba: el registro siempre anota un plan."""
    hoy = dt.date.today()
    hace = lambda n: (hoy - dt.timedelta(days=n)).isoformat()  # noqa: E731
    base = {"plan": "pyme", "confirmado": True, "fecha": hace(1), "estado": "En prueba"}
    casos = [({}, "En prueba"), ({"estado": "Sin medio de pago"}, "En prueba"), ({"fecha": hace(14)}, "En prueba"),
             ({"fecha": hace(15)}, "Prueba terminada"), ({"fin_prueba": hace(1) + "T12:00:00.000Z"}, "Prueba terminada"),
             ({"confirmado": False, "estado": "Correo sin confirmar"}, "Correo sin confirmar"),
             ({"estado": "Pagado"}, "Pagada"), ({"estado": "Eliminada", "confirmado": ""}, "Baja")]
    for cambios, esperado in casos:
        assert P.situacion_cuenta({**base, **cambios}) == esperado, cambios
    prod = P.producto()
    prod["registro"] = {"destino": "https://script.google.com/macros/s/abc/exec"}
    P.guardar_producto(prod)
    monkeypatch.setattr(P, "leer_planilla", lambda *a, **k: {"pagos": [], "cuentas": [
        {**base, **c, "id": f"DL-{i}", "empresa": f"E{i}", "correo": f"e{i}@sur.cl"} for i, (c, _) in enumerate(casos)]})
    P.crear_usuario("jean", "Clave2026!", "Jean")
    at = AppTest.from_file(PANEL, default_timeout=60).run()
    at.text_input(key="in_usuario").input("jean")
    at.text_input(key="in_clave").input("Clave2026!")
    at.button[0].click().run()
    abrir(at, "Clientes y pagos")
    assert not at.exception
    m = {x.label: x.value for x in at.metric}
    assert (m["En prueba"], m["Prueba terminada"], m["Sin confirmar correo"]) == ("3", "2", "1") and "Quieren contratar" not in m


def test_pantalla_cuentas_web(priv, docs):
    """Con la planilla conectada pero sin la clave del panel, la pestaña avisa qué falta (sin conectarse a internet)."""
    prod = P.producto()
    prod["registro"] = {"destino": "https://script.google.com/macros/s/abc/exec"}
    P.guardar_producto(prod)
    P.crear_usuario("jean", "Clave2026!", "Jean")
    at = AppTest.from_file(PANEL, default_timeout=60).run()
    at.text_input(key="in_usuario").input("jean")
    at.text_input(key="in_clave").input("Clave2026!")
    at.button[0].click().run()
    abrir(at, "Clientes y pagos")
    assert not at.exception
    assert any("clave del panel" in e.value for e in at.error)
    abrir(at, "Datos, precios y contacto")
    assert not at.exception
    assert any("planilla de Google" in t.label for t in at.text_input)


def test_web_pide_cuenta_antes_de_descargar():
    """Probar gratis, Contratar y Descargar llevan primero a crear la cuenta (registro.html)."""
    docs = RAIZ / "docs"
    reg = (docs / "registro.html").read_text(encoding="utf-8")
    for k in ('name="empresa"', 'name="rubro"', 'name="tamano"', 'name="correo"', 'name="telefono"', 'name="acepta"',
              'name="acepta_cobro"', 'id="form-entrar"', 'src="cuenta.js"', "DLCuenta.guardar",
              'id="paso-pago"', 'id="mc-pausar"', 'id="mc-eliminar"', "preapproval_id", "function faltaPago"):
        assert k in reg, k
    idx = (docs / "index.html").read_text(encoding="utf-8")
    assert 'src="cuenta.js"' in idx and "DLCuenta.proteger" in idx and "DLCuenta.enlace(pl.id, ciclo)" in idx
    assert 'class="btn prim enlace-mac" href="registro.html' in idx           # el .dmg no queda a la vista sin cuenta
    for pagina in ("blog.html", "nosotros.html"):
        assert "DLCuenta" in (docs / pagina).read_text(encoding="utf-8"), pagina
    assert "DLCuenta.registrado()" in (docs / "app" / "index.html").read_text(encoding="utf-8")
    gs = P.SCRIPT_REGISTRO.read_text(encoding="utf-8")
    assert "function doPost" in gs and "function doGet" in gs and "CLAVE_PANEL" in gs


def test_confirmar_correo_antes_de_descargar():
    """Sin confirmar el correo no hay descargas; el script se ejecuta de verdad con una planilla y un correo de mentira."""
    reg = (RAIZ / "docs" / "registro.html").read_text(encoding="utf-8")
    assert 'id="paso-correo"' in reg and "c.requiere_confirmar && !c.confirmado" in reg and "#confirmar=" in reg
    assert "function pedir(" in reg and 'pedir({ accion: "confirmar"' in reg and 'enviar({ accion: "confirmar"' not in reg
    assert "c.requiere_confirmar && !c.confirmado" in (RAIZ / "docs" / "cuenta.js").read_text(encoding="utf-8")
    node = shutil.which("node")
    if not node:
        pytest.skip("Node no está instalado")
    r = subprocess.run([node, str(RAIZ / "tests" / "registro_google_prueba.js")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr


def test_comprobante_y_dolar(priv):
    """El comprobante de un pago se pide a la planilla de Google; el dólar del día se lee de mindicador.cl."""
    url = "https://script.google.com/macros/s/abc/exec"
    pedidos = []

    def abrir(req, timeout=0):
        pedidos.append(json.loads(req.data.decode("utf-8")))
        return _Resp({"ok": True, "comprobante": "C-000007"})

    cli = P.guardar_cliente("jean", {"empresa": "Ferretería Sur", "contacto": "Ana", "correo": "ana@sur.cl", "plan": "Pyme",
                                     "precio": 29990, "inicio": "2026-12-01"})
    pago = P.registrar_pago("jean", cli["id"], 29990, "2026-12-21", 1, "Transferencia", "op 123")
    assert P.enviar_comprobante(cli, pago, "CLP", url, "frase", abrir=abrir) == "C-000007"
    d = pedidos[-1]
    assert d["accion"] == "comprobante" and d["clave"] == "frase" and d["correo"] == "ana@sur.cl" and d["monto"] == 29990
    assert "1 mes" in d["detalle"] and "op 123" in d["detalle"]
    P.marcar_comprobante(pago["id"], "C-000007")
    assert P.pagos()[0]["comprobante"] == "C-000007"
    with pytest.raises(ValueError, match="no tiene correo"):
        P.enviar_comprobante({**cli, "correo": ""}, pago, "CLP", url, "frase", abrir=abrir)
    with pytest.raises(ValueError, match="Actualizaste el script"):
        P.enviar_comprobante(cli, pago, "CLP", url, "frase", abrir=lambda r, timeout=0: _Resp({"ok": False, "error": "faltan"}))
    datos = P.leer_planilla(url, "frase", abrir=lambda u, timeout=0: _Resp({"ok": True, "cuentas": [], "pagos": [
        {"comprobante": "C-000001", "fecha": "2026-12-21T12:00:00Z", "monto": 32, "moneda": "USD", "origen": "Mercado Pago"}]}))
    assert datos["pagos"][0]["fecha"] == "2026-12-21" and datos["cuentas"] == []
    assert P.tipo_cambio_dolar(abrir=lambda u, timeout=0: _Resp({"serie": [{"valor": 951.237}]})) == 951.24
    with pytest.raises(ValueError):
        P.tipo_cambio_dolar(abrir=lambda u, timeout=0: _Resp({}))


def test_precios_en_dolares_y_paises():
    docs = RAIZ / "docs"
    prod = json.loads((docs / "producto.json").read_text(encoding="utf-8"))
    assert prod["pais_codigo"] == "CL" and prod["tipo_cambio_usd"] > 0
    assert all({"precio_mes_usd", "precio_anio_usd", "pago_mes_usd", "pago_anio_usd"} <= set(pl) for pl in prod["planes"])
    reg = (docs / "registro.html").read_text(encoding="utf-8")
    assert 'id="r-tipo"' in reg and 'id="r-pais"' in reg and "Intl.DisplayNames" in reg
    paises = reg.split('const PAISES = (')[1].split(').split')[0].replace('"', "").replace("+", " ").split()
    assert len(paises) > 240 and {"CL", "US", "MX", "HT", "ES", "BR"} <= set(paises)
    cuenta = (docs / "cuenta.js").read_text(encoding="utf-8")
    assert "window.DLMoneda" in cuenta and "pago_mes_usd" in cuenta
    gs = P.SCRIPT_REGISTRO.read_text(encoding="utf-8")
    assert 'accion === "comprobante"' in gs and "api.mercadopago.com/v1/payments" in gs and "MP_ACCESS_TOKEN" in gs
    assert '"pago_registrado"' in gs and '"pausar", "reanudar", "eliminar"' in gs and "api.mercadopago.com/preapproval/" in gs
    # pausar/eliminar no marcan la cuenta si Mercado Pago no confirmó el cambio
    assert "avisoUrgente_" in gs and "\"mercado_pago\"" in gs and "leida.status !== estadoMp" in gs


def test_iva_chile():
    assert P.precio_con_iva(29990, {"tasa": 19, "modo": "incluido"}) == 29990
    assert P.precio_con_iva(10000, {"tasa": 19, "modo": "suma"}) == 11900
    assert P.precio_con_iva(10000, {"tasa": 0, "modo": "suma"}) == 10000
    assert P.desglose_iva(11900, 19) == (10000, 1900)
    assert "neto $25.202 + IVA $4.788" in P.texto_iva({"tasa": 19, "modo": "incluido"}, [{"nombre": "Pyme", "precio_mes": 29990}])
    prod = json.loads((RAIZ / "docs" / "producto.json").read_text(encoding="utf-8"))
    assert prod["iva"] == {"tasa": 19, "modo": "incluido"}
    js = (RAIZ / "docs" / "cuenta.js").read_text(encoding="utf-8")
    assert "function desglose" in js and "iva: iva" in js
    gs = (RAIZ / "herramientas" / "registro_google.gs").read_text(encoding="utf-8")
    assert "const IVA = 19" in gs and "desgloseIva_" in gs and '"neto", "iva"' in gs
    for f in ("index.html", "registro.html"):
        assert "iva_inc" in (RAIZ / "docs" / f).read_text(encoding="utf-8")


def test_borrar_filas_de_prueba(priv, docs, monkeypatch):
    assert P.es_fila_de_prueba({"empresa": "PRUEBA (borrar)"}) and P.es_fila_de_prueba({"correo": "x@example.com"})
    assert not P.es_fila_de_prueba({"empresa": "Panadería Sol", "correo": "sol@gmail.com"})
    enviados = []

    def abrir_falso(pedido, timeout=0):
        enviados.append(json.loads(pedido.data.decode("utf-8")))
        return _Resp({"ok": True, "borradas": 1})
    assert P.borrar_filas_planilla("cuentas", ["DL-1"], url="https://script.google.com/x/exec", clave="k", abrir=abrir_falso) == 1
    assert enviados[0] == {"accion": "borrar", "clave": "k", "hoja": "cuentas", "ids": ["DL-1"]}
    with pytest.raises(ValueError):
        P.borrar_filas_planilla("otra", ["1"], url="https://script.google.com/x/exec", clave="k")
    gs = (RAIZ / "herramientas" / "registro_google.gs").read_text(encoding="utf-8")
    assert 'd.accion === "borrar"' in gs and "deleteRow" in gs
    # la pantalla muestra la opción con las filas de prueba ya marcadas
    prod = P.producto()
    prod["registro"] = {"destino": "https://script.google.com/macros/s/abc/exec"}
    P.guardar_producto(prod)
    monkeypatch.setattr(P, "leer_planilla", lambda *a, **k: {
        "cuentas": [{"id": "DL-1", "fecha": "2026-12-21", "empresa": "PRUEBA (borrar)", "correo": "p@example.com", "plan": "prueba"}],
        "pagos": [{"comprobante": "C-000001", "fecha": "2026-12-21", "empresa": "PRUEBA (borrar)", "monto": 1000, "moneda": "CLP"}]})
    P.crear_usuario("jean", "Clave2026!", "Jean")
    at = AppTest.from_file(PANEL, default_timeout=60).run()
    at.text_input(key="in_usuario").input("jean")
    at.text_input(key="in_clave").input("Clave2026!")
    at.button[0].click().run()
    abrir(at, "Clientes y pagos")
    assert not at.exception
    assert at.multiselect(key="bw_cuentas").value == ["DL-1"]
    assert at.multiselect(key="bw_pagos").value == ["C-000001"]
