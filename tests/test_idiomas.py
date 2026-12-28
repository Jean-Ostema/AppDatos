"""Idiomas: la app en español, inglés y portugués (los nombres de tus datos no se traducen)."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest, element_tree

from modulos import carga, consultas, idioma, nl, plantillas, requerimiento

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


# ───────── textos que trae la app (plantillas) frente a los que escribe el usuario ─────────
@pytest.mark.parametrize("lang, periodo, anio, cantidad, mas", [
    ("en", "06-01-2003 to 31-05-2005", "sales 2004", "1,200 records", "… and 7 more"),
    ("pt", "06-01-2003 a 31-05-2005", "venda 2004", "1.200 registros", "… e 7 mais")])
def test_periodo_anio_y_cantidades(lang, periodo, anio, cantidad, mas):
    idioma.fijar(lang)
    assert [idioma.t(x) for x in ("06-01-2003 a 31-05-2005", "venta 2004", "1.200 registros", "… y 7 más")] == [
        periodo, anio, cantidad, mas]


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_todas_las_plantillas_incluidas_estan_traducidas(lang):
    # iguales en los dos idiomas: una fuente con su enlace o «Comercial» en portugués
    exactos, _ = idioma._diccionario(lang)
    faltan = [x for x in plantillas.textos_incluidos() if x not in exactos and idioma.en_idioma(x, lang) == x and "http" not in x]
    nombres = {x["nombre"].replace("_", " ") for p in plantillas._incluidas() for x in p["metricas"] + p["terminos"]}
    assert not faltan and not [n for n in nombres if n not in exactos]


def test_lo_que_escribe_el_usuario_no_se_traduce():
    incluida = plantillas._incluidas()[1]["metricas"][0]
    suya = {**incluida, "sql": 'SUM("Monto")', "descripcion": "Venta con IVA"}
    assert incluida["nombre"] == "venta"
    assert "venta" not in plantillas.nombres_del_usuario([incluida], [])
    assert "venta" in plantillas.nombres_del_usuario([suya], []) and "venta" in plantillas.nombres_del_usuario([], [])
    idioma.fijar("en")
    idioma.proteger(plantillas.nombres_del_usuario([suya], []))
    try:
        assert idioma.t("venta") == "venta" and idioma.t("Línea base · venta 2003") == "Baseline · venta 2003"
    finally:
        idioma.proteger([])
    texto = "Una línea de pedido (ORDERNUMBER + ORDERLINENUMBER)"
    assert idioma.original(idioma.t(texto), texto) == idioma.original(idioma.en_idioma(texto, "pt"), texto) == texto
    assert idioma.original("One row per order", texto) == "One row per order"


@pytest.fixture
def opciones_traducidas(monkeypatch):
    """AppTest busca el valor interno (en español) entre las opciones ya traducidas: aquí también lo busca traducido."""
    class Opciones(list):
        def index(self, valor, *a):
            for v in (valor, idioma.en_idioma(valor, "en"), idioma.en_idioma(valor, "pt")):
                if v in self:
                    return super().index(v)
            return 0
    for nombre in ("Radio", "Selectbox"):
        clase = getattr(element_tree, nombre)

        def nuevo(self, *a, _init=clase.__init__, **k):
            _init(self, *a, **k)
            self.options = Opciones(self.options)
        monkeypatch.setattr(clase, "__init__", nuevo)


def _html(at):
    return "\n".join(str(m.value) for m in at.markdown)


def test_ficha_en_el_idioma_elegido_y_lo_escrito_se_respeta(opciones_traducidas):
    tabla = "sales_data_sample"
    at = AppTest.from_file(str(RAIZ / "app.py"), default_timeout=240)
    at.query_params["lang"] = "en"
    at.run()
    at.button(key=f"ej_{tabla}.csv").click().run()
    at.session_state["menu_completo"] = True
    at.run()
    at.session_state["pagina"] = "📋  Ficha de los datos"
    at.run()
    assert not at.exception
    original = at.session_state["detalles"][tabla]["decision"]
    assert original.startswith("Qué territorio")                     # por dentro sigue el texto de la plantilla
    assert at.text_input(key=f"dec_{tabla}_en").value == idioma.en_idioma(original, "en") != original
    html = _html(at)
    assert "sales 2004" in html and "Baseline · sales 2003" in html and "06-01-2003 to 31-05-2005" in html
    assert "venta 2004" not in html
    # cambia de idioma sin haber editado: la decisión también cambia
    at.session_state["idioma"] = "pt"
    at.run()
    assert at.text_input(key=f"dec_{tabla}_pt").value == idioma.en_idioma(original, "pt")
    # lo que escribe la persona queda igual en los otros idiomas
    at.text_input(key=f"dec_{tabla}_pt").input("Minha decisão: revisar venta").run()
    at.session_state["idioma"] = "en"
    at.run()
    assert at.text_input(key=f"dec_{tabla}_en").value == at.session_state["detalles"][tabla]["decision"] == "Minha decisão: revisar venta"


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_los_nombres_que_se_ven_se_entienden_al_preguntar(lang):
    p = plantillas._incluidas()[1]
    df = carga.leer_archivo("sales_data_sample.csv", (RAIZ / "datos_ejemplo" / "sales_data_sample.csv").read_bytes())[0]["df"]
    mets, terms = ([{**x, "tabla": "t"} for x in p[k]] for k in ("metricas", "terminos"))
    for x in mets:
        q = idioma.en_idioma(x["nombre"].replace("_", " "), lang)
        assert nl.interpretar_reglas(q, df, "t", mets, p["diccionario"], terms)["metrica_oficial"] == x["nombre"], q
    for x in terms:
        q = idioma.en_idioma(x["nombre"], lang)
        assert nl.interpretar_reglas(q, df, "t", mets, p["diccionario"], terms)["terminos"] == [x["nombre"]], q
