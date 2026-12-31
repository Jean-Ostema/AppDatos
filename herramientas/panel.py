"""Lógica del Panel de administración de DataCleanboard (solo para el dueño; NO va en el instalador).

- Usuarios del panel: usuario + contraseña guardados como «hash» PBKDF2 (la contraseña no se guarda en ninguna parte).
  Tras 5 intentos fallidos, ese usuario queda bloqueado 10 minutos.
- Contenido: docs/producto.json (precios, contacto, prueba gratis, cobro), docs/novedades.md, docs/privacidad.md,
  docs/terminos.md y docs/articulos.json (artículos y noticias del blog). Los usan la página web y la app.
- Publicar: sube los archivos cambiados a GitHub (rama main) con una clave de acceso de GitHub («token»). GitHub Pages
  actualiza la página web en 1 o 2 minutos.
- Licencias: emite claves con la llave privada de herramientas/licencias.py y lleva el registro de las emitidas.
- Clientes y pagos: quién es cliente, qué plan tiene, cuánto paga, hasta cuándo pagó y quién está atrasado.

Todo lo privado (usuarios, token, llave, registro) queda en la carpeta licencias_privado/, que nunca se sube a GitHub.
"""
from __future__ import annotations

import base64
import csv
import datetime as dt
import hashlib
import hmac
import html
import io
import json
import os
import secrets
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from modulos import licencia as L  # noqa: E402
from unir_cambios import unir_archivo  # noqa: E402

REPO = "jean-ostema/appdatos"
RAMA = "main"
ARCHIVOS_WEB = ["docs/producto.json", "docs/articulos.json", "docs/nosotros.json", "docs/portada.json", "docs/novedades.md", "docs/privacidad.md", "docs/terminos.md"]
IDIOMAS = {"es": "Español", "en": "Inglés", "pt": "Portugués"}
TIPOS_ARTICULO = {"articulo": "Artículo", "noticia": "Noticia"}
ROLES = {"admin": "Administrador (todo)", "editor": "Editor (solo la página web)",
         "cobranza": "Ventas y cobranza (clientes, pagos y dashboard)"}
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
    _recordar_base(ruta)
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


def crear_usuario(usuario: str, clave: str, nombre: str = "", rol: str = "admin", **perfil) -> None:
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
    todos[u].update(_limpiar_perfil(perfil))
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
    quitar_foto(u)


# ─────────────────────────── Perfil y foto ───────────────────────────
PERFIL = {"cargo": "Cargo", "area": "Área o equipo", "correo": "Correo", "telefono": "Teléfono o WhatsApp",
          "ciudad": "Ciudad y país", "linkedin": "LinkedIn", "sitio": "Sitio web o portafolio",
          "cumpleanos": "Cumpleaños", "bio": "Sobre mí", "idioma": "Idioma preferido",
          "modo": "Modo al entrar", "inicio": "Página al entrar"}
LARGO = {"bio": 400}                      # el resto: 120 caracteres
MODOS = {"sistema": "Como mi computador", "dia": "☀️ Modo día", "noche": "🌙 Modo noche"}
IDIOMA_PERFIL = {"": "—", **IDIOMAS}
# Lo que cuenta para «perfil completo» (la foto también cuenta)
COMPLETAR = ["cargo", "area", "correo", "telefono", "ciudad", "linkedin", "bio"]
FOTO_MAX_MB = 8
FOTO_LADO = 320


def _limpiar_perfil(perfil: dict) -> dict:
    datos = {k: str(perfil.get(k) or "").strip()[:LARGO.get(k, 120)] for k in PERFIL if k in perfil}
    correo = datos.get("correo", "")
    if correo and ("@" not in correo or "." not in correo.split("@")[-1] or " " in correo):
        raise ValueError("El correo no parece válido (ej.: nombre@empresa.cl).")
    for k in ("linkedin", "sitio"):
        v = datos.get(k, "")
        if v and not v.lower().startswith(("http://", "https://")):
            v = datos[k] = "https://" + v
        if v and (" " in v or "." not in v.split("//", 1)[-1] or not v.lower().startswith("https://")):
            raise ValueError(f"El enlace de «{PERFIL[k]}» no parece válido (ej.: https://linkedin.com/in/tu-nombre).")
    if datos.get("cumpleanos"):
        try:
            dt.date.fromisoformat(datos["cumpleanos"])
        except ValueError as e:
            raise ValueError("La fecha de cumpleaños no es válida.") from e
    if datos.get("modo") and datos["modo"] not in MODOS:
        raise ValueError("Modo no válido.")
    if datos.get("idioma") and datos["idioma"] not in IDIOMA_PERFIL:
        raise ValueError("Idioma no válido.")
    return datos


def perfil(usuario: str) -> dict:
    """Nombre, rol, datos de contacto, preferencias, fechas y si tiene foto (sin la contraseña)."""
    u = _normalizar(usuario)
    d = usuarios().get(u)
    if not d:
        return {}
    return {"usuario": u, "nombre": d.get("nombre", u), "rol": d.get("rol", ""), "creado": d.get("creado", ""),
            "ultimo_ingreso": d.get("ultimo_ingreso", ""), **{k: d.get(k, "") for k in PERFIL},
            "foto": foto(u) is not None}


def completitud(pf: dict) -> tuple[int, list[str]]:
    """Porcentaje del perfil completo y lo que falta (en palabras)."""
    faltan = (["Foto"] if not pf.get("foto") else []) + [PERFIL[k] for k in COMPLETAR if not pf.get(k)]
    total = len(COMPLETAR) + 1
    return round(100 * (total - len(faltan)) / total), faltan


def actualizar_perfil(usuario: str, nombre: str | None = None, **campos) -> dict:
    todos = usuarios()
    u = _normalizar(usuario)
    if u not in todos:
        raise ValueError("Ese usuario no existe.")
    if nombre is not None:
        if not nombre.strip():
            raise ValueError("Escribe el nombre.")
        todos[u]["nombre"] = nombre.strip()[:80]
    todos[u].update(_limpiar_perfil(campos))
    _escribir_json(_archivo_usuarios(), todos)
    return perfil(u)


def _carpeta_fotos() -> Path:
    c = carpeta_privada() / "fotos"
    c.mkdir(parents=True, exist_ok=True)
    return c


def foto(usuario: str) -> Path | None:
    ruta = _carpeta_fotos() / f"{_normalizar(usuario)}.jpg"
    return ruta if ruta.exists() else None


