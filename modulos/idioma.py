"""Idiomas de DataCleanboard: español (original), inglés y portugués.

La app está escrita en español. Cada texto que se muestra pasa por `t()`, que busca su traducción en
`modulos/traducciones/<idioma>.json` (clave = texto en español). Las claves pueden traer huecos {0}, {1}…
para textos armados con datos («Se eliminaron {0} duplicados»): el texto se reconoce aunque cambien los números
o los nombres, y los huecos se traducen también si son textos conocidos.

Si un texto no está en el diccionario, se prueba por partes (etiquetas HTML, líneas, viñetas, negritas, emojis);
si aun así no aparece, se muestra en español. Los nombres de las columnas y tablas del usuario nunca se traducen.

`traducir_streamlit()` hace que los textos de Streamlit (títulos, botones, listas, pestañas, avisos…) pasen
solos por `t()`; los valores que devuelven los controles no cambian, así que la lógica de la app sigue en español.
"""
from __future__ import annotations

import html
import json
import re
import threading
from functools import lru_cache
from pathlib import Path

IDIOMAS = {"es": "Español", "en": "English", "pt": "Português"}
COOKIE = "datalab_idioma"
CARPETA = Path(__file__).parent / "traducciones"

_local = threading.local()      # cada sesión de Streamlit corre en su propio hilo: el idioma es por sesión


def _st() -> dict:
    d = getattr(_local, "d", None)
    if d is None:
        d = _local.d = {"idioma": "es", "protegidos": frozenset()}
    return d


# ───────────────────────── idioma actual ─────────────────────────
def fijar(idioma: str) -> str:
    _st()["idioma"] = idioma if idioma in IDIOMAS else "es"
    return _st()["idioma"]


def actual() -> str:
    return _st()["idioma"]


def proteger(nombres) -> None:
    """Nombres que son datos del usuario (columnas, tablas): se muestran tal cual, sin traducir."""
    _st()["protegidos"] = frozenset(str(n) for n in nombres if n is not None)


def desde_navegador(locale: str | None) -> str:
    """Idioma inicial según el navegador (en-US → en, pt-BR → pt); español si no es inglés ni portugués."""
    cod = (locale or "").lower()[:2]
    return cod if cod in IDIOMAS else "es"


# ───────────────────────── diccionarios ─────────────────────────
_HUECO = re.compile(r"\{(\d+)\}")
_LETRAS = re.compile(r"[A-Za-zÁÉÍÓÚáéíóúÑñÜüÇçÃãÕõÂâÊêÔôÀà]")


def _literal(plantilla: str) -> str:
    return _HUECO.sub("", plantilla).replace("{{", "{").replace("}}", "}")


def _regex(plantilla: str) -> re.Pattern:
    partes, pos, grupos = [], 0, []
    for m in _HUECO.finditer(plantilla):
        partes.append(re.escape(plantilla[pos:m.start()].replace("{{", "{").replace("}}", "}")))
        partes.append(r"(?P<h%s>.+?)" % m.group(1) if m.group(1) not in grupos else r"(?P=h%s)" % m.group(1))
        grupos.append(m.group(1))
        pos = m.end()
    partes.append(re.escape(plantilla[pos:].replace("{{", "{").replace("}}", "}")))
    return re.compile("".join(partes), re.S)


_BORDE_CLAVE = " .,;:\n"
_VACIAS = {"para", "como", "pero", "entre", "sobre", "desde", "hasta", "cada", "todo", "todos", "esta", "este", "with",
           "from", "that", "this"}


@lru_cache(maxsize=None)
def _diccionario(idioma: str) -> tuple[dict, list]:
    """(textos exactos, plantillas con huecos ordenadas de la más específica a la más general)."""
    ruta = CARPETA / f"{idioma}.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    exactos, plantillas = {}, []
    pares = [(es, otro) for es, otro in datos.items() if otro and not es.startswith("_")]
    # Trozos de frases («. El de menor peso es…», «RUT inválidos: »): también sin los signos ni espacios de los bordes
    for es, otro in list(pares):
        es2, otro2 = es.strip(_BORDE_CLAVE), otro.strip(_BORDE_CLAVE)
        if es2 != es and es2 and otro2 and es2 not in datos:
            pares.append((es2, otro2))
    for es, otro in list(pares):
        if "**" in es and "**" in otro:
            es3, otro3 = es.replace("**", ""), otro.replace("**", "")
            if es3 not in datos:
                pares.append((es3, otro3))
    vistos = set()
    for es, otro in pares:
        if es in vistos:
            continue
        vistos.add(es)
        if not _HUECO.search(es):
            exactos[es] = otro
            continue
        exactos[es] = otro                                  # para t("… {0} …", valor)
        partes = re.split(r"\{\d+\}", es)
        lit = _literal(es)
        n_letras = len(_LETRAS.findall(lit))
        anclada = len(_LETRAS.findall(partes[0])) >= 3 or len(_LETRAS.findall(partes[-1])) >= 4
        palabras = [w for w in re.findall(r"[^\W\d_]{4,}", lit) if w.lower() not in _VACIAS]
        comillas = re.search(r"«\{\d+\}»", es) and n_letras >= 4
        ambigua = re.search(r"\{\d+\}[\s*]+\{\d+\}[\s*]+\{\d+\}", es)   # «{0} {1} {2}»: no se sabe dónde corta cada hueco
        if n_letras < 3 or ambigua or not (anclada or palabras or comillas):        # «{0} de {1} por {2}» es demasiado general
            continue
        trozo = max(partes, key=len).replace("{{", "{").replace("}}", "}")
        plantillas.append((len(lit), trozo, _regex(es), otro, "\n" in lit, len(_LETRAS.findall(partes[0])) >= 4))
    plantillas.sort(key=lambda x: -x[0])
    return exactos, plantillas


