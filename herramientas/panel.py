"""Lógica del Panel de administración de DataLab (solo para el dueño; NO va en el instalador).

- Usuarios del panel: usuario + contraseña guardados como «hash» PBKDF2 (la contraseña no se guarda en ninguna parte).
  Tras 5 intentos fallidos, ese usuario queda bloqueado 10 minutos.
- Contenido: docs/producto.json (precios, contacto, prueba gratis, cobro), docs/novedades.md, docs/privacidad.md y
  docs/terminos.md. Los usan la página web y la app.
- Publicar: sube los archivos cambiados a GitHub (rama main) con una clave de acceso de GitHub («token»). GitHub Pages
  actualiza la página web en 1 o 2 minutos.
- Licencias: emite claves con la llave privada de herramientas/licencias.py y lleva el registro de las emitidas.

Todo lo privado (usuarios, token, llave, registro) queda en la carpeta licencias_privado/, que nunca se sube a GitHub.
"""
from __future__ import annotations

import base64
import csv
import datetime as dt
import hashlib
import hmac
import io
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from modulos import licencia as L  # noqa: E402

REPO = "jean-ostema/appdatos"
RAMA = "main"
ARCHIVOS_WEB = ["docs/producto.json", "docs/novedades.md", "docs/privacidad.md", "docs/terminos.md"]
ROLES = {"admin": "Administrador (todo)", "editor": "Editor (solo la página web)"}
MAX_INTENTOS, BLOQUEO_MIN = 5, 10
ITERACIONES = 240_000


