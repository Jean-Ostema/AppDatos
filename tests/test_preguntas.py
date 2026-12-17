"""Preguntas clave de negocio: se proponen solas al cargar, se responden con los datos y llegan al informe."""
import pytest

from conftest import EJEMPLOS, cargar
from modulos import documentos
from modulos import preguntas as pq
from modulos.analisis import analizar
from modulos.validaciones import validar, veredicto


@pytest.fixture(scope="module")
def sales():
    return cargar("sales_data_sample.csv", (EJEMPLOS / "sales_data_sample.csv").read_bytes())


def test_ventas_trae_preguntas_de_todas_las_familias(ventas):
    _, df, _, _ = ventas
    items = pq.sugerir(df, "ventas")
    cats = {p["categoria"] for p in items}
    assert {"Panorama", "Dónde está el valor", "Concentración y riesgo", "Tendencia", "Alertas"} <= cats
    for p in items:
        r = pq.responder(p, df, "ventas")
        assert r["error"] is None, (p["pregunta"], r["error"])
        assert r["respuesta"], p["pregunta"]


def test_aporte_cuadra_con_los_datos(ventas):
    _, df, _, _ = ventas
    p = next(x for x in pq.sugerir(df, "ventas") if x["id"] == "aporte_categoria")
    r = pq.responder(p, df, "ventas")
    lider = df.groupby("categoria")["Venta"].sum().idxmax()
    assert r["tabla"].iloc[0]["categoria"] == lider
    assert r["tabla"]["participacion"].sum() == pytest.approx(1.0)
    assert lider in r["respuesta"]


def test_dataset_no_comercial_usa_promedios(wine):
    _, df, _, _ = wine
    items = pq.sugerir(df, "wine")
    assert all("suma" not in p["pregunta"].lower() for p in items)
    assert any(p["id"] == "eta" for p in items)
    assert all(pq.responder(p, df, "wine")["error"] is None for p in items)


def test_crecimiento_y_estacionalidad(sales):
    _, df, _, _ = sales
    ids = {p["id"] for p in pq.sugerir(df, "s")}
    assert {"tendencia_mes", "estacionalidad"} <= ids and any(i.startswith("crecimiento_") for i in ids)


def test_pregunta_propia_y_solo_lectura(ventas):
    _, df, _, _ = ventas
    p = pq.propia("Total de venta por categoría", 'SELECT categoria, SUM("Venta") AS venta FROM ventas GROUP BY 1')
    r = pq.responder(p, df, "ventas")
    assert r["error"] is None and "categoria" in r["tabla"].columns
    malo = pq.responder(pq.propia("borrar", "DELETE FROM ventas"), df, "ventas")
    assert malo["error"]


def test_informe_word_y_pdf_con_preguntas(ventas):
    t, df, bit, res = ventas
    a = analizar(df, res)
    val = validar(df, t["df"], res)
    ver = veredicto(val, res, df)
    elegidas = []
    for p in pq.sugerir(df, "ventas"):
        r = pq.responder(p, df, "ventas")
        elegidas.append(dict(pregunta=p["pregunta"], por_que=p["por_que"], respuesta=r["respuesta"],
                             tabla=pq.tabla_presentable(r["tabla"]), grafico=pq.datos_grafico(p, r["tabla"])))
    tt = dict(fuente="ventas.csv", resumen=res, bitacora=bit)
    cont = documentos.armar("ventas", tt, a, val, ver, df=df, preguntas=elegidas)
    assert len(cont["preguntas"]) == len(elegidas) and any(x["img"] for x in cont["preguntas"])
    assert documentos.a_word(cont)[:2] == b"PK"
    assert documentos.a_pdf(cont)[:4] == b"%PDF"
    assert "Preguntas clave de negocio" in pq.a_markdown(elegidas)


@pytest.mark.parametrize("tipo", __import__("modulos.graficos", fromlist=["x"]).TIPOS_RESPUESTA)
def test_todos_los_tipos_de_grafico(ventas, tipo):
    from modulos import graficos as gr
    _, df, _, _ = ventas
    for p in pq.sugerir(df, "ventas"):
        r = pq.responder(p, df, "ventas")
        g = pq.datos_grafico(p, r["tabla"])
        fig = gr.grafico_respuesta(g, tipo)
        assert (fig is None) == (g is None or tipo == "📋 Solo tabla")
        if g:
            assert documentos.graf_pregunta({**g, "elegido": tipo})[:4] == b"\x89PNG"


