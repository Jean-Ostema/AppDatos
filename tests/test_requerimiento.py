"""Requerimiento del jefe: se lee (Word, PDF o texto), se separa en pedidos y cada pedido se resuelve con los datos."""
import io

import pytest

from modulos import informe_req, nl, requerimiento as rq

PEDIDO = """Hola equipo, espero que estén bien.
Para el comité necesito:
1. Eliminar los duplicados y rellenar los faltantes con cero.
2. Total de Venta por categoria (gráfico de torta).
3. ¿Cuántos pedidos hay por estado?
4. Necesito saber las ventas por mes.
5. Top 5 cliente por Venta
6. Venta total del periodo.
7. Ventas por región.
Armar un dashboard y mandarme el informe en PDF y PowerPoint.
Gracias, saludos."""


@pytest.fixture(autouse=True)
def _sin_ia(monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "", "LLM_BASE_URL": "", "LLM_MODEL": ""})


def test_limpieza_pedida():
    cambios, notas = rq.pedido_limpieza(PEDIDO)
    assert cambios == {"quitar_duplicados": True, "imputar": True, "regla_num": "Cero"}
    assert "Eliminar las filas duplicadas" in notas
    assert rq.pedido_limpieza("No eliminar los duplicados. Eliminar las filas con datos faltantes.")[0] == \
        {"quitar_duplicados": False, "imputar": True, "regla_num": "Eliminar fila", "regla_texto": "Eliminar fila"}
    assert rq.pedido_limpieza("Dejar los faltantes en blanco y quitar los datos personales")[0] == \
        {"imputar": False, "quitar_personales": True}


def test_resolver_tareas(ventas):
    _, df, _, _ = ventas
    res = rq.resolver(PEDIDO, df, "v")
    textos = [x["texto"] for x in res["tareas"]]
    assert textos[0].startswith("Total de Venta por categoria")
    assert not any("Hola" in x or "Gracias" in x for x in textos)          # los saludos no son tareas
    por_texto = {x["texto"]: x for x in res["tareas"]}
    torta = por_texto["Total de Venta por categoria (gráfico de torta)."]
    assert torta["tipo"] == "pregunta" and torta["visual"]["tipo"] == "🍩 Dona" and torta["visual"]["eje"] == "categoria"
    assert por_texto["Necesito saber las ventas por mes."]["visual"]["tipo"] == "📈 Líneas"
    top = por_texto["Top 5 cliente por Venta"]
    assert len(top["tabla"]) == 5 and top["visual"]["top"] == 5
    total = por_texto["Venta total del periodo."]
    assert total["tipo"] == "indicador" and total["visual"]["tipo"] == "🔢 Tarjeta (KPI)"
    assert total["tabla"].iloc[0, 0] == pytest.approx(df["Venta"].sum())
    region = por_texto["Ventas por región."]
    assert region["parcial"] and "region" in region["aviso"] and region["visual"] is None   # no se inventa la región
    assert res["formatos"] == ["PDF", "PowerPoint"] and res["dashboard"] and res["informe"]


def test_pedido_que_modifica_datos_no_se_ejecuta(ventas):
    _, df, _, _ = ventas
    res = rq.resolver("Borrar los pedidos cancelados", df, "v")
    assert res["tareas"][0]["tipo"] == "sin_resolver"


def test_leer_archivos():
    from docx import Document
    doc = Document()
    doc.add_paragraph("Total de Venta por categoria")
    t = doc.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Indicador", "Venta por mes"
    b = io.BytesIO()
    doc.save(b)
    texto = rq.leer_archivo("pedido.docx", b.getvalue())
    assert "Total de Venta por categoria" in texto and "Venta por mes" in texto
    assert rq.leer_archivo("pedido.txt", "Venta por mes\r\n".encode("cp1252")) == "Venta por mes"
    with pytest.raises(ValueError):
        rq.leer_archivo("pedido.txt", b"   ")


def test_informe_del_requerimiento(ventas):
    _, df, _, resumen = ventas
    res = rq.resolver(PEDIDO, df, "v")
    c = informe_req.armar("v", "ventas.csv", PEDIDO, res, resumen, res["limpieza"][1])
    assert [x["n"] for x in c["tareas"]] == [x["n"] for x in res["tareas"]]
    assert c["indicadores"] and c["limpieza"][0] == "Eliminar las filas duplicadas"
    assert informe_req.a_word(c)[:2] == b"PK" and informe_req.a_ppt(c)[:2] == b"PK"
    pdf = informe_req.a_pdf(c)
    assert pdf[:4] == b"%PDF"
    from pypdf import PdfReader
    assert "Lo que se pidió" in PdfReader(io.BytesIO(pdf)).pages[0].extract_text()


def test_modo_segun_requerimiento_en_la_app():
    """Inicio → «Automático según el requerimiento» → se escribe el pedido → limpieza, informe y dashboard lo siguen;
    al volver a «Automático» todo queda como antes."""
    from pathlib import Path

    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=240)
    at.run()
    at.button(key="ej_Ventas tienda (con errores).csv").click()
    at.run()
    n = at.session_state["activa"]
    regla_auto = at.session_state["tablas"][n]["opciones"].regla_num
    at.button(key="modo_ini_req").click()
    at.run()
    assert at.session_state["pagina"] == "📝  Requerimiento"
    at.text_area(key=f"req_txt_{n}").input(PEDIDO)
    at.run()
    assert not at.exception
    t = at.session_state["tablas"][n]
    assert at.session_state["requerimientos"][n]["modo"] == "req" and t["opciones"].regla_num == "Cero"
    assert len(at.session_state["preguntas_sel"][n]) == 6
    assert any("1. Total de Venta por categoria" in m.value for m in at.markdown)
    at.session_state["pagina"] = "📊  Dashboard"
    at.run()
    assert not at.exception
    assert any("Dashboard según el requerimiento" in m.value for m in at.markdown)
    at.session_state["pagina"] = "📄  Informe"
    at.run()
    assert not at.exception
    assert any("Modo según el requerimiento" in m.value for m in at.markdown)
    at.session_state["pagina"] = "📝  Requerimiento"
    at.run()
    at.button(key="modo_req_auto").click()
    at.run()
    assert not at.exception
    t = at.session_state["tablas"][n]
    assert t["opciones"].regla_num == regla_auto and "opciones_auto" not in t
    assert at.session_state["preguntas_sel"].get(n) is None and not at.session_state["preguntas_propias"].get(n)