def ejecutar_en(idioma: str, protegidos: frozenset, fn, *args, **kwargs):
    """Ejecuta `fn` con un idioma fijo (para archivos que se arman después, al pulsar «Descargar»)."""
    d = _st()
    antes = dict(d)
    d["idioma"], d["protegidos"] = idioma, protegidos
    try:
        return fn(*args, **kwargs)
    finally:
        d.update(antes)


def _archivo_texto(datos, archivo: str):
    if not archivo.lower().endswith((".md", ".html", ".htm", ".txt")) or _st()["idioma"] == "es":
        return datos
    if isinstance(datos, bytes):
        try:
            return t(datos.decode("utf-8")).encode("utf-8")
        except UnicodeDecodeError:
            return datos
    return t(datos) if isinstance(datos, str) else datos


def texto_de_archivo(datos, archivo: str):
    """Markdown y HTML que se descargan: su texto se traduce (el código y los datos no)."""
    if callable(datos):
        return lambda *a, **k: _archivo_texto(datos(*a, **k), archivo)
    return _archivo_texto(datos, archivo)


def diferido(fn):
    """Envuelve una función que se ejecutará más tarde para que use el idioma de ahora."""
    d = dict(_st())
    return lambda *a, **k: ejecutar_en(d["idioma"], d["protegidos"], fn, *a, **k)


def recargar() -> None:
    _diccionario.cache_clear()
    _traducir.cache_clear()


# ───────────────────────── traducción ─────────────────────────
_ETIQUETA = re.compile(r"(<style\b.*?</style>|<script\b.*?</script>|<[^>]+>)", re.S | re.I)
_BORDES = re.compile(r"^([\s\W_]*)(.*?)([\s\W_]*)$", re.S)   # emojis, viñetas, **, :, … alrededor del texto
_MARCAS_MD = re.compile(r"^(\s*(?:#{1,6}\s+|[-*+]\s+|\d+[.)]\s+|>\s*)*)(.*)$", re.S)


_NUMERO = re.compile(r"^([+\-−]?)(\d{1,3}(?:\.\d{3})+|\d+)(,\d+)?(\s?%)?$")


_NUM_SUELTO = re.compile(r"(?<![\w.,])\d{1,3}(?:\.\d{3})+(?:,\d+)?(?![\w.,]\d)|(?<![\w.,])\d+,\d+(?![\w.,]\d)")


def numero(valor: str, idioma: str | None = None) -> str:
    """«1.234,5» (formato chileno) → «1,234.5» en inglés. En español y portugués queda igual."""
    if (idioma or _st()["idioma"]) != "en" or not isinstance(valor, str):
        return valor
    m = _NUMERO.match(valor.strip())
    if not m or ("." not in valor and "," not in valor):
        return valor
    signo, entero, dec, pct_ = m.groups()
    return valor.replace(valor.strip(), signo + entero.replace(".", ",") + (dec or "").replace(",", ".") + (pct_ or ""))


def _hueco(valor: str, idioma: str, prot: frozenset) -> str:
    if not _LETRAS.search(valor):                            # también dentro de **…**: «**150.608**»
        return _NUM_SUELTO.sub(lambda m: numero(m.group(0), idioma), valor) if idioma == "en" else valor
    if "/mes)" in valor:                                     # «Cliente A (2.757/mes), Cliente B (1.324/mes)»
        mes = {"en": "month", "pt": "mês"}.get(idioma, "mes")
        valor = re.sub(r"\(([\d.,]+)/mes\)", lambda m: f"({numero(m.group(1), idioma)}/{mes})", valor)
    r = _traducir(valor, idioma, prot)
    if r == valor and idioma in _CONJ:                       # lista de datos «Medium, Small y Large» → «… and Large»
        lista = _partir_lista(valor)
        if lista and all(len(x) <= 40 for x in lista[::2]):
            y_, o_ = _CONJ[idioma]
            r = "".join((y_ if x == " y " else o_ if x == " o " else x) if i % 2 else numero(x, idioma)
                        for i, x in enumerate(lista))
    return r


def _exacto_o_plantilla(s: str, idioma: str, prot: frozenset = frozenset()) -> str | None:
    exactos, plantillas = _diccionario(idioma)
    if s in exactos:
        return exactos[s]
    varias = "\n" in s
    for largo, trozo, rx, otro, con_salto, al_inicio in plantillas:
        if con_salto != varias or (trozo and trozo not in s):
            continue
        m = rx.fullmatch(s)
        if m:
            trozo_lit = _HUECO.sub("", otro)
            valores = {k[1:]: v for k, v in m.groupdict().items()}
            if not all(_equilibrado(v, al_inicio) for v in valores.values()):   # un hueco no puede cortar un paréntesis
                continue
            if not al_inicio and any(sep_ in v and sep_ not in trozo_lit for v in valores.values()
                                   for sep_ in (" · ", ". ", ": ", " • ", " — ", " ✔ ")):
                continue                                                         # se tragó otra frase
            if any(v.count("`") % 2 or ("`" in v and "`{" in otro) for v in valores.values()):
                continue
            if not al_inicio and sum(len(v) for v in valores.values()) > max(80, 5 * largo):   # «se tragó» un texto largo
                continue
            try:
                return _HUECO.sub(lambda h: _hueco(valores.get(h.group(1), ""), idioma, prot), otro)
            except Exception:  # noqa: BLE001
                return None
    return None


