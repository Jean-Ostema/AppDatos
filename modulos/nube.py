"""Archivos en la nube conectados por enlace: Google Sheets, Google Drive, OneDrive/SharePoint, Dropbox, GitHub
o cualquier enlace directo a un CSV, Excel o JSON.

La app vuelve a descargar el archivo cada cierto tiempo (o con un botón) y, si cambió, recarga la tabla
aplicando de nuevo la limpieza, las transformaciones y la plantilla. Solo se lee: nunca se escribe en el archivo.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import re
import urllib.parse
import urllib.request

LIMITE_MB = 200
INTERVALOS = {"Solo con el botón": 0, "Cada 1 minuto": 1, "Cada 5 minutos": 5, "Cada 15 minutos": 15, "Cada hora": 60,
              "Cada 6 horas": 360, "Cada día": 1440}


def servicio(url: str) -> str:
    u = url.lower()
    if "docs.google.com/spreadsheets" in u:
        return "Google Sheets"
    if "drive.google.com" in u:
        return "Google Drive"
    if "1drv.ms" in u or "onedrive.live.com" in u or "sharepoint.com" in u:
        return "OneDrive / SharePoint"
    if "dropbox.com" in u:
        return "Dropbox"
    if "github.com" in u or "githubusercontent.com" in u:
        return "GitHub"
    return "Enlace directo"


def enlace_directo(url: str) -> tuple[str, str]:
    """Convierte un enlace de «compartir» en uno de descarga. Devuelve (url_directa, extensión esperada)."""
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        raise ValueError("El enlace debe empezar con https://")
    s = servicio(url)
    if s == "Google Sheets":
        m = re.search(r"/spreadsheets/d/([\w-]+)", url)
        if not m:
            if "/d/e/" in url:   # «Publicar en la web»
                base = url.split("/pub")[0]
                gid = re.search(r"gid=(\d+)", url)
                return f"{base}/pub?output=csv" + (f"&gid={gid.group(1)}" if gid else ""), "csv"
            raise ValueError("No reconozco el enlace de Google Sheets.")
        gid = re.search(r"[#&?]gid=(\d+)", url)
        return (f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv"
                + (f"&gid={gid.group(1)}" if gid else "")), "csv"
    if s == "Google Drive":
        m = re.search(r"/d/([\w-]+)", url) or re.search(r"[?&]id=([\w-]+)", url)
        if not m:
            raise ValueError("No reconozco el enlace de Google Drive.")
        return f"https://drive.google.com/uc?export=download&id={m.group(1)}", ""
    if s == "OneDrive / SharePoint":
        if "sharepoint.com" in url.lower():
            partes = urllib.parse.urlsplit(url)
            q = urllib.parse.parse_qs(partes.query)
            q["download"] = ["1"]
            return urllib.parse.urlunsplit(partes._replace(query=urllib.parse.urlencode(q, doseq=True))), ""
        token = "u!" + base64.urlsafe_b64encode(url.encode("utf-8")).decode("ascii").rstrip("=")
        return f"https://api.onedrive.com/v1.0/shares/{token}/root/content", ""
    if s == "Dropbox":
        u = re.sub(r"([?&])dl=0", r"\1dl=1", url)
        return (u if "dl=1" in u else u + ("&" if "?" in u else "?") + "dl=1"), ""
    if s == "GitHub" and "github.com" in url.lower() and "/blob/" in url:
        return url.replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/"), ""
    return url, ""


def _extension(contenido: bytes, url: str, tipo: str, esperada: str) -> str:
    if contenido[:2] == b"PK":
        return "xlsx"
    if contenido[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return "xls"
    if contenido[:4] == b"PAR1":
        return "parquet"
    if contenido[:16].startswith(b"SQLite format 3"):
        return "db"
    inicio = contenido[:200].lstrip()
    if inicio[:1] in (b"{", b"["):
        return "json"
    if inicio[:1] == b"<" or "text/html" in tipo:
        raise ValueError("El enlace devolvió una página web, no un archivo. Revisa que el archivo esté compartido como "
                         "«Cualquier persona con el enlace puede ver».")
    if esperada:
        return esperada
    m = re.search(r"\.(csv|txt|tsv|xlsx|xls|json|parquet)(\?|$)", url.lower())
    return m.group(1) if m else "csv"


def descargar(url: str, timeout=60) -> dict:
    """Descarga el archivo del enlace. Devuelve {datos, extension, url_directa, servicio, huella, fecha}."""
    directa, esperada = enlace_directo(url)
    req = urllib.request.Request(directa, headers={"User-Agent": "DataCleanboard/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (enlace que escribe el usuario)
        datos = r.read(LIMITE_MB * 1024 * 1024 + 1)
        tipo = r.headers.get("Content-Type", "") or ""
    if len(datos) > LIMITE_MB * 1024 * 1024:
        raise ValueError(f"El archivo supera {LIMITE_MB} MB.")
    if not datos:
        raise ValueError("El archivo está vacío.")
    return dict(datos=datos, extension=_extension(datos, directa, tipo.lower(), esperada), url_directa=directa,
                servicio=servicio(url), huella=hashlib.sha256(datos).hexdigest(), fecha=dt.datetime.now())


def nombre_sugerido(url: str, extension: str) -> str:
    s = servicio(url)
    ruta = urllib.parse.urlsplit(url).path.rstrip("/").split("/")[-1]
    if s in ("Google Sheets", "Google Drive", "OneDrive / SharePoint") or not ruta or len(ruta) > 60:
        base = {"Google Sheets": "hoja_google", "Google Drive": "archivo_drive", "OneDrive / SharePoint": "archivo_onedrive"}.get(s, "archivo_nube")
    else:
        base = urllib.parse.unquote(ruta).rsplit(".", 1)[0]
    return f"{base}.{extension}"


def toca_actualizar(conexion: dict, ahora: dt.datetime | None = None) -> bool:
    minutos = conexion.get("cada_min") or 0
    if not minutos:
        return False
    ahora = ahora or dt.datetime.now()
    return ahora - conexion["ultima_revision"] >= dt.timedelta(minutes=minutos)


# ─────────── Guardar las conexiones con la sesión (así se reconectan solas al volver a abrir la app) ───────────
_FECHAS = ("ultima_revision", "ultima_actualizacion")


def conexiones_a_json(conexiones: dict) -> dict:
    out = {}
    for n, c in conexiones.items():
        x = {k: (v.isoformat() if isinstance(v, dt.datetime) else v) for k, v in c.items() if k != "historial"}
        x["historial"] = [[f.isoformat() if isinstance(f, dt.datetime) else f, filas, txt] for f, filas, txt in c.get("historial", [])][-50:]
        out[n] = x
    return out


def conexiones_desde_json(datos: dict | None) -> dict:
    out = {}
    for n, x in (datos or {}).items():
        try:
            c = dict(x)
            for k in _FECHAS:
                c[k] = dt.datetime.fromisoformat(c[k]) if isinstance(c.get(k), str) else dt.datetime.now()
            c["historial"] = [(dt.datetime.fromisoformat(f), filas, txt) for f, filas, txt in x.get("historial", [])]
            out[n] = c
        except (TypeError, ValueError, KeyError):
            continue
    return out