def carpeta_privada() -> Path:
    p = Path(os.getenv("DATALAB_PANEL_PRIVADO") or (RAIZ / "licencias_privado"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def _leer_json(ruta: Path, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001  (no existe o está dañado)
        return defecto


def _escribir_json(ruta: Path, datos) -> None:
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(ruta)


# ─────────────────────────── Usuarios del panel ───────────────────────────
def _archivo_usuarios() -> Path:
    return carpeta_privada() / "panel_usuarios.json"


def usuarios() -> dict:
    return _leer_json(_archivo_usuarios(), {})


def hay_usuarios() -> bool:
    return bool(usuarios())


def _hash(clave: str, sal: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", clave.encode("utf-8"), sal, ITERACIONES).hex()


def _normalizar(usuario: str) -> str:
    return usuario.strip().lower()


def validar_clave(clave: str) -> str | None:
    """Devuelve el problema de la contraseña, o None si sirve."""
    if len(clave) < 8:
        return "La contraseña debe tener al menos 8 caracteres."
    if clave.isdigit() or clave.isalpha():
        return "Mezcla letras y números en la contraseña."
    return None


def crear_usuario(usuario: str, clave: str, nombre: str = "", rol: str = "admin") -> None:
    u = _normalizar(usuario)
    if not u or not u.replace(".", "").replace("_", "").replace("-", "").isalnum():
        raise ValueError("El usuario solo puede tener letras, números, punto, guion o guion bajo.")
    if rol not in ROLES:
        raise ValueError("Rol desconocido.")
    problema = validar_clave(clave)
    if problema:
        raise ValueError(problema)
    todos = usuarios()
    if u in todos:
        raise ValueError(f"Ya existe el usuario «{u}».")
    sal = secrets.token_bytes(16)
    todos[u] = {"nombre": nombre.strip() or u, "rol": rol, "sal": sal.hex(), "hash": _hash(clave, sal),
                "creado": dt.date.today().isoformat(), "fallos": 0, "bloqueado_hasta": 0, "ultimo_ingreso": ""}
    _escribir_json(_archivo_usuarios(), todos)


def ingresar(usuario: str, clave: str, ahora: float | None = None) -> dict:
    """Comprueba usuario y contraseña. Devuelve los datos del usuario o lanza ValueError con un mensaje simple."""
    ahora = ahora or time.time()
    u = _normalizar(usuario)
    todos = usuarios()
    d = todos.get(u)
    if not d:
        _hash(clave, b"x" * 16)           # mismo tiempo de respuesta, exista o no el usuario
        raise ValueError("Usuario o contraseña incorrectos.")
    if d.get("bloqueado_hasta", 0) > ahora:
        minutos = int((d["bloqueado_hasta"] - ahora) // 60) + 1
        raise ValueError(f"Demasiados intentos. Espera {minutos} minuto{'s' if minutos != 1 else ''} y vuelve a probar.")
    if not hmac.compare_digest(_hash(clave, bytes.fromhex(d["sal"])), d["hash"]):
        d["fallos"] = d.get("fallos", 0) + 1
        if d["fallos"] >= MAX_INTENTOS:
            d["fallos"], d["bloqueado_hasta"] = 0, ahora + BLOQUEO_MIN * 60
        _escribir_json(_archivo_usuarios(), todos)
        raise ValueError("Usuario o contraseña incorrectos.")
    d["fallos"], d["bloqueado_hasta"] = 0, 0
    d["ultimo_ingreso"] = dt.datetime.fromtimestamp(ahora).strftime("%Y-%m-%d %H:%M")
    _escribir_json(_archivo_usuarios(), todos)
    return {"usuario": u, "nombre": d["nombre"], "rol": d["rol"]}


def cambiar_clave(usuario: str, actual: str, nueva: str) -> None:
    ingresar(usuario, actual)
    problema = validar_clave(nueva)
    if problema:
        raise ValueError(problema)
    todos = usuarios()
    sal = secrets.token_bytes(16)
    todos[_normalizar(usuario)].update(sal=sal.hex(), hash=_hash(nueva, sal))
    _escribir_json(_archivo_usuarios(), todos)


def restablecer_clave(usuario: str, nueva: str) -> None:
    """Un administrador pone una contraseña nueva a otro usuario (por ejemplo si la olvidó)."""
    problema = validar_clave(nueva)
    if problema:
        raise ValueError(problema)
    todos = usuarios()
    u = _normalizar(usuario)
    if u not in todos:
        raise ValueError("Ese usuario no existe.")
    sal = secrets.token_bytes(16)
    todos[u].update(sal=sal.hex(), hash=_hash(nueva, sal), fallos=0, bloqueado_hasta=0)
    _escribir_json(_archivo_usuarios(), todos)


def cambiar_rol(usuario: str, rol: str) -> None:
    todos = usuarios()
    u = _normalizar(usuario)
    if rol not in ROLES or u not in todos:
        raise ValueError("Usuario o rol desconocido.")
    if todos[u]["rol"] == "admin" and rol != "admin" and sum(x["rol"] == "admin" for x in todos.values()) == 1:
        raise ValueError("Debe quedar al menos un administrador.")
    todos[u]["rol"] = rol
    _escribir_json(_archivo_usuarios(), todos)


def borrar_usuario(usuario: str, quien: str) -> None:
    todos = usuarios()
    u = _normalizar(usuario)
    if u == _normalizar(quien):
        raise ValueError("No puedes borrar tu propio usuario.")
    if u not in todos:
        raise ValueError("Ese usuario no existe.")
    if todos[u]["rol"] == "admin" and sum(x["rol"] == "admin" for x in todos.values()) == 1:
        raise ValueError("Debe quedar al menos un administrador.")
    del todos[u]
    _escribir_json(_archivo_usuarios(), todos)


# ─────────────────────────── Bitácora (quién cambió qué) ───────────────────────────
def anotar(usuario: str, accion: str) -> None:
    ruta = carpeta_privada() / "panel_bitacora.csv"
    nuevo = not ruta.exists()
    with ruta.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if nuevo:
            w.writerow(["fecha", "usuario", "accion"])
        w.writerow([dt.datetime.now().strftime("%Y-%m-%d %H:%M"), usuario, accion])


def bitacora(n: int = 50) -> list[dict]:
    ruta = carpeta_privada() / "panel_bitacora.csv"
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f, delimiter=";"))
    return filas[::-1][:n]


# ─────────────────────────── Contenido de la web y de la app ───────────────────────────
def ruta_doc(rel: str) -> Path:
    return RAIZ / rel


def leer_texto(rel: str) -> str:
    try:
        return ruta_doc(rel).read_text(encoding="utf-8")
    except OSError:
        return ""


def guardar_texto(rel: str, texto: str) -> None:
    ruta_doc(rel).write_text(texto.replace("\r\n", "\n").rstrip("\n") + "\n", encoding="utf-8")


def producto() -> dict:
    return _leer_json(ruta_doc("docs/producto.json"), {})


def guardar_producto(datos: dict) -> None:
    for p in datos.get("planes", []):
        for k in ("precio_mes", "precio_anio"):
            if p.get(k) in ("", 0):
                p[k] = None
    _escribir_json(ruta_doc("docs/producto.json"), datos)


# ─────────────────────────── GitHub: publicar ───────────────────────────
def _archivo_token() -> Path:
    return carpeta_privada() / "panel_github.json"


def token() -> str:
    return os.getenv("DATALAB_GITHUB_TOKEN") or _leer_json(_archivo_token(), {}).get("token", "")


def guardar_token(valor: str) -> None:
    _escribir_json(_archivo_token(), {"token": valor.strip()})


def _api(metodo: str, ruta: str, datos: dict | None = None, tok: str | None = None):
    tok = tok if tok is not None else token()
    if not tok:
        raise ValueError("Falta la clave de acceso de GitHub. Pégala en la página «Publicar».")
    req = urllib.request.Request(
        f"https://api.github.com/{ruta}", method=metodo,
        data=json.dumps(datos).encode("utf-8") if datos is not None else None,
        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DataLab-Panel"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise ValueError("GitHub no aceptó la clave de acceso (puede haber vencido). Crea una nueva.") from e
        if e.code == 403:
            raise ValueError("La clave de acceso no tiene permiso para escribir en el repositorio.") from e
        if e.code == 404:
            raise FileNotFoundError(ruta) from e
        raise ValueError(f"GitHub respondió con un error ({e.code}).") from e
    except urllib.error.URLError as e:
        raise ValueError("No hay conexión con GitHub. Revisa tu internet.") from e


def probar_token(tok: str) -> str:
    """Comprueba que la clave sirve para escribir en el repositorio. Devuelve el usuario de GitHub."""
    repo = _api("GET", f"repos/{REPO}", tok=tok)
    if not repo.get("permissions", {}).get("push"):
        raise ValueError("La clave funciona, pero no tiene permiso de escritura en el repositorio.")
    try:
        return _api("GET", "user", tok=tok).get("login", "")
    except Exception:  # noqa: BLE001  (los tokens de un solo repositorio no siempre pueden leer el usuario)
        return ""


def remoto(rel: str) -> tuple[str, str | None]:
    """(texto publicado en GitHub, sha). Si el archivo aún no existe en GitHub: ("", None)."""
    try:
        d = _api("GET", f"repos/{REPO}/contents/{rel}?ref={RAMA}")
    except FileNotFoundError:
        return "", None
    return base64.b64decode(d.get("content", "")).decode("utf-8"), d.get("sha")


def pendientes(archivos=ARCHIVOS_WEB) -> list[dict]:
    """Archivos cuyo contenido en este computador es distinto del publicado."""
    salida = []
    for rel in archivos:
        texto, sha = remoto(rel)
        local = leer_texto(rel)
        if local.strip() != texto.strip():
            salida.append({"archivo": rel, "sha": sha, "local": local, "publicado": texto})
    return salida


def publicar(usuario: str, archivos=ARCHIVOS_WEB) -> list[str]:
    """Sube a GitHub (rama main) los archivos que cambiaron. Devuelve la lista de los publicados."""
    hechos = []
    for p in pendientes(archivos):
        cuerpo = {"message": f"Panel: actualiza {p['archivo']} (por {usuario})",
                  "content": base64.b64encode(p["local"].encode("utf-8")).decode("ascii"), "branch": RAMA}
        if p["sha"]:
            cuerpo["sha"] = p["sha"]
        _api("PUT", f"repos/{REPO}/contents/{p['archivo']}", cuerpo)
        hechos.append(p["archivo"])
    if hechos:
        anotar(usuario, "Publicó en la web: " + ", ".join(hechos))
    return hechos


def traer_publicado(usuario: str, archivos=ARCHIVOS_WEB) -> list[str]:
    """Reemplaza las copias de este computador por lo publicado en GitHub (para empezar desde lo que está en línea)."""
    hechos = []
    for rel in archivos:
        texto, sha = remoto(rel)
        if sha and texto.strip() != leer_texto(rel).strip():
            guardar_texto(rel, texto)
            hechos.append(rel)
    if hechos:
        anotar(usuario, "Trajo lo publicado: " + ", ".join(hechos))
    return hechos


def ultima_version_publicada() -> dict:
    try:
        r = _api("GET", f"repos/{REPO}/releases/latest")
        return {"version": r.get("tag_name", ""), "fecha": (r.get("published_at") or "")[:10], "url": r.get("html_url", "")}
    except FileNotFoundError:
        return {}


def publicar_version(usuario: str, version: str, notas: str) -> str:
    """Crea la versión vX.Y.Z en GitHub Releases. GitHub arma y prueba el instalador solo (unos 15 minutos)."""
    version = version.strip().lstrip("vV")
    partes = version.split(".")
    if len(partes) != 3 or not all(x.isdigit() for x in partes):
        raise ValueError("La versión debe tener la forma 2.1.0 (tres números separados por puntos).")
    if pendientes(["docs/producto.json"]):
        raise ValueError("Primero publica los cambios de la página «Publicar», para que el instalador los incluya.")
    r = _api("POST", f"repos/{REPO}/releases", {"tag_name": f"v{version}", "target_commitish": RAMA,
                                                "name": f"DataLab {version}", "body": notas})
    anotar(usuario, f"Publicó la versión {version} del instalador")
    return r.get("html_url", "")


# ─────────────────────────── Licencias ───────────────────────────
def _registro_licencias() -> Path:
    return carpeta_privada() / "licencias_emitidas.csv"


def hay_llave() -> bool:
    try:
        llave_privada()
        return True
    except ValueError:
        return False


def llave_privada() -> bytes:
    h = os.getenv("DATALAB_LLAVE_PRIVADA") or ""
    ruta = carpeta_privada() / "llave_privada.txt"
    if not h and ruta.exists():
        h = ruta.read_text(encoding="utf-8").strip()
    if not h:
        raise ValueError(f"No encuentro la llave privada en {ruta}. Sin ella no se pueden emitir licencias.")
    k = bytes.fromhex(h)
    if L.publica_de(k).hex() != L.LLAVE_PUBLICA:
        raise ValueError("La llave privada no corresponde a la de la app: las claves no serían aceptadas.")
    return k


def sumar_meses(d: dt.date, meses: int) -> dt.date:
    m = d.month - 1 + meses
    a, m = d.year + m // 12, m % 12 + 1
    for dia in (d.day, 30, 29, 28):
        try:
            return dt.date(a, m, dia)
        except ValueError:
            continue
    return d


def emitir_licencia(usuario: str, empresa: str, plan_id: str, meses: int, correo: str = "",
                    llave: bytes | None = None) -> dict:
    empresa = empresa.strip()
    if not empresa:
        raise ValueError("Escribe el nombre de la empresa.")
    planes = {p["id"]: p for p in producto().get("planes", [])}
    plan = planes.get(plan_id, {"nombre": plan_id, "usuarios": 0})
    vence = sumar_meses(dt.date.today(), int(meses)).isoformat()
    clave = L.emitir(llave or llave_privada(), empresa, plan.get("nombre", plan_id), vence, plan.get("usuarios", 0), correo.strip())
    ruta = _registro_licencias()
    nuevo = not ruta.exists()
    with ruta.open("a", encoding="utf-8") as r:
        if nuevo:
            r.write("fecha;empresa;correo;plan;vence;clave\n")
        r.write(f"{dt.date.today()};{empresa};{correo.strip()};{plan_id};{vence};{clave}\n")
    anotar(usuario, f"Emitió licencia {plan.get('nombre', plan_id)} para {empresa} hasta {vence}")
    return {"clave": clave, "empresa": empresa, "plan": plan.get("nombre", plan_id), "vence": vence}


def licencias_emitidas(hoy: dt.date | None = None) -> list[dict]:
    hoy = hoy or dt.date.today()
    ruta = _registro_licencias()
    if not ruta.exists():
        return []
    filas = []
    for f in csv.DictReader(io.StringIO(ruta.read_text(encoding="utf-8")), delimiter=";"):
        try:
            dias = (dt.date.fromisoformat(f["vence"]) - hoy).days
        except (ValueError, TypeError, KeyError):
            dias = None
        estado = "—" if dias is None else ("Vencida" if dias < 0 else ("Vence pronto" if dias <= 30 else "Vigente"))
        filas.append({**f, "dias": dias, "estado": estado})
    return filas[::-1]
