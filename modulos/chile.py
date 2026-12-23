"""Herramientas para empresas chilenas: RUT, pesos chilenos (CLP) y UF, regiones y documentos del SII.

· RUT: valida el dígito verificador (módulo 11) y lo deja con formato 12.345.678-5.
· CLP: montos sin decimales y con punto de miles ($1.234.567). UF: convierte con el valor del día
  (se puede escribir a mano o traer de mindicador.cl, que publica el valor del Banco Central).
· Regiones: reconoce las 16 regiones escritas de muchas formas («RM», «Santiago», «V Región», «Biobío»…).
· SII: lee el Registro de Compras y Ventas (RCV) que se descarga del SII y revisa IVA, totales, RUT y folios.
"""
from __future__ import annotations

import json
import re
import unicodedata
import urllib.request

import numpy as np
import pandas as pd

IVA = 0.19


# ─────────────── RUT ───────────────
_RUT = re.compile(r"^\s*(\d{1,3}(?:\.?\d{3}){1,2})\s*-?\s*([\dkK])\s*$")


def dv(cuerpo: int | str) -> str:
    """Dígito verificador (módulo 11)."""
    s, m = 0, 2
    for d in reversed(str(int(cuerpo))):
        s += int(d) * m
        m = 2 if m == 7 else m + 1
    r = 11 - s % 11
    return "0" if r == 11 else "K" if r == 10 else str(r)


def partes(rut) -> tuple[str, str] | None:
    if rut is None or (isinstance(rut, float) and np.isnan(rut)):
        return None
    m = _RUT.match(str(rut))
    if not m:
        return None
    return m.group(1).replace(".", ""), m.group(2).upper()


def valido(rut) -> bool:
    p = partes(rut)
    return bool(p) and int(p[0]) > 0 and dv(p[0]) == p[1]


def formatear(rut) -> str | None:
    p = partes(rut)
    if not p:
        return None
    return f"{int(p[0]):,}".replace(",", ".") + "-" + p[1]


def es_columna_rut(s: pd.Series) -> bool:
    if pd.api.types.is_numeric_dtype(s):
        return False
    m = s.dropna().astype(str).head(300)
    return len(m) > 0 and (m.map(lambda x: partes(x) is not None).mean() >= 0.7)


def columnas_rut(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if es_columna_rut(df[c])]


def revisar_ruts(s: pd.Series) -> dict:
    v = s.dropna().astype(str)
    ok = v.map(valido)
    malos = v[~ok]
    return dict(total=len(v), validos=int(ok.sum()), invalidos=int((~ok).sum()), ejemplos=malos.drop_duplicates().head(20).tolist(),
                vacios=int(s.isna().sum()))


