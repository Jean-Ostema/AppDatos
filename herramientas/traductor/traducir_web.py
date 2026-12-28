"""Traduce solo al inglés y al portugués lo que se publica en español en la página web.

Lo ejecuta GitHub (.github/workflows/traducir_web.yml) cada vez que el Panel publica. No usa servicios de pago ni claves:
el modelo de traducción corre en la máquina de GitHub (motor.mjs).

Qué traduce: los textos de producto.json, y en portada.json, nosotros.json y articulos.json lo que no tiene traducción o
la tiene vieja (cambió el español y nadie cambió el inglés o el portugués). privacidad.md y terminos.md, solo si
TRADUCIR_LEGALES está activo.
Lo que una persona escribió en inglés o portugués no se toca.

Dónde lo deja: docs/traducciones.json (lo lee docs/idiomas.js) y privacidad/terminos .en.md y .pt.md. No cambia los
archivos que edita el Panel, para que el Panel no los vea como distintos de lo publicado.

memoria.json recuerda cada texto traducido y qué traducción correspondía a qué texto en español: así solo se traduce lo
nuevo y se reconoce una traducción que quedó vieja.

Uso:  python traducir_web.py --revisar            # dice cuántos textos faltan, sin traducir
      python traducir_web.py --modelo modelo.gguf  # traduce y guarda
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
MOTOR = Path(__file__).with_name("motor.mjs")
IDIOMAS = ("en", "pt")
CON_IDIOMAS = ("portada.json", "nosotros.json", "articulos.json")     # traen {"es": …, "en": …, "pt": …}
LEGALES = ("privacidad", "terminos")
TRADUCIR_LEGALES = False         # son textos legales: su inglés y portugués los revisa una persona antes de publicarlos
NO_SE_TRADUCE = {"icono", "imagen", "demo_archivo"}
INTENTOS = 3

_CORTE = re.compile(r"(\n\s*\n|\n(?=\s*(?:[-*]|\d+\.|#{1,6})\s))")
_MARCA = re.compile(r"^\s*(?:(?:[-*]|\d+\.|#{1,6})\s+)?")


# ─────────────────────────── Textos ───────────────────────────
def huella(texto: str) -> str:
    return hashlib.sha256(texto.strip().encode("utf-8")).hexdigest()[:16]


def traducible(texto) -> bool:
    """Falso para vacíos, cifras, nombres de archivo y enlaces."""
    t = texto.strip() if isinstance(texto, str) else ""
    return bool(re.search(r"[^\W\d_]", t)) and not re.fullmatch(r"https?://\S+|\S+\.[A-Za-z]{2,5}", t)


def trozos(texto: str) -> list[tuple[str, str, str]]:
    """Parte un texto en párrafos y puntos de lista: [(separador anterior, marca «- » o «2. », contenido)]."""
    partes = _CORTE.split(texto.strip())
    salida = []
    for i in range(0, len(partes), 2):
        marca = _MARCA.match(partes[i]).group(0)
        cuerpo = partes[i][len(marca):]
        if "|" not in cuerpo:                                   # las líneas cortadas de un párrafo son una sola frase
            cuerpo = re.sub(r"\s*\n\s*", " ", cuerpo)
        salida.append((partes[i - 1] if i else "", marca, cuerpo.strip()))
    return salida


def problema(es: str, x) -> str:
    """Motivo por el que una traducción no sirve, o "" si está bien."""
    if not isinstance(x, str) or not x.strip():
        return "The translation was empty."
    cifras = lambda s: sorted(re.sub(r"\D", "", n) for n in re.findall(r"\d[\d.,]*", s))  # noqa: E731
    if cifras(es) != cifras(x):
        return "Your previous translation changed the numbers. Keep every number, in digits."
    enlaces = lambda s: sorted(re.findall(r"\]\(([^)]*)\)|(https?://[^\s)]+)", s))  # noqa: E731
    if enlaces(es) != enlaces(x) or es.count("**") != x.count("**"):
        return "Your previous translation changed the links or the ** marks. Keep them as they are."
    if es.count("DataCleanboard") != x.count("DataCleanboard"):
        return "Your previous translation changed how many times DataCleanboard is named. Keep the name as it is."
    if len(x) > 2.5 * len(es) + 30:
        return "Your previous translation was much longer than the original."
    return ""


# ─────────────────────────── Memoria ───────────────────────────
class Memoria:
    def __init__(self, datos: dict):
        self.textos = {i: dict(datos.get(i) or {}) for i in IDIOMAS}
        self.pares = {i: dict((datos.get("pares") or {}).get(i) or {}) for i in IDIOMAS}
        self.auto = {i: list((datos.get("auto") or {}).get(i) or []) for i in IDIOMAS}

    def datos(self) -> dict:
        return {"_nota": "La escribe traducir_web.py; no hace falta editarla. en/pt: cada trozo de texto en español y su "
                         "traducción. pares: qué traducción se escribió para qué texto. auto: lo que esta herramienta puso "
                         "en docs/traducciones.json.",
                **self.textos, "pares": self.pares, "auto": self.auto}

    def aprender(self, i: str, es: str, x: str) -> None:
        """Guarda una traducción hecha por una persona."""
        self.pares[i][huella(es)] = huella(x)
        a, b = trozos(es), trozos(x)
        if len(a) == len(b) and all(p[1].strip() == q[1].strip() for p, q in zip(a, b)):
            self.textos[i].update({p[2]: q[2] for p, q in zip(a, b) if traducible(p[2]) and q[2]})

    def quedo_vieja(self, i: str, es: str, x: str) -> bool:
        """La traducción se escribió para otro texto en español (el español cambió después)."""
        e, h = huella(es), huella(x)
        return self.pares[i].get(e) != h and h in self._duenos[i]

    def fijar_duenos(self) -> None:
        self._duenos = {i: set(self.pares[i].values()) for i in IDIOMAS}

    def faltan(self, i: str, es: str) -> list[str]:
        return [c for _, _, c in trozos(es) if traducible(c) and c not in self.textos[i]]

    def traduccion(self, i: str, es: str) -> str | None:
        """El texto completo traducido, o None si falta algún trozo."""
        if self.faltan(i, es):
            return None
        return "".join(sep + marca + self.textos[i].get(c, c) for sep, marca, c in trozos(es))

    def ejemplos(self, es: str, idiomas, n: int = 3) -> list[dict]:
        """Traducciones aprobadas de textos parecidos, para usar las mismas palabras."""
        base = self.textos[idiomas[0]]
        cerca = difflib.get_close_matches(es, [k for k in base if len(k) < 900 and k != es], n=n, cutoff=0.45)
        return [{"es": k, **{i: self.textos[i][k] for i in idiomas if k in self.textos[i]}} for k in cerca]


# ─────────────────────────── Lo publicado ───────────────────────────
def leer(ruta: Path):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def escribir(ruta: Path, texto: str) -> bool:
    if ruta.exists() and ruta.read_text(encoding="utf-8") == texto:
        return False
    ruta.write_text(texto, encoding="utf-8")
    return True


def textos_producto(p: dict) -> list[str]:
    c = p.get("contacto") or {}
    t = [c.get("texto"), *(c.get("motivos") or []), (p.get("avisos") or {}).get("web"),
         (p.get("soporte") or {}).get("horario")]
    for plan in p.get("planes") or []:
        t += [plan.get("nombre"), *(plan.get("incluye") or [])]
    for paso in p.get("detalle") or []:
        t += [paso.get("titulo"), paso.get("texto"), *(paso.get("puntos") or [])]
    for f in p.get("preguntas_frecuentes") or []:
        t += [f.get("pregunta"), f.get("respuesta")]
    return [x for x in t if traducible(x)]


def pares_de(es, x):
    """Recorre a la vez el español y su traducción: (texto en español, traducción o "")."""
    if isinstance(es, str):
        if traducible(es):
            yield es, x.strip() if isinstance(x, str) else ""
    elif isinstance(es, list):
        for n, e in enumerate(es):
            yield from pares_de(e, x[n] if isinstance(x, list) and n < len(x) else None)
    elif isinstance(es, dict):
        for k, e in es.items():
            if k not in NO_SE_TRADUCE:
                yield from pares_de(e, x.get(k) if isinstance(x, dict) else None)


def bloques(d):
    """Cada parte de un archivo que trae sus textos por idioma."""
    if isinstance(d, dict):
        if "es" in d:
            yield d
        else:
            for v in d.values():
                yield from bloques(v)
    elif isinstance(d, list):
        for v in d:
            yield from bloques(v)


def revisar(docs: Path, mem: Memoria) -> tuple[dict, dict]:
    """(textos que necesitan traducción por idioma, traducciones que ya estaban en la web). Aprende lo que escribió una persona."""
    mem.fijar_duenos()
    actuales = leer(docs / "traducciones.json")
    necesita = {i: [] for i in IDIOMAS}
    for i in IDIOMAS:
        for es, x in (actuales.get(i) or {}).items():
            if mem.traduccion(i, es) != x:
                mem.aprender(i, es, x)
        for archivo in CON_IDIOMAS:
            for b in bloques(leer(docs / archivo)):
                for es, x in pares_de(b["es"], b.get(i)):
                    if x and not mem.quedo_vieja(i, es, x):
                        mem.aprender(i, es, x)
                    else:
                        necesita[i].append(es)
        necesita[i] += textos_producto(leer(docs / "producto.json"))
        for n in LEGALES:
            es, x = docs / f"{n}.md", docs / f"{n}.{i}.md"
            if es.exists() and x.exists():
                a, b = es.read_text(encoding="utf-8"), x.read_text(encoding="utf-8")
                if _plano(mem.traduccion(i, a) or "") != _plano(b) and not mem.quedo_vieja(i, a, b):
                    mem.aprender(i, a, b)
    return necesita, actuales


def legales(docs: Path) -> list[str]:
    if not TRADUCIR_LEGALES:
        return []
    return [(docs / f"{n}.md").read_text(encoding="utf-8") for n in LEGALES if (docs / f"{n}.md").exists()]


def por_traducir(docs: Path, mem: Memoria, necesita: dict) -> dict[str, list[str]]:
    """{trozo en español: idiomas que le faltan}, sin repetir."""
    faltan: dict[str, list[str]] = {}
    for i in IDIOMAS:
        for es in necesita[i] + legales(docs):
            for c in mem.faltan(i, es):
                if i not in faltan.setdefault(c, []):
                    faltan[c].append(i)
    return faltan


def guardar(docs: Path, ruta_memoria: Path, mem: Memoria, necesita: dict, actuales: dict) -> list[str]:
    """Escribe lo que cambió y devuelve los nombres de los archivos."""
    web = {"_nota": actuales.get("_nota", "")}
    for i in IDIOMAS:
        web[i] = {es: x for es, x in (actuales.get(i) or {}).items() if es not in mem.auto[i]}
        propias = set(web[i])
        listas = {es: mem.traduccion(i, es) for es in necesita[i]}
        web[i].update({es: x for es, x in listas.items() if x is not None})
        mem.auto[i] = sorted(set(web[i]) - propias)
    cambiados = []
    texto = lambda d: json.dumps(d, ensure_ascii=False, indent=1) + "\n"  # noqa: E731
    for n in LEGALES if TRADUCIR_LEGALES else ():
        for i in IDIOMAS:
            es = docs / f"{n}.md"
            x = mem.traduccion(i, es.read_text(encoding="utf-8")) if es.exists() else None
            destino = docs / f"{n}.{i}.md"
            if x is None or (destino.exists() and _plano(destino.read_text(encoding="utf-8")) == _plano(x)):
                continue
            mem.pares[i][huella(es.read_text(encoding="utf-8"))] = huella(x)
            if escribir(destino, x + "\n"):
                cambiados.append(destino.name)
    if escribir(docs / "traducciones.json", texto(web)):
        cambiados.append("traducciones.json")
    if escribir(ruta_memoria, texto(mem.datos())):
        cambiados.append(ruta_memoria.name)
    return cambiados


def _plano(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


# ─────────────────────────── Traducir ───────────────────────────
def motor_local(modelo: str):
    """Abre el modelo una sola vez y devuelve una función pedido → respuesta."""
    p = subprocess.Popen(["node", str(MOTOR), modelo], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def pedir(pedido: dict) -> dict:
        p.stdin.write(json.dumps(pedido, ensure_ascii=False) + "\n")
        p.stdin.flush()
        linea = p.stdout.readline()
        if not linea:
            raise RuntimeError("El motor de traducción se cerró antes de responder.")
        return json.loads(linea)
    return pedir


def traducir(faltan: dict[str, list[str]], mem: Memoria, pedir) -> list[str]:
    """Traduce cada trozo y lo guarda en la memoria. Devuelve los que no se pudieron traducir bien."""
    fallas = []
    for n, (es, idiomas) in enumerate(faltan.items(), 1):
        pendientes, nota = list(idiomas), ""
        for _ in range(INTENTOS):
            r = pedir({"texto": es, "idiomas": pendientes, "ejemplos": mem.ejemplos(es, pendientes), "nota": nota})
            motivos = {i: problema(es, r.get(i)) for i in pendientes}
            for i in pendientes:
                if not motivos[i]:
                    mem.textos[i][es] = r[i].strip()
            pendientes = [i for i in pendientes if motivos[i]]
            if not pendientes:
                break
            nota = motivos[pendientes[0]]
        print(f"[{n}/{len(faltan)}] {es}")
        for i in idiomas:
            print(f"    {i}: {mem.textos[i].get(es, 'SIN TRADUCIR')}", flush=True)
        if pendientes:
            fallas.append(f"{es[:80]} ({', '.join(pendientes)})")
    return fallas


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Traduce al inglés y portugués lo publicado en la página web.")
    a.add_argument("--revisar", action="store_true", help="solo decir cuántos textos faltan")
    a.add_argument("--modelo", help="archivo .gguf del modelo de traducción")
    a.add_argument("--docs", type=Path, default=RAIZ / "docs")
    a.add_argument("--memoria", type=Path, default=Path(__file__).with_name("memoria.json"))
    o = a.parse_args(argv)
    mem = Memoria(leer(o.memoria))
    necesita, actuales = revisar(o.docs, mem)
    faltan = por_traducir(o.docs, mem, necesita)
    if o.revisar:
        print(len(faltan))
        return 0
    if faltan and not o.modelo:
        a.error(f"faltan {len(faltan)} textos: indica --modelo")
    fallas = traducir(faltan, mem, motor_local(o.modelo)) if faltan else []
    print("Archivos actualizados:", ", ".join(guardar(o.docs, o.memoria, mem, necesita, actuales)) or "ninguno")
    if fallas:                                                  # lo demás ya quedó guardado; se reintenta en la próxima publicación
        print("::error::Quedaron textos sin traducir: " + " · ".join(fallas))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
