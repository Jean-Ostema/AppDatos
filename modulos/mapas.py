"""Mapas: detecta solo las columnas de ubicación de cualquier dataset (país, estado de EE. UU., latitud y longitud).

No necesita internet: los países se reconocen con una tabla interna de nombres (inglés y español, más códigos ISO de
3 letras) y los contornos del mapa vienen incluidos en static/topojson (sane-topojson, licencia MIT).
Las ciudades sin coordenadas no se pueden ubicar en el mapa sin un servicio externo, así que se muestran como ranking.
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

from .limpieza import tipo_columna

TOPOJSON_URL = "app/static/topojson/"     # se sirve con server.enableStaticServing = true

PAISES = {
    'Afganistán': 'AFG',
    'Afghanistan': 'AFG',
    'Albania': 'ALB',
    'Alemania': 'DEU',
    'Algeria': 'DZA',
    'Angola': 'AGO',
    'Arabia Saudita': 'SAU',
    'Arabia Saudí': 'SAU',
    'Argelia': 'DZA',
    'Argentina': 'ARG',
    'Armenia': 'ARM',
    'Australia': 'AUS',
    'Austria': 'AUT',
    'Azerbaijan': 'AZE',
    'Bahamas': 'BHS',
    'Bahrain': 'BHR',
    'Bangladesh': 'BGD',
    'Barbados': 'BRB',
    'Belarus': 'BLR',
    'Belgium': 'BEL',
    'Belize': 'BLZ',
    'Benin': 'BEN',
    'Bhutan': 'BTN',
    'Birmania': 'MMR',
    'Bolivia': 'BOL',
    'Bosnia and Herzegovina': 'BIH',
    'Botswana': 'BWA',
    'Brasil': 'BRA',
    'Brazil': 'BRA',
    'Brunei': 'BRN',
    'Bulgaria': 'BGR',
    'Burkina Faso': 'BFA',
    'Burundi': 'BDI',
    'Bélgica': 'BEL',
    'Cambodia': 'KHM',
    'Camboya': 'KHM',
    'Cameroon': 'CMR',
    'Camerún': 'CMR',
    'Canada': 'CAN',
    'Canadá': 'CAN',
    'Central African Republic': 'CAF',
    'Chad': 'TCD',
    'Chequia': 'CZE',
    'Chile': 'CHL',
    'China': 'CHN',
    'Colombia': 'COL',
    'Comoros': 'COM',
    'Congo': 'COG',
    'Congo, Dem. Rep.': 'COD',
    'Congo, Rep.': 'COG',
    'Corea': 'KOR',
    'Corea del Norte': 'PRK',
    'Corea del Sur': 'KOR',
    'Costa Rica': 'CRI',
    "Cote d'Ivoire": 'CIV',
    'Croacia': 'HRV',
    'Croatia': 'HRV',
    'Cuba': 'CUB',
    'Cyprus': 'CYP',
    'Czech Republic': 'CZE',
    'Czechia': 'CZE',
    'Democratic Republic of the Congo': 'COD',
    'Denmark': 'DNK',
    'Dinamarca': 'DNK',
    'Djibouti': 'DJI',
    'Dominican Republic': 'DOM',
    'EE. UU.': 'USA',
    'EE.UU.': 'USA',
    'EEUU': 'USA',
    'Ecuador': 'ECU',
    'Egipto': 'EGY',
    'Egypt': 'EGY',
    'El Salvador': 'SLV',
    'Emiratos Árabes Unidos': 'ARE',
    'England': 'GBR',
    'Equatorial Guinea': 'GNQ',
    'Eritrea': 'ERI',
    'Escocia': 'GBR',
    'Eslovaquia': 'SVK',
    'Eslovenia': 'SVN',
    'España': 'ESP',
    'Estados Unidos': 'USA',
    'Estonia': 'EST',
    'Ethiopia': 'ETH',
    'Etiopía': 'ETH',
    'Fiji': 'FJI',
    'Filipinas': 'PHL',
    'Finland': 'FIN',
    'Finlandia': 'FIN',
    'France': 'FRA',
    'Francia': 'FRA',
    'Gabon': 'GAB',
    'Gales': 'GBR',
    'Gambia': 'GMB',
    'Georgia': 'GEO',
    'Germany': 'DEU',
    'Ghana': 'GHA',
    'Great Britain': 'GBR',
    'Grecia': 'GRC',
    'Greece': 'GRC',
    'Guatemala': 'GTM',
    'Guinea': 'GIN',
    'Guinea-Bissau': 'GNB',
    'Guyana': 'GUY',
    'Haiti': 'HTI',
    'Haití': 'HTI',
    'Holanda': 'NLD',
    'Honduras': 'HND',
    'Hong Kong': 'HKG',
    'Hong Kong, China': 'HKG',
    'Hungary': 'HUN',
    'Hungría': 'HUN',
    'Iceland': 'ISL',
    'India': 'IND',
    'Indonesia': 'IDN',
    'Inglaterra': 'GBR',
    'Irak': 'IRQ',
    'Iran': 'IRN',
    'Iraq': 'IRQ',
    'Ireland': 'IRL',
    'Irlanda': 'IRL',
    'Irán': 'IRN',
    'Islandia': 'ISL',
    'Israel': 'ISR',
    'Italia': 'ITA',
    'Italy': 'ITA',
    'Ivory Coast': 'CIV',
    'Jamaica': 'JAM',
    'Japan': 'JPN',
    'Japón': 'JPN',
    'Jordan': 'JOR',
    'Jordania': 'JOR',
    'Kazakhstan': 'KAZ',
    'Kenia': 'KEN',
    'Kenya': 'KEN',
    'Korea': 'KOR',
    'Korea, Dem. Rep.': 'KOR',
    'Korea, Rep.': 'KOR',
    'Kuwait': 'KWT',
    'Kyrgyzstan': 'KGZ',
    'Laos': 'LAO',
    'Latvia': 'LVA',
    'Lebanon': 'LBN',
    'Lesotho': 'LSO',
    'Liberia': 'LBR',
    'Libya': 'LBY',
    'Lithuania': 'LTU',
    'Luxembourg': 'LUX',
    'Luxemburgo': 'LUX',
    'Líbano': 'LBN',
    'Macedonia': 'MKD',
    'Madagascar': 'MDG',
    'Malasia': 'MYS',
    'Malawi': 'MWI',
    'Malaysia': 'MYS',
    'Mali': 'MLI',
    'Malta': 'MLT',
    'Marruecos': 'MAR',
    'Mauritania': 'MRT',
    'Mauritius': 'MUS',
    'Mexico': 'MEX',
    'Moldova': 'MDA',
    'Mongolia': 'MNG',
    'Montenegro': 'MNE',
    'Morocco': 'MAR',
    'Mozambique': 'MOZ',
    'Myanmar': 'MMR',
    'México': 'MEX',
    'Namibia': 'NAM',
    'Nepal': 'NPL',
    'Netherlands': 'NLD',
    'New Zealand': 'NZL',
    'Nicaragua': 'NIC',
    'Niger': 'NER',
    'Nigeria': 'NGA',
    'North Korea': 'PRK',
    'North Macedonia': 'MKD',
    'Noruega': 'NOR',
    'Norway': 'NOR',
    'Nueva Zelanda': 'NZL',
    'Oman': 'OMN',
    'Pakistan': 'PAK',
    'Pakistán': 'PAK',
    'Panama': 'PAN',
    'Panamá': 'PAN',
    'Papua New Guinea': 'PNG',
    'Paraguay': 'PRY',
    'Países Bajos': 'NLD',
    'Peru': 'PER',
    'Perú': 'PER',
    'Philippines': 'PHL',
    'Poland': 'POL',
    'Polonia': 'POL',
    'Portugal': 'PRT',
    'Puerto Rico': 'PRI',
    'Qatar': 'QAT',
    'Reino Unido': 'GBR',
    'Republic of the Congo': 'COG',
    'República Checa': 'CZE',
    'República Dominicana': 'DOM',
    'Reunion': 'REU',
    'Romania': 'ROU',
    'Rumania': 'ROU',
    'Rumanía': 'ROU',
    'Rusia': 'RUS',
    'Russia': 'RUS',
    'Russian Federation': 'RUS',
    'Rwanda': 'RWA',
    'Sao Tome and Principe': 'STP',
    'Saudi Arabia': 'SAU',
    'Senegal': 'SEN',
    'Serbia': 'SRB',
    'Sierra Leone': 'SLE',
    'Singapore': 'SGP',
    'Singapur': 'SGP',
    'Siria': 'SYR',
    'Slovak Republic': 'SVK',
    'Slovakia': 'SVK',
    'Slovenia': 'SVN',
    'Somalia': 'SOM',
    'South Africa': 'ZAF',
    'South Korea': 'KOR',
    'Spain': 'ESP',
    'Sri Lanka': 'LKA',
    'Sudan': 'SDN',
    'Sudáfrica': 'ZAF',
    'Suecia': 'SWE',
    'Suiza': 'CHE',
    'Suriname': 'SUR',
    'Swaziland': 'SWZ',
    'Sweden': 'SWE',
    'Switzerland': 'CHE',
    'Syria': 'SYR',
    'Tailandia': 'THA',
    'Taiwan': 'TWN',
    'Taiwán': 'TWN',
    'Tajikistan': 'TJK',
    'Tanzania': 'TZA',
    'Thailand': 'THA',
    'Togo': 'TGO',
    'Trinidad and Tobago': 'TTO',
    'Tunisia': 'TUN',
    'Turkey': 'TUR',
    'Turkmenistan': 'TKM',
    'Turquía': 'TUR',
    'Túnez': 'TUN',
    'Türkiye': 'TUR',
    'U.K.': 'GBR',
    'U.S.': 'USA',
    'U.S.A.': 'USA',
    'UAE': 'ARE',
    'UK': 'GBR',
    'US': 'USA',
    'USA': 'USA',
    'Ucrania': 'UKR',
    'Uganda': 'UGA',
    'Ukraine': 'UKR',
    'United Arab Emirates': 'ARE',
    'United Kingdom': 'GBR',
    'United States': 'USA',
    'United States of America': 'USA',
    'Uruguay': 'URY',
    'Uzbekistan': 'UZB',
    'Venezuela': 'VEN',
    'Viet Nam': 'VNM',
    'Vietnam': 'VNM',
    'West Bank and Gaza': 'PSE',
    'Yemen': 'YEM',
    'Yemen, Rep.': 'YEM',
    'Zambia': 'ZMB',
    'Zimbabue': 'ZWE',
    'Zimbabwe': 'ZWE'
}
ISO3 = set(PAISES.values())
ESTADOS_USA = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND "
                  "OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
_PISTA_PAIS = re.compile(r"pais|country|nacion|nation|territorio_pais", re.I)
_PISTA_ESTADO = re.compile(r"state|estado|provincia", re.I)
_PISTA_LAT = re.compile(r"^(lat|latitud|latitude|y_lat)$|(^|_)lat(itud|itude)?($|_)", re.I)
_PISTA_LON = re.compile(r"^(lon|lng|long|longitud|longitude|x_lon)$|(^|_)(lon|lng|longitud|longitude)($|_)", re.I)


def _norm(t) -> str:
    t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"\s+", " ", t)


_INDICE = {_norm(k): v for k, v in PAISES.items()} | {_norm(v): v for v in ISO3}


def iso3(valor) -> str | None:
    """Código ISO de 3 letras de un país escrito en inglés, español o como código. None si no se reconoce."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return None
    return _INDICE.get(_norm(valor))


