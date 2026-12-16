"""Gobierno de las respuestas: registro de auditoría y aprobación humana antes de llegar a gerencia.

- Registro de auditoría: cada pregunta, con su hora, motor (IA o reglas), SQL, resultado, bloqueos y si se envió
  contexto a una IA externa. Se guarda en la sesión y en registros/auditoria_AAAA-MM-DD.jsonl (no se borra al cerrar).
- Aprobación: el informe pasa por Borrador → Revisado → Aprobado, con nombre, rol y fecha de quien lo aprueba.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import pandas as pd

CARPETA = Path(__file__).resolve().parent.parent / "registros"
ESTADOS = ["Borrador", "Revisado", "Aprobado"]
COLUMNAS = ["hora", "origen", "tabla", "pregunta", "motor", "modelo", "sql", "filas", "resultado", "bloqueo",
            "contexto_ia", "usuario"]


def entrada(origen, tabla, pregunta="", motor="", sql="", filas=None, resultado="", bloqueo=None, contexto_ia=False,
            modelo="", usuario="") -> dict:
    return dict(hora=dt.datetime.now().isoformat(timespec="seconds"), origen=origen, tabla=tabla, pregunta=pregunta,
                motor=motor, modelo=modelo, sql=sql or "", filas=filas, resultado=str(resultado)[:200], bloqueo=bloqueo or "",
                contexto_ia=bool(contexto_ia), usuario=usuario)


def registrar(registro: list, e: dict, guardar=True) -> bool:
    """Agrega la entrada (sin repetir la última, porque la pantalla se redibuja). Devuelve True si se agregó."""
    clave = (e["origen"], e["tabla"], e["pregunta"], e["sql"], e["bloqueo"])
    if registro and (registro[-1]["origen"], registro[-1]["tabla"], registro[-1]["pregunta"], registro[-1]["sql"],
                     registro[-1]["bloqueo"]) == clave:
        return False
    registro.append(e)
    if guardar and not os.environ.get("APPDATOS_SIN_REGISTRO"):
        try:
            CARPETA.mkdir(exist_ok=True)
            with open(CARPETA / f"auditoria_{e['hora'][:10]}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        except OSError:
            pass
    return True


def tabla(registro: list) -> pd.DataFrame:
    df = pd.DataFrame(registro, columns=COLUMNAS)
    df.columns = ["Hora", "Origen", "Tabla", "Pregunta", "Motor", "Modelo", "SQL", "Filas", "Resultado", "Bloqueo",
                  "¿Se envió contexto a una IA?", "Usuario"]
    return df


def nueva_aprobacion() -> dict:
    return dict(estado="Borrador", revisor="", rol="", fecha="", nota="", historial=[])


def cambiar(ap: dict, estado: str, revisor: str, rol: str, nota: str = "") -> dict:
    """Cambia el estado. Revisado y Aprobado exigen nombre y rol de quien firma."""
    if estado not in ESTADOS:
        raise ValueError("Estado desconocido")
    if estado != "Borrador" and not (revisor.strip() and rol.strip()):
        raise ValueError("Para revisar o aprobar indica tu nombre y tu rol.")
    ahora = dt.datetime.now().strftime("%d-%m-%Y %H:%M")
    ap = dict(ap)
    ap.update(estado=estado, revisor=revisor.strip(), rol=rol.strip(), fecha=ahora, nota=nota.strip())
    ap["historial"] = list(ap.get("historial", [])) + [(ahora, estado, revisor.strip(), rol.strip(), nota.strip())]
    return ap


def sello(ap: dict | None) -> str:
    """Texto que va en la portada del informe."""
    if not ap or ap.get("estado") == "Borrador":
        return "BORRADOR · no enviar a gerencia sin aprobación"
    txt = f"{ap['estado'].upper()} por {ap['revisor']} ({ap['rol']}) el {ap['fecha']}"
    return txt + (f" · {ap['nota']}" if ap.get("nota") else "")
