"""Analítica de la página web de DataCleanboard para el Panel de administración.

De dónde salen los números:
- **Visitas, páginas, origen, países, dispositivos y clics**: GoatCounter (goatcounter.com), un contador de visitas
  gratuito, sin cookies y sin datos personales. La web carga docs/analitica.js, que cuenta cada página vista y cada clic
  importante (descargar, contratar, WhatsApp, correo, redes sociales) y si la persona llegó a ver los planes o la sección
  de descarga. El panel lee esos números con la clave de la API de GoatCounter.
- **Descargas del instalador**: GitHub Releases (cuántas veces se bajó cada archivo de cada versión). GitHub solo entrega
  el total acumulado y no dice quién bajó: ahí están también las pruebas del equipo y las automáticas. Por eso el panel
  anota un punto de partida («contar desde») y muestra lo nuevo desde ese día; el historial completo se conserva. Además
  guarda una foto diaria para mostrar cuántas descargas hubo cada día.
- **Visitas al repositorio de GitHub** (opcional): la API de tráfico de GitHub, con la misma clave de «Publicar».

Lo público (el código del contador) queda en docs/producto.json → «analitica». Lo privado (la clave de la API y el
historial de descargas) queda en la carpeta privada del panel, que nunca se sube a GitHub.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

import panel as P

CREAR_CUENTA = "https://www.goatcounter.com/signup"
TIPOS_DESGLOSE = ("toprefs", "locations", "browsers", "systems", "sizes", "languages", "campaigns")
PERIODOS = {7: "Últimos 7 días", 30: "Últimos 30 días", 90: "Últimos 90 días", 365: "Últimos 12 meses"}

# Nombre claro de cada página de la web (antes del dominio propio la ruta empezaba con /AppDatos/)
PAGINAS = {"": "Portada", "index.html": "Portada", "blog.html": "Blog (artículos y noticias)",
           "nosotros.html": "Quiénes somos", "privacidad.html": "Política de privacidad",
           "terminos.html": "Términos de uso", "app": "App en línea (teléfono)", "app/index.html": "App en línea (teléfono)"}
# Clics y momentos que cuenta docs/analitica.js
EVENTOS = {
    "descarga-windows": "⬇️ Descargó para Windows", "descarga-mac-apple": "⬇️ Descargó para Mac (chip Apple)",
    "descarga-mac-intel": "⬇️ Descargó para Mac (Intel)", "descarga-otro": "⬇️ Descargó otro archivo",
    "contratar": "🛒 Pulsó «Contratar»", "contacto-whatsapp": "💬 Abrió WhatsApp", "contacto-correo": "✉️ Escribió por correo",
    "contacto-telefono": "📞 Pulsó el teléfono", "contacto-formulario": "📝 Envió el formulario de contacto",
    "quiere-probar": "👉 Pulsó «Probar» o «Descargar» (sin cuenta todavía)", "registro-entrar": "🔑 Entró a su cuenta",
    "registro-confirmado": "✅ Confirmó su correo", "registro-pago": "💳 Registró su medio de pago",
    "app-en-linea": "📱 Abrió la app en línea", "instalo-telefono": "📲 Instaló DataCleanboard en el teléfono",
    "vio-planes": "👀 Vio los planes y precios", "vio-descargar": "👀 Vio la sección de descarga",
    "vio-contacto": "👀 Vio la sección de contacto",
}
REDES = ("facebook", "instagram", "youtube", "tiktok", "linkedin", "x")
# Al crear la cuenta la web anota «registro-<plan>»; los otros «registro-…» son pasos de una cuenta que ya existe
CUENTA_NUEVA = "registro-(?!(?:entrar|confirmado|pago)$)"
# Archivos que nadie baja desde la web: la prueba automática de cada instalador nuevo baja este para revisar la actualización
AUTOMATICAS = {("v2.1.0", "DataLab_Instalador.exe")}
PASOS_EMBUDO = [("Visitas a la web", None), ("Vieron los planes", "vio-planes"),
                ("Vieron la sección de descarga", "vio-descargar"), ("Crearon su cuenta", CUENTA_NUEVA),
                ("Descargaron el instalador", "descarga-"),
                ("Pidieron contacto o contrataron", "contacto-|contratar")]
BUSCADORES = ("google", "bing", "duckduckgo", "yahoo", "ecosia", "yandex", "baidu", "brave", "startpage", "qwant")
SOCIALES = {"facebook": "Facebook", "fb.": "Facebook", "instagram": "Instagram", "linkedin": "LinkedIn", "lnkd.in": "LinkedIn",
            "t.co": "X (Twitter)", "twitter": "X (Twitter)", "x.com": "X (Twitter)", "tiktok": "TikTok", "youtube": "YouTube",
            "youtu.be": "YouTube", "whatsapp": "WhatsApp", "wa.me": "WhatsApp", "reddit": "Reddit", "pinterest": "Pinterest"}
PLATAFORMAS = {"exe": "Windows", "applesilicon": "Mac (chip Apple)", "intel": "Mac (Intel)", "dmg": "Mac"}
DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


# ─────────────────────────── Configuración ───────────────────────────
def codigo() -> str:
    """El código de GoatCounter (lo que va antes de .goatcounter.com). Es público: va en la web."""
    return str((P.producto().get("analitica") or {}).get("goatcounter") or "").strip().lower()


def guardar_codigo(usuario: str, valor: str) -> str:
    valor = valor.strip().lower()
    valor = re.sub(r"^https?://", "", valor).split(".goatcounter.com")[0].strip("/ ")
    if valor and not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,48}", valor):
        raise ValueError("El código solo lleva letras minúsculas, números y guiones, por ejemplo «datacleanboard».")
    prod = P.producto()
    prod["analitica"] = {**(prod.get("analitica") or {}), "goatcounter": valor}
    P.guardar_producto(prod)
    P.anotar(usuario, f"Configuró el contador de visitas: «{valor or '(apagado)'}»")
    return valor


def _archivo_clave():
    return P.carpeta_privada() / "analitica_clave.json"


def clave_api() -> str:
    return P._leer_json(_archivo_clave(), {}).get("token", "")


def guardar_clave_api(valor: str) -> None:
    P._escribir_json(_archivo_clave(), {"token": valor.strip()})


def configurado() -> bool:
    return bool(codigo() and clave_api())


# ─────────────────────────── GoatCounter ───────────────────────────
def _gc(ruta: str, params: dict | None = None, cod: str | None = None, tok: str | None = None) -> dict:
    cod, tok = cod or codigo(), tok if tok is not None else clave_api()
    if not cod or not tok:
        raise ValueError("Falta configurar el contador de visitas (pestaña «Configurar»).")
    q = urllib.parse.urlencode(params or {}, doseq=True)
    req = urllib.request.Request(f"https://{cod}.goatcounter.com/api/v0/{ruta}" + (f"?{q}" if q else ""),
                                 headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
                                          "User-Agent": "DataCleanboard-Panel"})
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 429 and intento < 2:          # máximo 4 consultas por segundo: espera y reintenta
                time.sleep(1.2)
                continue
            if e.code == 404 and intento < 2:          # GoatCounter falla así en el primer uso de una clave (y el primero de cada día)
                time.sleep(1.2)
                continue
            if e.code in (401, 403):
                raise ValueError("GoatCounter no aceptó la clave de la API. Revisa que la copiaste completa y que "
                                 "tiene el permiso «Read statistics».") from e
            if e.code == 400 and b"no site" in e.read():
                raise ValueError(f"No existe el contador «{cod}». Revisa el código.") from e
            raise ValueError(f"GoatCounter respondió con un error ({e.code}).") from e
        except urllib.error.URLError as e:
            raise ValueError("No hay conexión con GoatCounter. Revisa tu internet.") from e
    raise ValueError("GoatCounter está ocupado. Prueba de nuevo en un minuto.")


def _rango(inicio: dt.date, fin: dt.date) -> dict:
    """GoatCounter pide fechas redondeadas a la hora. fin incluye todo ese día."""
    return {"start": f"{inicio.isoformat()}T00:00:00Z", "end": f"{(fin + dt.timedelta(days=1)).isoformat()}T00:00:00Z"}


def probar_conexion(cod: str, tok: str) -> int:
    """Comprueba código y clave. Devuelve las visitas de los últimos 7 días."""
    hoy = dt.date.today()
    return _visitas(_gc("stats/total", _rango(hoy - dt.timedelta(days=6), hoy), cod=cod, tok=tok))


def _visitas(total: dict) -> int:
    """Solo páginas vistas: el «total» de GoatCounter suma también los clics y momentos («vio los planes»…)."""
    return max(int(total.get("total") or 0) - int(total.get("total_events") or 0), 0)


def _total(inicio: dt.date, fin: dt.date, rutas: list[str] | None = None) -> dict:
    return _gc("stats/total", {**_rango(inicio, fin), **({"include_paths": rutas} if rutas else {})})


def _hits(inicio: dt.date, fin: dt.date, maximo: int = 300) -> list[dict]:
    """Todas las rutas (páginas y clics) del período; GoatCounter las entrega de 100 en 100."""
    filas, excluir = [], []
    while len(filas) < maximo:
        d = _gc("stats/hits", {**_rango(inicio, fin), "limit": 100, **({"exclude_paths": excluir} if excluir else {})})
        nuevas = d.get("hits") or []
        filas += nuevas
        excluir += [str(h.get("path_id")) for h in nuevas]
        if not d.get("more") or not nuevas:
            break
    return filas


def _desglose(tipo: str, inicio: dt.date, fin: dt.date, rutas: list[str], maximo: int = 200) -> list[dict]:
    filas, offset = [], 0
    while len(filas) < maximo:
        d = _gc(f"stats/{tipo}", {**_rango(inicio, fin), "include_paths": rutas, "limit": 100, "offset": offset})
        nuevas = d.get("stats") or []
        filas += nuevas
        offset += len(nuevas)
        if not d.get("more") or not nuevas:
            break
    return filas


# ─────────────────────────── Nombres claros ───────────────────────────
def nombre_pagina(ruta: str, articulos: dict | None = None) -> str:
    r = str(ruta or "").strip()
    if r.startswith("http"):
        r = urllib.parse.urlparse(r).path + ("?" + urllib.parse.urlparse(r).query if "?" in r else "")
    r = re.sub(r"^/+(appdatos/)?", "", r, flags=re.I)
    base, _, query = r.partition("?")
    base = base.rstrip("/")
    articulos = articulos if articulos is not None else _titulos_articulos()
    aid = urllib.parse.parse_qs(query).get("a", [""])[0]
    if base.startswith("a/") and base.endswith(".html"):
        aid = base[2:-5]
    if aid:
        return "Artículo: " + articulos.get(aid, aid.replace("-", " ").capitalize())
    return PAGINAS.get(base, "/" + base)


def _titulos_articulos() -> dict:
    try:
        return {a["id"]: (a.get("es") or {}).get("titulo") or a["id"] for a in P.blog().get("articulos", [])}
    except Exception:  # noqa: BLE001
        return {}


def nombre_evento(clave: str) -> str:
    clave = str(clave or "").strip().lstrip("/")
    if clave in EVENTOS:
        return EVENTOS[clave]
    if clave.startswith("contratar-"):
        return f"🛒 Pulsó «Contratar» ({clave[10:].replace('-', ' ')})"
    if clave.startswith("registro-"):
        return f"🆕 Creó su cuenta ({clave[9:].replace('-', ' ')})"
    if clave.startswith("red-"):
        return f"🔗 Fue a {clave[4:].capitalize()}"
    if clave.startswith("articulo-"):
        return f"📖 Clic en un artículo ({clave[9:]})"
    return f"🖱️ {clave}"


def canal(sitio: str, esquema: str = "") -> str:
    s = str(sitio or "").lower()
    if esquema == "c" or s.startswith("utm") or "campa" in s:
        return "Campañas"
    if not s or s in ("(no data)", "(unknown)", "direct", "directo") or s.startswith("("):
        return "Directo"
    if any(b in s for b in BUSCADORES):
        return "Buscadores"
    if any(k in s for k in SOCIALES):
        return "Redes sociales"
    if "github" in s:
        return "GitHub"
    return "Otros sitios"


def nombre_sitio(sitio: str) -> str:
    s = str(sitio or "").strip()
    if not s or s.startswith("("):
        return "Directo / sin origen"
    for k, v in SOCIALES.items():
        if k in s.lower():
            return v
    return re.sub(r"^www\.", "", s)


def tipo_pantalla(nombre: str) -> str:
    n = str(nombre or "").lower()
    if "phone" in n and "tablet" not in n:
        return "Teléfono"
    if "tablet" in n or "large phone" in n:
        return "Tablet"
    if "monitor" in n or "laptop" in n or "computer" in n:
        return "Computador"
    return "Sin dato"


# ─────────────────────────── GitHub: descargas reales ───────────────────────────
def _github(ruta: str, con_clave: bool = True):
    tok = P.token() if con_clave else ""
    req = urllib.request.Request(f"https://api.github.com/{ruta}", headers={
        **({"Authorization": f"Bearer {tok}"} if tok else {}), "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "DataCleanboard-Panel"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403) and tok and con_clave and ruta.startswith(f"repos/{P.REPO}/releases"):
            return _github(ruta, con_clave=False)       # las versiones son públicas: se pueden leer sin clave
        raise ValueError(f"GitHub respondió con un error ({e.code}).") from e
    except urllib.error.URLError as e:
        raise ValueError("No hay conexión con GitHub. Revisa tu internet.") from e


def plataforma(archivo: str) -> str:
    a = str(archivo or "").lower().replace("_", "").replace("-", "")
    for k, v in PLATAFORMAS.items():
        if k in a:
            return v
    return "Otro archivo"


def descargas_por_archivo(versiones: list | None = None) -> pd.DataFrame:
    """Una fila por archivo de cada versión publicada: versión, fecha, archivo, plataforma y descargas acumuladas."""
    versiones = versiones if versiones is not None else _github(f"repos/{P.REPO}/releases?per_page=100") or []
    filas = []
    for r in versiones:
        if r.get("draft"):
            continue
        for a in r.get("assets") or []:
            filas.append({"version": r.get("tag_name", ""), "publicada": (r.get("published_at") or "")[:10],
                          "archivo": a.get("name", ""), "plataforma": plataforma(a.get("name")),
                          "descargas": int(a.get("download_count") or 0)})
    return pd.DataFrame(filas, columns=["version", "publicada", "archivo", "plataforma", "descargas"])


def _archivo_inicio():
    return P.carpeta_privada() / "analitica_inicio.json"


def inicio_descargas() -> dict:
    """Punto de partida para contar descargas: {"fecha", "archivos": {"versión/archivo": total de ese día}} (vacío si no hay)."""
    try:
        d = json.loads(_archivo_inicio().read_text(encoding="utf-8"))
        dt.date.fromisoformat(d["fecha"])
        return {"fecha": d["fecha"], "archivos": {str(k): int(v) for k, v in d["archivos"].items()}}
    except Exception:  # noqa: BLE001  (todavía no hay punto de partida)
        return {}


def marcar_inicio_descargas(df: pd.DataFrame, hoy: dt.date | None = None) -> None:
    """Desde ahora se cuenta de cero. No borra nada: solo anota cuántas descargas tenía ya cada archivo."""
    base = {f"{v}/{a}": int(n) for v, a, n in zip(df["version"], df["archivo"], df["descargas"])}
    _archivo_inicio().write_text(json.dumps({"fecha": (hoy or dt.date.today()).isoformat(), "archivos": base},
                                            ensure_ascii=False, indent=1), encoding="utf-8")


def descargas_desde_inicio(df: pd.DataFrame) -> pd.DataFrame:
    """Las descargas de cada archivo desde el punto de partida, sin las de las pruebas automáticas."""
    base = inicio_descargas().get("archivos", {})
    df = df[[(v, a) not in AUTOMATICAS for v, a in zip(df["version"], df["archivo"])]].copy()
    antes = [base.get(f"{v}/{a}", 0) for v, a in zip(df["version"], df["archivo"])]
    # Si el archivo se volvió a subir, GitHub empieza de cero: todo lo que marca es nuevo
    df["descargas"] = [n - b if n >= b else n for n, b in zip(df["descargas"], antes)]
    return df.reset_index(drop=True)


def _archivo_historial(nuevas: bool = False):
    return P.carpeta_privada() / ("analitica_descargas_nuevas.csv" if nuevas else "analitica_descargas.csv")


def guardar_foto_descargas(df: pd.DataFrame, hoy: dt.date | None = None, nuevas: bool = False) -> None:
    """Anota el total acumulado de cada plataforma de hoy (una fila por día y plataforma; reemplaza la de hoy).

    Con «nuevas», la foto es de las descargas desde el punto de partida, en su propio archivo."""
    if df.empty:
        return
    hoy = (hoy or dt.date.today()).isoformat()
    previas = [f for f in historial_crudo(nuevas) if f["fecha"] != hoy]
    for plat, total in df.groupby("plataforma")["descargas"].sum().items():
        previas.append({"fecha": hoy, "plataforma": plat, "total": int(total)})
    with _archivo_historial(nuevas).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["fecha", "plataforma", "total"])
        w.writeheader()
        w.writerows(sorted(previas, key=lambda x: (x["fecha"], x["plataforma"])))


def historial_crudo(nuevas: bool = False) -> list[dict]:
    try:
        with _archivo_historial(nuevas).open(encoding="utf-8") as f:
            return [{"fecha": r["fecha"], "plataforma": r["plataforma"], "total": int(r["total"])} for r in csv.DictReader(f)]
    except Exception:  # noqa: BLE001  (todavía no hay historial)
        return []


def descargas_por_dia(nuevas: bool = False) -> pd.DataFrame:
    """Descargas nuevas de cada día, según las fotos diarias (el primer día solo sirve de punto de partida)."""
    h = pd.DataFrame(historial_crudo(nuevas))
    if h.empty:
        return pd.DataFrame(columns=["fecha", "plataforma", "descargas"])
    t = h.pivot_table(index="fecha", columns="plataforma", values="total", aggfunc="max").sort_index().ffill().fillna(0)
    nuevas = t.diff().clip(lower=0).iloc[1:]
    return nuevas.reset_index().melt(id_vars="fecha", var_name="plataforma", value_name="descargas")


def trafico_github() -> dict:
    """Visitas y clonaciones del repositorio en GitHub (últimos 14 días). Necesita la clave de «Publicar»."""
    if not P.token():
        raise ValueError("Para ver el tráfico de GitHub, guarda la clave de acceso en la página «Publicar».")
    vistas = _github(f"repos/{P.REPO}/traffic/views") or {}
    return {
        "dias": pd.DataFrame([{"fecha": v["timestamp"][:10], "visitas": v["count"], "personas": v["uniques"]}
                              for v in vistas.get("views", [])], columns=["fecha", "visitas", "personas"]),
        "visitas": int(vistas.get("count", 0)), "personas": int(vistas.get("uniques", 0)),
        "origen": pd.DataFrame([{"sitio": r["referrer"], "visitas": r["count"], "personas": r["uniques"]}
                                for r in _github(f"repos/{P.REPO}/traffic/popular/referrers") or []],
                               columns=["sitio", "visitas", "personas"]),
        "paginas": pd.DataFrame([{"pagina": r.get("title") or r["path"], "visitas": r["count"], "personas": r["uniques"]}
                                 for r in _github(f"repos/{P.REPO}/traffic/popular/paths") or []],
                                columns=["pagina", "visitas", "personas"]),
    }


# ─────────────────────────── Armado del resumen ───────────────────────────
def _df(filas: list[dict], columnas: list[str]) -> pd.DataFrame:
    return pd.DataFrame(filas, columns=columnas)


def _por_dia(total: dict, inicio: dt.date, fin: dt.date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(visitas por día, visitas por día de la semana y hora)."""
    dias, horas = {}, []
    for s in total.get("stats") or []:
        dia = str(s.get("day", ""))[:10]
        dias[dia] = dias.get(dia, 0) + int(s.get("daily") or 0)
        try:
            ds = dt.date.fromisoformat(dia).weekday()
        except ValueError:
            continue
        for h, n in enumerate(s.get("hourly") or []):
            if n:
                horas.append({"dia_semana": ds, "hora": h, "visitas": int(n)})
    todos = pd.date_range(inicio, fin, freq="D").strftime("%Y-%m-%d")
    serie = pd.DataFrame({"fecha": todos, "visitas": [dias.get(d, 0) for d in todos]})
    calor = _df(horas, ["dia_semana", "hora", "visitas"]).groupby(["dia_semana", "hora"], as_index=False)["visitas"].sum()
    return serie, calor