def guardar_foto(usuario: str, datos: bytes) -> Path:
    """Recibe la imagen subida (JPG, PNG, WEBP…), la recorta cuadrada al centro, la achica y la guarda como JPG.
    Queda en la carpeta privada: nunca se sube a GitHub ni a la página web."""
    u = _normalizar(usuario)
    if u not in usuarios():
        raise ValueError("Ese usuario no existe.")
    if len(datos) > FOTO_MAX_MB * 1024 * 1024:
        raise ValueError(f"La foto pesa más de {FOTO_MAX_MB} MB. Elige una más liviana.")
    from PIL import Image, ImageOps
    try:
        img = Image.open(io.BytesIO(datos))
        img = ImageOps.exif_transpose(img)            # fotos de celular: respeta la orientación
        img = ImageOps.fit(img.convert("RGB"), (FOTO_LADO, FOTO_LADO), Image.LANCZOS)
    except Exception as e:                            # noqa: BLE001 (cualquier archivo que no sea imagen)
        raise ValueError("Ese archivo no es una imagen. Sube una foto JPG o PNG.") from e
    ruta = _carpeta_fotos() / f"{u}.jpg"
    img.save(ruta, "JPEG", quality=88)
    return ruta


def quitar_foto(usuario: str) -> None:
    ruta = foto(usuario)
    if ruta:
        ruta.unlink()


def foto_base64(usuario: str) -> str:
    ruta = foto(usuario)
    return base64.b64encode(ruta.read_bytes()).decode() if ruta else ""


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
    _recordar_base(ruta_doc(rel))
    ruta_doc(rel).write_text(texto.replace("\r\n", "\n").rstrip("\n") + "\n", encoding="utf-8")


def producto() -> dict:
    return _leer_json(ruta_doc("docs/producto.json"), {})


def guardar_producto(datos: dict) -> None:
    for p in datos.get("planes", []):
        for k in ("precio_mes", "precio_anio"):
            if p.get(k) in ("", 0):
                p[k] = None
        for k in ("pago_mes", "pago_anio"):
            p[k] = str(p.get(k) or "").strip()
    _escribir_json(ruta_doc("docs/producto.json"), datos)


# ─────────────────────────── Artículos y noticias (blog) ───────────────────────────
def blog() -> dict:
    d = _leer_json(ruta_doc("docs/articulos.json"), {})
    d.setdefault("categorias", {})
    d.setdefault("articulos", [])
    return d


def _guardar_blog(d: dict) -> None:
    d["articulos"].sort(key=lambda a: str(a.get("fecha", "")), reverse=True)
    _escribir_json(ruta_doc("docs/articulos.json"), d)


def slug(texto: str) -> str:
    """«¿Qué es la limpieza de datos?» → «que-es-la-limpieza-de-datos» (para la dirección del artículo)."""
    t = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    t = "".join(c if c.isalnum() else "-" for c in t)
    while "--" in t:
        t = t.replace("--", "-")
    return t.strip("-")[:70].strip("-")


def guardar_articulo(usuario: str, datos: dict, id_anterior: str | None = None) -> dict:
    """Crea o actualiza un artículo. datos: tipo, fecha, categoria, icono, imagen, autor, publicado, destacado,
    es/en/pt = {titulo, resumen, cuerpo}. El español es obligatorio; los otros idiomas, opcionales."""
    d = blog()
    es = datos.get("es") or {}
    if not str(es.get("titulo", "")).strip():
        raise ValueError("Escribe al menos el título en español.")
    if not str(es.get("cuerpo", "")).strip():
        raise ValueError("Escribe el texto del artículo en español.")
    if datos.get("tipo") not in TIPOS_ARTICULO:
        raise ValueError("El tipo debe ser artículo o noticia.")
    fecha = str(datos.get("fecha") or dt.date.today().isoformat())[:10]
    try:
        dt.date.fromisoformat(fecha)
    except ValueError as e:
        raise ValueError("La fecha no es válida (usa AAAA-MM-DD).") from e
    imagen = str(datos.get("imagen") or "").strip()
    if imagen and not (enlace_valido(imagen) or imagen.startswith("img/")):
        raise ValueError("La imagen debe ser un enlace que empiece con https:// (o una ruta img/…).")
    otros = [a for a in d["articulos"] if a.get("id") != id_anterior]
    base = slug(datos.get("id") or es["titulo"]) or "articulo"
    nuevo_id, n = (id_anterior if id_anterior and not datos.get("id") else base), 2
    while any(a.get("id") == nuevo_id for a in otros):
        nuevo_id, n = f"{base}-{n}", n + 1
    art = {"id": nuevo_id, "tipo": datos["tipo"], "fecha": fecha, "categoria": str(datos.get("categoria") or "").strip(),
           "icono": str(datos.get("icono") or "").strip(), "imagen": imagen,
           "autor": str(datos.get("autor") or "").strip(), "publicado": bool(datos.get("publicado", True)),
           "destacado": bool(datos.get("destacado"))}
    for k in IDIOMAS:
        x = datos.get(k) or {}
        art[k] = {c: str(x.get(c) or "").replace("\r\n", "\n").strip() for c in ("titulo", "resumen", "cuerpo")}
    if art["destacado"]:                                    # solo uno destacado a la vez
        for a in otros:
            a["destacado"] = False
    d["articulos"] = otros + [art]
    _guardar_blog(d)
    paginas_para_compartir()
    anotar(usuario, ("Editó" if id_anterior else "Creó") + f" el {TIPOS_ARTICULO[art['tipo']].lower()} «{es['titulo'].strip()}»")
    return art


def borrar_articulo(usuario: str, aid: str) -> None:
    d = blog()
    art = next((a for a in d["articulos"] if a.get("id") == aid), None)
    if not art:
        raise ValueError("Ese artículo ya no existe.")
    d["articulos"] = [a for a in d["articulos"] if a.get("id") != aid]
    _guardar_blog(d)
    paginas_para_compartir()
    anotar(usuario, f"Borró «{(art.get('es') or {}).get('titulo', aid)}»")


