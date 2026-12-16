"""Pruebas del paso Transformar: pasos sobre la tabla y tablas nuevas."""
import pandas as pd
import pytest

from conftest import EJEMPLOS, cargar
from modulos import consultas, plantillas, transformacion as tx
from modulos.limpieza import Opciones


@pytest.fixture(scope="module")
def ss():
    t, _, _, _ = cargar("sales_data_sample.csv", (EJEMPLOS / "sales_data_sample.csv").read_bytes())
    p = plantillas.mejor([str(c).strip() for c in t["df"].columns])
    return cargar("sales_data_sample.csv", (EJEMPLOS / "sales_data_sample.csv").read_bytes(), plantillas.opciones_de(p, t["df"].columns))[1]


def test_columna_calculada_y_filtro(ss):
    df, reg = tx.aplicar(ss, [
        dict(tipo="calcular", nombre="precio_real", formula='ROUND("SALES" / "QUANTITYORDERED", 2)'),
        dict(tipo="filtrar", condicion=tx.condicion("STATUS", "=", "Cancelled"), mantener=False),
    ])
    assert all(r["ok"] for r in reg)
    assert "precio_real" in df.columns and (df["STATUS"] != "Cancelled").all()
    assert len(df) == len(ss) - (ss["STATUS"] == "Cancelled").sum()
    assert round(df.loc[df["YEAR_ID"] == 2004, "SALES"].sum(), 2) == 4578386.04


def test_partes_fecha_rangos_y_categorias(ss):
    df, reg = tx.aplicar(ss, [
        dict(tipo="partes_fecha", columna="ORDERDATE", partes=["año", "trimestre", "nombre del mes", "día de la semana"]),
        dict(tipo="rangos", columna="SALES", cortes=[3000, 7000], nombre="tamaño", etiquetas=["Pequeño", "Mediano", "Grande"]),
        dict(tipo="reemplazar", columna="PRODUCTLINE", mapa={"Classic Cars": "Autos", "Vintage Cars": "Autos"}, destino="familia"),
    ])
    assert all(r["ok"] for r in reg), reg
    assert df["ORDERDATE_año"].min() == 2003 and set(df["ORDERDATE_trimestre"].dropna()) == {"T1", "T2", "T3", "T4"}
    assert df.loc[0, "ORDERDATE_nombre_del_mes"] == "febrero"                       # 2/24/2003
    assert set(df["tamaño"]) == {"Pequeño", "Mediano", "Grande"}
    # Igual que DEALSIZE del dataset: Small < 3000 ≤ Medium < 7000 ≤ Large
    assert (df["tamaño"].map({"Pequeño": "Small", "Mediano": "Medium", "Grande": "Large"}) == df["DEALSIZE"]).mean() > 0.99
    assert "Autos" in set(df["familia"]) and "Classic Cars" in set(df["PRODUCTLINE"])


def test_texto_dividir_renombrar_quitar_tipo():
    d = pd.DataFrame({"codigo": ["S10-1678", "S12-0001"], "nombre": ["ÁRBOL", "camión"], "n": ["1", "2"], "x": [1, 2]})
    df, reg = tx.aplicar(d, [dict(tipo="dividir", columna="codigo", separador="-", nombres=["serie", "numero"]),
                             dict(tipo="texto", columna="nombre", accion="sin tildes"),
                             dict(tipo="texto", columna="nombre", accion="Tipo Título"),
                             dict(tipo="renombrar", mapa={"x": "cantidad"}),
                             dict(tipo="quitar", columnas=["codigo"]),
                             dict(tipo="tipo", columna="n", a="número")])
    assert all(r["ok"] for r in reg), reg
    assert list(df["serie"]) == ["S10", "S12"] and list(df["nombre"]) == ["Arbol", "Camion"]
    assert "cantidad" in df.columns and "codigo" not in df.columns and df["n"].sum() == 3


