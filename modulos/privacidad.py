"""Detector de datos personales (nombres de personas, correos, teléfonos, direcciones, RUT/DNI, fechas de nacimiento).

Control: las columnas detectadas NUNCA se envían a la IA (ni sus valores) y la validación lo informa.
"""
from __future__ import annotations

import re

import pandas as pd

_NOMBRE_COL = [
    (r"(first|last|given|family|sur)_?name|apellido|^nombres?$|nombre_?(completo|persona|contacto|cliente)?$|^contact|contacto", "nombre de persona"),
    (r"e-?mail|correo", "correo electrónico"),
    (r"phone|tel[eé]fono|^tel$|celular|movil|móvil|whatsapp", "teléfono"),
    (r"address|direcci[oó]n|domicilio|calle", "dirección"),
    (r"^rut$|rut_|^dni$|c[eé]dula|pasaporte|passport|ssn|nif|curp|documento", "documento de identidad"),
    (r"birth|nacimiento|fecha_?nac", "fecha de nacimiento"),
    (r"^ip$|ip_?address", "dirección IP"),
]
_EMAIL = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")
_FONO = re.compile(r"^\+?[\d\s().-]{7,}$")
_RUT = re.compile(r"^\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]$")


def detectar(df: pd.DataFrame) -> dict[str, str]:
    """Devuelve {columna: tipo de dato personal}."""
    out = {}
    for c in df.columns:
        nombre = str(c).strip().lower().replace(" ", "_")
        for patron, tipo in _NOMBRE_COL:
            if re.search(patron, nombre):
                out[c] = tipo
                break
        if c in out:
            continue
        if pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_datetime64_any_dtype(df[c]):
            continue
        s = df[c].dropna().astype(str).str.strip().head(500)
        if s.empty or s.str.match(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}").mean() > 0.5:   # fechas, no teléfonos
            continue
        if s.str.match(_EMAIL).mean() > 0.5:
            out[c] = "correo electrónico"
        elif s.str.match(_RUT).mean() > 0.5:
            out[c] = "documento de identidad"
        elif s.str.match(_FONO).mean() > 0.8 and s.str.count(r"\d").mean() >= 8:
            out[c] = "teléfono"
    return out