def _texto(df, c):
    return tipo_columna(df[c]) == "texto" and 1 < df[c].nunique() <= 400


def detectar(df: pd.DataFrame) -> dict:
    """{'pais': col | None, 'estado_usa': col | None, 'lat': col | None, 'lon': col | None, 'ciudad': col | None}."""
    out = dict(pais=None, estado_usa=None, lat=None, lon=None, ciudad=None)
    mejor = 0.0
    for c in df.columns:
        if not _texto(df, c):
            continue
        vals = df[c].dropna().astype(str).str.strip().unique()
        if not len(vals):
            continue
        ok = sum(1 for v in vals if iso3(v)) / len(vals)
        umbral = 0.6 if _PISTA_PAIS.search(_norm(c)) else 0.85
        if ok >= umbral and ok > mejor:
            out["pais"], mejor = c, ok
    for c in df.columns:
        if c == out["pais"] or not _texto(df, c):
            continue
        vals = df[c].dropna().astype(str).str.strip().str.upper().unique()
        ok = sum(1 for v in vals if v in ESTADOS_USA) / len(vals) if len(vals) else 0
        if ok >= (0.8 if _PISTA_ESTADO.search(_norm(c)) else 0.95) and len(vals) >= 3:
            out["estado_usa"] = c
            break
    nums = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    for c in nums:
        s = df[c].dropna()
        if s.empty:
            continue
        if out["lat"] is None and _PISTA_LAT.search(_norm(c)) and s.between(-90, 90).all():
            out["lat"] = c
        elif out["lon"] is None and _PISTA_LON.search(_norm(c)) and s.between(-180, 180).all():
            out["lon"] = c
    if not (out["lat"] and out["lon"]):
        out["lat"] = out["lon"] = None
    out["ciudad"] = next((c for c in df.columns if re.search(r"ciudad|city|comuna|localidad|municipio", _norm(c))
                          and _texto(df, c)), None)
    return out


def hay_mapa(geo: dict) -> bool:
    return bool(geo.get("pais") or geo.get("estado_usa") or (geo.get("lat") and geo.get("lon")))


def por_pais(df: pd.DataFrame, col_pais: str, col_valor: str) -> pd.DataFrame:
    """Agrega por país: columnas país (como viene), iso3, valor. Los no reconocidos quedan fuera (se informan aparte)."""
    d = df[[col_pais, col_valor]].copy()
    d["iso3"] = d[col_pais].map(iso3)
    g = d.dropna(subset=["iso3"]).groupby("iso3").agg(pais=(col_pais, "first"), valor=(col_valor, "sum")).reset_index()
    return g.sort_values("valor", ascending=False)


def no_reconocidos(serie: pd.Series) -> list[str]:
    return sorted({str(v) for v in serie.dropna().unique() if not iso3(v)})
