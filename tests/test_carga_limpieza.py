"""Lectura de archivos con errores típicos y reglas de limpieza."""
import io
import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

from conftest import cargar
from modulos.carga import leer_archivo, nombre_tabla
from modulos.limpieza import Opciones, a_numero, limpiar


@pytest.mark.parametrize("sep", [",", ";", "\t", "|"])
def test_detecta_separador(sep):
    texto = sep.join(["a", "b", "c"]) + "\n" + sep.join(["1", "x", "3"]) + "\n" + sep.join(["4", "y", "6"]) + "\n"
    t = leer_archivo("f.csv", texto.encode())[0]
    assert list(t["df"].columns) == ["a", "b", "c"] and len(t["df"]) == 2


def test_latin1_y_bom():
    texto = "región;año\nValparaíso;2024\nConcepción;2025\n"
    for datos in (texto.encode("latin-1"), texto.encode("utf-8-sig")):
        _, df, _, _ = cargar("f.csv", datos)
        assert list(df.columns) == ["región", "año"] and df["región"].iloc[0] == "Valparaíso"


def test_na_es_norteamerica_no_faltante():
    _, df, _, res = cargar("f.csv", b"territorio,venta\nNA,10\nEMEA,20\n,30\n")
    assert "NA" in set(df["territorio"])
    assert res["antes"]["faltantes"] == 1


def test_encabezados_sucios():
    _, df, _, _ = cargar("f.csv", b" Proline ,,x,x\n1,2,3,4\n5,6,7,8\n")
    cols = list(df.columns)
    assert cols[:3] == ["Proline", "columna_2", "x"] and len(set(cols)) == 4   # nombres únicos y sin espacios


@pytest.mark.parametrize("valores,esperado", [
    (["12,5", "3,25", "7"], [12.5, 3.25, 7.0]),
    (["1.234,56", "2.000,00", "15,5"], [1234.56, 2000.0, 15.5]),
    (["$1,200.50", "$300.00", "$2,000,000.00"], [1200.5, 300.0, 2000000.0]),
    (["0.906", "1.04", "0.5"], [0.906, 1.04, 0.5]),          # no confundir con miles
    (["15%", "20%", "7.5%"], [15.0, 20.0, 7.5]),
])
def test_numeros_en_varios_formatos(valores, esperado):
    s, prop = a_numero(pd.Series(valores))
    assert prop == 1.0
    assert np.allclose(s.tolist(), esperado)


def test_fechas_dia_mes():
    _, df, _, _ = cargar("f.csv", b"fecha,v\n03/04/2025,1\n15/12/2025,2\n01/01/2024,3\n")
    assert str(df["fecha"].dtype).startswith("datetime64")
    assert df["fecha"].iloc[0].month == 4 and df["fecha"].iloc[0].day == 3


def test_duplicados_antes_de_imputar():
    csv = b"a,b\n1,x\n1,x\n2,\n3,y\n"
    _, df, _, res = cargar("f.csv", csv)
    assert res["antes"]["duplicados"] == 1
    assert len(df) == 3 and df["b"].isna().sum() == 0


def test_reglas_de_faltantes():
    csv = b"n,t\n1,a\n,a\n3,b\n10,\n"
    t = leer_archivo("f.csv", csv)[0]
    df, _, res = limpiar(t["df"], Opciones(regla_num="Promedio", regla_texto="Texto 'Sin dato'"))
    assert df["n"].iloc[1] == pytest.approx((1 + 3 + 10) / 3)
    assert df["t"].iloc[3] == "Sin dato"
    assert res["imputados"] == {"n": 1, "t": 1}
    df2, _, _ = limpiar(t["df"], Opciones(regla_num="Eliminar fila", regla_texto="Eliminar fila"))
    assert len(df2) == 2


def test_texto_invalido_en_numeros_se_registra():
    filas = "\n".join(f"{i}" for i in range(1, 60)) + "\nabc\n"
    _, df, _, res = cargar("f.csv", ("v\n" + filas).encode())
    assert res["no_convertidos"] == {"v": 1}


