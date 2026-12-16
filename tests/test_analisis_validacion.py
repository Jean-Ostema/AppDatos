"""Cifras de control del Lab 1 (tabla 2.4) y validaciones antes del informe."""
import datetime as dt

import pandas as pd
import pytest

from conftest import cargar
from modulos.analisis import analizar
from modulos.validaciones import validar, veredicto


def test_wine_tabla_2_4(wine):
    t, df, bit, res = wine
    a = analizar(df, res)
    assert a["segmento"] == "class"
    comp = a["composicion"]
    assert comp["class"].iloc[0] == 2 and comp["Registros"].iloc[0] == 71
    assert comp["class"].iloc[-1] == 3 and comp["Registros"].iloc[-1] == 48
    tm = a["tabla"].set_index("Métrica")
    assert list(tm.index[:4]) == ["Flavanoids", "Proline", "OD280/OD315 of diluted wines", "Alcohol"]
    assert tm.loc["Flavanoids", "η²"] == pytest.approx(0.73, abs=0.005)
    assert tm.loc["Flavanoids", "Promedio"] == pytest.approx(2.03, abs=0.005)
    assert tm.loc["Flavanoids", "Mediana"] == pytest.approx(2.135, abs=0.001)
    assert tm.loc["Flavanoids", "CV %"] == pytest.approx(49.2, abs=0.05)
    assert tm.loc["Alcohol", "CV %"] == pytest.approx(6.2, abs=0.05)
    assert sorted(round(abs(p[2]), 2) for p in a["fuertes"]) == [0.79, 0.86]
    assert a["calidad"]["n_atipicos"] == 21 and (tm["Atípicos"] > 0).sum() == 7
    assert set(tm[tm["Asimetría"].abs() > 1].index) == {"Malic acid", "Magnesium"}
    medias = df.groupby("class")["Flavanoids"].mean().round(2).to_dict()
    assert medias == {1: 2.98, 2: 2.08, 3: 0.78}
    assert df.columns[-1] == "Proline"


def test_sin_benchmark_si_no_son_comparables(wine):
    _, df, _, res = wine
    assert not any("referencia" in r for r in analizar(df, res, "class", False)["recomendaciones"])
    assert any("referencia" in r for r in analizar(df, res, "class", True)["recomendaciones"])


def test_wine_es_apto(wine):
    t, df, _, res = wine
    val = validar(df, t["df"], res)
    assert veredicto(val, res, df)["estado"] == "Apto"


def test_validaciones_detectan_problemas():
    hoy = dt.date(2025, 6, 1)
    csv = ("id,fecha,cantidad,precio,venta\n"
           "1,01/05/2025,2,10,20\n2,02/05/2025,3,10,30\n3,03/05/1850,1,10,10\n"
           "4,04/05/2025,-1,10,-10\n5,05/05/2025,2,10,99\n5,15/07/2025,2,10,20\n" +
           "".join(f"{i},06/05/2025,1,10,10\n" for i in range(7, 40))).encode()
    t, df, _, res = cargar("f.csv", csv)
    val = validar(df, t["df"], res, requeridas=["fecha", "cliente"], hoy=hoy)
    reglas = {(r["nivel"], r["regla"]) for r in val}
    assert ("error", "Columnas requeridas") in reglas
    assert ("error", "Fechas imposibles") in reglas
    assert ("advertencia", "Fechas futuras") in reglas
    assert ("advertencia", "Valores negativos") in reglas
    assert any(r["regla"] == "Totales que no cuadran" for r in val)
    assert ("advertencia", "Claves repetidas") in reglas
    v = veredicto(val, res, df)
    assert v["estado"] == "No apto" and v["puntaje"] < v["indice"]


def test_ventas_con_errores(ventas):
    t, df, _, res = ventas
    assert res["antes"]["duplicados"] == 18 and res["antes"]["faltantes"] == 41
    assert len(df) == 480 and df.isna().sum().sum() == 0
    assert set(df["territorio"]) == {"LATAM", "NA"}
    val = validar(df, t["df"], res)
    assert veredicto(val, res, df)["estado"] == "Apto con observaciones"
