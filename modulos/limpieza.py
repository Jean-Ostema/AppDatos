"""Limpieza automática con bitácora.

Pasos, en este orden:
 1. Encabezados: quita espacios al inicio y final, nombres vacíos o repetidos.
 2. Celdas de texto: quita espacios sobrantes; celdas vacías pasan a faltante.
 3. Elimina filas y columnas completamente vacías.
 4. Tipos: detecta números (punto o coma decimal, miles, $ y %) y fechas.
 5. Elimina filas duplicadas (antes de imputar, para no crear duplicados falsos).
 6. Reemplaza los faltantes según la regla de cada columna.
Cada paso deja una línea en la bitácora para poder explicar y auditar el resultado.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

REGLAS_NUM = ["Mediana", "Promedio", "Cero", "Eliminar fila", "Dejar vacío"]
REGLAS_TEXTO = ["Moda (valor más frecuente)", "Texto 'Sin dato'", "Eliminar fila", "Dejar vacío"]
REGLAS_FECHA = ["Dejar vacío", "Valor anterior", "Eliminar fila"]

_NUM_SIMPLE = re.compile(r"^[+-]?\d+(\.\d+)?([eE][+-]?\d+)?$")
_NUM_COMA = re.compile(r"^[+-]?\d+,\d+$")                       # 12,5
_MILES_PUNTO = re.compile(r"^[+-]?[1-9]\d{0,2}(\.\d{3})+(,\d+)?$")    # 1.234.567,89
_MILES_COMA = re.compile(r"^[+-]?[1-9]\d{0,2}(,\d{3})+(\.\d+)?$")     # 1,234,567.89
_FECHA = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}([ T]\d{1,2}:\d{2}(:\d{2})?)?$")


@dataclass
class Opciones:
    quitar_duplicados: bool = True
    columnas_clave_duplicados: list = field(default_factory=list)  # vacío = fila completa
    imputar: bool = True
    regla_num: str = "Mediana"
    regla_texto: str = "Moda (valor más frecuente)"
    regla_fecha: str = "Dejar vacío"
    reglas_columna: dict = field(default_factory=dict)  # columna -> regla específica
    umbral_columna_vacia: float = 0.6   # columnas con más faltantes que esto se avisan
    eliminar_columnas_muy_vacias: bool = False
    dia_primero: bool = True             # 03/04/2025 = 3 de abril
    quitar_personales: bool = False      # elimina columnas con datos de personas (nombres, teléfonos, direcciones…)


def _limpiar_encabezados(cols, bit):
    nuevos, vistos = [], {}
    for i, c in enumerate(cols):
        original = "" if c is None else str(c)
        n = re.sub(r"\s+", " ", original).strip()
        if not n or n.lower().startswith("unnamed:"):
            n = f"columna_{i + 1}"
        if n in vistos:
            vistos[n] += 1
            n = f"{n}_{vistos[n]}"
        else:
            vistos[n] = 1
        if n != original:
            bit.append(("Encabezados", f"«{original}» → «{n}»", 1))
        nuevos.append(n)
    return nuevos


def a_numero(s: pd.Series) -> tuple[pd.Series, float]:
    """Convierte texto a número aceptando coma decimal, miles, $, % y espacios.

    Devuelve la serie convertida y la proporción de valores no vacíos que se pudieron convertir.
    """
    t = s.dropna().astype(str).str.strip()
    if t.empty:
        return pd.to_numeric(s, errors="coerce"), 0.0
    t = t.str.replace(r"^[\$€£]|[\$€£%]$", "", regex=True).str.replace(" ", "", regex=False)
    # Prueba rápida con una muestra: si la mayoría no parece número, no se recorre toda la columna
    muestra = t.head(2000)
    patron = muestra.str.match(_NUM_SIMPLE) | muestra.str.match(_NUM_COMA) | muestra.str.match(_MILES_PUNTO) | muestra.str.match(_MILES_COMA)
    if patron.mean() < 0.9:
        return pd.to_numeric(s, errors="coerce"), float(patron.mean())
    # Formato latino (coma decimal) solo si hay alguna coma decimal real: "12,5" o "1.234,56".
    # "1.040" sin ninguna coma en la columna se lee como decimal (1,04), no como mil cuarenta.
    usa_coma = bool(t.str.match(_NUM_COMA).any() or (t.str.match(_MILES_PUNTO) & t.str.contains(",", regex=False)).any())
    usa_punto_miles = bool(t.str.match(_MILES_COMA).any()) and not usa_coma

    def conv(v: str):
        if _NUM_SIMPLE.match(v):
            if usa_coma and _MILES_PUNTO.match(v):   # 1.234 en formato latino = mil doscientos
                return float(v.replace(".", ""))
            return float(v)
        if _NUM_COMA.match(v):
            return float(v.replace(",", "."))
        if _MILES_PUNTO.match(v):
            return float(v.replace(".", "").replace(",", "."))
        if usa_punto_miles and _MILES_COMA.match(v):
            return float(v.replace(",", ""))
        return np.nan

    convertidos = t.map(conv)
    proporcion = float(convertidos.notna().mean())
    salida = pd.Series(np.nan, index=s.index, dtype="float64")
    salida.loc[convertidos.index] = convertidos.astype(float)
    return salida, proporcion


def a_fecha(s: pd.Series, dia_primero=True) -> tuple[pd.Series, float]:
    t = s.dropna().astype(str).str.strip()
    if t.empty or t.head(2000).str.match(_FECHA).mean() < 0.9 or t.str.match(_FECHA).mean() < 0.9:
        return s, 0.0
    # Detecta solo el orden día/mes: si algún primer número pasa de 12, es día/mes (24/02/2003);
    # si algún segundo número pasa de 12, es mes/día como en Sample Sales (2/24/2003). Si no se sabe, usa la opción.
    partes = t.str.extract(r"^(\d{1,4})[-/.](\d{1,2})[-/.](\d{1,4})")
    orden = "día/mes/año" if dia_primero else "mes/día/año"
    if partes[0].str.len().max() == 4:
        dia_primero, orden = False, "año-mes-día"
    else:
        a, b = pd.to_numeric(partes[0], errors="coerce"), pd.to_numeric(partes[1], errors="coerce")
        if (a > 12).any() and not (b > 12).any():
            dia_primero, orden = True, "día/mes/año"
        elif (b > 12).any() and not (a > 12).any():
            dia_primero, orden = False, "mes/día/año"
    f = pd.to_datetime(t, errors="coerce", dayfirst=dia_primero, format="mixed")
    salida = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    salida.loc[f.index] = f
    salida.attrs["orden"] = orden
    return salida, float(f.notna().mean())


def tipo_columna(s: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(s):
        return "texto"
    if pd.api.types.is_numeric_dtype(s):
        return "número"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "fecha"
    return "texto"


def limpiar(df_original: pd.DataFrame, op: Opciones) -> tuple[pd.DataFrame, list, dict]:
    """Aplica la limpieza y devuelve (df_limpio, bitácora, resumen antes/después)."""
    bit: list[tuple[str, str, int]] = []   # (paso, detalle, cantidad)
    imputados: dict[str, int] = {}          # columna -> celdas reemplazadas
    no_convertidos: dict[str, int] = {}     # columna -> valores inválidos que pasaron a faltante
    df = df_original.copy()
    antes = dict(filas=len(df), columnas=df.shape[1],
                 faltantes=int(df.isna().sum().sum()) + sum(int((df[c].dropna().astype(str).str.strip() == "").sum()) for c in df.columns),
                 duplicados=int(df.duplicated().sum()))

    # 1. Encabezados
    df.columns = _limpiar_encabezados(df.columns, bit)

    # 2. Espacios en celdas de texto y celdas vacías
    recortes = 0
    for c in df.columns:
        if df[c].dtype == object or pd.api.types.is_string_dtype(df[c]):
            s = df[c]
            mask = s.notna()
            limpio = s[mask].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
            recortes += int((limpio != s[mask].astype(str)).sum())
            limpio = limpio.replace("", np.nan)
            df[c] = s.astype(object)
            df.loc[mask, c] = limpio
    if recortes:
        bit.append(("Espacios", "Celdas con espacios sobrantes corregidas (ej. «Hogar » → «Hogar»)", recortes))

    # 3. Filas y columnas totalmente vacías
    vacias_f = int(df.isna().all(axis=1).sum())
    if vacias_f:
        df = df.loc[~df.isna().all(axis=1)]
        bit.append(("Filas vacías", "Filas sin ningún dato eliminadas", vacias_f))
    vacias_c = [c for c in df.columns if df[c].isna().all()]
    if vacias_c:
        df = df.drop(columns=vacias_c)
        bit.append(("Columnas vacías", "Eliminadas: " + ", ".join(vacias_c), len(vacias_c)))

    # 3b. Datos personales (minimización de datos)
    if op.quitar_personales:
        from .privacidad import detectar
        pers = list(detectar(df))
        if pers:
            df = df.drop(columns=pers)
            bit.append(("Datos personales", "Columnas con datos de personas eliminadas: " + ", ".join(pers), len(pers)))

    # 4. Tipos
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            continue
        num, prop = a_numero(s)
        if prop >= 0.95:
            invalidos = int(s.notna().sum() - num.notna().sum())
            if num.dropna().empty:
                continue
            if (num.dropna() % 1 == 0).all() and num.notna().all():
                num = num.astype("int64")
            df[c] = num
            txt = f"«{c}» convertida a número"
            if invalidos:
                txt += f"; {invalidos} valores no numéricos pasan a faltante"
                no_convertidos[c] = invalidos
            bit.append(("Tipos", txt, int(num.notna().sum())))
            continue
        fec, propf = a_fecha(s, op.dia_primero)
        if propf >= 0.9:
            invalidos = int(s.notna().sum() - fec.notna().sum())
            df[c] = fec
            if invalidos:
                no_convertidos[c] = invalidos
            bit.append(("Tipos", f"«{c}» convertida a fecha ({fec.attrs.get('orden', '')})" + (f"; {invalidos} fechas inválidas pasan a faltante" if invalidos else ""), int(fec.notna().sum())))

    # 5. Duplicados
    if op.quitar_duplicados:
        clave = [c for c in op.columnas_clave_duplicados if c in df.columns] or None
        dup = int(df.duplicated(subset=clave).sum())
        if dup:
            df = df.drop_duplicates(subset=clave, keep="first")
            criterio = "fila completa" if clave is None else "columnas " + ", ".join(clave)
            bit.append(("Duplicados", f"Filas duplicadas eliminadas (criterio: {criterio}); se conserva la primera", dup))
        else:
            bit.append(("Duplicados", "No se encontraron filas duplicadas", 0))

    # Columnas muy vacías
    prop_falt = df.isna().mean()
    muy_vacias = [c for c in df.columns if prop_falt[c] > op.umbral_columna_vacia]
    if muy_vacias:
        if op.eliminar_columnas_muy_vacias:
            df = df.drop(columns=muy_vacias)
            bit.append(("Columnas incompletas", f"Eliminadas por tener más de {op.umbral_columna_vacia:.0%} de faltantes: " + ", ".join(muy_vacias), len(muy_vacias)))
        else:
            bit.append(("Columnas incompletas", f"Aviso: más de {op.umbral_columna_vacia:.0%} de faltantes en " + ", ".join(muy_vacias) + ". Revisa su origen antes de concluir.", len(muy_vacias)))

    # 6. Faltantes
    if op.imputar:
        eliminar = pd.Series(False, index=df.index)
        for c in df.columns:
            n = int(df[c].isna().sum())
            if not n:
                continue
            t = tipo_columna(df[c])
            regla = op.reglas_columna.get(c) or {"número": op.regla_num, "texto": op.regla_texto, "fecha": op.regla_fecha}[t]
            if regla not in ("Dejar vacío", "Eliminar fila"):
                imputados[c] = n
            if regla == "Dejar vacío":
                bit.append(("Faltantes", f"«{c}»: {n} faltantes se dejan vacíos", n))
            elif regla == "Eliminar fila":
                eliminar |= df[c].isna()
                bit.append(("Faltantes", f"«{c}»: se eliminan las filas con faltante", n))
            elif regla == "Mediana":
                v = df[c].median()
                df[c] = df[c].fillna(v)
                bit.append(("Faltantes", f"«{c}»: {n} faltantes reemplazados por la mediana ({v:,.4g})", n))
            elif regla == "Promedio":
                v = df[c].mean()
                df[c] = df[c].fillna(v)
                bit.append(("Faltantes", f"«{c}»: {n} faltantes reemplazados por el promedio ({v:,.4g})", n))
            elif regla == "Cero":
                df[c] = df[c].fillna(0)
                bit.append(("Faltantes", f"«{c}»: {n} faltantes reemplazados por 0", n))
            elif regla.startswith("Moda"):
                moda = df[c].mode(dropna=True)
                v = moda.iloc[0] if not moda.empty else "Sin dato"
                df[c] = df[c].fillna(v)
                bit.append(("Faltantes", f"«{c}»: {n} faltantes reemplazados por la moda («{v}»)", n))
            elif regla.startswith("Texto"):
                df[c] = df[c].fillna("Sin dato")
                bit.append(("Faltantes", f"«{c}»: {n} faltantes reemplazados por «Sin dato»", n))
            elif regla == "Valor anterior":
                df[c] = df[c].ffill().bfill()
                bit.append(("Faltantes", f"«{c}»: {n} faltantes reemplazados por el valor anterior", n))
            # Si la columna numérica quedó completa y entera, la dejamos como entero
            if pd.api.types.is_float_dtype(df[c]) and df[c].notna().all() and (df[c] % 1 == 0).all():
                df[c] = df[c].astype("int64")
        if eliminar.any():
            df = df.loc[~eliminar]
            bit.append(("Faltantes", "Filas eliminadas por faltantes", int(eliminar.sum())))

    df = df.reset_index(drop=True)
    # Texto como object/str homogéneo para Arrow
    for c in df.columns:
        if df[c].dtype == object:
            df[c] = df[c].map(lambda v: v if v is None or (isinstance(v, float) and np.isnan(v)) else str(v))
    despues = dict(filas=len(df), columnas=df.shape[1], faltantes=int(df.isna().sum().sum()),
                   duplicados=int(df.duplicated().sum()))
    return df, bit, dict(antes=antes, despues=despues, imputados=imputados, no_convertidos=no_convertidos)


def bitacora_df(bit) -> pd.DataFrame:
    return pd.DataFrame(bit, columns=["Paso", "Detalle", "Celdas o filas afectadas"])