def test_paso_roto_se_informa_y_no_rompe():
    d = pd.DataFrame({"a": [1, 2]})
    df, reg = tx.aplicar(d, [dict(tipo="quitar", columnas=["a"]), dict(tipo="calcular", nombre="b", formula='"a" * 2')])
    assert reg[0]["ok"] and not reg[1]["ok"]


def test_formula_no_permite_escribir():
    with pytest.raises(ValueError):
        tx.aplicar_paso(pd.DataFrame({"a": [1]}), dict(tipo="calcular", nombre="b", formula="1; DROP TABLE datos"))
    with pytest.raises(ValueError):
        tx.aplicar_paso(pd.DataFrame({"a": [1]}), dict(tipo="filtrar", condicion="a IN (SELECT * FROM read_csv('x'))"))


def test_tablas_nuevas(ss):
    sql = tx.sql_resumir("ventas", ["PRODUCTLINE"], [("Suma", "SALES", "venta"), ("Conteo de distintos", "ORDERNUMBER", "pedidos")])
    assert consultas.validar_sql(sql)[0]
    r = consultas.ejecutar(sql, {"ventas": ss})
    assert len(r) == 7 and round(r["venta"].sum(), 2) == round(ss["SALES"].sum(), 2)
    clientes = ss.groupby("CUSTOMERNAME", as_index=False)["COUNTRY"].first().rename(columns={"COUNTRY": "pais"})
    sql = tx.sql_unir("ventas", "clientes", [("CUSTOMERNAME", "CUSTOMERNAME")], "Todas las filas de la primera tabla", ["pais"])
    u = consultas.ejecutar(sql, {"ventas": ss, "clientes": clientes})
    assert len(u) == len(ss) and (u["pais"] == u["COUNTRY"]).all()
    a = tx.apilar({"ene": ss.head(10), "feb": ss.tail(5)}, ["ene", "feb"])
    assert len(a) == 15 and set(a["origen"]) == {"ene", "feb"}


def test_pasos_viajan_en_la_plantilla(tmp_path, monkeypatch):
    monkeypatch.setattr(plantillas, "CARPETA", tmp_path)
    pasos = [dict(tipo="partes_fecha", columna="fecha", partes=["año"])]
    p = plantillas.crear("Con pasos", ["fecha"], [], Opciones(), None, False, "", [], "v", pasos=pasos)
    plantillas.guardar(p)
    assert next(x for x in plantillas.listar() if x["nombre"] == "Con pasos")["pasos"] == pasos


def test_detalles_del_dataset(ss):
    from modulos import detalles
    from modulos.limpieza import limpiar
    t, _, _, _ = cargar("sales_data_sample.csv", (EJEMPLOS / "sales_data_sample.csv").read_bytes())
    p = plantillas.mejor([str(c).strip() for c in t["df"].columns])
    base, bit, res = limpiar(t["df"], plantillas.opciones_de(p, t["df"].columns))
    limpia, reg = tx.aplicar(base, [dict(tipo="partes_fecha", columna="ORDERDATE", partes=["año"])])
    tabla = dict(original=t["df"], base=base, limpia=limpia, resumen=res, bitacora=bit, registro_tx=reg,
                 pasos=[1], fuente="sales_data_sample.csv", plantilla=p["nombre"])
    h = detalles.hechos(tabla)
    assert h["filas"] == 2823 and h["periodo"].startswith("06-01-2003 a 31-05-2005")
    assert set(h["personales_quitadas"]) == {"PHONE", "ADDRESSLINE1", "ADDRESSLINE2", "CONTACTLASTNAME", "CONTACTFIRSTNAME"}
    dic = detalles.diccionario(tabla, p["detalles"]["columnas"])
    fila = dic.set_index("Columna")
    assert fila.loc["ORDERDATE_año", "Origen"] == "transformación" and fila.loc["SALES", "Rol"] == "medida"
    assert fila.loc["STATE", "Faltantes en el archivo"].startswith("52")
    md = detalles.a_markdown("sales_data_sample", p["detalles"], h, dic, bit, reg)
    assert "## Diccionario de datos" in md and "SALES" in md