def _equilibrado(v: str, negritas: bool = True) -> bool:
    """El valor de un hueco no puede cortar un paréntesis, unas comillas «» o una negrita."""
    if v.count("**") % 2 or (not negritas and "**" in v):
        return False
    prof = 0
    for c in v:
        if c in "(«[":
            prof += 1
        elif c in ")»]":
            prof -= 1
            if prof < 0:
                return False
    return prof == 0


_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
          "diciembre"]
_DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_NOMBRES = {"en": (["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                    "November", "December"], ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]),
            "pt": (["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
                    "novembro", "dezembro"], ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira",
                                              "sábado", "domingo"])}
_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
_CORTOS_OTRO = {"en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
                "pt": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]}
_PALABRA_FECHA = re.compile(r"\b(" + "|".join(_MESES + _DIAS + _CORTOS) + r")\b\.?", re.I)
_SOLO_FECHA = re.compile(r"^(?:[\s\d,.;:/·\-–()]*\b(?:" + "|".join(_MESES + _DIAS + _CORTOS) + r")\b\.?)+[\s\d,.;:/·\-–()]*$", re.I)


def _fechas(s: str, idioma: str) -> str | None:
    """«junio 2005», «noviembre, octubre, mayo», «lunes», «ene 2024» → nombres en el otro idioma."""
    if idioma not in _NOMBRES or not _SOLO_FECHA.match(s):
        return None
    meses, dias = _NOMBRES[idioma]

    def cambio(m):
        w = m.group(1)
        lw = w.lower()
        if lw in _MESES:
            r = meses[_MESES.index(lw)]
        elif lw in _DIAS:
            r = dias[_DIAS.index(lw)]
        else:
            r = _CORTOS_OTRO[idioma][_CORTOS.index(lw)]
        if w[:1].isupper():
            r = r[:1].upper() + r[1:]
        return r + (m.group(0)[len(w):])
    s = _PALABRA_FECHA.sub(cambio, s)
    return _NUM_SUELTO.sub(lambda m: numero(m.group(0), idioma), s) if idioma == "en" else s     # «abril 2005: 261.633»


def _espacios(p: str, idioma: str, prot: frozenset) -> str:
    """Traduce un trozo conservando los espacios de los bordes."""
    n = p.strip()
    i = p.index(n[0]) if n else 0
    return p[:i] + _traducir(n, idioma, prot) + p[i + len(n):]


_EN_LINEA = re.compile(r"</?(?:b|strong)>", re.I)
_BLOQUE = re.compile(r"(<style\b.*?</style>|<script\b.*?</script>|<(?!/?(?:b|strong)>)[^>]+>)", re.S | re.I)
_CONJ = {"en": (" and ", " or "), "pt": (" e ", " ou ")}
_NUM_A = re.compile(r"^(-?\d[\d.,]*) a (-?\d[\d.,]*)$")
_CON_ANIO = re.compile(r"^([^\W\d][^\d]{1,40}) ((?:19|20)\d\d)$")
_CANTIDAD = re.compile(r"^([\d.,]+|%\{[^}]+\}) registros((?: \(%\{percent\}\))?)$")   # «120 registros»
_Y_MAS = re.compile(r"^… y ([\d.,]+) más$")
_FECHA_A = re.compile(r"^(\d{1,4}[-/]\d{1,2}[-/]\d{1,4}) a (\d{1,4}[-/]\d{1,2}[-/]\d{1,4})(?= \(|$)")   # «06-01-2003 a 31-05-2005»
_NUM_DE = re.compile(r"^(\d[\d.,]*) de (\d[\d.,]*)$")


def _bordes(s: str, idioma: str, prot: frozenset) -> str | None:
    """Prueba el texto sin emojis, viñetas, signos o espacios al comienzo y/o al final."""
    m = _BORDES.match(s)
    if not m or not m.group(2) or not (m.group(1) or m.group(3)):
        return None
    g1, g3 = m.group(1), m.group(3)
    for i in range(len(g1) + 1):
        for j in range(len(g3) + 1):
            if i == 0 and j == 0:
                continue
            nucleo = s[i:len(s) - j]
            if not nucleo.strip() or not _equilibrado(nucleo):
                continue
            r = _exacto_o_plantilla(nucleo, idioma, prot) or _fechas(nucleo, idioma)
            if r is not None:
                return s[:i] + r + s[len(s) - j:]
    nucleo = m.group(2)
    if not _equilibrado(nucleo):
        return None
    r2 = _traducir(nucleo, idioma, prot)
    return (g1 + r2 + g3) if r2 != nucleo else None


def _partir(s: str, sep: str) -> list[str]:
    """Corta `s` en `sep` solo fuera de paréntesis, comillas «» y corchetes."""
    trozos, actual, prof, i = [], "", 0, 0
    while i < len(s):
        c = s[i]
        if prof == 0 and s.startswith(sep, i):
            trozos.append(actual)
            actual = ""
            i += len(sep)
            continue
        if c in "(«[":
            prof += 1
        elif c in ")»]":
            prof = max(0, prof - 1)
        actual += c
        i += 1
    trozos.append(actual)
    return trozos


def _partir_lista(s: str) -> list[str] | None:
    """«A, B y C» → [A, ", ", B, " y ", C], sin cortar dentro de paréntesis, comillas «» o negritas."""
    trozos, actual, prof, i = [], "", 0, 0
    while i < len(s):
        c = s[i]
        if c in "(«[":
            prof += 1
        elif c in ")»]":
            prof = max(0, prof - 1)
        if prof == 0:
            for sep in (", ", " y ", " o "):
                if s.startswith(sep, i):
                    trozos += [actual, sep]
                    actual = ""
                    i += len(sep)
                    break
            else:
                actual += c
                i += 1
            continue
        actual += c
        i += 1
    trozos.append(actual)
    return trozos if len(trozos) > 1 else None


