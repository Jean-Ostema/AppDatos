"""Comparación entre periodos, plantillas e informes Word/PDF."""
import pytest

from conftest import cargar
from modulos import documentos, periodos, plantillas
from modulos.analisis import analizar
from modulos.limpieza import Opciones
from modulos.validaciones import validar, veredicto


def test_comparacion_cuadra(ventas):
    _, df, _, _ = ventas
    c = periodos.comparar(df, "fecha", "Venta", "Suma", "mes", "2025-12", "2025-11", "categoria")
    dic = df[df["fecha"].dt.strftime("%Y-%m") == "2025-12"]["Venta"].sum()
    nov = df[df["fecha"].dt.strftime("%Y-%m") == "2025-11"]["Venta"].sum()
    assert c["valor_actual"] == pytest.approx(dic) and c["valor_anterior"] == pytest.approx(nov)
    assert c["tabla"]["Diferencia"].sum() == pytest.approx(dic - nov)
    assert c["tabla"]["Aporte a la variación"].sum() == pytest.approx(1.0)
    assert "bajó" in c["texto"] or "subió" in c["texto"]


def test_periodo_anio_anterior():
    assert periodos.periodo_anio_anterior("2025-03", "mes") == "2024-03"
    assert periodos.periodo_anio_anterior("2025-T2", "trimestre") == "2024-T2"
    assert periodos.periodo_anio_anterior("2025", "año") == "2024"


def test_plantilla_ida_y_vuelta(ventas, tmp_path, monkeypatch):
    monkeypatch.setattr(plantillas, "CARPETA", tmp_path)
    _, df, _, _ = ventas
    op = Opciones(regla_num="Promedio", reglas_columna={"cantidad": "Cero", "no_existe": "Cero"})
    mets = [{"nombre": "venta_neta", "tabla": "v", "sql": 'SUM("Venta")', "filtro": "", "descripcion": "", "dueno": "Finanzas"}]
    p = plantillas.crear("Ventas mensuales", df.columns, ["fecha", "Venta"], op, "categoria", False, "Ventas tienda", mets, "v")
    plantillas.guardar(p)
    plantillas.guardar(p)
    lista = [x for x in plantillas.listar() if not x["incluida"]]
    assert len(lista) == 1 and lista[0]["version"] == 2
    assert any(x["incluida"] for x in plantillas.listar())          # la plantilla del caso viene con la app
    assert plantillas.mejor(list(df.columns) + ["extra"])["nombre"] == "Ventas mensuales"
    assert plantillas.mejor(["a", "b", "c"]) is None
    op2 = plantillas.opciones_de(lista[0], df.columns)
    assert op2.regla_num == "Promedio" and op2.reglas_columna == {"cantidad": "Cero"}
    assert plantillas.metricas_para(lista[0], "nueva")[0]["tabla"] == "nueva"


@pytest.mark.parametrize("cual", ["wine", "ventas"])
def test_informes_word_pdf(cual, wine, ventas):
    t0, df, bit, res = wine if cual == "wine" else ventas
    t = dict(original=t0["df"], limpia=df, bitacora=bit, resumen=res, fuente=t0["fuente"])
    a = analizar(df, res)
    val = validar(df, t0["df"], res)
    ver = veredicto(val, res, df)
    comp = None
    if cual == "ventas":
        _, c = periodos.comparacion_automatica(df, "fecha", "Venta", "categoria")
        comp = dict(resultado=c, dimension="categoria", serie=periodos.serie(df, "fecha", "Venta"), titulo_serie="Venta")
    cont = documentos.armar(cual, t, a, val, ver, comp, "contexto", "Empresa", "Autor", None, df)
    assert documentos.a_word(cont)[:2] == b"PK"
    assert documentos.a_pdf(cont)[:4] == b"%PDF"
