"""Licencia por empresa y período de prueba gratis.

Cómo funciona:
- La primera vez que DataCleanboard se abre en un computador empieza la prueba gratis (los días están en docs/producto.json).
- Al comprar, la empresa recibe una clave de licencia (texto que empieza con «DL2-»). Se pega en la página
  «Licencia y planes» y queda guardada en el computador.
- La clave está FIRMADA con una llave privada que solo tiene el dueño de DataCleanboard (herramientas/licencias.py).
  La app solo trae la llave pública: puede comprobar una clave, pero no fabricarla. Si alguien cambia una letra de la
  clave (la empresa, el plan o la fecha), la firma deja de calzar y la clave no se acepta.
- Todo funciona sin internet: no se envía nada a ningún servidor.

La firma es Ed25519 (RFC 8032), escrita aquí en Python puro para no sumar librerías al instalador.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import os
from pathlib import Path

PREFIJO = "DL2-"
# Llave pública de DataCleanboard (la privada NO está en el repositorio). Se cambia con: python herramientas/licencias.py llaves
LLAVE_PUBLICA = "2c137e15153911c29cf15b2460c30cbe8483ac9ecd7806c1a9384546488aba34"

RAIZ = Path(__file__).resolve().parent.parent
PRODUCTO = RAIZ / "docs" / "producto.json"


# ─────────────────────────── Datos del producto ───────────────────────────
def producto() -> dict:
    try:
        return json.loads(PRODUCTO.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001  (archivo ausente o dañado: valores mínimos)
        return {"version": "2.0.0", "nombre": "DataCleanboard", "soporte": {}, "prueba_dias": 14, "planes": [], "moneda": "CLP"}


def precio(valor, moneda="CLP") -> str:
    if not valor:
        return "A convenir"
    if moneda == "CLP":
        return "$" + f"{int(valor):,}".replace(",", ".") + " CLP"
    return f"{moneda} {valor:,.2f}"


def enlace_whatsapp(numero: str, texto: str = "") -> str:
    digitos = "".join(c for c in str(numero) if c.isdigit())
    if not digitos:
        return ""
    from urllib.parse import quote
    return f"https://wa.me/{digitos}" + (f"?text={quote(texto)}" if texto else "")


def enlace_contratar(plan: dict, ciclo: str = "mes", texto: str = "") -> str:
    """Adónde lleva el botón «Contratar» de un plan: su enlace de pago (Mercado Pago, Flow, Stripe…) si el dueño lo
    pegó en el Panel; si no, WhatsApp o el correo de soporte con el mensaje listo; si no, la página de planes."""
    otro = "pago_mes" if ciclo == "anio" else "pago_anio"
    for k in (f"pago_{ciclo}", otro):
        u = str(plan.get(k) or "").strip()
        if u.lower().startswith("https://"):
            return u
    p = producto()
    s = p.get("soporte") or {}
    texto = texto or f"Hola, quiero contratar el plan {plan.get('nombre', '')} de DataCleanboard."
    wa = enlace_whatsapp(s.get("whatsapp", ""), texto)
    if wa:
        return wa
    if s.get("correo"):
        from urllib.parse import quote
        return f"mailto:{s['correo']}?subject={quote('Contratar DataCleanboard ' + str(plan.get('nombre', '')))}&body={quote(texto)}"
    return (p.get("web") or "").rstrip("/") + "/#planes" if p.get("web") else ""


# ─────────────────────────── Ed25519 (solo lo necesario) ───────────────────────────
_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _h(m: bytes) -> bytes:
    return hashlib.sha512(m).digest()


def _sumar(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    A = (y1 - x1) * (y2 - x2) % _P
    B = (y1 + x1) * (y2 + x2) % _P
    C = 2 * t1 * t2 * _D % _P
    D = 2 * z1 * z2 % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _P, G * H % _P, F * G % _P, E * H % _P)


def _mult(s: int, p):
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            q = _sumar(q, p)
        p = _sumar(p, p)
        s >>= 1
    return q


def _x_de(y: int, signo: int):
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P)
    if x2 == 0:
        return None if signo else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _I % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != signo:
        x = _P - x
    return x


_GY = 4 * pow(5, _P - 2, _P) % _P
_GX = _x_de(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _comprimir(p) -> bytes:
    zinv = pow(p[2], _P - 2, _P)
    x, y = p[0] * zinv % _P, p[1] * zinv % _P
    return int.to_bytes(y | ((x & 1) << 255), 32, "little")


def _descomprimir(s: bytes):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    signo = y >> 255
    y &= (1 << 255) - 1
    x = _x_de(y, signo)
    return None if x is None else (x, y, 1, x * y % _P)


def _iguales(a, b) -> bool:
    return (a[0] * b[2] - b[0] * a[2]) % _P == 0 and (a[1] * b[2] - b[1] * a[2]) % _P == 0


def _secreto(privada: bytes) -> tuple[int, bytes]:
    h = _h(privada)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def publica_de(privada: bytes) -> bytes:
    a, _ = _secreto(privada)
    return _comprimir(_mult(a, _G))


def firmar(privada: bytes, msj: bytes) -> bytes:
    a, prefijo = _secreto(privada)
    A = _comprimir(_mult(a, _G))
    r = int.from_bytes(_h(prefijo + msj), "little") % _L
    R = _comprimir(_mult(r, _G))
    k = int.from_bytes(_h(R + A + msj), "little") % _L
    return R + int.to_bytes((r + k * a) % _L, 32, "little")


def verificar_firma(publica: bytes, msj: bytes, firma: bytes) -> bool:
    if len(publica) != 32 or len(firma) != 64:
        return False
    A = _descomprimir(publica)
    R = _descomprimir(firma[:32])
    if A is None or R is None:
        return False
    s = int.from_bytes(firma[32:], "little")
    if s >= _L:
        return False
    k = int.from_bytes(_h(firma[:32] + publica + msj), "little") % _L
    return _iguales(_mult(s, _G), _sumar(R, _mult(k, A)))


# ─────────────────────────── Claves de licencia ───────────────────────────
def _b32(b: bytes) -> str:
    return base64.b32encode(b).decode().rstrip("=")


def _desde_b32(t: str) -> bytes:
    t = "".join(t.split()).upper().replace("-", "")
    return base64.b32decode(t + "=" * (-len(t) % 8))


def emitir(privada: bytes, empresa: str, plan: str, vence: str, usuarios: int = 0, correo: str = "") -> str:
    """Crea una clave firmada. vence = 'AAAA-MM-DD'. usuarios = 0 → ilimitados."""
    datos = {"e": empresa.strip(), "p": plan.strip(), "v": vence, "u": int(usuarios),
             "c": correo.strip(), "f": dt.date.today().isoformat()}
    cuerpo = json.dumps(datos, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    txt = _b32(cuerpo + firmar(privada, cuerpo))
    return PREFIJO + "-".join(txt[i:i + 5] for i in range(0, len(txt), 5))


def leer_clave(clave: str, publica_hex: str | None = None) -> dict:
    """Comprueba una clave. Devuelve los datos de la licencia o lanza ValueError con un mensaje simple."""
    clave = (clave or "").strip()
    publica_hex = publica_hex or LLAVE_PUBLICA
    if not clave.upper().startswith(PREFIJO):
        raise ValueError(f"La clave debe empezar con «{PREFIJO}».")
    try:
        crudo = _desde_b32(clave[len(PREFIJO):])
    except Exception as e:  # noqa: BLE001
        raise ValueError("La clave tiene letras que no corresponden. Cópiala completa, tal como llegó.") from e
    cuerpo, firma = crudo[:-64], crudo[-64:]
    if len(crudo) <= 64 or not verificar_firma(bytes.fromhex(publica_hex), cuerpo, firma):
        raise ValueError("La clave no es válida. Revisa que esté completa o escríbenos a soporte.")
    d = json.loads(cuerpo.decode("utf-8"))
    return {"empresa": d["e"], "plan": d["p"], "vence": d["v"], "usuarios": d.get("u", 0), "correo": d.get("c", ""),
            "emitida": d.get("f", "")}


# ─────────────────────────── Estado en este computador ───────────────────────────
def carpeta_datos() -> Path:
    if os.getenv("DATALAB_DATOS"):
        p = Path(os.environ["DATALAB_DATOS"])
    elif os.getenv("APPDATA"):            # Windows: C:\Users\<persona>\AppData\Roaming\DataLab
        p = Path(os.environ["APPDATA"]) / "DataLab"
    else:
        p = Path.home() / ".datalab"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _archivo() -> Path:
    return carpeta_datos() / "licencia.json"


def _leer() -> dict:
    try:
        return json.loads(_archivo().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _escribir(d: dict) -> None:
    _archivo().write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def exigida() -> bool:
    """La licencia se exige solo en la versión instalada (el lanzador define DATALAB_EDICION=escritorio) y solo cuando
    «cobro_activo» está en true en docs/producto.json. La app en línea se usa como demostración, sin bloqueo."""
    return os.getenv("DATALAB_EDICION", "").lower() == "escritorio" and bool(producto().get("cobro_activo"))


def estado(hoy: dt.date | None = None) -> dict:
    """{'tipo': 'licencia'|'prueba'|'vencida', 'dias': días que quedan, 'datos': licencia, 'mensaje': texto}"""
    hoy = hoy or dt.date.today()
    d = _leer()
    if d.get("clave"):
        try:
            lic = leer_clave(d["clave"])
            vence = dt.date.fromisoformat(lic["vence"])
            dias = (vence - hoy).days
            if dias >= 0:
                return {"tipo": "licencia", "dias": dias, "datos": lic,
                        "mensaje": f"Licencia {lic['plan']} de {lic['empresa']}, vigente hasta el {vence:%d-%m-%Y}."}
            return {"tipo": "vencida", "dias": 0, "datos": lic,
                    "mensaje": f"La licencia de {lic['empresa']} venció el {vence:%d-%m-%Y}. Renueva para seguir."}
        except ValueError:
            pass
    if "inicio_prueba" not in d:
        d["inicio_prueba"] = hoy.isoformat()
        try:
            _escribir(d)
        except OSError:
            pass
    total = int(producto().get("prueba_dias", 14))
    usados = (hoy - dt.date.fromisoformat(d["inicio_prueba"])).days
    quedan = max(total - usados, 0)
    if quedan > 0:
        return {"tipo": "prueba", "dias": quedan, "datos": None,
                "mensaje": f"Prueba gratis: te quedan {quedan} día{'s' if quedan != 1 else ''}."}
    return {"tipo": "vencida", "dias": 0, "datos": None,
            "mensaje": "Terminó la prueba gratis. Activa una licencia para seguir usando DataCleanboard."}


def activar(clave: str) -> dict:
    lic = leer_clave(clave)
    if dt.date.fromisoformat(lic["vence"]) < dt.date.today():
        raise ValueError(f"Esta clave venció el {lic['vence']}. Pide una renovación a soporte.")
    d = _leer()
    d["clave"] = clave.strip()
    d["activada"] = dt.date.today().isoformat()
    _escribir(d)
    return lic


def quitar() -> None:
    d = _leer()
    d.pop("clave", None)
    _escribir(d)