def test_respuesta_al_dashboard(ventas):
    from modulos import visuales
    _, df, _, _ = ventas
    n = 0
    for p in pq.sugerir(df, "ventas"):
        v = pq.a_visual(p, df, "📊 Columnas")
        if v:
            n += 1
            assert visuales.valido(df, visuales.nuevo(**v)) is None, p["pregunta"]
            assert visuales.figura(df, visuales.nuevo(**v))[0] != "vacio"
    assert n >= 4


def test_explicacion_de_cualquier_dataset(ventas, wine, sales):
    from modulos import explicacion as ex
    _, df, _, res = sales
    e = ex.explicar(df, "sales_data_sample", res)
    assert e["tema"] == "ventas o pedidos"
    texto = " ".join(e["parrafos"])
    assert "2.823 filas" in texto and "SALES" in texto and "2003" in texto
    _, dw, _, rw = wine
    assert ex.explicar(dw, "wine", rw)["tema"].startswith("mediciones")
    assert ex.explicar(df.iloc[0:0], "vacio")["parrafos"]


def test_graficos_con_titulo_y_ejes(ventas):
    from modulos import graficos as gr
    _, df, _, _ = ventas
    for p in pq.sugerir(df, "ventas"):
        g = pq.datos_grafico(p, pq.responder(p, df, "ventas")["tabla"])
        if not g:
            continue
        assert g["titulo"] and g["eje_cat"] and g["eje_val"]
        for tipo in ("✨ Automático", "📊 Columnas", "📶 Barras horizontales", "📈 Línea"):
            f = gr.grafico_respuesta(g, tipo)
            assert f.layout.title.text
            assert f.layout.xaxis.title.text and f.layout.yaxis.title.text, (p["id"], tipo)


def test_informe_incluye_explicacion(ventas):
    from modulos import explicacion as ex
    t, df, bit, res = ventas
    a = analizar(df, res)
    val = validar(df, t["df"], res)
    ver = veredicto(val, res, df)
    cont = documentos.armar("ventas", dict(fuente="v.csv", resumen=res, bitacora=bit), a, val, ver, df=df,
                            explicacion=ex.explicar(df, "ventas", res)["parrafos"])
    assert cont["explicacion"] and "**" not in cont["explicacion"][0]
    assert documentos.a_word(cont)[:2] == b"PK" and documentos.a_pdf(cont)[:4] == b"%PDF"


CASOS_NUEVOS = {
    "⏱️ Velocímetro": dict(valor="Venta", calculo="Promedio"),
    "🌊 Cascada": dict(eje="categoria", valor="Venta"),
    "📐 Pareto": dict(eje="cliente", valor="Venta"),
    "🔻 Embudo": dict(eje="estado", calculo="Conteo de filas"),
    "🧩 Mapa de árbol": dict(eje="categoria", valor="Venta", leyenda="territorio"),
    "☀️ Sunburst": dict(eje="territorio", valor="Venta", leyenda="categoria"),
    "🕸️ Radar": dict(eje="categoria", valor="Venta", leyenda="territorio"),
    "🍭 Paleta (lollipop)": dict(eje="cliente", valor="Venta"),
    "🌀 Barras polares": dict(eje="categoria", valor="Venta"),
    "🔀 Sankey (flujos)": dict(eje="territorio", valor="Venta", leyenda="categoria"),
    "🫧 Burbujas": dict(eje="cantidad", valor="Venta", tamano="Precio unitario", leyenda="categoria"),
    "📦 Caja y bigotes": dict(valor="Venta", grupo="categoria"),
    "🎻 Violín": dict(valor="Venta"),
}


@pytest.mark.parametrize("tipo", list(CASOS_NUEVOS))
def test_graficos_nuevos_en_mis_graficos(ventas, tipo):
    from modulos import visuales
    _, df, _, _ = ventas
    v = visuales.nuevo(tipo, **CASOS_NUEVOS[tipo])
    assert visuales.valido(df, v) is None
    clase, fig = visuales.figura(df, v)
    assert clase == "plotly" and fig.layout.title.text