# ─────────────── CLP y UF ───────────────
def clp(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "—"
    return ("-" if v < 0 else "") + "$" + f"{abs(round(float(v))):,.0f}".replace(",", ".")


def uf_txt(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "—"
    return "UF " + f"{float(v):,.2f}".replace(",", "§").replace(".", ",").replace("§", ".")


def uf_del_dia(timeout: float = 6.0) -> tuple[float, str] | None:
    """Valor de la UF de hoy desde mindicador.cl (datos del Banco Central). None si no hay internet."""
    try:
        req = urllib.request.Request("https://mindicador.cl/api/uf", headers={"User-Agent": "DataCleanboard"})
        with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 (URL fija)
            d = json.loads(r.read().decode("utf-8"))
        s = d["serie"][0]
        return float(s["valor"]), str(s["fecha"])[:10]
    except Exception:  # noqa: BLE001
        return None


def a_uf(monto: pd.Series, valor_uf: float) -> pd.Series:
    return (pd.to_numeric(monto, errors="coerce") / float(valor_uf)).round(2)


# ─────────────── Regiones ───────────────
REGIONES = [  # (número, romano, nombre oficial corto, sinónimos)
    (15, "XV", "Arica y Parinacota", ["arica", "parinacota"]),
    (1, "I", "Tarapacá", ["tarapaca", "iquique", "alto hospicio"]),
    (2, "II", "Antofagasta", ["antofagasta", "calama"]),
    (3, "III", "Atacama", ["atacama", "copiapo", "vallenar"]),
    (4, "IV", "Coquimbo", ["coquimbo", "la serena", "ovalle"]),
    (5, "V", "Valparaíso", ["valparaiso", "vina del mar", "quilpue", "villa alemana", "san antonio", "los andes"]),
    (13, "RM", "Metropolitana", ["metropolitana", "region metropolitana", "rm", "santiago", "stgo", "xiii", "puente alto",
                                  "maipu", "las condes", "providencia", "nunoa", "la florida"]),
    (6, "VI", "O'Higgins", ["o'higgins", "ohiggins", "libertador", "rancagua", "san fernando"]),
    (7, "VII", "Maule", ["maule", "talca", "curico", "linares"]),
    (16, "XVI", "Ñuble", ["nuble", "chillan"]),
    (8, "VIII", "Biobío", ["biobio", "bio bio", "bio-bio", "concepcion", "talcahuano", "los angeles"]),
    (9, "IX", "La Araucanía", ["araucania", "temuco"]),
    (14, "XIV", "Los Ríos", ["los rios", "valdivia"]),
    (10, "X", "Los Lagos", ["los lagos", "puerto montt", "osorno", "chiloe", "castro"]),
    (11, "XI", "Aysén", ["aysen", "aisen", "coyhaique"]),
    (12, "XII", "Magallanes", ["magallanes", "punta arenas", "antartica"]),
]
_ROMANOS = {r[1].lower(): r for r in REGIONES}
_NUM = {r[0]: r for r in REGIONES}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"\s+", " ", t.replace("_", " ").replace(".", " ")).strip()


def region(txt) -> str | None:
    """Nombre oficial corto de la región, o None si no se reconoce."""
    if txt is None or (isinstance(txt, float) and np.isnan(txt)):
        return None
    t = _norm(txt)
    t2 = re.sub(r"^(region|reg)( de| del)? ", "", t)
    t2 = re.sub(r" region$", "", t2).strip()
    m = re.fullmatch(r"(\d{1,2})(a|ª)?( region)?", t2) or re.fullmatch(r"region (\d{1,2})", t)
    if m and int(m.group(1)) in _NUM:
        return _NUM[int(m.group(1))][2]
    m = re.fullmatch(r"([ivx]+)( region)?", t2)
    if m and m.group(1) in _ROMANOS:
        return _ROMANOS[m.group(1)][2]
    if t2 == "xiii":
        return "Metropolitana"
    for _, _, nombre, sin in REGIONES:
        if t2 == _norm(nombre) or t2 in sin:
            return nombre
    for _, _, nombre, sin in REGIONES:      # «Región del Biobío», «Santiago Centro»…
        if any(re.search(rf"\b{re.escape(s)}\b", t) for s in sin if len(s) > 3):
            return nombre
    return None


def orden_region(nombre: str) -> int:
    """Orden geográfico de norte a sur."""
    return next((i for i, r in enumerate(REGIONES) if r[2] == nombre), 99)


def columnas_region(df: pd.DataFrame) -> list[str]:
    out = []
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]):
            continue
        u = pd.Series(df[c].dropna().astype(str).unique()[:200])
        if len(u) and u.map(lambda x: region(x) is not None).mean() >= 0.6:
            out.append(c)
    return out


# ─────────────── SII: Registro de Compras y Ventas ───────────────
TIPOS_DTE = {
    "30": "Factura", "32": "Factura exenta", "33": "Factura electrónica", "34": "Factura exenta electrónica",
    "35": "Boleta", "38": "Boleta exenta", "39": "Boleta electrónica", "41": "Boleta exenta electrónica",
    "46": "Factura de compra electrónica", "48": "Comprobante de pago electrónico", "52": "Guía de despacho electrónica",
    "56": "Nota de débito electrónica", "61": "Nota de crédito electrónica", "110": "Factura de exportación electrónica",
    "112": "Nota de crédito de exportación electrónica",
}
NOTAS_CREDITO = {"60", "61", "112"}

# nombres de columnas del archivo del SII (vienen con variaciones de tildes y mayúsculas)
_CAMPOS = {
    "tipo": r"^tipo ?(doc|dte|documento)",
    "rut": r"^rut ?(cliente|proveedor|receptor|emisor)?$",
    "razon": r"^razon ?social",
    "folio": r"^folio$",
    "fecha": r"^fecha ?(docto|documento|emision|emisión)?$",
    "exento": r"^monto ?exento",
    "neto": r"^monto ?neto",
    "iva": r"^monto ?iva( recuperable)?$|^iva$",
    "total": r"^monto ?total",
}


def campos_sii(df: pd.DataFrame) -> dict:
    out = {}
    for clave, patron in _CAMPOS.items():
        for c in df.columns:
            if re.search(patron, _norm(c)):
                out[clave] = c
                break
    return out


def es_rcv(df: pd.DataFrame) -> bool:
    c = campos_sii(df)
    return all(k in c for k in ("tipo", "neto", "total")) and ("iva" in c)


