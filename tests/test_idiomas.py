"""Idiomas: la app en español, inglés y portugués (los nombres de tus datos no se traducen)."""
import pytest

from modulos import consultas, idioma, nl


@pytest.fixture(autouse=True)
def _espanol_al_final():
    yield
    idioma.fijar("es")


def test_espanol_no_cambia():
    idioma.fijar("es")
    assert idioma.t("🏠  Inicio") == "🏠  Inicio"
    assert idioma.t("«{0}» venía con {1} de faltantes.", "STATE", "52,6%") == "«STATE» venía con 52,6% de faltantes."


@pytest.mark.parametrize("lang, esperado", [("en", "🏠  Home"), ("pt", "🏠  Início")])
def test_menu_traducido(lang, esperado):
    idioma.fijar(lang)
    assert idioma.t("🏠  Inicio") == esperado


def test_frases_con_datos_y_numeros():
    idioma.fijar("en")
    assert idioma.t("«STATE» venía con 52,6% de faltantes: no la uses para conclusiones.") == \
        "«STATE» came with 52.6% missing: don't use it for conclusions."
    assert idioma.t("**81** registros tienen SALES por sobre 7.964,85. Se listan los 20 más extremos para revisarlos uno a uno.") == \
        "**81** records have SALES above 7,964.85. The 20 most extreme are listed to review them one by one."
    idioma.fijar("pt")
    assert idioma.t("**Medium** lidera con **60,7%** del total. El de menor peso es **Large** (13,0%).") == \
        "**Medium** lidera com **60,7%** do total. O de menor peso é **Large** (13,0%)."


def test_nombres_del_usuario_no_se_traducen():
    idioma.fijar("en")
    idioma.proteger(["fecha", "Venta"])
    assert idioma.t("fecha") == "fecha"
    assert idioma.palabra("fecha") == "date"           # el tipo de columna sí se traduce
    idioma.proteger([])


def test_html_con_negrita_con_estilo():
    idioma.fijar("en")
    h = '<b style="color:#946200">🟡 Mucha dependencia de «Hogar»</b><br>texto'
    assert idioma.t(h).startswith('<b style="color:#946200">🟡 High dependence on «Hogar»</b>')


@pytest.mark.parametrize("pregunta, dims, limite", [
    ("Total sales by category", ["categoria"], None),
    ("Top 5 customers by sales", ["cliente"], 5),
    ("Qual é o total de Venta por categoria?", ["categoria"], None),
])
def test_preguntas_en_ingles_y_portugues(ventas, pregunta, dims, limite, monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "", "LLM_BASE_URL": "", "LLM_MODEL": ""})
    _, df, _, _ = ventas
    r = nl.responder(pregunta, df, "v", [])
    assert r["motor"] == "reglas"
    assert r["peticion"]["dimensiones"] == dims and r["peticion"]["limite"] == limite
    consultas.ejecutar(r["sql"], {"v": df})
