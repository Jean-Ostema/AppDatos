"""Pronóstico, alertas, recomendaciones, cierre de mes, sello «cifra verificada», Chile y dashboard en un archivo."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from modulos import alertas as al, carga, chile, cierre, cifras, documentos, pronostico as pr, recomendaciones as rc, tablero_html
from modulos.limpieza import Opciones, limpiar

EJ = Path(__file__).resolve().parent.parent / "datos_ejemplo"


def _cargar(nombre):
    t = carga.leer_archivo(nombre, (EJ / nombre).read_bytes(), carga.FALTANTES_DEFECTO)[0]
    df, _, res = limpiar(t["df"], Opciones())
    return df, res


def test_pronostico_elige_holt_winters_con_temporada():
    idx = pd.period_range("2022-01", periods=36, freq="M")
    y = 1000 + 20 * np.arange(36) + 200 * np.sin(np.arange(36) * 2 * np.pi / 12)
    r = pr.pronosticar(pd.Series(y, index=idx), 3)
    assert r["metodo"] == "Tendencia + temporada (Holt-Winters)" and r["confianza"] == "alta"
    assert list(r["tabla"]["Mes"]) == ["enero 2025", "febrero 2025", "marzo 2025"]
    assert (r["bajo"] <= r["pronostico"]).all() and (r["pronostico"] <= r["alto"]).all()
    assert "enero 2025" in pr.texto(r)[0]


def test_pronostico_pocos_meses_y_mes_incompleto():
    assert pr.pronosticar(pd.Series([1.0, 2, 3], index=pd.period_range("2024-01", periods=3, freq="M"))) is None
    fechas = pd.date_range("2024-01-01", "2024-12-10", freq="D")
    df = pd.DataFrame({"f": fechas, "v": 1.0})
    s, nota = pr.serie_mensual(df, "f", "v")
    assert s.index[-1] == pd.Period("2024-11", "M") and "incompleto" in nota


def test_alertas_y_recomendaciones_ventas():
    df, res = _cargar("Ventas tienda (con errores).csv")
    cols = al.elegir_columnas(df)
    assert cols["fecha"] == "fecha" and cols["monto"].strip() == "Venta" and cols["cliente"] == "cliente"
    alertas = al.generar(df, cols, res)
    assert any("dejaron de comprar" in a["titulo"] or "no compraron" in a["titulo"] for a in alertas)
    recs = rc.generar(df, cols, res)
    assert recs and recs[0]["prioridad"] == "Alta"
    assert all(r["por_que"] and r["que_hacer"] for r in recs)
    assert rc.a_pdf(recs, "R").startswith(b"%PDF") and rc.a_word(recs, "R")[:2] == b"PK"
    assert "Qué hacer" in rc.a_markdown(recs)


def test_recomendaciones_sin_datos_de_ventas():
    df, res = _cargar("Wine dataset.csv")
    recs = rc.generar(df, al.elegir_columnas(df), res)
    assert len(recs) == 1 and "fecha" in recs[0]["por_que"]


def test_cifra_verificada_por_dos_caminos():
    df = pd.DataFrame({"f": pd.to_datetime(["2025-01-05", "2025-01-20", "2025-02-03"]), "v": [10.0, 20.0, 5.5],
                       "g": ["a", "b", "a"]})
    c = cifras.verificar(df, "t", "Total", "suma", "v", "f", "2025-01-01", "2025-02-01")
    assert c["ok"] and c["valor"] == 30 and len(c["codigo"]) == 8
    assert cifras.verificar(df, "t", "N", "conteo", filtro={"g": "a"})["valor"] == 2
    c2 = cifras.verificar(df.assign(v=[10.0, 20.0, 6.5]), "t", "Total", "suma", "v", "f", "2025-01-01", "2025-02-01")
    assert c2["codigo"] == c["codigo"]          # mismo valor del mes → mismo código
    c3 = cifras.verificar(df.assign(v=[11.0, 20.0, 5.5]), "t", "Total", "suma", "v", "f", "2025-01-01", "2025-02-01")
    assert c3["codigo"] != c["codigo"]


def test_cierre_de_mes_y_paquete():
    df, res = _cargar("sales_data_sample.csv")
    c = cierre.calcular(df, "ventas", "ORDERDATE", "SALES", pd.Period("2004-11", "M"), "PRODUCTLINE", "CUSTOMERNAME", res)
    assert c["total"]["ok"] and all(x["ok"] for x in c["cifras"])
    assert abs(c["total"]["valor"] - df.loc[df["ORDERDATE"].dt.to_period("M") == "2004-11", "SALES"].sum()) < 1e-6
    assert c["var_anio"] is not None and c["pronostico"] is not None
    assert cierre.pdf(c).startswith(b"%PDF") and cierre.excel(c, df.head(50))[:2] == b"PK"
    assert cierre.paquete({"a.pdf": b"x", "b.txt": b""})[:2] == b"PK"


def test_chile_rut_region_uf():
    assert chile.valido("12.345.678-5") and chile.valido("76086428-5") and not chile.valido("12.345.678-K")
    assert chile.formatear("123456785") is None or chile.formatear("12345678-5") == "12.345.678-5"
    assert chile.dv(76086428) == "5"
    assert chile.region("RM") == "Metropolitana" and chile.region("V Región") == "Valparaíso"
    assert chile.region("Región del Bío Bío") == "Biobío" and chile.region("Ñuble") == "Ñuble"
    assert chile.region("Marte") is None
    assert chile.clp(1234567.4) == "$1.234.567" and chile.uf_txt(12.5) == "UF 12,50"
    assert chile.a_uf(pd.Series([39500.0]), 39500).iloc[0] == 1


def test_chile_registro_compras_ventas_sii():
    df, _ = _cargar("RCV ventas SII (ejemplo).csv")
    assert chile.es_rcv(df) and chile.columnas_rut(df) == ["Rut cliente"]
    r = chile.revisar_sii(df)
    obs = {o["regla"]: o["n"] for o in r["observaciones"]}
    assert obs == {"IVA distinto al 19 % del neto": 1, "Total no cuadra": 1, "RUT inválido": 1, "Folio repetido": 2}
    assert r["totales"]["notas_credito"] > 0
    assert r["por_tipo"]["Total"].sum() == r["totales"]["total"]


def test_dashboard_en_un_archivo():
    fig = go.Figure(go.Bar(x=["a", "b"], y=[1, 2]))
    fig.update_layout(title="Prueba </script>")
    html = tablero_html.armar("Tablero <x>", "sub", [("1 ✔", "Total")], [(None, fig)],
                              [al._a("rojo", "Baja <b>", "texto **fuerte**", "llamar")], ["**hola**"],
                              {"color": "#123456", "empresa": "ACME"}, "sello", [cifras.verificar(pd.DataFrame({"v": [1]}), "t", "N", "conteo")])
    assert html.startswith("<!DOCTYPE html>") and "Plotly.newPlot('g0'" in html
    assert "Tablero &lt;x&gt;" in html and "Baja &lt;b&gt;" in html and "Prueba </script>" not in html
    assert "cdn" not in html.split("<script>")[0]          # no depende de internet


def test_informe_con_alertas_pronostico_consejos_y_sello():
    df, res = _cargar("sales_data_sample.csv")
    s, _ = pr.serie_mensual(df, "ORDERDATE", "SALES")
    p = pr.pronosticar(s)
    png = documentos.graf_pronostico(p, "Pronóstico")
    assert png[:4] == b"\x89PNG"