def _pagina_compartir(a: dict, web: str) -> str:
    """Página mínima docs/a/<id>.html: trae el título, resumen e imagen del artículo para la vista previa de LinkedIn,
    WhatsApp, X y Facebook (no ejecutan JavaScript), y lleva al lector al artículo en blog.html."""
    es = a.get("es") or {}
    e = lambda v: html.escape(str(v or ""), quote=True)  # noqa: E731
    img = a.get("imagen") if enlace_valido(a.get("imagen")) else web + (a.get("imagen") or "img/dashboard_por_pais.jpg")
    destino = f"../blog.html?a={e(a['id'])}"
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(es.get("titulo"))} · DataCleanboard</title>
<meta name="description" content="{e(es.get("resumen"))}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="DataCleanboard">
<meta property="og:title" content="{e(es.get("titulo"))}">
<meta property="og:description" content="{e(es.get("resumen"))}">
<meta property="og:url" content="{e(web)}a/{e(a['id'])}.html">
<meta property="og:image" content="{e(img)}">
<meta name="twitter:card" content="summary_large_image">
<meta http-equiv="refresh" content="0; url={destino}">
<script>location.replace("{destino}");</script>
</head>
<body><p><a href="{destino}">{e(es.get("titulo"))}</a></p></body>
</html>
"""


def paginas_para_compartir() -> list[str]:
    """Escribe docs/a/<id>.html de cada artículo publicado y borra las de artículos que ya no están."""
    web = str(producto().get("web") or "https://datacleanboard.com/").rstrip("/") + "/"
    carpeta = ruta_doc("docs/a")
    carpeta.mkdir(parents=True, exist_ok=True)
    hechos = []
    for a in blog()["articulos"]:
        if a.get("publicado", True) and a.get("id"):
            rel = f"docs/a/{a['id']}.html"
            nuevo = _pagina_compartir(a, web)
            if leer_texto(rel) != nuevo:
                ruta_doc(rel).write_text(nuevo, encoding="utf-8")
            hechos.append(rel)
    for f in carpeta.glob("*.html"):
        if f"docs/a/{f.name}" not in hechos:
            f.unlink()
    return hechos


def archivos_web() -> list[str]:
    """Lo que «Publicar» revisa y sube: los archivos fijos más la página para compartir de cada artículo."""
    return ARCHIVOS_WEB + sorted(f"docs/a/{f.name}" for f in ruta_doc("docs/a").glob("*.html"))


# ─────────────────────────── Portada: frase principal y «consultor» ───────────────────────────
def portada() -> dict:
    return _leer_json(ruta_doc("docs/portada.json"), {})


def guardar_portada(usuario: str, idioma: str, datos: dict) -> None:
    """Guarda los textos de la parte de arriba de la portada y de «Tu consultor de datos» de un idioma."""
    if idioma not in IDIOMAS:
        raise ValueError("Idioma no válido.")
    limpio = lambda v: str(v or "").replace("\r\n", "\n").strip()  # noqa: E731
    lineas = lambda v: [limpio(x) for x in (v or []) if limpio(x)]  # noqa: E731
    c = datos.get("consultor") or {}
    x = {k: limpio(datos.get(k)) for k in ("eti", "titulo", "formatos", "bajada", "boton", "demo_archivo")}
    x["demo_pasos"] = [limpio(v) for v in (datos.get("demo_pasos") or [])][:3]
    x["preguntas"] = [{"pregunta": limpio(q.get("pregunta")), "respuesta": limpio(q.get("respuesta"))}
                      for q in datos.get("preguntas") or [] if limpio(q.get("pregunta"))]
    x["consultor"] = {k: limpio(c.get(k)) for k in ("titulo", "sub", "ejemplo_titulo", "alerta", "causa", "pronostico", "nota")}
    x["consultor"].update(puntos=lineas(c.get("puntos")), consejos=lineas(c.get("consejos")))
    if idioma == "es" and not x["titulo"]:
        raise ValueError("Escribe la frase principal en español.")
    d = portada()
    d[idioma] = x
    _escribir_json(ruta_doc("docs/portada.json"), d)
    anotar(usuario, f"Editó la portada ({IDIOMAS[idioma].lower()})")


# ─────────────────────────── Quiénes somos y diferencias ───────────────────────────
CAMPOS_NOSOTROS_TEXTO = ("quienes_titulo", "quienes_texto", "que_hacemos", "que_hacemos_texto", "mision", "vision",
                         "cuando_otros", "nota_fuentes")
CAMPOS_NOSOTROS_LISTA = ("valores", "servicios", "diferencias")


def nosotros() -> dict:
    return _leer_json(ruta_doc("docs/nosotros.json"), {})


def guardar_nosotros(usuario: str, idioma: str, datos: dict) -> None:
    """Guarda los textos de «Quiénes somos» de un idioma. Las listas son [{icono, titulo, texto}]; la comparación,
    filas de 5 textos (aspecto, DataCleanboard, Power BI, Tableau, Excel). Lo vacío se descarta."""
    if idioma not in IDIOMAS:
        raise ValueError("Idioma no válido.")
    d = nosotros()
    x = {}
    for k in CAMPOS_NOSOTROS_TEXTO:
        x[k] = str(datos.get(k) or "").replace("\r\n", "\n").strip()
    for k in CAMPOS_NOSOTROS_LISTA:
        x[k] = [{c: str(i.get(c) or "").strip() for c in ("icono", "titulo", "texto")}
                for i in datos.get(k) or [] if str(i.get("titulo") or "").strip()]
    cols = [str(c or "").strip() for c in (datos.get("columnas") or [])][:5]
    x["columnas"] = (cols + [""] * 5)[:5]
    x["comparacion"] = [[str(c or "").strip() for c in (f + [""] * 5)[:5]] for f in datos.get("comparacion") or []
                        if str((f or [""])[0] or "").strip()]
    if idioma == "es" and not x["quienes_texto"]:
        raise ValueError("Escribe al menos el texto de «Quiénes somos» en español.")
    d[idioma] = x
    _escribir_json(ruta_doc("docs/nosotros.json"), d)
    anotar(usuario, f"Editó «Quiénes somos» ({IDIOMAS[idioma].lower()})")


def guardar_categorias(usuario: str, categorias: dict) -> None:
    d = blog()
    d["categorias"] = {slug(k): {i: str(v.get(i) or "").strip() for i in IDIOMAS}
                       for k, v in categorias.items() if slug(k) and str(v.get("es") or "").strip()}
    _guardar_blog(d)
    anotar(usuario, "Editó los temas del blog")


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
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DataCleanboard-Panel"})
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
        if e.code == 409:
            raise ValueError("La web cambió justo mientras publicabas. Pulsa «Publicar ahora» otra vez.") from e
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


# Qué cambió Jean y qué cambió en la web. Antes de la primera edición de un archivo se guarda cómo estaba («base»): así se
# sabe si la diferencia con lo publicado es suya, de la web o de los dos. El registro va en la carpeta del Panel, no en la
# privada, porque vale solo para esta copia. Al publicar o actualizar un archivo, su base se borra.
MIO, ATRASADO, UNIDO, CHOQUE = "mio", "atrasado", "unido", "choque"


def _archivo_bases() -> Path:
    return RAIZ / ".panel_bases.json"


def _recordar_base(ruta: Path) -> None:
    """Se llama antes de guardar un archivo: si es de la web y es su primera edición, recuerda cómo estaba."""
    try:
        rel = ruta.relative_to(RAIZ).as_posix()
    except ValueError:
        return
    if rel in ARCHIVOS_WEB:
        bases = _leer_json(_archivo_bases(), {})
        if rel not in bases:
            bases[rel] = leer_texto(rel)
            _escribir_json(_archivo_bases(), bases)


def _olvidar_base(rel: str) -> None:
    bases = _leer_json(_archivo_bases(), {})
    if bases.pop(rel, None) is not None:
        _escribir_json(_archivo_bases(), bases)


def _estuvo_publicado(texto: str) -> bool:
    """¿Este contenido exacto estuvo alguna vez en GitHub? Entonces es una copia vieja y no una edición."""
    datos = texto.encode("utf-8")
    sha = hashlib.sha1(b"blob %d\0" % len(datos) + datos).hexdigest()  # noqa: S324  (así identifica git cada archivo)
    try:
        _api("GET", f"repos/{REPO}/git/blobs/{sha}")
        return True
    except FileNotFoundError:
        return False


def pendientes(archivos=None, prefiero: dict | None = None) -> list[dict]:
    """Archivos de este computador distintos de lo publicado. «estado» dice de quién es el cambio:
    mio (solo aquí), atrasado (solo en la web), unido (los dos, y se pueden juntar) o choque (los dos cambiaron lo mismo).
    «nuevo» es lo que corresponde publicar. prefiero: {archivo: "mio" o "web"} para resolver un choque."""
    archivos = archivos_web() if archivos is None else archivos
    bases = _leer_json(_archivo_bases(), {})
    salida = []
    for rel in archivos:
        texto, sha = remoto(rel)
        local, base = leer_texto(rel), bases.get(rel)
        if local.strip() == texto.strip():
            continue
        p = {"archivo": rel, "sha": sha, "local": local, "publicado": texto, "nuevo": local, "choques": [], "estado": MIO}
        if sha is None or (base is not None and base.strip() == texto.strip()):
            pass
        elif base is not None and base.strip() == local.strip() or base is None and _estuvo_publicado(local):
            p.update(estado=ATRASADO, nuevo=texto)
        elif rel not in ARCHIVOS_WEB:                           # docs/a/: el Panel las arma a partir de los artículos
            pass
        else:
            elegido = (prefiero or {}).get(rel)
            p["nuevo"], p["choques"] = unir_archivo(rel, base, local, texto, elegido or "mio")
            p["estado"] = CHOQUE if p["choques"] and not elegido else UNIDO
        salida.append(p)
    return salida


def publicar(usuario: str, archivos=None, prefiero: dict | None = None) -> list[str]:
    """Sube a GitHub (rama main) lo que cambió aquí. Nunca sube un archivo atrasado, y si hay un choque sin resolver no sube
    nada. Devuelve la lista de los publicados."""
    lista = pendientes(archivos, prefiero)
    if choques := [p["archivo"] for p in lista if p["estado"] == CHOQUE]:
        raise ValueError("Cambió también en la web: " + ", ".join(choques) + ". Elige qué versión queda y publica de nuevo.")
    hechos = []
    for p in lista:
        rel = p["archivo"]
        if p["estado"] == ATRASADO:
            continue
        if p["nuevo"].strip() != p["publicado"].strip():
            cuerpo = {"message": f"Panel: actualiza {rel} (por {usuario})",
                      "content": base64.b64encode(p["nuevo"].encode("utf-8")).decode("ascii"), "branch": RAMA}
            if p["sha"]:
                cuerpo["sha"] = p["sha"]
            _api("PUT", f"repos/{REPO}/contents/{rel}", cuerpo)
            hechos.append(rel)
        _poner(rel, p["nuevo"])
    if hechos:
        anotar(usuario, "Publicó en la web: " + ", ".join(hechos))
    return hechos


def _poner(rel: str, texto: str) -> None:
    """Deja el archivo de este computador igual a lo publicado."""
    if leer_texto(rel).strip() != texto.strip():
        ruta_doc(rel).write_text(texto, encoding="utf-8")
    _olvidar_base(rel)


def actualizar_copia(usuario: str) -> list[str]:
    """Trae de la web solo los archivos atrasados. Lo que se editó aquí no se toca."""
    hechos = []
    for p in pendientes():
        if p["estado"] == ATRASADO:
            _poner(p["archivo"], p["publicado"])
            hechos.append(p["archivo"])
    if "docs/articulos.json" in hechos:
        paginas_para_compartir()
    if hechos:
        anotar(usuario, "Actualizó su copia: " + ", ".join(hechos))
    return hechos


def traer_publicado(usuario: str, archivos=None) -> list[str]:
    """Reemplaza las copias de este computador por lo publicado en GitHub, también lo editado sin publicar."""
    archivos = ARCHIVOS_WEB if archivos is None else archivos
    hechos = []
    for rel in archivos:
        texto, sha = remoto(rel)
        if sha and texto.strip() != leer_texto(rel).strip():
            hechos.append(rel)
        if sha:
            _poner(rel, texto)
    if "docs/articulos.json" in hechos:
        paginas_para_compartir()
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
        raise ValueError("Primero deja al día la página «Publicar» (publica tus cambios o actualiza tu copia), para que el "
                         "instalador los incluya.")
    r = _api("POST", f"repos/{REPO}/releases", {"tag_name": f"v{version}", "target_commitish": RAMA,
                                                "name": f"DataCleanboard {version}", "body": notas})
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


# ─────────────────────────── Clientes y pagos ───────────────────────────
ESTADOS_CLIENTE = ["Activo", "En prueba", "Pausado", "Cancelado"]
CICLOS = {"mensual": 1, "trimestral": 3, "semestral": 6, "anual": 12}
MEDIOS = ["Transferencia", "Tarjeta", "Efectivo", "PayPal", "Mercado Pago", "Webpay", "Otro"]


def _archivo_clientes() -> Path:
    return carpeta_privada() / "clientes.json"


def _datos_clientes() -> dict:
    d = _leer_json(_archivo_clientes(), {})
    d.setdefault("clientes", [])
    d.setdefault("pagos", [])
    return d


def _guardar_clientes(d: dict) -> None:
    _escribir_json(_archivo_clientes(), d)


def clientes() -> list[dict]:
    return _datos_clientes()["clientes"]


def pagos() -> list[dict]:
    return _datos_clientes()["pagos"]


def cliente(cid: str) -> dict | None:
    return next((c for c in clientes() if c["id"] == cid), None)


def guardar_cliente(usuario: str, datos: dict) -> dict:
    """Crea (sin id) o actualiza (con id) un cliente."""
    empresa = str(datos.get("empresa", "")).strip()
    if not empresa:
        raise ValueError("Escribe el nombre de la empresa.")
    if datos.get("ciclo", "mensual") not in CICLOS:
        raise ValueError("Ciclo de pago desconocido.")
    if datos.get("estado", "Activo") not in ESTADOS_CLIENTE:
        raise ValueError("Estado desconocido.")
    try:
        precio = float(datos.get("precio") or 0)
        inicio = dt.date.fromisoformat(str(datos.get("inicio") or dt.date.today()))
    except ValueError as e:
        raise ValueError("Revisa el precio y la fecha de inicio.") from e
    if precio < 0:
        raise ValueError("El precio no puede ser negativo.")
    d = _datos_clientes()
    limpio = {"empresa": empresa, "contacto": str(datos.get("contacto", "")).strip(),
              "correo": str(datos.get("correo", "")).strip(), "telefono": str(datos.get("telefono", "")).strip(),
              "pais": str(datos.get("pais", "")).strip(), "plan": str(datos.get("plan", "")).strip(),
              "ciclo": datos.get("ciclo", "mensual"), "precio": precio, "inicio": inicio.isoformat(),
              "estado": datos.get("estado", "Activo"), "notas": str(datos.get("notas", "")).strip()}
    if datos.get("id"):
        c = next((x for x in d["clientes"] if x["id"] == datos["id"]), None)
        if not c:
            raise ValueError("Ese cliente ya no existe.")
        c.update(limpio)
        anotar(usuario, f"Editó el cliente {empresa}")
    else:
        if any(x["empresa"].lower() == empresa.lower() for x in d["clientes"]):
            raise ValueError(f"Ya existe un cliente llamado «{empresa}».")
        c = {"id": secrets.token_hex(4), "creado": dt.date.today().isoformat(), **limpio}
        d["clientes"].append(c)
        anotar(usuario, f"Agregó el cliente {empresa}")
    _guardar_clientes(d)
    return c


def borrar_cliente(usuario: str, cid: str) -> None:
    d = _datos_clientes()
    c = next((x for x in d["clientes"] if x["id"] == cid), None)
    if not c:
        raise ValueError("Ese cliente no existe.")
    d["clientes"] = [x for x in d["clientes"] if x["id"] != cid]
    d["pagos"] = [x for x in d["pagos"] if x["cliente_id"] != cid]
    _guardar_clientes(d)
    anotar(usuario, f"Borró el cliente {c['empresa']} y sus pagos")


def registrar_pago(usuario: str, cid: str, monto: float, fecha: dt.date | str, periodos: int = 1,
                   medio: str = "Transferencia", nota: str = "") -> dict:
    """Anota un pago. «periodos» = cuántos períodos del ciclo del cliente cubre (1 mes si es mensual, 1 año si es anual)."""
    c = cliente(cid)
    if not c:
        raise ValueError("Elige un cliente.")
    try:
        monto = float(monto)
        fecha = dt.date.fromisoformat(str(fecha))
        periodos = int(periodos)
    except ValueError as e:
        raise ValueError("Revisa el monto, la fecha y los períodos.") from e
    if monto <= 0 or periodos < 0:
        raise ValueError("El monto debe ser mayor que cero.")
    d = _datos_clientes()
    pago = {"id": secrets.token_hex(4), "cliente_id": cid, "fecha": fecha.isoformat(), "monto": monto,
            "meses": periodos * CICLOS[c["ciclo"]], "medio": medio, "nota": nota.strip()}
    d["pagos"].append(pago)
    _guardar_clientes(d)
    anotar(usuario, f"Registró pago de {monto:,.0f} de {c['empresa']}".replace(",", "."))
    return pago


def marcar_comprobante(pid: str, numero: str) -> None:
    """Anota en el pago el número del comprobante enviado por correo."""
    d = _datos_clientes()
    for p in d["pagos"]:
        if p["id"] == pid:
            p["comprobante"] = numero
    _guardar_clientes(d)


def borrar_pago(usuario: str, pid: str) -> None:
    d = _datos_clientes()
    p = next((x for x in d["pagos"] if x["id"] == pid), None)
    if not p:
        raise ValueError("Ese pago no existe.")
    d["pagos"] = [x for x in d["pagos"] if x["id"] != pid]
    _guardar_clientes(d)
    c = cliente(p["cliente_id"]) or {"empresa": "?"}
    anotar(usuario, f"Borró un pago de {c['empresa']} ({p['fecha']})")


def estado_de_pago(c: dict, hoy: dt.date | None = None, todos_pagos: list[dict] | None = None) -> dict:
    """Hasta cuándo pagó el cliente, si está al día o atrasado y cuánto debe."""
    hoy = hoy or dt.date.today()
    lista = [p for p in (todos_pagos if todos_pagos is not None else pagos()) if p["cliente_id"] == c["id"]]
    meses = sum(int(p.get("meses", 0)) for p in lista)
    inicio = dt.date.fromisoformat(c["inicio"])
    hasta = sumar_meses(inicio, meses)
    ciclo = CICLOS.get(c.get("ciclo"), 1)
    pagado = sum(float(p["monto"]) for p in lista)
    ultimo = max((p["fecha"] for p in lista), default="")
    base = {"pagado_hasta": hasta.isoformat(), "total_pagado": pagado, "ultimo_pago": ultimo, "periodos_debe": 0,
            "deuda": 0.0, "dias": (hasta - hoy).days}
    if c.get("estado") != "Activo":
        return {**base, "situacion": c.get("estado", "—")}
    if hasta > hoy:
        return {**base, "situacion": "Por vencer" if (hasta - hoy).days <= 7 else "Al día"}
    debe = 0
    while sumar_meses(hasta, debe * ciclo) <= hoy:
        debe += 1
    return {**base, "situacion": "Atrasado", "periodos_debe": debe, "deuda": debe * float(c.get("precio") or 0)}


def resumen_clientes(hoy: dt.date | None = None) -> list[dict]:
    todos = pagos()
    return [{**c, **estado_de_pago(c, hoy, todos)} for c in clientes()]


def indicadores(hoy: dt.date | None = None) -> dict:
    hoy = hoy or dt.date.today()
    filas = resumen_clientes(hoy)
    activos = [f for f in filas if f["estado"] == "Activo"]
    mensual = sum(float(f["precio"] or 0) / CICLOS.get(f["ciclo"], 1) for f in activos)
    pg = pagos()
    mes = hoy.strftime("%Y-%m")
    return {
        "clientes": len(filas),
        "activos": len(activos),
        "en_prueba": sum(f["estado"] == "En prueba" for f in filas),
        "cancelados": sum(f["estado"] == "Cancelado" for f in filas),
        "al_dia": sum(f["situacion"] == "Al día" for f in activos),
        "atrasados": sum(f["situacion"] == "Atrasado" for f in activos),
        "por_vencer": sum(f["situacion"] == "Por vencer" for f in activos),
        "deuda": sum(f["deuda"] for f in activos),
        "ingreso_mensual": mensual,
        "cobrado_mes": sum(float(p["monto"]) for p in pg if p["fecha"].startswith(mes)),
        "cobrado_anio": sum(float(p["monto"]) for p in pg if p["fecha"].startswith(str(hoy.year))),
        "cobrado_total": sum(float(p["monto"]) for p in pg),
    }


def ingresos_por_mes(meses: int = 12, hoy: dt.date | None = None) -> list[dict]:
    hoy = hoy or dt.date.today()
    inicio = sumar_meses(hoy.replace(day=1), -(meses - 1))
    claves = [sumar_meses(inicio, i).strftime("%Y-%m") for i in range(meses)]
    suma = {k: 0.0 for k in claves}
    for p in pagos():
        if p["fecha"][:7] in suma:
            suma[p["fecha"][:7]] += float(p["monto"])
    return [{"mes": k, "monto": v} for k, v in suma.items()]


def mensaje_cobro(f: dict, moneda: str = "CLP") -> str:
    monto = L.precio(f.get("deuda") or f.get("precio"), moneda)
    venc = dt.date.fromisoformat(f["pagado_hasta"]).strftime("%d-%m-%Y")
    saludo = f"Hola {f['contacto']}" if f.get("contacto") else "Hola"
    if f.get("situacion") == "Atrasado":
        return (f"{saludo}, te escribimos de DataCleanboard. Tu plan {f.get('plan') or ''} de {f['empresa']} venció el {venc} "
                f"y queda pendiente {monto}. ¿Nos confirmas el pago? Si ya pagaste, envíanos el comprobante. ¡Gracias!")
    return (f"{saludo}, te escribimos de DataCleanboard. Te recordamos que tu plan {f.get('plan') or ''} de {f['empresa']} "
            f"vence el {venc}. El monto es {monto}. ¡Gracias por confiar en nosotros!")


def exportar_clientes_csv() -> bytes:
    filas = resumen_clientes()
    campos = ["empresa", "contacto", "correo", "telefono", "pais", "plan", "ciclo", "precio", "inicio", "estado",
              "situacion", "pagado_hasta", "ultimo_pago", "total_pagado", "deuda", "notas"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, campos, delimiter=";", extrasaction="ignore")
    w.writeheader()
    w.writerows(filas)
    return buf.getvalue().encode("utf-8-sig")


# ─────────────────────────── Cuentas creadas en la página web ───────────────────────────
# La web (docs/registro.html) pide crear una cuenta con los datos de la empresa antes de descargar o contratar.
# Las cuentas llegan a una planilla de Google (herramientas/registro_google.gs). Aquí se leen para hacer seguimiento.
SCRIPT_REGISTRO = Path(__file__).resolve().parent / "registro_google.gs"


def enlace_registro_valido(u: str) -> bool:
    """La dirección de la planilla de Google (Apps Script, termina en /exec) o de un formulario Formspree."""
    u = str(u or "").strip()
    return enlace_valido(u) and (u.startswith("https://script.google.com/") or u.startswith("https://formspree.io/"))


def destino_registro(prod: dict | None = None) -> str:
    prod = producto() if prod is None else prod
    return str((prod.get("registro") or {}).get("destino") or "").strip()


def _archivo_clave_registro() -> Path:
    return carpeta_privada() / "registro_clave.json"


def clave_registro() -> str:
    return os.getenv("DATALAB_REGISTRO_CLAVE") or _leer_json(_archivo_clave_registro(), {}).get("clave", "")


def guardar_clave_registro(valor: str) -> None:
    _escribir_json(_archivo_clave_registro(), {"clave": str(valor or "").strip()})


def _planilla(url: str | None, clave: str | None) -> tuple[str, str]:
    url = (url if url is not None else destino_registro()).strip()
    clave = clave if clave is not None else clave_registro()
    if not url.startswith("https://script.google.com/"):
        raise ValueError("Primero pega la dirección de la planilla de Google (termina en /exec) en «Datos, precios y contacto».")
    if not clave:
        raise ValueError("Falta la clave del panel (la misma frase que pusiste en CLAVE_PANEL del script de Google).")
    return url, clave


def _respuesta_planilla(pedido, abrir=None) -> dict:
    pedir = abrir or urllib.request.urlopen
    try:
        with pedir(pedido, timeout=60) as r:
            datos = json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ValueError(f"No se pudo conectar con la planilla de Google ({e}). Revisa tu internet.") from e
    except ValueError as e:
        raise ValueError("La planilla respondió algo inesperado. ¿Implementaste el script como «Aplicación web»?") from e
    if not datos.get("ok"):
        err = datos.get("error")
        raise ValueError("La planilla no aceptó la clave del panel. Revisa que sea igual a CLAVE_PANEL del script."
                         if err == "clave_panel" else "El cliente no tiene un correo válido." if err == "correo"
                         else f"La planilla respondió un error: {err}. ¿Actualizaste el script a la última versión?")
    return datos


def leer_planilla(url: str | None = None, clave: str | None = None, abrir=None) -> dict:
    """Cuentas, pagos y contactos de la planilla de Google: {'cuentas': [...], 'pagos': [...], 'contactos': [...] | None}.

    'contactos' es None si el script de la planilla es de una versión anterior (todavía no guarda los contactos)."""
    url, clave = _planilla(url, clave)
    from urllib.parse import urlencode
    datos = _respuesta_planilla(url + ("&" if "?" in url else "?") + urlencode({"accion": "listar", "clave": clave}), abrir)
    cuentas = []
    for c in datos.get("cuentas") or []:
        c = {k: ("" if v is None else v) for k, v in c.items() if k not in ("clave", "codigo")}
        for k in ("cobro_automatico", "novedades"):
            c[k] = c.get(k) in (True, "TRUE", "true", 1)
        c["fecha"] = str(c.get("fecha") or "")[:10]
        cuentas.append(c)
    pagos = [{**{k: ("" if v is None else v) for k, v in p.items()}, "fecha": str(p.get("fecha") or "")[:10]}
             for p in datos.get("pagos") or []]
    contactos = None
    if "contactos" in datos:
        contactos = sorted((_contacto(x) for x in datos.get("contactos") or []), key=lambda c: c["fecha"], reverse=True)
    return {"cuentas": sorted(cuentas, key=lambda c: c["fecha"], reverse=True),
            "pagos": sorted(pagos, key=lambda p: p["fecha"], reverse=True), "contactos": contactos}


# ─────────────────────────── Contactos del formulario de la web ───────────────────────────
ESTADOS_CONTACTO = ["Nuevo", "Respondido", "Es cliente", "Descartado"]


def _contacto(x: dict) -> dict:
    c = {k: ("" if v is None else str(v)) for k, v in x.items()}
    f = c.get("fecha", "")
    try:   # la planilla entrega la fecha en UTC (2026-12-31T15:28:00.000Z): se muestra en la hora de Chile
        d = dt.datetime.fromisoformat(f.replace("Z", "+00:00"))
        if d.tzinfo:
            d = d.astimezone(dt.timezone(dt.timedelta(hours=-3)))
        c["fecha"] = d.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        c["fecha"] = f[:16].replace("T", " ")
    c["estado"] = c.get("estado") or "Nuevo"
    for k in ("mensaje", "nombre", "empresa", "motivo", "telefono"):   # quita la comilla que evita fórmulas en la planilla
        if c.get(k, "").startswith("'"):
            c[k] = c[k][1:]
    return c


def traer_contactos(url: str | None = None, clave: str | None = None, abrir=None) -> list[dict] | None:
    return leer_planilla(url, clave, abrir)["contactos"]


def cambiar_contacto(cid: str, estado: str | None = None, nota: str | None = None, url: str | None = None,
                     clave: str | None = None, abrir=None) -> None:
    """Cambia el estado (Nuevo, Respondido, Es cliente, Descartado) o la nota de un contacto en la planilla."""
    if estado is not None and estado not in ESTADOS_CONTACTO:
        raise ValueError("Estado desconocido.")
    url, clave = _planilla(url, clave)
    datos = {"accion": "contacto_estado", "clave": clave, "id": str(cid),
             **({"estado": estado} if estado is not None else {}), **({"nota": nota} if nota is not None else {})}
    pedido = urllib.request.Request(url, data=json.dumps(datos).encode("utf-8"), method="POST",
                                    headers={"Content-Type": "text/plain;charset=utf-8"})
    _respuesta_planilla(pedido, abrir)


def enlace_whatsapp(telefono: str, texto: str = "") -> str:
    """wa.me con el número solo en dígitos; un celular chileno de 9 dígitos (9xxxxxxxx) recibe el 56 delante."""
    n = "".join(ch for ch in str(telefono or "") if ch.isdigit())
    if len(n) == 9 and n.startswith("9"):
        n = "56" + n
    if len(n) < 8:
        return ""
    from urllib.parse import quote
    return f"https://wa.me/{n}" + (f"?text={quote(texto)}" if texto else "")


def contacto_a_cliente(usuario: str, c: dict) -> dict:
    """Pasa un contacto del formulario a «Clientes y pagos» (en prueba, sin plan): para seguirlo y luego cobrarle."""
    notas = [f"Contacto web {c.get('id', '')}".strip(), c.get("motivo", ""), str(c.get("mensaje", ""))[:300]]
    return guardar_cliente(usuario, {
        "empresa": c.get("empresa") or c.get("nombre") or c.get("correo", ""), "contacto": c.get("nombre", ""),
        "correo": c.get("correo", ""), "telefono": c.get("telefono", ""), "pais": "", "plan": "", "ciclo": "mensual",
        "precio": 0.0, "inicio": dt.date.today().isoformat(), "estado": "En prueba",
        "notas": " · ".join(x for x in notas if x)})


def exportar_contactos_csv(contactos: list[dict]) -> bytes:
    campos = ["fecha", "estado", "nombre", "empresa", "correo", "telefono", "motivo", "mensaje", "idioma", "nota", "id"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=campos, extrasaction="ignore", delimiter=";")
    w.writeheader()
    w.writerows(contactos)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def traer_cuentas(url: str | None = None, clave: str | None = None, abrir=None) -> list[dict]:
    """Lee las cuentas de la planilla de Google. Lanza ValueError con un mensaje claro si algo falla."""
    return leer_planilla(url, clave, abrir)["cuentas"]


def enviar_comprobante(c: dict, pago: dict, moneda: str = "CLP", url: str | None = None, clave: str | None = None,
                       abrir=None) -> str:
    """Pide a la planilla de Google que envíe el comprobante de un pago al correo del cliente (con copia para ti).
    Devuelve el número de comprobante. c: el cliente; pago: el registrado en «Clientes y pagos»."""
    url, clave = _planilla(url, clave)
    correo = str(c.get("correo") or "").strip()
    if "@" not in correo:
        raise ValueError(f"«{c.get('empresa')}» no tiene correo: agrégalo en «Clientes» para enviarle el comprobante.")
    meses = int(pago.get("meses") or 0)
    detalle = f"{meses} mes(es) de servicio" if meses else ""
    if pago.get("nota"):
        detalle = (detalle + " · " if detalle else "") + str(pago["nota"])
    datos = {"accion": "comprobante", "clave": clave, "correo": correo, "empresa": c.get("empresa", ""),
             "nombre": c.get("contacto", ""), "plan": c.get("plan", ""), "monto": float(pago.get("monto") or 0),
             "moneda": moneda, "medio": pago.get("medio", ""), "fecha": pago.get("fecha", ""), "detalle": detalle,
             "id_pago": pago.get("id", "")}
    pedido = urllib.request.Request(url, data=json.dumps(datos).encode("utf-8"), method="POST",
                                    headers={"Content-Type": "text/plain;charset=utf-8"})
    return str(_respuesta_planilla(pedido, abrir).get("comprobante") or "")


def es_fila_de_prueba(f: dict) -> bool:
    """Cuenta o comprobante hecho para probar: «PRUEBA» en el nombre o un correo @example.com."""
    texto = " ".join(str(f.get(k) or "") for k in ("empresa", "nombre", "detalle")).lower()
    correos = " ".join(str(f.get(k) or "") for k in ("correo", "enviado_a")).lower()
    return "prueba" in texto or "@example." in correos


def borrar_filas_planilla(hoja: str, ids: list, url: str | None = None, clave: str | None = None, abrir=None) -> int:
    """Borra filas de la planilla de Google: hoja «cuentas» o «contactos» (por id) o «pagos» (por número de comprobante)."""
    if hoja not in ("cuentas", "pagos", "contactos"):
        raise ValueError("Hoja desconocida.")
    url, clave = _planilla(url, clave)
    datos = {"accion": "borrar", "clave": clave, "hoja": hoja, "ids": [str(i) for i in ids if str(i).strip()]}
    pedido = urllib.request.Request(url, data=json.dumps(datos).encode("utf-8"), method="POST",
                                    headers={"Content-Type": "text/plain;charset=utf-8"})
    return int(_respuesta_planilla(pedido, abrir).get("borradas") or 0)


def tipo_cambio_dolar(abrir=None) -> float:
    """Pesos chilenos por dólar (dólar observado del Banco Central, vía mindicador.cl)."""
    pedir = abrir or urllib.request.urlopen
    try:
        with pedir("https://mindicador.cl/api/dolar", timeout=20) as r:
            serie = json.loads(r.read().decode("utf-8")).get("serie") or []
        return round(float(serie[0]["valor"]), 2)
    except Exception as e:  # noqa: BLE001
        raise ValueError("No se pudo obtener el dólar de hoy. Escríbelo a mano.") from e


def situacion_cuenta(c: dict, hoy: dt.date | None = None) -> str:
    """En qué va una cuenta de la web: «Correo sin confirmar», «En prueba», «Prueba terminada», «Pagada» o «Baja».

    El plan no sirve para saberlo: el registro siempre anota uno, aunque la persona solo esté probando gratis.
    El teléfono usa la misma regla (docs/panel/panel.js).
    """
    estado = str(c.get("estado") or "")
    if estado.startswith(("Pausada", "Eliminada")):
        return "Baja"
    if estado.startswith(("Pagado", "Activa")):
        return "Pagada"
    if c.get("confirmado") not in (True, "TRUE", "true"):
        return "Correo sin confirmar"
    for campo, dias in (("fin_prueba", 0), ("fecha", 14)):      # las cuentas antiguas no tienen fin de prueba anotado
        try:
            fin = dt.date.fromisoformat(str(c.get(campo) or "")[:10]) + dt.timedelta(days=dias)
        except ValueError:
            continue
        return "En prueba" if (hoy or dt.date.today()) <= fin else "Prueba terminada"
    return "En prueba"


def cuenta_ya_es_cliente(c: dict, lista: list[dict] | None = None) -> bool:
    lista = clientes() if lista is None else lista
    correo, empresa = str(c.get("correo", "")).lower(), str(c.get("empresa", "")).lower()
    return any((correo and x.get("correo", "").lower() == correo) or x["empresa"].lower() == empresa for x in lista)


def cuenta_a_cliente(usuario: str, c: dict, prod: dict | None = None) -> dict:
    """Pasa una cuenta de la web a «Clientes y pagos» para cobrarle y hacerle seguimiento."""
    prod = producto() if prod is None else prod
    pl = next((p for p in prod.get("planes", []) if p.get("id") == c.get("plan")), None)
    anual = str(c.get("ciclo", "")).startswith("anual")
    precio = (pl.get("precio_anio") if anual else pl.get("precio_mes")) if pl else 0
    inicio = str(c.get("fecha") or "")[:10] or dt.date.today().isoformat()
    try:
        dt.date.fromisoformat(inicio)
    except ValueError:
        inicio = dt.date.today().isoformat()
    notas = [f"Cuenta web {c['id']}" if c.get("id") else "Cuenta web",
             f"RUT {c['rut']}" if c.get("rut") else "", c.get("rubro", ""), c.get("tamano", "") and f"{c['tamano']} personas",
             c.get("ciudad", ""), "quiere cobro automático" if c.get("cobro_automatico") else "",
             f"Quiere: {c['uso']}" if c.get("uso") else ""]
    return guardar_cliente(usuario, {
        "empresa": c.get("empresa", ""), "contacto": c.get("nombre", ""), "correo": c.get("correo", ""),
        "telefono": c.get("telefono", ""), "pais": c.get("pais", ""), "plan": pl.get("nombre", "") if pl else "",
        "ciclo": "anual" if anual else "mensual", "precio": float(precio or 0), "inicio": inicio, "estado": "En prueba",
        "notas": " · ".join(x for x in notas if x)})


def exportar_cuentas_csv(cuentas: list[dict]) -> bytes:
    campos = ["fecha", "id", "plan", "ciclo", "empresa", "rut", "rubro", "tamano", "pais", "ciudad", "web", "nombre", "cargo",
              "correo", "telefono", "origen", "uso", "cobro_automatico", "novedades", "estado", "ultimo_ingreso"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, campos, delimiter=";", extrasaction="ignore")
    w.writeheader()
    w.writerows(cuentas)
    return buf.getvalue().encode("utf-8-sig")


# ─────────────────────────── ¿Listo para vender? ───────────────────────────
def enlace_valido(u: str) -> bool:
    u = str(u or "").strip().lower()
    return u.startswith("https://") and "." in u[8:] and " " not in u


def lista_para_vender(prod: dict | None = None) -> list[dict]:
    """Lo que hace falta para que alguien pueda contratar DataCleanboard sin escribirte primero.

    Cada punto: {'ok': bool, 'tarea': texto, 'detalle': por qué importa, 'donde': página del panel}.
    """
    prod = producto() if prod is None else prod
    planes = prod.get("planes", [])
    con_precio = [p for p in planes if p.get("precio_mes") or p.get("precio_anio")]
    con_pago = [p for p in con_precio
                if enlace_valido(p.get("pago_mes")) or enlace_valido(p.get("pago_anio"))]
    s = prod.get("soporte") or {}
    redes = prod.get("redes") or {}
    return [
        {"ok": bool(con_precio) and len(con_precio) == len(planes), "donde": "web",
         "tarea": "Poner precio a cada plan",
         "detalle": "Sin precio la web muestra «Precio pronto» y nadie compra sin saber cuánto cuesta."},
        {"ok": bool(con_precio) and len(con_pago) == len(con_precio), "donde": "web",
         "tarea": "Pegar el enlace de pago de cada plan",
         "detalle": "Crea un enlace de pago en Mercado Pago, Flow o Stripe y pégalo en el plan: el botón «Contratar» "
                    "de la web y de la app lleva directo a pagar."},
        {"ok": bool(s.get("correo") or s.get("whatsapp")), "donde": "web",
         "tarea": "Completar el correo o WhatsApp de soporte",
         "detalle": "Es lo primero que busca un cliente antes de pagar."},
        {"ok": enlace_registro_valido(destino_registro(prod)), "donde": "web",
         "tarea": "Conectar las cuentas de la web a tu planilla de Google",
         "detalle": "Antes de descargar o contratar, cada persona crea su cuenta con los datos de su empresa. Sin la planilla "
                    "conectada esos datos no te llegan y no puedes hacerle seguimiento."},
        {"ok": enlace_valido((prod.get("contacto") or {}).get("formulario")), "donde": "web",
         "tarea": "Conectar el formulario de contacto a tu correo",
         "detalle": "Con Formspree los mensajes de la web te llegan solos, aunque la persona no tenga correo configurado."},
        {"ok": any(str(v or "").strip() for v in redes.values()), "donde": "web",
         "tarea": "Agregar al menos una red social",
         "detalle": "Da confianza: muestra que hay una empresa real detrás."},
        {"ok": hay_llave(), "donde": "lic",
         "tarea": "Tener la llave para emitir licencias en este computador",
         "detalle": "Sin la llave no puedes entregar la clave a quien paga."},
        {"ok": bool(prod.get("cobro_activo")), "donde": "app",
         "tarea": "Encender el cobro de licencias en la app",
         "detalle": "Mientras esté apagado, todos usan la app gratis aunque termine la prueba."},
        {"ok": bool(token()), "donde": "pub",
         "tarea": "Conectar GitHub para publicar",
         "detalle": "Así los cambios que haces aquí llegan a la página web."},
    ]


# ─────────────────────────── IVA ───────────────────────────
def precio_con_iva(precio, iva: dict | None) -> int:
    """Lo que paga un cliente del país: el precio tal cual (IVA incluido) o precio + IVA (modo «suma»)."""
    tasa = float((iva or {}).get("tasa") or 0)
    precio = int(precio or 0)
    if not precio or not tasa or (iva or {}).get("modo") != "suma":
        return precio
    return round(precio * (1 + tasa / 100))


def desglose_iva(total, tasa) -> tuple[int, int]:
    """(neto, iva) de un total que ya incluye el IVA."""
    total, tasa = round(float(total or 0)), float(tasa or 0)
    if not total or not tasa:
        return total, 0
    neto = round(total / (1 + tasa / 100))
    return neto, total - neto


def texto_iva(iva: dict | None, planes: list) -> str:
    """Explicación para el Panel: cuánto cobrar en Mercado Pago por cada plan."""
    tasa = float((iva or {}).get("tasa") or 0)
    if not tasa:
        return "Sin IVA: la web cobra exactamente tus precios."
    partes = []
    for pl in planes or []:
        v = precio_con_iva(pl.get("precio_mes"), iva)
        if v:
            neto, imp = desglose_iva(v, tasa)
            partes.append(f"{pl.get('nombre', pl.get('id'))}: ${v:,.0f}/mes (neto ${neto:,.0f} + IVA ${imp:,.0f})".replace(",", "."))
    modo = "La web muestra «IVA incluido»." if (iva or {}).get("modo") != "suma" else "La web suma el IVA a tus precios."
    return (f"IVA {tasa:g} %. {modo} En Mercado Pago, cada suscripción debe cobrar el total con IVA: "
            + ("; ".join(partes) if partes else "pon precios para ver los montos") + ". "
            "El comprobante separa neto e IVA. Para que sea legal emite además la boleta o factura electrónica del SII.")
