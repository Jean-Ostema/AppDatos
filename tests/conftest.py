import os
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parent.parent
os.environ["APPDATOS_SIN_REGISTRO"] = "1"   # las pruebas no escriben en registros/
if not os.environ.get("DATALAB_DATOS"):        # cuentas y envíos de prueba en una carpeta temporal, nunca en la real
    import tempfile
    os.environ["DATALAB_DATOS"] = tempfile.mkdtemp(prefix="datalab_pruebas_")
sys.path.insert(0, str(RAIZ))

from modulos.carga import leer_archivo  # noqa: E402
from modulos.limpieza import Opciones, limpiar  # noqa: E402

EJEMPLOS = RAIZ / "datos_ejemplo"


def cargar(nombre, datos: bytes, op=None):
    t = leer_archivo(nombre, datos)[0]
    df, bit, res = limpiar(t["df"], op or Opciones())
    return t, df, bit, res


@pytest.fixture(scope="session")
def wine():
    return cargar("Wine dataset.csv", (EJEMPLOS / "Wine dataset.csv").read_bytes())


@pytest.fixture(scope="session")
def ventas():
    return cargar("ventas.csv", (EJEMPLOS / "Ventas tienda (con errores).csv").read_bytes())