def _oraciones(trozos: tuple, idioma: str, prot: frozenset, sep: str = ". ") -> str | None:
    """Agrupa trozos consecutivos que juntos forman una clave conocida (la más larga primero)."""
    punto = "." if sep == ". " else ""
    out, i, alguna = [], 0, False
    while i < len(trozos):
        for j in range(len(trozos), i + 1, -1):
            bloque = sep.join(trozos[i:j]) + (punto if j < len(trozos) else "")
            r = _exacto_o_plantilla(bloque, idioma, prot)
            if r is not None:
                out.append(r[:-1] if punto and j < len(trozos) and r.endswith(".") else r)
                i, alguna = j, True
                break
        else:
            x = trozos[i] + (punto if i < len(trozos) - 1 else "")
            r = _traducir(x, idioma, prot)
            out.append(r[:-1] if punto and i < len(trozos) - 1 and r.endswith(".") else r)
            i += 1
    return sep.join(out) if alguna else None


_POR = {"en": " by ", "pt": " por "}


def _por_columna(s: str, idioma: str, prot: frozenset) -> str | None:
    """«Venta por city» → «Venta by city»: títulos y preguntas armados con columnas del usuario. Solo si lo que va
    después de «por» son nombres de columnas, para no tocar otras frases."""
    a, sep, b = s.rpartition(" por ")
    if not sep or idioma not in _POR or not a.strip() or not re.search(r"\w$", a) or _ETIQUETA.search(a) or "\n" in a:
        return None
    fin = b[len(b.rstrip("?.:")):]
    cols = b[:len(b) - len(fin)]
    if cols not in prot and not all(x in prot for x in re.split(r", | y ", cols)):
        return None
    y_ = _CONJ[idioma][0]
    return _hueco(a, idioma, prot) + _POR[idioma] + (cols if cols in prot else cols.replace(" y ", y_)) + fin