def resumen(dias: int = 30, hoy: dt.date | None = None) -> dict:
    """Todo lo que muestra el dashboard, leído de GoatCounter y GitHub. Lo que no se pudo leer queda en «errores»."""
    hoy = hoy or dt.date.today()
    inicio, fin = hoy - dt.timedelta(days=dias - 1), hoy
    ant_fin = inicio - dt.timedelta(days=1)
    ant_inicio = ant_fin - dt.timedelta(days=dias - 1)
    r = {"ejemplo": False, "dias": dias, "inicio": inicio, "fin": fin, "errores": []}
    titulos = _titulos_articulos()
    if configurado():
        try:
            hits = _hits(inicio, fin)
            pags = [h for h in hits if not h.get("event")]
            evs = [h for h in hits if h.get("event")]
            # Los clics no son visitas: el total, los días y los desgloses se piden solo para las páginas
            rutas = [str(h["path_id"]) for h in pags]
            time.sleep(0.25)
            tot = _total(inicio, fin, rutas) if rutas else {}
            r["visitas"] = _visitas(tot)
            r["por_dia"], r["calor"] = _por_dia(tot, inicio, fin)
            time.sleep(0.25)
            r["visitas_anterior"] = _visitas(_total(ant_inicio, ant_fin))
            r["paginas"] = (_df([{"pagina": nombre_pagina(h.get("path"), titulos), "ruta": h.get("path"),
                                  "visitas": int(h.get("count") or 0)} for h in pags], ["pagina", "ruta", "visitas"])
                            .groupby("pagina", as_index=False).agg(visitas=("visitas", "sum"), ruta=("ruta", "first"))
                            .sort_values("visitas", ascending=False, ignore_index=True))
            r["eventos"] = _df([{"accion": nombre_evento(h.get("path")), "clave": str(h.get("path", "")).lstrip("/"),
                                 "clics": int(h.get("count") or 0)} for h in evs], ["accion", "clave", "clics"]
                               ).sort_values("clics", ascending=False, ignore_index=True)
            d = {}
            for tipo in TIPOS_DESGLOSE:
                time.sleep(0.25)
                d[tipo] = _desglose(tipo, inicio, fin, rutas) if rutas else []
            r["origen"] = _df([{"sitio": nombre_sitio(x.get("name")), "canal": canal(x.get("name"), x.get("ref_scheme", "")),
                                "visitas": int(x.get("count") or 0)} for x in d["toprefs"]], ["sitio", "canal", "visitas"])
            r["paises"] = _df([{"pais": x.get("name") or "Sin dato", "codigo": x.get("id") or "", "visitas": int(x.get("count") or 0)}
                               for x in d["locations"]], ["pais", "codigo", "visitas"])
            r["navegadores"] = _df([{"nombre": x.get("name") or "Sin dato", "visitas": int(x.get("count") or 0)}
                                    for x in d["browsers"]], ["nombre", "visitas"])
            r["sistemas"] = _df([{"nombre": x.get("name") or "Sin dato", "visitas": int(x.get("count") or 0)}
                                 for x in d["systems"]], ["nombre", "visitas"])
            r["pantallas"] = _df([{"nombre": tipo_pantalla(x.get("name")), "visitas": int(x.get("count") or 0)}
                                  for x in d["sizes"]], ["nombre", "visitas"])
            r["idiomas"] = _df([{"nombre": x.get("name") or "Sin dato", "visitas": int(x.get("count") or 0)}
                                for x in d["languages"]], ["nombre", "visitas"])
            r["campanas"] = _df([{"nombre": x.get("name") or "Sin dato", "visitas": int(x.get("count") or 0)}
                                 for x in d["campaigns"]], ["nombre", "visitas"])
        except ValueError as e:
            r["errores"].append(str(e))
    try:
        r["descargas"] = descargas_por_archivo()
        guardar_foto_descargas(r["descargas"], hoy)
        if not r["descargas"].empty:
            if not inicio_descargas():
                marcar_inicio_descargas(r["descargas"], hoy)
            r["descargas_nuevas"] = descargas_desde_inicio(r["descargas"])
            guardar_foto_descargas(r["descargas_nuevas"], hoy, nuevas=True)
    except ValueError as e:
        r["errores"].append("Descargas: " + str(e))
    r["descargas_dia"] = descargas_por_dia()
    r["descargas_inicio"] = inicio_descargas().get("fecha")
    nuevas = descargas_por_dia(nuevas=True)
    r["descargas_dia_nuevas"] = nuevas[nuevas["fecha"] > r["descargas_inicio"]] if r["descargas_inicio"] else nuevas
    return completar(r)