def revisar_sii(df: pd.DataFrame) -> dict:
    """Revisión del Registro de Compras y Ventas: IVA, totales, RUT, folios repetidos y resumen por tipo y por mes."""
    c = campos_sii(df)
    d = pd.DataFrame(index=df.index)
    tipo = df[c["tipo"]].astype(str).str.extract(r"(\d+)")[0].fillna(df[c["tipo"]].astype(str))
    d["Tipo"] = tipo
    d["Documento"] = tipo.map(TIPOS_DTE).fillna("Tipo " + tipo)
    signo = np.where(tipo.isin(NOTAS_CREDITO), -1, 1)
    num = {k: pd.to_numeric(df[c[k]], errors="coerce").fillna(0) if k in c else pd.Series(0.0, index=df.index)
           for k in ("exento", "neto", "iva", "total")}
    for k in num:
        d[k] = num[k] * signo
    obs = []
    # 1) IVA = 19 % del neto (tolerancia de $2 por redondeo)
    iva_esp = (num["neto"] * IVA).round()
    mal_iva = (num["iva"] - iva_esp).abs() > 2
    mal_iva &= ~tipo.isin(["34", "41", "32", "38"])     # documentos exentos no llevan IVA
    # 2) total = neto + IVA + exento
    mal_total = (num["neto"] + num["iva"] + num["exento"] - num["total"]).abs() > 2
    # 3) RUT
    mal_rut = pd.Series(False, index=df.index)
    if "rut" in c:
        mal_rut = ~df[c["rut"]].astype(str).map(valido)
        mal_rut &= df[c["rut"]].notna()
        # boletas sin RUT del cliente (66.666.666-6 es el RUT genérico): no es error
        mal_rut &= ~df[c["rut"]].astype(str).str.replace(".", "", regex=False).str.startswith("66666666")
    # 4) folio repetido dentro del mismo tipo
    mal_folio = pd.Series(False, index=df.index)
    if "folio" in c:
        mal_folio = df.duplicated(subset=[c["tipo"], c["folio"]], keep=False)
    for mask, regla, detalle in [
        (mal_iva, "IVA distinto al 19 % del neto", "El IVA no calza con el neto × 19 %."),
        (mal_total, "Total no cuadra", "Neto + IVA + exento ≠ total."),
        (mal_rut, "RUT inválido", "El dígito verificador no corresponde."),
        (mal_folio, "Folio repetido", "El mismo tipo de documento y folio aparece más de una vez."),
    ]:
        obs.append(dict(regla=regla, n=int(mask.sum()), detalle=detalle))
    problemas = df[mal_iva | mal_total | mal_rut | mal_folio].copy()
    problemas.insert(0, "Problema", np.select([mal_iva, mal_total, mal_rut, mal_folio],
                                              ["IVA", "Total", "RUT", "Folio repetido"], "")[
        (mal_iva | mal_total | mal_rut | mal_folio).to_numpy()])
    por_tipo = (d.groupby("Documento").agg(Documentos=("Tipo", "size"), Neto=("neto", "sum"), IVA=("iva", "sum"),
                                           Exento=("exento", "sum"), Total=("total", "sum"))
                .sort_values("Total", ascending=False).reset_index())
    por_mes = None
    if "fecha" in c:
        f = pd.to_datetime(df[c["fecha"]], errors="coerce", dayfirst=True)
        if f.notna().any():
            por_mes = (d.assign(Mes=f.dt.to_period("M").astype(str)).groupby("Mes")
                       .agg(Documentos=("Tipo", "size"), Neto=("neto", "sum"), IVA=("iva", "sum"), Total=("total", "sum"))
                       .reset_index())
    totales = dict(documentos=len(df), neto=float(d["neto"].sum()), iva=float(d["iva"].sum()),
                   exento=float(d["exento"].sum()), total=float(d["total"].sum()),
                   notas_credito=int(tipo.isin(NOTAS_CREDITO).sum()))
    return dict(campos=c, observaciones=obs, problemas=problemas, por_tipo=por_tipo, por_mes=por_mes, totales=totales)


def arreglar(df: pd.DataFrame, col_rut: list[str] = (), col_region: list[str] = (), col_uf: list[str] = (),
             valor_uf: float | None = None) -> pd.DataFrame:
    """Copia de la tabla con RUT formateado y revisado, región oficial y montos en UF."""
    out = df.copy()
    for c in col_rut:
        out[f"{c}_formato"] = out[c].map(formatear)
        out[f"{c}_valido"] = out[c].map(lambda x: "Sí" if valido(x) else ("" if pd.isna(x) else "No"))
    for c in col_region:
        out[f"{c}_oficial"] = out[c].map(region)
    if valor_uf:
        for c in col_uf:
            out[f"{c}_UF"] = a_uf(out[c], valor_uf)
    return out
