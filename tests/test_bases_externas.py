"""Conexión a PostgreSQL, MySQL, MariaDB y SQL Server: los conectores vienen con la app y los errores se entienden."""
import sys

import pytest

from modulos import carga, idioma


@pytest.mark.parametrize("url, conector, nombre", [
    ("postgresql://u:c%40ve@srv:5432/base", "psycopg2", "PostgreSQL"),
    ("postgres://u:c%40ve@srv/base", "psycopg2", "PostgreSQL"),
    ("postgresql+psycopg2://u:c%40ve@srv/base", "psycopg2", "PostgreSQL"),
    ("mysql://u:c%40ve@srv:3306/base", "pymysql", "MySQL"),
    ("mysql+pymysql://u:c%40ve@srv/base", "pymysql", "MySQL"),
    ("mariadb://u:c%40ve@srv/base", "pymysql", "MariaDB"),
    ("mssql://u:c%40ve@srv:1433/base", "pymssql", "SQL Server"),
    (" SQLServer://u:c%40ve@srv:1433/base ", "pymssql", "SQL Server"),
])
def test_cada_motor_usa_el_conector_incluido(url, conector, nombre):
    motor = carga._motor(url)      # crear el motor carga el conector: falla si no está en requirements.txt
    assert motor.dialect.driver == conector
    assert motor.url.password == "c@ve" and motor.url.database == "base"
    assert carga.motor_legible(url) == nombre


def test_claves_de_mysql_8():
    from pymysql import _auth
    assert _auth._have_cryptography


@pytest.mark.parametrize("url, texto", [
    ("servidor sin formato secreta", "dirección no es válida"),
    ("mysql://u:secreta@srv:puerto/base", "dirección no es válida"),
    ("mongodb://u:secreta@srv/base", "no está disponible"),
])
def test_errores_claros_y_sin_la_clave(url, texto):
    with pytest.raises(ValueError, match=texto) as e:
        carga.listar_tablas_externas(url)
    assert "secreta" not in str(e.value)


def test_conector_ausente(monkeypatch):
    monkeypatch.setitem(sys.modules, "pymssql", None)
    with pytest.raises(ValueError, match="falta el conector de SQL Server") as e:
        carga.listar_tablas_externas("sqlserver://u:secreta@srv/base")
    try:
        idioma.fijar("en")
        assert idioma.t(f"No se pudo conectar: {e.value}").startswith("Could not connect: the SQL Server connector is missing")
    finally:
        idioma.fijar("es")
