"""SQL de solo lectura, modelo semántico y preguntas en lenguaje natural (con IA simulada)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pandas as pd
import pytest

from modulos import consultas, nl


@pytest.mark.parametrize("sql", ["DELETE FROM t WHERE 1=1", "DROP TABLE t", "select 1; drop table t",
                                 "UPDATE t SET a=1", "INSERT INTO t VALUES (1)", "select * from read_csv('c:/x.csv')",
                                 "ATTACH 'x.db'", "COPY t TO 'x.csv'"])
def test_bloquea_escrituras(sql):
    ok, _ = consultas.validar_sql(sql)
    assert not ok


@pytest.mark.parametrize("sql", ["SELECT * FROM t", "WITH a AS (SELECT 1) SELECT * FROM a", "select 'drop' as x",
                                 "SELECT last_update FROM t -- delete"])
def test_permite_lecturas(sql):
    assert consultas.validar_sql(sql)[0]


def test_metrica_oficial(ventas):
    _, df, _, _ = ventas
    sql = consultas.compilar("v", 'SUM("Venta")', "\"estado\" <> 'Cancelado'", ["territorio"])
    r = consultas.ejecutar(sql, {"v": df}).set_index("territorio")["valor"]
    esperado = df[df["estado"] != "Cancelado"].groupby("territorio")["Venta"].sum()
    assert r.round(2).to_dict() == esperado.round(2).to_dict()


@pytest.fixture
def mets():
    return [consultas.nueva_metrica("venta_neta", "v", 'SUM("Venta")', "\"estado\" <> 'Cancelado'", "Venta sin cancelados",
                                    "Finanzas", "venta, ventas, facturación")]


@pytest.mark.parametrize("pregunta,dims,filtros,limite", [
    ("¿Cuánto vendimos en 2025?", [], {}, None),
    ("Venta por categoría", ["categoria"], {}, None),
    ("Top 5 clientes por venta", ["cliente"], {}, 5),
    ("¿Cuántos pedidos hubo en NA?", [], {"territorio": ["NA"]}, None),
])
def test_reglas_sin_ia(ventas, mets, pregunta, dims, filtros, limite, monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "", "LLM_BASE_URL": "", "LLM_MODEL": ""})
    _, df, _, _ = ventas
    r = nl.responder(pregunta, df, "v", mets)
    assert r["motor"] == "reglas"
    assert r["peticion"]["dimensiones"] == dims and r["peticion"]["filtros"] == filtros and r["peticion"]["limite"] == limite
    consultas.ejecutar(r["sql"], {"v": df})


def test_vendimos_usa_la_metrica_oficial(ventas, mets, monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "", "LLM_BASE_URL": "", "LLM_MODEL": ""})
    _, df, _, _ = ventas
    r = nl.responder("¿Cuánto vendimos en 2025?", df, "v", mets)
    valor = consultas.ejecutar(r["sql"], {"v": df}).iloc[0, 0]
    assert valor == pytest.approx(df[df["estado"] != "Cancelado"]["Venta"].sum())


class _FalsoLLM(BaseHTTPRequestHandler):
    respuesta = {}
    recibido = {}

    def do_POST(self):  # noqa: N802
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _FalsoLLM.recibido = cuerpo
        datos = json.dumps({"choices": [{"message": {"content": "```json\n" + json.dumps(_FalsoLLM.respuesta) + "\n```"}}]})
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(datos.encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def servidor():
    srv = HTTPServer(("127.0.0.1", 0), _FalsoLLM)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1"
    srv.shutdown()


def test_ia_simulada_y_privacidad(ventas, mets, servidor, monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "x", "LLM_BASE_URL": servidor, "LLM_MODEL": "m"})
    _, df, _, _ = ventas
    _FalsoLLM.respuesta = {"metrica_oficial": "venta_neta", "dimensiones": ["territorio", "columna_inventada"],
                           "filtros": {"categoria": ["Hogar", "ValorInventado"]}, "anio": {}, "por_tiempo": None,
                           "orden_desc": True, "limite": None}
    r = nl.responder("ventas de hogar por territorio", df, "v", mets)
    assert r["motor"] == "IA"
    assert r["peticion"]["dimensiones"] == ["territorio"]           # se descarta lo inventado
    assert r["peticion"]["filtros"] == {"categoria": ["Hogar"]}
    consultas.ejecutar(r["sql"], {"v": df})
    enviado = json.dumps(_FalsoLLM.recibido, ensure_ascii=False)
    assert "Cliente 001" not in enviado     # nunca se envían filas ni identificadores de clientes


def test_si_la_ia_falla_usa_reglas(ventas, mets, monkeypatch):
    monkeypatch.setattr(nl, "leer_config", lambda: {"LLM_API_KEY": "x", "LLM_BASE_URL": "http://127.0.0.1:9/v1", "LLM_MODEL": "m"})
    _, df, _, _ = ventas
    r = nl.responder("Venta por categoría", df, "v", mets)
    assert r["motor"] == "reglas" and r["aviso"] and r["peticion"]["dimensiones"] == ["categoria"]


# «¿Cuánto vendimos por ciudad?» respondía con la cantidad de filas cuando no había una métrica oficial definida.
@pytest.mark.parametrize("pregunta", ["¿Cuánto vendimos por ciudad?", "¿Qué ciudad vende más?", "¿Cuánto facturamos por ciudad?",
                                      "How much did we sell by city?", "Quanto vendemos por cidade?"])
def test_cuanto_vendimos_suma_el_monto(ventas, pregunta):
    _, df, _, _ = ventas
    r = nl.responder(pregunta, df, "v", [], False)
    res = consultas.ejecutar(r["sql"], {"v": df}).set_index("ciudad").iloc[:, 0]
    assert res.round(2).to_dict() == df.groupby("ciudad")["Venta"].sum().round(2).to_dict()
    assert r["aviso"] is None


@pytest.mark.parametrize("pregunta, descripcion", [
    ("¿Cuánto vendimos?", "suma de Venta"),
    ("¿Cuál es el promedio vendido por ciudad?", "promedio de Venta"),
    ("¿Cuántas unidades vendimos por ciudad?", "suma de cantidad"),
    ("¿Cuántos pedidos vendimos por ciudad?", "conteo de filas"),      # los conteos siguen siendo conteos
    ("¿Cuántos registros hay por ciudad?", "conteo de filas"),
])
def test_monto_unidades_o_conteo(ventas, pregunta, descripcion):
    _, df, _, _ = ventas
    assert nl.responder(pregunta, df, "v", [], False)["descripcion"] == descripcion


def test_columna_del_monto_vendido():
    assert nl.columnas_de_venta(["inventario", "Precio venta", "total_venta", "meta_ventas"]) == ["total_venta"]
    assert nl.columnas_de_venta(["sales_rep_age", "Sales Target", "TotalSales"]) == ["TotalSales"]
    assert nl.columnas_de_venta(["Monto Exento", "Monto Neto", "Monto IVA", "Monto total"]) == ["Monto total", "Monto Neto"]
    assert nl.columnas_de_venta(["Total phenols", "edad"]) == []


def test_monto_en_pesos_sin_repetidos_no_es_identificador():
    df = pd.DataFrame({"ciudad": ["Arica", "Talca"] * 15, "venta": [10_000 + 37 * i for i in range(30)]})
    r = nl.responder("¿Cuánto vendimos por ciudad?", df, "v", [], False)
    assert r["descripcion"] == "suma de venta"


def test_avisa_si_no_hay_monto_o_hay_dos():
    sin = pd.DataFrame({"ciudad": ["Arica", "Talca", "Arica"], "peso": [1.5, 2.5, 3.0]})
    assert "cantidad de filas" in nl.responder("¿Cuánto vendimos por ciudad?", sin, "v", [], False)["aviso"]
    dos = pd.DataFrame({"ciudad": ["Arica", "Talca"], "Monto Neto": [100.0, 200.0], "Monto total": [119.0, 238.0]})
    r = nl.responder("¿Cuánto vendimos por ciudad?", dos, "v", [], False)
    assert r["descripcion"] == "suma de Monto total" and "Monto Neto" in r["aviso"]


@pytest.mark.parametrize("es, otras", [
    ("Venta por línea de producto en 2004", ["Sales by product line in 2004", "Vendas por linha de produto em 2004"]),
    ("¿Cuánto vendimos por línea de producto en 2004?", ["How much did we sell by product line in 2004?",
                                                         "Quanto vendemos por linha de produto em 2004?"]),
    ("¿Cuánto vendimos de motocicletas en Japón?", ["How much did we sell in motorcycles in Japan?",
                                                    "Quanto vendemos de motocicletas no Japão?"]),
    ("Top 3 países por venta en EMEA", ["Top 3 countries by sales in EMEA", "Top 3 países por vendas em EMEA"]),
    ("¿Cuántos pedidos cancelados hubo?", ["How many cancelled orders were there?", "Quantos pedidos cancelados houve?"]),
    ("Venta por mes en 2004", ["Sales by month in 2004", "Vendas por mês em 2004"]),
    ("¿Cuántos clientes VIP hay en la zona costa?", ["How many VIP customers are there in the coast zone?",
                                                     "Quantos clientes VIP há na zona costa?"]),
])
def test_ejemplos_del_manual_en_tres_idiomas(es, otras):
    """Las preguntas que el manual pone de ejemplo dan la misma cifra en español, inglés y portugués."""
    import json
    from pathlib import Path

    from modulos import carga, consultas, limpieza
    raiz = Path(nl.__file__).resolve().parent.parent
    csv, plantilla = ("clientes_lab3.csv", "clientes_lab3") if "VIP" in es else ("sales_data_sample.csv", "sample_sales_kaggle")
    ruta = next(p for p in raiz.glob(f"*/{csv}"))
    df = limpieza.limpiar(carga.leer_archivo(csv, ruta.read_bytes())[0]["df"], limpieza.Opciones())[0]
    p = json.loads((raiz / "plantillas_base" / f"{plantilla}.json").read_text(encoding="utf-8").replace("{tabla}", "t"))

    def filas(q):
        r = nl.responder(q, df, "t", p["metricas"], False, p["diccionario"], p["terminos"])
        return [tuple(f) for f in consultas.ejecutar(r["sql"], {"t": df}).values.tolist()]
    esperado = filas(es)
    assert esperado
    for q in otras:
        assert filas(q) == esperado, q