@pytest.mark.parametrize("color", ["#C8102E", "#FFD100", "no-es-color"])
def test_informe_con_marca_de_la_empresa_en_word_pptx_y_pdf(ventas, color, tmp_path):
    """Logo, color oficial y área llegan al Word, al PowerPoint editable y al PDF (con colores claros u oscuros)."""
    import io
    import os

    from docx import Document
    from PIL import Image
    from pptx import Presentation
    t, df, bit, res = ventas
    a = analizar(df, res)
    val = validar(df, t["df"], res)
    ver = veredicto(val, res, df)
    logo = io.BytesIO()
    Image.new("RGBA", (300, 100), (200, 16, 46, 255)).save(logo, format="PNG")
    elegidas = []
    for p in pq.sugerir(df, "ventas")[:3]:
        r = pq.responder(p, df, "ventas")
        elegidas.append(dict(pregunta=p["pregunta"], por_que=p["por_que"], respuesta=r["respuesta"],
                             tabla=pq.tabla_presentable(r["tabla"]), grafico=pq.datos_grafico(p, r["tabla"])))
    cont = documentos.armar("ventas", dict(fuente="v.csv", resumen=res, bitacora=bit), a, val, ver, contexto="Revisión mensual",
                            empresa="Comercial Andes", autor="Ana", df=df, preguntas=elegidas,
                            explicacion=["Este dataset trata de ventas."],
                            marca=dict(logo=logo.getvalue(), color=color, area="Gerencia Comercial"))
    assert cont["marca"]["logo"] and cont["marca"]["area"] == "Gerencia Comercial"
    assert cont["marca"]["color"] == (color.upper() if color.startswith("#") else documentos.COLOR_DATALAB)
    w, pp, pdf = documentos.a_word(cont), documentos.a_ppt(cont), documentos.a_pdf(cont)
    assert pdf[:4] == b"%PDF"
    d = Document(io.BytesIO(w))
    assert any("Gerencia Comercial" in p.text for p in d.paragraphs)
    assert len(d.inline_shapes) >= 2           # logo en la portada + gráficos
    prs = Presentation(io.BytesIO(pp))
    textos = " ".join(sh.text_frame.text for sl in prs.slides for sh in sl.shapes if sh.has_text_frame)
    assert "Área: Gerencia Comercial" in textos and "Comercial Andes".upper() in textos
    assert len(prs.slides) >= 8
    assert sum(1 for sh in prs.slides[1].shapes if sh.shape_type == 13) >= 1   # el logo va en cada diapositiva
    if os.environ.get("GUARDAR_MUESTRAS"):
        for ext, b in (("docx", w), ("pptx", pp), ("pdf", pdf)):
            (__import__("pathlib").Path("/tmp/muestras") / f"marca_{color.strip('#')}.{ext}").write_bytes(b)


def test_logo_invalido_no_rompe_el_informe():
    assert documentos.logo_png(b"no soy una imagen") is None
    assert documentos.marca_normal({"logo": b"xx", "color": "#abc"})["color"] == documentos.COLOR_DATALAB


def test_lectura_no_dice_que_cae_si_crece():
    """Si todos los grupos crecen frente al año anterior, la lectura no puede decir «el que más cae»."""
    from modulos.lectura import _frase_cambios
    todos_suben = _frase_cambios((0.156, "Classic Cars"), (0.40, "Ships"), 2003)
    assert "cae" not in todos_suben and "todos crecen" in todos_suben and "+15,6%" in todos_suben
    todos_bajan = _frase_cambios((-0.30, "A"), (-0.05, "B"), 2003)
    assert "crece" not in todos_bajan and "todos caen" in todos_bajan
    mixto = _frase_cambios((-0.10, "A"), (0.20, "B"), 2003)
    assert "más cae es **A** (−10,0%)" in mixto and "más crece, **B** (+20,0%)" in mixto
    assert "crece" in _frase_cambios((0.1, "X"), (0.1, "X"), 2003)