VACIOS = {"por_dia": ["fecha", "visitas"], "calor": ["dia_semana", "hora", "visitas"], "paginas": ["pagina", "ruta", "visitas"],
          "eventos": ["accion", "clave", "clics"], "origen": ["sitio", "canal", "visitas"], "paises": ["pais", "codigo", "visitas"],
          "navegadores": ["nombre", "visitas"], "sistemas": ["nombre", "visitas"], "pantallas": ["nombre", "visitas"],
          "idiomas": ["nombre", "visitas"], "campanas": ["nombre", "visitas"],
          "descargas": ["version", "publicada", "archivo", "plataforma", "descargas"],
          "descargas_dia": ["fecha", "plataforma", "descargas"],
          "descargas_nuevas": ["version", "publicada", "archivo", "plataforma", "descargas"],
          "descargas_dia_nuevas": ["fecha", "plataforma", "descargas"]}


def completar(r: dict) -> dict:
    """Rellena lo que falte y calcula los indicadores derivados (todo en un solo lugar, igual con datos reales o de ejemplo)."""
    for k, cols in VACIOS.items():
        if not isinstance(r.get(k), pd.DataFrame):
            r[k] = pd.DataFrame(columns=cols)
    r.setdefault("visitas", int(r["por_dia"]["visitas"].sum()) if not r["por_dia"].empty else 0)
    r.setdefault("visitas_anterior", 0)
    ev = r["eventos"]
    clics = lambda patron: int(ev.loc[ev["clave"].str.contains(patron, regex=True), "clics"].sum()) if not ev.empty else 0  # noqa: E731
    r["clics_descarga"] = clics("^descarga-")
    r["cuentas"] = clics("^" + CUENTA_NUEVA)
    r["clics_contacto"] = clics("^contacto-|^contratar")
    r["conversion"] = (r["clics_descarga"] / r["visitas"] * 100) if r["visitas"] else 0.0
    r["promedio_diario"] = r["visitas"] / max(int(r.get("dias") or 1), 1)
    r["variacion"] = ((r["visitas"] - r["visitas_anterior"]) / r["visitas_anterior"] * 100) if r["visitas_anterior"] else None
    r["descargas_total"] = int(r["descargas"]["descargas"].sum()) if not r["descargas"].empty else 0
    r["descargas_nuevas_total"] = int(r["descargas_nuevas"]["descargas"].sum()) if not r["descargas_nuevas"].empty else 0
    r.setdefault("descargas_inicio", None)
    p = r["pantallas"].groupby("nombre")["visitas"].sum() if not r["pantallas"].empty else pd.Series(dtype=float)
    r["pct_telefono"] = (p.get("Teléfono", 0) / p.sum() * 100) if p.sum() else None
    r["embudo"] = embudo(r)
    return r


