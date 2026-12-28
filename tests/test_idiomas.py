"""Idiomas: la app en español, inglés y portugués (los nombres de tus datos no se traducen)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from modulos import consultas, idioma, nl, requerimiento

RAIZ = Path(__file__).resolve().parent.parent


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


# ───────────── Requerimiento en inglés y portugués ─────────────
PEDIDOS = {
    "en": "Hello team,\nI need a report with the following:\n- Remove duplicates and fill missing values with zero.\n"
          "- Total sales by category (pie chart).\n- Top 5 customers by sales\n- How many orders are there?\n"
          "- Build a dashboard and send me the report in PDF and slides.\nThanks",
    "pt": "Olá equipe,\nPreciso de um relatório com o seguinte:\n- Remover os duplicados e preencher os faltantes com zero.\n"
          "- Total de vendas por categoria (gráfico de pizza).\n- Top 5 clientes por vendas\n- Quantos pedidos há?\n"
          "- Montar um dashboard e me enviar o relatório em PDF e apresentação.\nObrigado",
}


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_requerimiento_en_ingles_y_portugues(ventas, lang, monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "", "LLM_BASE_URL": "", "LLM_MODEL": ""})
    df = ventas[1]
    r = requerimiento.resolver(PEDIDOS[lang], df, "v")
    assert r["limpieza"][0] == {"quitar_duplicados": True, "imputar": True, "regla_num": "Cero"}
    assert r["formatos"] == ["PDF", "PowerPoint"] and r["dashboard"] and r["informe"]
    assert [x["tipo"] for x in r["tareas"]] == ["pregunta", "pregunta", "indicador"]
    assert r["tareas"][0]["visual"]["tipo"] == "🍩 Dona" and '"categoria"' in r["tareas"][0]["sql"]
    assert "LIMIT 5" in r["tareas"][1]["sql"]


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_requerimiento_de_ejemplo_se_entiende_en_su_idioma(ventas, lang, monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "", "LLM_BASE_URL": "", "LLM_MODEL": ""})
    df = ventas[1]
    idioma.fijar(lang)
    idioma.proteger(df.columns)
    texto = "\n".join(idioma.t(x) for x in requerimiento.ejemplo(df).split("\n"))
    idioma.proteger([])
    assert "Eliminar" not in texto and "reunión" not in texto
    r = requerimiento.resolver(texto, df, "v")
    assert len(r["tareas"]) == 5 and all(x["tipo"] == "pregunta" and not x["aviso"] for x in r["tareas"])


# ───────────── Títulos con columnas del usuario ─────────────
def test_por_columna():
    idioma.fijar("en")
    idioma.proteger(["Venta", "city", "country"])
    assert idioma.t("Venta por city") == "Venta by city"
    assert idioma.t("• ¿Cuántos registros hay por city?") == "• How many records are there per city?"
    assert idioma.t("suma de Venta por city, country") == "sum of Venta by city, country"
    assert idioma.t("Gracias por esperar") == "Gracias por esperar"      # «esperar» no es una columna
    idioma.proteger([])


# ───────────── Cifras en inglés: nunca se convierten dos veces ─────────────
def test_cifras_en_ingles_en_word_y_powerpoint():
    from docx import Document
    from pptx import Presentation
    idioma.traducir_documentos()
    idioma.fijar("en")
    doc, pres = Document(), Presentation()
    celda = doc.add_table(1, 1).rows[0].cells[0]
    caja = pres.slides.add_slide(pres.slide_layouts[6]).shapes.add_textbox(0, 0, 9, 9).text_frame
    for es, en in [("2.823", "2,823"), ("1.234,5", "1,234.5"), ("34.995.579", "34,995,579")]:
        celda.text = caja.text = es
        assert celda.text == en and caja.text == en and doc.add_paragraph(es).text == en


def test_frase_con_cifras_ya_traducida_queda_igual():
    idioma.fijar("en")
    s = idioma.t("En los próximos 3 meses (enero 2026 a marzo 2026) se esperan **150.608** en total, 24,2% menos que los "
                 "últimos 3 meses (198.635).")
    assert "**150,608**" in s and "(198,635)" in s
    assert idioma.t(s) == s and idioma.t(f"<div>{s}</div>".replace("**150,608**", "<b>150,608</b>")).count("150,608") == 1
    assert idioma.t("abril 2005: 261.633") == "April 2005: 261,633"


# ───────────── La app abre en el idioma pedido y tiene el botón a la vista ─────────────
@pytest.mark.parametrize("lang, titulo, resuelto", [("en", "📝 Requirement", "Solved with the data"), ("pt", "📝 Requisito", "Resolvidos com os dados")])
def test_app_en_otro_idioma(lang, titulo, resuelto):
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=240)
    at.query_params["lang"] = lang
    at.run()
    assert at.session_state["idioma"] == lang and not at.exception
    assert at.segmented_control(key="idioma").options == ["Español", "English", "Português"]
    assert [idioma.desde_navegador(x) for x in ("en-US", "pt-BR", "es-CL", None)] == ["en", "pt", "es", "es"]
    idioma.fijar(lang)
    assert idioma.t("📝 Requerimiento") == titulo and idioma.t("Resueltos con los datos") == resuelto


@pytest.mark.parametrize("lang, esperado", [("en", "Word, PDF or text"), ("pt", "Word, PDF ou texto")])
def test_etiqueta_para_subir_el_requerimiento(lang, esperado):
    idioma.fijar(lang)
    assert idioma.t("Word, PDF o texto") == esperado


def test_un_texto_visto_en_portugues_se_traduce_igual_al_ingles():
    """La memoria de textos ya traducidos va por idioma: usar la app en portugués no deja textos sin traducir en inglés."""
    texto = "<b>7.823</b><br>registros"
    anterior = idioma.actual()
    try:
        idioma.fijar("pt")
        assert idioma.t(texto) == "<b>7.823</b><br>registros"
        idioma.fijar("en")
        assert idioma.t(texto) == "<b>7,823</b><br>records"
    finally:
        idioma.fijar(anterior)
