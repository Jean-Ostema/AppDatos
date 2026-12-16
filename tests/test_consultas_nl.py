"""SQL de solo lectura, modelo semántico y preguntas en lenguaje natural (con IA simulada)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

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