def embudo(r: dict) -> pd.DataFrame:
    ev = r["eventos"]
    filas = []
    for nombre, patron in PASOS_EMBUDO:
        if patron is None:
            n = r["visitas"]
        else:
            n = int(ev.loc[ev["clave"].str.contains("^(?:" + patron + ")", regex=True), "clics"].sum()) if not ev.empty else 0
        filas.append({"paso": nombre, "personas": n})
    df = pd.DataFrame(filas)
    base = df["personas"].iloc[0] or 1
    df["pct_del_total"] = df["personas"] / base * 100
    return df


def principal(df: pd.DataFrame, col: str) -> tuple[str, float]:
    """(nombre con más visitas, % del total) de una tabla."""
    if df.empty or not df["visitas"].sum():
        return "—", 0.0
    g = df.groupby(col)["visitas"].sum().sort_values(ascending=False)
    return str(g.index[0]), float(g.iloc[0] / g.sum() * 100)


# ─────────────────────────── Datos de ejemplo ───────────────────────────
def datos_ejemplo(dias: int = 30, hoy: dt.date | None = None) -> dict:
    """Números inventados (marcados como ejemplo) para ver cómo se verá el dashboard antes de conectar el contador."""
    import numpy as np
    rng = np.random.default_rng(2026)
    hoy = hoy or dt.date.today()
    inicio = hoy - dt.timedelta(days=dias - 1)
    fechas = pd.date_range(inicio, hoy, freq="D")
    base = np.linspace(28, 46, len(fechas)) * np.where(fechas.day_of_week < 5, 1.0, 0.62)
    visitas = rng.poisson(base).astype(int)
    calor = []
    for ds in range(7):
        for h in range(24):
            forma = np.exp(-((h - 11) ** 2) / 18) + 0.8 * np.exp(-((h - 20) ** 2) / 10)
            calor.append({"dia_semana": ds, "hora": h, "visitas": int(rng.poisson(forma * (1 if ds < 5 else .6) * dias / 3))})
    total = int(visitas.sum())
    rep = lambda pares: [(n, max(1, int(total * w))) for n, w in pares]  # noqa: E731
    paginas = rep([("Portada", .52), ("Blog (artículos y noticias)", .13), ("Artículo: Limpieza de datos: por qué importa", .08),
                   ("Quiénes somos", .07), ("Artículo: KPIs para pymes", .06), ("Artículo: Valores faltantes: media, mediana o moda", .05),
                   ("App en línea (teléfono)", .04), ("Política de privacidad", .02), ("Términos de uso", .01)])
    eventos = rep([("vio-planes", .34), ("vio-descargar", .27), ("quiere-probar", .16), ("registro-prueba", .11), ("descarga-windows", .085), ("descarga-mac-apple", .02),
                   ("descarga-mac-intel", .008), ("contacto-whatsapp", .022), ("contratar-pyme", .008), ("contratar-empresa", .006),
                   ("contacto-formulario", .006), ("vio-contacto", .12), ("red-linkedin", .01), ("app-en-linea", .015)])
    origen = rep([("", .38), ("www.google.com", .27), ("linkedin.com", .13), ("l.facebook.com", .06), ("wa.me", .05),
                  ("github.com", .04), ("bing.com", .03), ("instagram.com", .02), ("utm:newsletter", .02)])
    r = {"ejemplo": True, "dias": dias, "inicio": inicio, "fin": hoy, "errores": [],
         "visitas": total, "visitas_anterior": int(total * .84),
         "por_dia": pd.DataFrame({"fecha": fechas.strftime("%Y-%m-%d"), "visitas": visitas}),
         "calor": pd.DataFrame(calor),
         "paginas": pd.DataFrame([{"pagina": n, "ruta": "", "visitas": v} for n, v in paginas]),
         "eventos": pd.DataFrame([{"accion": nombre_evento(k), "clave": k, "clics": v} for k, v in eventos]).sort_values("clics", ascending=False, ignore_index=True),
         "origen": pd.DataFrame([{"sitio": nombre_sitio(s), "canal": canal(s, "c" if s.startswith("utm") else ""), "visitas": v} for s, v in origen]),
         "paises": pd.DataFrame([{"pais": p, "codigo": c, "visitas": v} for (p, c), v in zip(
             [("Chile", "CL"), ("Peru", "PE"), ("Mexico", "MX"), ("Colombia", "CO"), ("Argentina", "AR"), ("Spain", "ES"),
              ("Brazil", "BR"), ("United States", "US")], [int(total * w) for w in (.58, .1, .08, .07, .06, .04, .04, .03)])]),
         "navegadores": pd.DataFrame(rep([("Chrome", .62), ("Safari", .19), ("Edge", .1), ("Firefox", .05), ("Samsung Internet", .04)]), columns=["nombre", "visitas"]),
         "sistemas": pd.DataFrame(rep([("Windows", .47), ("Android", .24), ("iOS", .15), ("macOS", .11), ("Linux", .03)]), columns=["nombre", "visitas"]),
         "pantallas": pd.DataFrame(rep([("Computador", .6), ("Teléfono", .36), ("Tablet", .04)]), columns=["nombre", "visitas"]),
         "idiomas": pd.DataFrame(rep([("Spanish", .82), ("English", .1), ("Portuguese", .08)]), columns=["nombre", "visitas"]),
         "campanas": pd.DataFrame(rep([("newsletter", .02), ("linkedin-post", .01)]), columns=["nombre", "visitas"]),
         "descargas": pd.DataFrame([
             {"version": "v2.0.0", "publicada": (hoy - dt.timedelta(days=20)).isoformat(), "archivo": "DataCleanboard_Instalador.exe", "plataforma": "Windows", "descargas": 146},
             {"version": "v2.0.0", "publicada": (hoy - dt.timedelta(days=20)).isoformat(), "archivo": "DataCleanboard_Mac_AppleSilicon.dmg", "plataforma": "Mac (chip Apple)", "descargas": 31},
             {"version": "v2.0.0", "publicada": (hoy - dt.timedelta(days=20)).isoformat(), "archivo": "DataCleanboard_Mac_Intel.dmg", "plataforma": "Mac (Intel)", "descargas": 9},
             {"version": "v1.0.0", "publicada": (hoy - dt.timedelta(days=60)).isoformat(), "archivo": "DataCleanboard_Instalador.exe", "plataforma": "Windows", "descargas": 88}]),
         "descargas_dia": pd.DataFrame([{"fecha": f, "plataforma": p, "descargas": int(rng.poisson(m))}
                                        for f in fechas.strftime("%Y-%m-%d") for p, m in (("Windows", 3.2), ("Mac (chip Apple)", .8), ("Mac (Intel)", .25))])}
    r["descargas_nuevas"], r["descargas_dia_nuevas"] = r["descargas"], r["descargas_dia"]
    r["descargas_inicio"] = (hoy - dt.timedelta(days=60)).isoformat()
    return completar(r)