@lru_cache(maxsize=60000)
def _traducir(s: str, idioma: str, prot: frozenset = frozenset()) -> str:
    if not s or s in prot or s in _hechos[idioma]:
        return s
    if not _LETRAS.search(s):                           # «2.823» → «2,823» en inglés (también dentro de **…** o (…))
        return _NUM_SUELTO.sub(lambda m: numero(m.group(0), idioma), s) if idioma == "en" else s
    r = _exacto_o_plantilla(s, idioma, prot)
    if r is not None:
        return r
    r = _fechas(s, idioma)
    if r is not None:
        return r
    if idioma == "en" and _FECHA_A.match(s):              # periodo que cubre una tabla
        inicio, resto = s.split(" a ", 1)
        fin, _, aclaracion = resto.partition(" ")
        return f"{inicio} to {fin}" + (" " + _traducir(aclaracion, idioma, prot) if aclaracion else "")
    m = _CANTIDAD.match(s)
    if m:
        return f"{numero(m.group(1), idioma)} {'records' if idioma == 'en' else 'registros'}{m.group(2)}"
    m = _Y_MAS.match(s)
    if m:
        return f"… and {numero(m.group(1), idioma)} more" if idioma == "en" else f"… e {m.group(1)} mais"
    m = _CON_ANIO.match(s)
    if m and m.group(1) not in prot:                      # «venta 2004»
        nombre = _exacto_o_plantilla(m.group(1), idioma, prot)
        if nombre is not None:
            return f"{nombre} {m.group(2)}"
    m = _NUM_DE.match(s.strip())
    if m:
        return s.replace(" de ", " of " if idioma == "en" else " de ")
    m = _NUM_A.match(s.strip())
    if m:                                               # «482,13 a 14.082,80» (rango de una columna)
        return f"{numero(m.group(1), idioma)}{' to ' if idioma == 'en' else ' a '}{numero(m.group(2), idioma)}"
    # 1) HTML: se traduce cada trozo de texto entre etiquetas (el CSS y los scripts no). Las negritas <b> quedan
    #    dentro del texto (como **…**) para que la frase completa se reconozca.
    if "<" in s and _ETIQUETA.search(s):
        partes = _BLOQUE.split(s)
        if len(partes) > 1 or _EN_LINEA.search(s):
            out = []
            for i, p in enumerate(partes):
                if i % 2 or not p.strip():
                    out.append(p)
                elif _EN_LINEA.search(p) and len(re.findall(r"<(?:b|strong)>", p)) != len(re.findall(r"</(?:b|strong)>", p)):
                    # una etiqueta abre o cierra fuera de este trozo (<b style=…>): se traduce cada pedazo
                    out.append("".join(x if j % 2 else _espacios(x, idioma, prot) if x.strip() else x
                                       for j, x in enumerate(re.split(r"(</?(?:b|strong)>)", p))))
                elif _EN_LINEA.search(p):
                    md = _EN_LINEA.sub("**", p)
                    tr_ = _espacios(md, idioma, prot)
                    out.append(re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", tr_) if tr_ != md else p)
                else:
                    out.append(_espacios(p, idioma, prot))
            return "".join(out)
    # 2) varias líneas o párrafos
    if "\n" in s.strip():
        return "\n".join(_traducir(linea, idioma, prot) for linea in s.split("\n"))
    # 3) viñetas y títulos de Markdown
    m = _MARCAS_MD.match(s)
    if m and m.group(1):
        return m.group(1) + _traducir(m.group(2), idioma, prot)
    m = re.match(r"^(\W*)\[([^\]]{2,40})\]( +)(.+)$", s, re.S)
    if m:                                               # «• [Contexto] El segmento…» (hallazgos en los informes)
        return f"{m.group(1)}[{_traducir(m.group(2), idioma, prot)}]{m.group(3)}{_traducir(m.group(4), idioma, prot)}"
    # 4) emojis, signos y espacios alrededor
    r = _bordes(s, idioma, prot)
    if r is not None:
        return r
    r = _por_columna(s, idioma, prot)
    if r is not None:
        return r
    # 5) frases separadas por « · », « | », « • », oraciones, «; » o «: »
    for sep in (" · ", " | ", " • ", " — ", " ✔ ", ". ", ": ", "; "):
        if sep in s:
            trozos = _partir(s, sep)
            if len(trozos) < 2:
                continue
            punto = sep == ". "
            if len(trozos) > 2:                               # varios trozos seguidos pueden ser una sola clave
                r = _oraciones(tuple(trozos), idioma, prot, sep)
                if r is not None:
                    return r
            nuevos = [_traducir(x + ("." if punto and i < len(trozos) - 1 else ""), idioma, prot) for i, x in enumerate(trozos)]
            if punto:
                nuevos = [n[:-1] if (i < len(trozos) - 1 and n.endswith(".")) else n for i, n in enumerate(nuevos)]
            if sep == ": " and nuevos[0] == trozos[0] and " " in trozos[0].strip():   # «Etiqueta en español: …» sin traducir
                if len(trozos) == 2 and not _LETRAS.search(trozos[1]) and nuevos != trozos:      # «venta 2004: 4.578.386,04»
                    return sep.join(nuevos)
                continue
            if nuevos != trozos:
                return sep.join(nuevos)
    # 6) listas «A, B y C»
    lista = _partir_lista(s)
    if lista:
        y_, o_ = _CONJ.get(idioma, (" y ", " o "))
        nuevos = [(y_ if x == " y " else o_ if x == " o " else x) if i % 2 else _traducir(x, idioma, prot)
                  for i, x in enumerate(lista)]
        if [n for i, n in enumerate(nuevos) if i % 2 == 0] != [x for i, x in enumerate(lista) if i % 2 == 0]:
            return "".join(nuevos)
    # 7) negritas: **texto** se traduce por dentro
    if "**" in s:
        partes = re.split(r"(\*\*[^*]+\*\*)", s)
        if len(partes) > 1:
            nuevas = [("**" + _traducir(p[2:-2], idioma, prot) + "**") if p.startswith("**") and p.endswith("**") and len(p) > 4
                      else _traducir(p, idioma, prot) if p.strip() else p for p in partes]
            return "".join(nuevas)
    # 8) «texto (aclaración)»: cada parte por separado
    m = re.match(r"^(.+?)( ?)(\([^()]+\))([.:]?)$", s, re.S)
    if m:
        a, b = _traducir(m.group(1), idioma, prot), _traducir(m.group(3), idioma, prot)
        if (a, b) != (m.group(1), m.group(3)):
            return a + m.group(2) + b + m.group(4)
    return s


# Textos con cifras que ya salieron traducidos: si vuelven a pasar por t() (p. ej. dentro de una tarjeta HTML) quedan igual.
# Sin esto, «50,951» (inglés) se leería como decimal en español y saldría «50.951».
# Va por idioma: lo que salió en portugués («2.823 registros») todavía hay que traducirlo si alguien usa la app en inglés.
_hechos: dict[str, set[str]] = {i: set() for i in IDIOMAS}


def _anotar_hecho(r: str) -> str:
    if _LETRAS.search(r) and re.search(r"\d[.,]\d", r):
        hechos = _hechos[_st()["idioma"]]
        if len(hechos) > 20000:
            hechos.clear()
        hechos.update((r, html.escape(r)))
    return r


def t(texto, *args, **kw):
    """Traduce `texto` al idioma actual. Con argumentos, después rellena {0}, {1}… o {nombre}."""
    if texto is None:
        return texto
    if not isinstance(texto, str):
        return texto
    idioma = _st()["idioma"]
    if idioma == "en" and not args and not kw and not _LETRAS.search(texto):
        return _NUM_SUELTO.sub(lambda m: numero(m.group(0), idioma), texto)
    if idioma != "es":
        if args or kw:
            exactos, _ = _diccionario(idioma)
            plant = exactos.get(texto)
            if plant is not None:
                args = tuple(t(a) if isinstance(a, str) else a for a in args)
                try:
                    return plant.format(*args, **kw)
                except (IndexError, KeyError, ValueError):
                    pass
            texto = _formato(texto, args, kw)
        return _anotar_hecho(_traducir(texto, idioma, _st()["protegidos"]))
    return _formato(texto, args, kw) if (args or kw) else texto


def en_idioma(texto: str, idioma: str) -> str:
    """Un texto de la app en un idioma concreto, sin cambiar el idioma actual."""
    return texto if idioma == "es" else _traducir(texto, idioma, frozenset())


def original(mostrado: str, propio: str) -> str:
    """Lo contrario de t() para un cuadro editable que muestra un texto de la app: si nadie lo cambió, devuelve el texto
    original en español, para que siga cambiando con el idioma; si alguien lo editó, devuelve lo que escribió."""
    if not isinstance(mostrado, str) or not isinstance(propio, str):
        return mostrado
    igual = {propio.strip()} | {en_idioma(propio, i).strip() for i in IDIOMAS}
    return propio if mostrado.strip() in igual else mostrado


def palabra(texto: str) -> str:
    """Traduce una palabra de la app (p. ej. el tipo «fecha») aunque una columna del usuario se llame igual."""
    idioma = _st()["idioma"]
    return texto if idioma == "es" or not isinstance(texto, str) else _traducir(texto, idioma, frozenset())


def _formato(texto, args, kw):
    try:
        return texto.format(*args, **kw)
    except (IndexError, KeyError, ValueError):
        return texto


def tr(obj):
    """Traduce en profundidad: textos dentro de listas, tuplas y diccionarios (las claves no)."""
    if _st()["idioma"] == "es":
        return obj
    if isinstance(obj, str):
        return t(obj)
    if isinstance(obj, list):
        return [tr(x) for x in obj]
    if isinstance(obj, tuple):
        return tuple(tr(x) for x in obj)
    if isinstance(obj, dict):
        return {k: tr(v) for k, v in obj.items()}
    try:
        import pandas as pd
        if isinstance(obj, pd.DataFrame):
            return tabla(obj)
    except Exception:  # noqa: BLE001
        pass
    return obj


def etiquetas(df, column_config=None) -> dict:
    """column_config con los encabezados traducidos como etiquetas (el nombre real de la columna no cambia)."""
    cc = dict(column_config or {})
    if _st()["idioma"] == "es":
        return cc
    prot = _st()["protegidos"]
    for c in getattr(df, "columns", []):
        if isinstance(c, str) and c not in prot:
            tc = t(c)
            if tc != c and c not in cc:
                cc[c] = tc
            elif tc != c and isinstance(cc[c], dict) and not cc[c].get("label"):     # configurada, pero sin título propio
                cc[c] = {**cc[c], "label": tc}
    return cc


def _cifras(v):
    """Cifras ya formateadas por la app («4.053,38 (+14,1%)») a la inglesa; si hay letras, el texto no se toca."""
    if _st()["idioma"] != "en" or not isinstance(v, str) or _LETRAS.search(v):
        return v
    return _NUM_SUELTO.sub(lambda m: numero(m.group(0), "en"), v)


def tabla(df, renombrar: bool = True):
    """Copia de una tabla armada por la app con encabezados y textos traducidos (los nombres del usuario no)."""
    if _st()["idioma"] == "es":
        return df
    try:
        import pandas as pd
        if not isinstance(df, pd.DataFrame) or len(df) > 2000:
            return df
        prot = _st()["protegidos"]
        out = df.copy()
        for c in out.columns:
            if str(c) in prot:
                if out.attrs.get("cifras_en_texto"):         # respuestas ya formateadas por la app («15.716.156»)
                    out[c] = out[c].map(_cifras)
                continue
            if out[c].dtype == object or pd.api.types.is_string_dtype(out[c]):
                out[c] = out[c].map(lambda v: t(v) if isinstance(v, str) else v)
        nuevos = {c: t(c) for c in out.columns if isinstance(c, str)}
        if renombrar and len(set(nuevos.values())) == len(nuevos):
            out = out.rename(columns=nuevos)
        if out.index.dtype == object:
            try:
                out.index = [t(i) if isinstance(i, str) and str(i) not in prot else i for i in out.index]
            except Exception:  # noqa: BLE001
                pass
        if isinstance(out.index.name, str):
            out.index.name = t(out.index.name)
        return out
    except Exception:  # noqa: BLE001
        return df


def figura(fig):
    """Traduce títulos, ejes, leyendas, anotaciones y nombres de series de un gráfico Plotly (en el mismo objeto)."""
    if _st()["idioma"] == "es" or fig is None:
        return fig
    try:
        lay = fig.layout
        hecha = lay.meta == "traducida"                           # un mismo gráfico puede dibujarse dos veces
        lay.meta = "traducida"
        if _st()["idioma"] == "en" and lay.separators == ",.":
            lay.separators = ".,"
        if lay.title and lay.title.text:
            lay.title.text = t(lay.title.text)
        for k in list(lay.to_plotly_json().keys()):
            if k.startswith(("xaxis", "yaxis")) or k in ("coloraxis",):
                eje = getattr(lay, k, None)
                tt = getattr(eje, "title", None)
                if tt is not None and getattr(tt, "text", None):
                    tt.text = t(tt.text)
                cb = getattr(eje, "colorbar", None)
                if cb is not None and cb.title and cb.title.text:
                    cb.title.text = t(cb.title.text)
        if lay.legend and lay.legend.title and lay.legend.title.text:
            lay.legend.title.text = t(lay.legend.title.text)
        if lay.annotations:
            for a in lay.annotations:
                if a.text:
                    a.text = t(a.text)
        for tr_ in fig.data:
            tx = getattr(tr_, "text", None)                       # cifras escritas sobre las barras y los puntos
            if _st()["idioma"] == "en" and not hecha and tx is not None and not isinstance(tx, str) and len(tx) \
                    and all(x is None or isinstance(x, str) for x in tx) and not any(_LETRAS.search(x or "") for x in tx):
                tr_.text = [x and _NUM_SUELTO.sub(lambda m: numero(m.group(0), "en"), x) for x in tx]
            n = getattr(tr_, "name", None)
            if isinstance(n, str) and n:
                tr_.name = t(n)
            for dueno in (tr_, getattr(tr_, "marker", None)):      # título de la barra de colores (mapas y mapas de calor)
                cb = getattr(dueno, "colorbar", None) if dueno is not None else None
                if cb is not None and cb.title and cb.title.text:
                    cb.title.text = t(cb.title.text)
            ht = getattr(tr_, "hovertemplate", None)
            if isinstance(ht, str) and ht:
                tr_.hovertemplate = t(ht)
            for eje in ("x", "y", "labels"):
                v = getattr(tr_, eje, None) if eje in tr_ else None
                if v is not None and len(v) and len(v) <= 60 and all(isinstance(x, str) for x in v):
                    nuevos = [t(x) for x in v]
                    if nuevos != list(v):
                        setattr(tr_, eje, nuevos)
            if "header" in tr_ and getattr(tr_.header, "values", None) is not None:   # tablas de Plotly
                tr_.header.values = [t(x) if isinstance(x, str) else x for x in tr_.header.values]
    except Exception:  # noqa: BLE001
        pass
    return fig


# ───────────────────────── Streamlit ─────────────────────────
# Argumentos de texto de cada función de Streamlit (posición del primer argumento = 0, sin contar self)
_TEXTO = {
    "markdown": (0,), "caption": (0,), "title": (0,), "header": (0,), "subheader": (0,), "text": (0,), "write": None,
    "info": (0,), "warning": (0,), "success": (0,), "error": (0,), "exception": (), "toast": (0,),
    "button": (0,), "download_button": (0,), "link_button": (0,), "form_submit_button": (0,), "page_link": (1,),
    "checkbox": (0,), "toggle": (0,), "radio": (0,), "selectbox": (0,), "multiselect": (0,), "select_slider": (0,),
    "slider": (0,), "number_input": (0,), "text_input": (0,), "text_area": (0,), "date_input": (0,), "time_input": (0,),
    "file_uploader": (0,), "color_picker": (0,), "pills": (0,), "segmented_control": (0,), "feedback": (),
    "expander": (0,), "popover": (0,), "metric": (0,), "tabs": (), "chat_input": (0,), "status": (0,), "progress": (1,),
    "data_editor": (),
}
_KW = ("label", "help", "placeholder", "body", "value_label", "caption", "text")
_OPCIONES = ("radio", "selectbox", "multiselect", "select_slider", "pills", "segmented_control")


def _yo():
    """Este módulo tal como está cargado ahora (la app puede recargarlo después de una actualización)."""
    import sys
    return sys.modules.get(__name__) or sys.modules.get("modulos.idioma")


def _ui(v):
    return _yo().t(v) if isinstance(v, str) else v


def _activo() -> bool:
    return _yo()._st()["idioma"] != "es"


def _envolver(nombre, f):
    pos = _TEXTO.get(nombre, ())

    def envuelta(self, *args, **kwargs):
        if _activo():
            args = list(args)
            if nombre == "write":
                args = [_ui(a) for a in args]
            elif nombre == "data_editor":
                datos_ = args[0] if args else kwargs.get("data")
                kwargs["column_config"] = _yo().etiquetas(datos_, kwargs.get("column_config"))
            elif nombre == "tabs" and args:
                args[0] = [_ui(x) for x in args[0]]
            elif nombre == "metric":
                if args:
                    args[0] = _ui(args[0])
                for k in ("value", "delta"):
                    if isinstance(kwargs.get(k), str):
                        kwargs[k] = _ui(kwargs[k])
                if len(args) > 1 and isinstance(args[1], str):
                    args[1] = _ui(args[1])
            else:
                for i in pos or ():
                    if i < len(args):
                        args[i] = _ui(args[i])
            for k in _KW:
                if k in kwargs:
                    kwargs[k] = _ui(kwargs[k])
            if nombre == "download_button":
                datos_ = args[1] if len(args) > 1 else kwargs.get("data")
                archivo_ = str(args[2] if len(args) > 2 else kwargs.get("file_name") or "")
                if callable(datos_):
                    datos_ = _yo().diferido(_yo().texto_de_archivo(datos_, archivo_))
                else:
                    datos_ = _yo().texto_de_archivo(datos_, archivo_)
                    if len(args) > 1:
                        args[1] = datos_
                    else:
                        kwargs["data"] = datos_
            if nombre in _OPCIONES:
                ff = kwargs.get("format_func") or str
                kwargs["format_func"] = lambda o, _ff=ff: _ui(_ff(o))
            args = tuple(args)
        return f(self, *args, **kwargs)

    envuelta.__wrapped__ = f
    envuelta._datalab_idioma = True
    return envuelta


def _envolver_modulo(nombre, f):
    def envuelta(*args, **kwargs):
        if _activo():
            args = tuple(_ui(a) if i == 0 else a for i, a in enumerate(args))
            for k in _KW:
                if k in kwargs:
                    kwargs[k] = _ui(kwargs[k])
        return f(*args, **kwargs)
    envuelta.__wrapped__ = f
    envuelta._datalab_idioma = True
    return envuelta


def traducir_streamlit(st) -> None:
    """Hace que los textos de Streamlit pasen por `t()`. Se aplica una sola vez por proceso."""
    from streamlit.delta_generator import DeltaGenerator as DG
    if getattr(DG, "_datalab_idioma", False):
        return
    for nombre in _TEXTO:
        f = getattr(DG, nombre, None)
        if f is None or getattr(f, "_datalab_idioma", False):
            continue
        setattr(DG, nombre, _envolver(nombre, f))
    # st.markdown, st.button… son métodos ya ligados al contenedor principal: se vuelven a ligar
    #  (cada uno a su mismo contenedor: st.toast, por ejemplo, va ligado al contenedor de eventos, no al principal)
    for nombre in _TEXTO:
        if hasattr(st, nombre) and hasattr(DG, nombre):
            actual_ = getattr(st, nombre)
            dueno = getattr(actual_, "__self__", None)
            if isinstance(dueno, DG):
                setattr(st, nombre, getattr(dueno, nombre))
    for nombre in ("spinner", "toast"):
        f = getattr(st, nombre, None)
        if f is not None and not getattr(f, "_datalab_idioma", False) and getattr(f, "__self__", None) is None:
            setattr(st, nombre, _envolver_modulo(nombre, f))
    # Columnas configuradas (st.column_config.NumberColumn("Etiqueta", help=…))
    try:
        cc = st.column_config
        for nombre in [n for n in dir(cc) if n.endswith("Column")]:
            f = getattr(cc, nombre)
            if callable(f) and not getattr(f, "_datalab_idioma", False):
                setattr(cc, nombre, _envolver_modulo(nombre, f))
    except Exception:  # noqa: BLE001
        pass
    # Diálogos: el título
    DG._datalab_idioma = True


# ───────────────────────── Informes: Word, PDF, PowerPoint y gráficos ─────────────────────────
def _dentro(fn, *args, **kwargs):
    """Ejecuta el método original sin volver a traducir lo que él llame por dentro: el texto de una celda pasa por el
    del párrafo, y una cifra ya escrita a la inglesa (2,823) se tomaría por un decimal en español (2.823)."""
    d = _yo()._st()
    antes = d.get("dentro", False)
    d["dentro"] = True
    try:
        return fn(*args, **kwargs)
    finally:
        d["dentro"] = antes


def _traducir_aqui() -> bool:
    return _activo() and not _yo()._st().get("dentro", False)


def _envolver_texto(f, pos: int, kw: str):
    def envuelta(self, *args, **kwargs):
        if _traducir_aqui():
            if len(args) > pos and isinstance(args[pos], str):
                args = list(args)
                args[pos] = _ui(args[pos])
            elif isinstance(kwargs.get(kw), str):
                kwargs[kw] = _ui(kwargs[kw])
        return _dentro(f, self, *args, **kwargs)
    envuelta.__wrapped__ = f
    envuelta._datalab_idioma = True
    return envuelta


def _envolver_propiedad(cls, nombre: str) -> None:
    prop = cls.__dict__.get(nombre)
    if not isinstance(prop, property) or prop.fset is None or getattr(prop.fset, "_datalab_idioma", False):
        return
    fset = prop.fset

    def nuevo(self, valor):
        _dentro(fset, self, _ui(valor) if (_traducir_aqui() and isinstance(valor, str)) else valor)
    nuevo._datalab_idioma = True
    setattr(cls, nombre, property(prop.fget, nuevo, prop.fdel, prop.__doc__))


def _parchar(cls, metodo: str, pos: int, kw: str) -> None:
    f = cls.__dict__.get(metodo)
    if f is not None and not getattr(f, "_datalab_idioma", False):
        setattr(cls, metodo, _envolver_texto(f, pos, kw))


def traducir_documentos() -> None:
    """Hace que el texto que se escribe en Word, PDF, PowerPoint y en los gráficos de matplotlib pase por `t()`.
    En español no cambia nada."""
    try:
        from docx.document import Document
        from docx.table import _Cell
        from docx.text.paragraph import Paragraph
        _parchar(Paragraph, "add_run", 0, "text")
        _parchar(Document, "add_paragraph", 0, "text")
        _parchar(Document, "add_heading", 0, "text")
        _envolver_propiedad(_Cell, "text")
        _envolver_propiedad(Paragraph, "text")
    except Exception:  # noqa: BLE001
        pass
    try:
        from fpdf import FPDF
        _parchar(FPDF, "cell", 2, "text")
        _parchar(FPDF, "multi_cell", 2, "text")
        _parchar(FPDF, "write", 1, "text")
        _parchar(FPDF, "text", 2, "text")
    except Exception:  # noqa: BLE001
        pass
    try:
        from pptx.table import _Cell as _CeldaPpt
        from pptx.text.text import TextFrame, _Paragraph, _Run
        for cls in (_Run, TextFrame, _Paragraph, _CeldaPpt):
            _envolver_propiedad(cls, "text")
    except Exception:  # noqa: BLE001
        pass
    try:
        from matplotlib.text import Text
        _parchar(Text, "set_text", 0, "s")
    except Exception:  # noqa: BLE001
        pass
    try:                                    # hojas de Excel: nombre de la hoja, encabezados y textos armados por la app
        import pandas as pd
        f = pd.DataFrame.to_excel
        if not getattr(f, "_datalab_idioma", False):
            def to_excel(self, excel_writer, *args, **kwargs):
                if _activo():
                    self = tabla(self)
                    if args and isinstance(args[0], str):
                        args = (_hoja(args[0]),) + tuple(args[1:])
                    elif isinstance(kwargs.get("sheet_name"), str):
                        kwargs["sheet_name"] = _hoja(kwargs["sheet_name"])
                return f(self, excel_writer, *args, **kwargs)
            to_excel._datalab_idioma = True
            to_excel.__wrapped__ = f
            pd.DataFrame.to_excel = to_excel
    except Exception:  # noqa: BLE001
        pass


def _hoja(nombre: str) -> str:
    """Nombre de hoja de Excel traducido (máximo 31 caracteres, sin caracteres prohibidos)."""
    n = t(nombre.replace("_", " ")) if "_" in nombre and t(nombre.replace("_", " ")) != nombre.replace("_", " ") else t(nombre)
    n = re.sub(r"[\\/*?:\[\]]", " ", n)[:31]
    return n or nombre[:31]
