"""Cuentas de usuario con contraseña: cada persona entra con su usuario y ve solo sus datos.

Cómo funciona:
- Mientras no exista ninguna cuenta, la app se abre sin pedir contraseña (como siempre).
- En «👥 Usuarios y accesos» se crea la primera cuenta, que queda como administrador. Desde ese momento la app
  pide usuario y contraseña al abrirse.
- El administrador crea las cuentas de su equipo, cambia contraseñas, desactiva o elimina cuentas.
- Cada cuenta guarda sus datos, conexiones y envíos por separado: una persona no ve lo que cargó otra.

Seguridad: las contraseñas no se guardan, solo una huella PBKDF2-SHA256 con sal (200.000 iteraciones). Después de
5 intentos fallidos la cuenta se bloquea 5 minutos. Al ingresar se crea una llave aleatoria (cookie «datalab_ingreso»)
que dura 7 días o hasta «Cerrar sesión»; en el archivo solo queda su huella.

Los archivos viven en la carpeta de datos de DataCleanboard (variable DATALAB_DATOS o «.datalab» en la carpeta del usuario).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from pathlib import Path

COOKIE = "datalab_ingreso"
DIAS_INGRESO = 7
ITERACIONES = 200_000
MIN_CLAVE = 8
MAX_INTENTOS, BLOQUEO_MIN = 5, 5
ROLES = {"admin": "Administrador", "usuario": "Usuario"}
_USUARIO = re.compile(r"^[a-z0-9._-]{3,40}$")
_cerrojo = threading.Lock()


def carpeta_datos() -> Path:
    """Carpeta donde DataCleanboard guarda cuentas, datos por usuario y envíos programados."""
    c = Path(os.environ.get("DATALAB_DATOS") or Path.home() / ".datalab")
    c.mkdir(parents=True, exist_ok=True)
    return c


def _archivo() -> Path:
    return carpeta_datos() / "usuarios.json"


def _leer() -> dict:
    try:
        d = json.loads(_archivo().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d.setdefault("usuarios", {})
    d.setdefault("ingresos", {})
    d.setdefault("secreto", "")
    return d


def _escribir(d: dict) -> None:
    ruta = _archivo()
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, ruta)
    try:
        os.chmod(ruta, 0o600)
    except OSError:
        pass


def _ahora() -> dt.datetime:
    return dt.datetime.now().replace(microsecond=0)


def _huella(clave: str, sal: str, iteraciones: int = ITERACIONES) -> str:
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), bytes.fromhex(sal), iteraciones).hex()


def normalizar(usuario: str) -> str:
    return (usuario or "").strip().lower()


def validar_clave(clave: str) -> str | None:
    """Devuelve el problema de la contraseña, o None si sirve."""
    if len(clave or "") < MIN_CLAVE:
        return f"La contraseña debe tener al menos {MIN_CLAVE} caracteres."
    if clave.isdigit() or clave.isalpha():
        return "Usa letras y números en la contraseña."
    return None


# ─────────────────────────── consultas ───────────────────────────
def hay_cuentas() -> bool:
    return bool(_leer()["usuarios"])


def listar() -> list[dict]:
    return [dict(usuario=u, **{k: v for k, v in d.items() if k not in ("huella", "sal", "iteraciones")})
            for u, d in sorted(_leer()["usuarios"].items())]


def datos_de(usuario: str) -> dict | None:
    d = _leer()["usuarios"].get(normalizar(usuario))
    return None if d is None else dict(usuario=normalizar(usuario), **{k: v for k, v in d.items() if k not in ("huella", "sal")})


def es_admin(usuario: str | None) -> bool:
    d = datos_de(usuario or "")
    return bool(d and d.get("rol") == "admin" and d.get("activo", True))


# ─────────────────────────── altas y cambios ───────────────────────────
def crear(usuario: str, clave: str, nombre: str = "", rol: str = "usuario", correo: str = "") -> dict:
    """Crea una cuenta. La primera cuenta siempre es administrador."""
    u = normalizar(usuario)
    if not _USUARIO.match(u):
        raise ValueError("El usuario debe tener de 3 a 40 caracteres: letras sin tilde, números, punto, guion o guion bajo.")
    problema = validar_clave(clave)
    if problema:
        raise ValueError(problema)
    if rol not in ROLES:
        raise ValueError("Rol desconocido.")
    with _cerrojo:
        d = _leer()
        if u in d["usuarios"]:
            raise ValueError(f"Ya existe el usuario «{u}».")
        if not d["usuarios"]:
            rol = "admin"
        if not d["secreto"]:
            d["secreto"] = secrets.token_hex(32)
        sal = secrets.token_hex(16)
        d["usuarios"][u] = dict(nombre=nombre.strip() or u, correo=correo.strip(), rol=rol, activo=True,
                                sal=sal, huella=_huella(clave, sal), iteraciones=ITERACIONES,
                                creado=_ahora().isoformat(), ultimo_ingreso=None, fallidos=0, bloqueado_hasta=None)
        _escribir(d)
    return datos_de(u)


def cambiar_clave(usuario: str, nueva: str) -> None:
    problema = validar_clave(nueva)
    if problema:
        raise ValueError(problema)
    u = normalizar(usuario)
    with _cerrojo:
        d = _leer()
        if u not in d["usuarios"]:
            raise ValueError("No existe ese usuario.")
        sal = secrets.token_hex(16)
        d["usuarios"][u].update(sal=sal, huella=_huella(nueva, sal), iteraciones=ITERACIONES, fallidos=0, bloqueado_hasta=None)
        d["ingresos"] = {k: v for k, v in d["ingresos"].items() if v["usuario"] != u}   # cierra sus otras sesiones
        _escribir(d)


def _admins_activos(d: dict) -> list[str]:
    return [u for u, x in d["usuarios"].items() if x.get("rol") == "admin" and x.get("activo", True)]


def actualizar(usuario: str, *, nombre: str | None = None, rol: str | None = None, activo: bool | None = None,
               correo: str | None = None) -> None:
    u = normalizar(usuario)
    with _cerrojo:
        d = _leer()
        x = d["usuarios"].get(u)
        if x is None:
            raise ValueError("No existe ese usuario.")
        quedaria_sin_admin = (u in _admins_activos(d) and len(_admins_activos(d)) == 1
                              and ((rol is not None and rol != "admin") or activo is False))
        if quedaria_sin_admin:
            raise ValueError("Debe quedar al menos un administrador activo.")
        if nombre is not None:
            x["nombre"] = nombre.strip() or u
        if correo is not None:
            x["correo"] = correo.strip()
        if rol is not None:
            if rol not in ROLES:
                raise ValueError("Rol desconocido.")
            x["rol"] = rol
        if activo is not None:
            x["activo"] = bool(activo)
            if not activo:
                d["ingresos"] = {k: v for k, v in d["ingresos"].items() if v["usuario"] != u}
        _escribir(d)


def eliminar(usuario: str) -> None:
    u = normalizar(usuario)
    with _cerrojo:
        d = _leer()
        if u not in d["usuarios"]:
            return
        if u in _admins_activos(d) and len(_admins_activos(d)) == 1:
            raise ValueError("No puedes eliminar al único administrador.")
        d["usuarios"].pop(u)
        d["ingresos"] = {k: v for k, v in d["ingresos"].items() if v["usuario"] != u}
        _escribir(d)


# ─────────────────────────── ingreso ───────────────────────────
def verificar(usuario: str, clave: str) -> tuple[bool, str]:
    """Revisa usuario y contraseña. Devuelve (ok, mensaje)."""
    u = normalizar(usuario)
    with _cerrojo:
        d = _leer()
        x = d["usuarios"].get(u)
        if x is None:
            _huella(clave or "-", "00" * 16)          # mismo tiempo de respuesta exista o no el usuario
            return False, "Usuario o contraseña incorrectos."
        ahora = _ahora()
        if x.get("bloqueado_hasta") and dt.datetime.fromisoformat(x["bloqueado_hasta"]) > ahora:
            return False, f"Cuenta bloqueada por intentos fallidos. Prueba de nuevo a las {x['bloqueado_hasta'][11:16]}."
        if not x.get("activo", True):
            return False, "Esta cuenta está desactivada. Pide al administrador que la active."
        ok = hmac.compare_digest(_huella(clave or "", x["sal"], x.get("iteraciones", ITERACIONES)), x["huella"])
        if ok:
            x.update(fallidos=0, bloqueado_hasta=None, ultimo_ingreso=ahora.isoformat())
            msg = "ok"
        else:
            x["fallidos"] = x.get("fallidos", 0) + 1
            if x["fallidos"] >= MAX_INTENTOS:
                x.update(fallidos=0, bloqueado_hasta=(ahora + dt.timedelta(minutes=BLOQUEO_MIN)).isoformat())
                msg = f"Demasiados intentos. La cuenta queda bloqueada {BLOQUEO_MIN} minutos."
            else:
                msg = "Usuario o contraseña incorrectos."
        _escribir(d)
    return ok, msg


def _hash_llave(llave: str) -> str:
    return hashlib.sha256(llave.encode("utf-8")).hexdigest()


def abrir_ingreso(usuario: str, dias: int = DIAS_INGRESO) -> str:
    """Crea la llave de ingreso (va en la cookie). Solo se guarda su huella."""
    llave = secrets.token_urlsafe(32)
    with _cerrojo:
        d = _leer()
        ahora = _ahora()
        d["ingresos"] = {k: v for k, v in d["ingresos"].items() if dt.datetime.fromisoformat(v["vence"]) > ahora}
        d["ingresos"][_hash_llave(llave)] = dict(usuario=normalizar(usuario), vence=(ahora + dt.timedelta(days=dias)).isoformat())
        _escribir(d)
    return llave


def usuario_de_llave(llave: str | None) -> str | None:
    if not isinstance(llave, str) or not llave or len(llave) > 200:
        return None
    d = _leer()
    x = d["ingresos"].get(_hash_llave(llave))
    if not x or dt.datetime.fromisoformat(x["vence"]) <= _ahora():
        return None
    u = d["usuarios"].get(x["usuario"])
    return x["usuario"] if u and u.get("activo", True) else None


def cerrar_ingreso(llave: str | None) -> None:
    if not isinstance(llave, str) or not llave:
        return
    with _cerrojo:
        d = _leer()
        if d["ingresos"].pop(_hash_llave(llave), None) is not None:
            _escribir(d)


def id_sesion(usuario: str) -> str:
    """Identificador fijo de los datos guardados de una cuenta (no se puede adivinar sin el secreto del archivo)."""
    d = _leer()
    secreto = d["secreto"] or "datalab"
    return "u_" + hmac.new(secreto.encode(), normalizar(usuario).encode(), hashlib.sha256).hexdigest()[:32]