# ─────────────────────────── Exportar ───────────────────────────
HOJAS = {"Visitas por día": "por_dia", "Páginas": "paginas", "Clics": "eventos", "Embudo": "embudo", "Origen": "origen",
         "Países": "paises", "Navegadores": "navegadores", "Sistemas": "sistemas", "Pantallas": "pantallas",
         "Idiomas": "idiomas", "Campañas": "campanas", "Descargas nuevas": "descargas_nuevas", "Descargas por versión": "descargas", "Descargas por día": "descargas_dia"}


def exportar_excel(r: dict) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame([
            {"Indicador": "Período", "Valor": f"{r['inicio']} a {r['fin']}" + (" (DATOS DE EJEMPLO)" if r.get("ejemplo") else "")},
            {"Indicador": "Visitas", "Valor": r["visitas"]},
            {"Indicador": "Visitas período anterior", "Valor": r["visitas_anterior"]},
            {"Indicador": "Promedio diario", "Valor": round(r["promedio_diario"], 1)},
            {"Indicador": "Cuentas creadas en la web", "Valor": r["cuentas"]},
            {"Indicador": "Descargas desde la web", "Valor": r["clics_descarga"]},
            {"Indicador": "Conversión a descarga (%)", "Valor": round(r["conversion"], 2)},
            {"Indicador": f"Descargas en GitHub desde el {r['descargas_inicio'] or 'inicio'}", "Valor": r["descargas_nuevas_total"]},
            {"Indicador": "Descargas en GitHub, todo el historial (incluye pruebas)", "Valor": r["descargas_total"]},
            {"Indicador": "Contactos y contratar", "Valor": r["clics_contacto"]},
        ]).to_excel(w, sheet_name="Resumen", index=False)
        for hoja, k in HOJAS.items():
            df = r.get(k)
            if isinstance(df, pd.DataFrame) and not df.empty:
                df.to_excel(w, sheet_name=hoja[:31], index=False)
    return buf.getvalue()
