"""Emite claves de licencia de DataCleanboard (solo para el dueño de DataCleanboard, NO va en el instalador).

Uso (desde la carpeta de DataCleanboard):
    python herramientas/licencias.py emitir          → pregunta empresa, plan y meses, y muestra la clave
    python herramientas/licencias.py llaves          → crea un par de llaves NUEVO (invalida todas las claves anteriores)
    python herramientas/licencias.py revisar CLAVE   → muestra a quién pertenece una clave y hasta cuándo vale

La llave privada se lee de licencias_privado/llave_privada.txt (o de la variable DATALAB_LLAVE_PRIVADA).
Esa carpeta está en .gitignore: nunca se sube a GitHub. Guarda una copia de respaldo (por ejemplo en un pendrive):
si la pierdes, no podrás emitir claves que acepten las copias ya instaladas.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import secrets
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from modulos import licencia as L  # noqa: E402

PRIVADA = RAIZ / "licencias_privado" / "llave_privada.txt"


def _privada() -> bytes:
    h = os.getenv("DATALAB_LLAVE_PRIVADA") or (PRIVADA.read_text(encoding="utf-8").strip() if PRIVADA.exists() else "")
    if not h:
        sys.exit(f"No encuentro la llave privada en {PRIVADA}. Cópiala ahí (o crea una nueva con «llaves»).")
    k = bytes.fromhex(h)
    if L.publica_de(k).hex() != L.LLAVE_PUBLICA:
        sys.exit("Esta llave privada no corresponde a la llave pública de la app: las claves no serían aceptadas.")
    return k


def _sumar_meses(d: dt.date, meses: int) -> dt.date:
    m = d.month - 1 + meses
    a, m = d.year + m // 12, m % 12 + 1
    for dia in (d.day, 30, 29, 28):
        try:
            return dt.date(a, m, dia)
        except ValueError:
            continue
    return d


def cmd_llaves():
    if PRIVADA.exists() and input("Ya hay una llave privada. ¿Crear otra y dejar inválidas todas las claves emitidas? (si/no) ").strip().lower() != "si":
        return
    k = secrets.token_bytes(32)
    PRIVADA.parent.mkdir(exist_ok=True)
    PRIVADA.write_text(k.hex() + "\n", encoding="utf-8")
    pub = L.publica_de(k).hex()
    f = RAIZ / "modulos" / "licencia.py"
    f.write_text(re.sub(r'LLAVE_PUBLICA = "[0-9a-f]+"', f'LLAVE_PUBLICA = "{pub}"', f.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Llave privada guardada en {PRIVADA}\nLlave pública actualizada en modulos/licencia.py: {pub}")
    print("Vuelve a armar el instalador para que las nuevas copias acepten las claves nuevas.")


def cmd_emitir():
    planes = {p["id"]: p for p in L.producto().get("planes", [])}
    empresa = input("Nombre de la empresa: ").strip()
    correo = input("Correo de contacto de la empresa (opcional): ").strip()
    print("Planes: " + ", ".join(planes) if planes else "")
    plan = input("Plan [pyme/empresa]: ").strip().lower() or "pyme"
    meses = int(input("¿Cuántos meses? [12]: ").strip() or 12)
    usuarios = planes.get(plan, {}).get("usuarios", 0)
    vence = _sumar_meses(dt.date.today(), meses).isoformat()
    clave = L.emitir(_privada(), empresa, planes.get(plan, {}).get("nombre", plan), vence, usuarios, correo)
    print("\nClave de licencia (envíala completa a la empresa):\n")
    print(clave)
    print(f"\nEmpresa: {empresa} · plan {plan} · vence {vence}")
    registro = PRIVADA.parent / "licencias_emitidas.csv"
    nuevo = not registro.exists()
    with registro.open("a", encoding="utf-8") as r:
        if nuevo:
            r.write("fecha;empresa;correo;plan;vence;clave\n")
        r.write(f"{dt.date.today()};{empresa};{correo};{plan};{vence};{clave}\n")
    print(f"Quedó anotada en {registro}")


def cmd_revisar(clave):
    try:
        print(L.leer_clave(clave))
    except ValueError as e:
        print("No válida:", e)


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else "emitir"
    if accion == "llaves":
        cmd_llaves()
    elif accion == "revisar":
        cmd_revisar(sys.argv[2] if len(sys.argv) > 2 else input("Clave: "))
    else:
        cmd_emitir()