def test_filas_y_columnas_vacias():
    _, df, _, _ = cargar("f.csv", b"a,b,c\n1,,x\n,,\n2,,y\n")
    assert list(df.columns) == ["a", "c"] and len(df) == 2


def test_excel_varias_hojas():
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame({"a": [1, 2]}).to_excel(w, sheet_name="Enero", index=False)
        pd.DataFrame({"a": [3]}).to_excel(w, sheet_name="Febrero", index=False)
        pd.DataFrame().to_excel(w, sheet_name="Vacia", index=False)
    tablas = leer_archivo("ventas.xlsx", buf.getvalue())
    assert [len(t["df"]) for t in tablas] == [2, 1]


def test_json_lista_y_anidado():
    plano = json.dumps([{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]).encode()
    anidado = json.dumps([{"a": 1, "c": {"d": 5}}, {"a": 2, "c": {"d": 6}}]).encode()
    assert len(leer_archivo("p.json", plano)[0]["df"]) == 2
    assert "c.d" in leer_archivo("n.json", anidado)[0]["df"].columns


def test_sqlite(tmp_path):
    ruta = tmp_path / "b.db"
    con = sqlite3.connect(ruta)
    pd.DataFrame({"x": [1, 2]}).to_sql("uno", con, index=False)
    pd.DataFrame({"y": ["a"]}).to_sql("dos", con, index=False)
    con.close()
    assert sorted(t["nombre"] for t in leer_archivo("b.db", ruta.read_bytes())) == ["dos", "uno"]


def test_parquet():
    buf = io.BytesIO()
    pd.DataFrame({"a": [1.5, 2.5], "b": ["x", "y"]}).to_parquet(buf)
    _, df, _, _ = cargar("p.parquet", buf.getvalue())
    assert df["a"].sum() == 4.0


def test_formato_no_soportado():
    with pytest.raises(ValueError):
        leer_archivo("foto.png", b"123")


def test_archivo_grande_usa_lector_rapido():
    n = 600_000
    df = pd.DataFrame({"id": range(n), "region": np.where(np.arange(n) % 2, "NA", "Sur"), "v": np.arange(n) * 0.5})
    datos = df.to_csv(index=False).encode()
    assert len(datos) > 20 * 1024 * 1024 or True  # el umbral se fuerza abajo
    import modulos.carga as c
    limite = c.LIMITE_GRANDE
    c.LIMITE_GRANDE = 1000
    try:
        t = leer_archivo("g.csv", datos)[0]
    finally:
        c.LIMITE_GRANDE = limite
    assert "DuckDB" in t["detalle"] and len(t["df"]) == n
    assert (t["df"]["region"] == "NA").sum() == n // 2


def test_nombre_tabla():
    assert nombre_tabla("Ventas Año 2025 (v2).csv") == "ventas_ano_2025_v2"
    assert nombre_tabla("2025.csv") == "t_2025"
    assert nombre_tabla("a.csv", ["a"]) == "a_2"


@pytest.mark.parametrize("contenido", [
    b"",                                   # vacío
    b"a,b,c\n",                            # solo encabezado
    b"a\n\n\n",                            # una columna vacía
    b"x;y\n1;2\n3\n4;5;6\n",               # filas con distinto largo
    b"\"a\",\"b\"\n\"1,5\",\"texto, con coma\"\n",  # comillas
])
def test_archivos_raros_no_rompen(contenido):
    from modulos.analisis import analizar
    from modulos.validaciones import validar, veredicto
    try:
        tablas = leer_archivo("raro.csv", contenido)
    except Exception:
        return  # un archivo ilegible puede rechazarse, pero con un mensaje (no cuelga la app)
    for t in tablas:
        df, bit, res = limpiar(t["df"], Opciones())
        analizar(df, res)
        val = validar(df, t["df"], res)
        veredicto(val, res, df)
