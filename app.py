"""DataCleanboard · Analiza tus datos
Carga archivos o una base de datos → limpieza automática → explorar → consultas → informe → dashboard.

Ejecutar:  python -m streamlit run app.py   (o doble clic en iniciar.bat / iniciar.command)
Los datos se procesan en este computador; no se envían a ningún servidor.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import replace
import base64
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

# En la app en línea, Python guarda en memoria los módulos ya importados. Después de una actualización, app.py es nuevo
# pero «modulos/…» puede seguir siendo la versión antigua (error «module has no attribute …»). Si un archivo de
# «modulos» cambió desde que se cargó, se vuelve a cargar antes de usarlo.
import importlib as _importlib  # noqa: E402
import sys as _sys  # noqa: E402
import time as _time  # noqa: E402

for _n in sorted(k for k in list(_sys.modules) if k.startswith("modulos.")):
    _m = _sys.modules.get(_n)
    _f = getattr(_m, "__file__", None)
    try:
        if _f and Path(_f).stat().st_mtime > getattr(_m, "_cargado_en", 0):
            _m = _importlib.reload(_m)
            _m._cargado_en = _time.time()
    except Exception:  # noqa: BLE001
        pass

from modulos import analisis as an
from modulos import sesion, biblioteca
from modulos import cuentas, correo
from modulos import (alertas as al, cierre, cifras, chile, pronostico as pr, recomendaciones as rc, tablero_html)
from modulos import (carga, consultas, controles, detalles, nube, transformacion, documentos, graficos as gr, informe, nl, periodos, plantillas, privacidad,
                     validaciones, verificacion, lectura, gobierno, mapas, proyecto, visuales, preguntas as pq, explicacion)
from modulos import comercial
from modulos import informe_req, requerimiento as rq
from modulos import idioma
from modulos.limpieza import (REGLAS_FECHA, REGLAS_NUM, REGLAS_TEXTO, Opciones, bitacora_df, limpiar,
                              tipo_columna)

for _n in [k for k in list(_sys.modules) if k.startswith("modulos.")]:      # marca la hora de carga de los recién importados
    if not hasattr(_sys.modules[_n], "_cargado_en"):
        _sys.modules[_n]._cargado_en = _time.time()

CARPETA = Path(__file__).parent
EJEMPLOS = CARPETA / "datos_ejemplo"
MANUAL = CARPETA / "static" / "manual"

# ─────────────────────────── Idioma (español, inglés, portugués) ───────────────────────────
# Todo lo que se muestra pasa por idioma.t(): menús, avisos, respuestas, gráficos e informes. Los valores internos
# (nombres de páginas, opciones elegidas) siguen en español, así que la lógica de la app no cambia con el idioma.
idioma.traducir_streamlit(st)
idioma.traducir_documentos()


def _idioma_inicial() -> str:
    """Idioma al abrir: el del enlace (?lang=en), el que eligió la última vez (cookie) o el del navegador."""
    try:
        q_ = st.query_params.get("lang")
        if q_ in idioma.IDIOMAS:
            return q_
    except Exception:  # noqa: BLE001
        pass
    try:
        c_ = st.context.cookies.get(idioma.COOKIE)
        if c_ in idioma.IDIOMAS:
            return c_
    except Exception:  # noqa: BLE001
        pass
    try:
        return idioma.desde_navegador(st.context.locale)
    except Exception:  # noqa: BLE001
        return "es"


if st.session_state.get("idioma") not in idioma.IDIOMAS:
    st.session_state["idioma"] = _idioma_inicial()
IDIOMA = idioma.fijar(st.session_state["idioma"])

st.set_page_config(page_title=idioma.t("DataCleanboard · Datos confiables"), page_icon=str(Path(__file__).parent / "static" / "marca" / "datalab_256.png"),
                   layout="wide",
                   initial_sidebar_state="auto")   # en el computador se abre el menú; en el teléfono queda guardado tras ☰

# ─────────────────────────── Estilo visual ───────────────────────────
st.markdown("""
<style>
:root { --primario:#2563eb; --primario-osc:#1d4ed8; --marino:#0b1f44; --tinta:#0f172a; --texto2:#64748b; --borde:#e3e8f1;
        --suave:#f1f5fb; --ok:#13794a; --alerta:#946200; --error:#b42324;
        --sombra: 0 1px 2px rgba(16,24,40,.04), 0 6px 18px rgba(16,24,40,.05); }
html, body, [class*="css"] { -webkit-font-smoothing: antialiased; }
.block-container { padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1380px; }
[data-testid="stHeader"] { background: transparent; }
footer { visibility: hidden; }

/* ── Menú lateral ── */
[data-testid="stSidebar"] { background: radial-gradient(120% 60% at 0% 0%, #17336e 0%, #0b1f44 55%, #08162f 100%); }
[data-testid="stSidebar"] .block-container, [data-testid="stSidebarContent"] { padding-top: .4rem; }
/* La barra lateral se puede angostar: el nombre y los botones de idioma se achican con ella, sin cortarse */
[data-testid="stSidebarUserContent"] { container-type: inline-size; }
.marca { --logo:clamp(26px, 17cqi, 38px); display:flex; align-items:center; gap:10px; margin: 4px 0 2px 2px; }
.marca .logo { flex:none; width:var(--logo); height:var(--logo); border-radius:11px; display:flex; align-items:center; justify-content:center;
               background: linear-gradient(135deg,#60a5fa,#2563eb); box-shadow: 0 6px 16px rgba(37,99,235,.45); font-size:calc(var(--logo) * .48); }
.marca .nombre { font-size:clamp(.7rem, calc((100cqi - var(--logo) - 12px) / 9), 1.35rem); white-space:nowrap; font-weight:800; letter-spacing:.2px; color:#fff; line-height:1.1; }
.marca .lema { font-size:clamp(.5rem, 5cqi, .74rem); white-space:nowrap; color:#9fb3d9; letter-spacing:.4px; }
/* Botones de los gráficos (zoom, PNG…): la ayuda sale a la izquierda, en la misma franja, y nunca tapa el título */
.js-plotly-plot .plotly .modebar-btn[data-title]::before { display:none !important; }
.js-plotly-plot .plotly .modebar-btn[data-title]::after { top:50% !important; bottom:auto !important; left:auto !important;
  right:calc(100% + 6px) !important; transform:translateY(-50%) !important; margin:0 !important; z-index:1002; }
.js-plotly-plot .plotly .modebar { padding-top:2px; }
/* ayudas de los botones en español */
.js-plotly-plot .plotly .modebar-btn[data-title="Download plot as a PNG"]::after { content:"Descargar como imagen PNG" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Zoom"]::after { content:"Zoom (arrastra un recuadro)" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Pan"]::after { content:"Mover" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Zoom in"]::after { content:"Acercar" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Zoom out"]::after { content:"Alejar" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Reset axes"]::after { content:"Volver a la vista original" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Reset view"]::after { content:"Volver a la vista original" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Reset"]::after { content:"Volver a la vista original" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Show closest data on hover"]::after { content:"Mostrar el dato más cercano" !important; }
.js-plotly-plot .plotly .modebar-btn[data-title="Compare data on hover"]::after { content:"Comparar datos" !important; }
[data-testid="stSidebar"] [role="radiogroup"] { gap: 1px; padding-top: 18px; }
[data-testid="stSidebar"] [role="radiogroup"] > div { position:relative; width:100%; border-radius: 10px; transition: background .15s ease; }
[data-testid="stSidebar"] [role="radiogroup"] > div label { padding: 7px 12px; width:100%; }
[data-testid="stSidebar"] [role="radiogroup"] > div label > div > div:first-child { display:none; }
[data-testid="stSidebar"] [role="radiogroup"] > div label p { font-size: .95rem; color:#c9d5ee; }
[data-testid="stSidebar"] [role="radiogroup"] > div:hover { background: rgba(255,255,255,.07); }
[data-testid="stSidebar"] [role="radiogroup"] > div[data-selected="true"] { background: rgba(96,165,250,.18); box-shadow: inset 3px 0 0 #60a5fa; }
[data-testid="stSidebar"] [role="radiogroup"] > div[data-selected="true"] p { color:#fff; font-weight:700; }
[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.10); margin: 14px 0; }
.mis-datos { font-size:.68rem; font-weight:700; letter-spacing:1.4px; color:#7f94c0; margin: 2px 0 8px 2px; }
.tabla-lat { background: rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.08); border-radius:10px; padding:8px 10px;
             margin-bottom:6px; }
.tabla-lat.activa { background: rgba(96,165,250,.16); border-color: rgba(96,165,250,.45); }
.tabla-lat b { color:#fff; font-size:.88rem; word-break: break-all; }
.tabla-lat span { display:block; color:#9fb3d9; font-size:.75rem; }
.privado { font-size:.75rem; color:#9fb3d9; }
[data-testid="stSidebar"] button { background: #2563eb !important; border: 0 !important; }
[data-testid="stSidebar"] button:hover { background: #1d4ed8 !important; }
[data-testid="stSidebar"] button * { color: #fff !important; font-weight: 600; }
.st-key-idioma [data-testid="stWidgetLabel"] { margin-bottom: 4px; min-height: 0; }
.st-key-idioma [role="radiogroup"] { flex-wrap: nowrap !important; gap: 4px !important; padding-top: 0 !important; }
.st-key-idioma [role="radio"] { flex: 1 1 auto; min-width: 0; padding: 6px 2px !important; border-radius: 8px !important; }
.st-key-idioma [role="radio"] p { font-size: clamp(.6rem, 6cqi, .8rem); white-space: nowrap; }
[data-testid="stSidebar"] .st-key-idioma [role="radio"][aria-checked="false"] { background: rgba(255,255,255,.10) !important; }
[data-testid="stSidebar"] .st-key-idioma [role="radio"][aria-checked="false"]:hover { background: rgba(255,255,255,.22) !important; }

/* ── Encabezado de página ── */
.cabecera { display:flex; justify-content:space-between; align-items:flex-end; gap:18px; flex-wrap:wrap; margin: 4px 0 6px 0; }
.miga { font-size:.72rem; font-weight:700; letter-spacing:1.3px; color: var(--primario); text-transform:uppercase; margin-bottom:4px; }
.titulo { font-size: 1.85rem; font-weight: 800; color: var(--tinta); margin: 0; letter-spacing:-.4px; line-height:1.15; }
.subtitulo { color: var(--texto2); margin: 6px 0 0 0; font-size: .98rem; max-width: 900px; }
.activa-chip { background:#fff; border:1px solid var(--borde); border-radius:999px; padding:6px 14px; font-size:.82rem; color:#334155;
               box-shadow: var(--sombra); white-space:nowrap; }
.activa-chip b { color: var(--tinta); }
.flujo { display:flex; align-items:center; gap:6px; margin: 14px 0 20px 0; flex-wrap:wrap; }
.flujo .p { font-size:.78rem; padding:5px 12px; border-radius:999px; background:#fff; border:1px solid var(--borde); color:#64748b; }
.flujo .p.hecho { color: var(--ok); border-color:#bfe6cf; background:#f1fbf5; }
.flujo .p.actual { color:#fff; background: var(--primario); border-color: var(--primario); font-weight:700;
                   box-shadow: 0 4px 12px rgba(37,99,235,.3); }
.flujo .s { color:#cbd5e1; font-size:.8rem; }
.linea-cab { height:1px; background: linear-gradient(90deg, var(--borde), transparent); margin: 0 0 18px 0; }

/* ── Portada ── */
.hero { position:relative; overflow:hidden; background: linear-gradient(125deg,#0b1f44 0%,#173a85 45%,#2563eb 100%); color: white;
        border-radius: 20px; padding: 30px 34px; margin-bottom: 20px; box-shadow: 0 14px 34px rgba(11,31,68,.22); }
.hero::after { content:""; position:absolute; right:-80px; top:-80px; width:320px; height:320px; border-radius:50%;
               background: radial-gradient(circle, rgba(96,165,250,.35), transparent 70%); }
.hero .eti { font-size:.74rem; font-weight:700; letter-spacing:1.6px; color:#93c5fd; margin-bottom:8px; }
.hero h1 { color: white; font-size: 2.1rem; font-weight:800; margin: 0 0 8px 0; padding: 0; letter-spacing:-.5px; }
.hero p { color: #dbe7ff; font-size: 1.03rem; margin: 0; max-width: 820px; }
.pasos { display:flex; gap:8px; flex-wrap:wrap; margin-top:18px; position:relative; z-index:1; }
.paso { background: rgba(255,255,255,.10); border:1px solid rgba(255,255,255,.22); padding:6px 13px; border-radius:999px;
        font-size:.86rem; color:#eaf1ff; }

/* ── Tarjetas e indicadores ── */
.kpi { background: white; border:1px solid var(--borde); border-radius: 14px; padding: 14px 16px 13px 16px; box-shadow: var(--sombra);
       height: 100%; position:relative; overflow:hidden; }
.kpi::before { content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background: linear-gradient(180deg,#60a5fa,#2563eb); }
.kpi .v { font-size: 1.6rem; font-weight: 800; color: var(--tinta); line-height: 1.15; letter-spacing:-.3px; }
.kpi .l { font-size: .8rem; color: var(--texto2); margin-top: 3px; font-weight:500; }
.kpi .d { font-size: .76rem; margin-top: 5px; color: #475569; }
.tarjeta { background: white; border:1px solid var(--borde); border-radius: 14px; padding: 14px 16px; margin-bottom: 10px; box-shadow: var(--sombra); }
.tarjeta h4 { margin: 0 0 4px 0; font-size: 1.02rem; color: var(--tinta); }
.chip { display:inline-block; font-size:.73rem; padding:2px 9px; border-radius:999px; background:#eef4ff; color:#1d4ed8; margin-right:4px; font-weight:600; }
.chip.ok { background:#e8f7ee; color:var(--ok); } .chip.warn { background:#fff6e0; color:var(--alerta); } .chip.bad { background:#fdecec; color:var(--error); }
.tag { display:inline-block; color:white; font-size:.7rem; font-weight:700; padding:2px 9px; border-radius:999px; margin-right:8px; letter-spacing:.2px; }
.hallazgo { padding: 11px 13px; border-radius: 12px; background: #fff; border:1px solid var(--borde); margin-bottom: 8px; }
.sello { font-size: .77rem; color: #475569; background:#f8fafd; border:1px solid var(--borde); border-left: 3px solid var(--primario);
         padding: 7px 11px; border-radius: 8px; margin: 8px 0 14px 0; }
.vacio { text-align:center; padding: 44px 20px; border:2px dashed #c7d5ee; border-radius: 18px; background: #fff; color:#334155; }
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { border-radius: 14px; }
[data-testid="stExpander"] details { background:#fff; border-radius: 12px; border-color: var(--borde); }
[data-testid="stExpander"] summary:hover { color: var(--primario); }
[data-testid="stDataFrame"], [data-testid="stDataEditor"] { border-radius: 12px; overflow: hidden; }
[data-testid="stPlotlyChart"] { background:#fff; border:1px solid var(--borde); border-radius:14px; padding: 8px 10px; box-shadow: var(--sombra); }
[data-testid="stAlert"] { border-radius: 12px; }
[data-testid="stVerticalBlockBorderWrapper"] [data-testid="stPlotlyChart"],
[data-testid="stColumn"] [data-testid="stVerticalBlockBorderWrapper"] [data-testid="stPlotlyChart"] { border:0; box-shadow:none; padding:0;
        background: transparent; }

/* ── Botones y pestañas ── */
.stButton button, .stDownloadButton button, .stFormSubmitButton button { font-weight:600; transition: all .15s ease; }
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
        background: linear-gradient(180deg,#3b82f6,#2563eb); border: 0; box-shadow: 0 4px 12px rgba(37,99,235,.25); }
.stButton button[kind="primary"]:hover, .stFormSubmitButton button[kind="primary"]:hover { box-shadow: 0 6px 16px rgba(37,99,235,.35);
        transform: translateY(-1px); }
.stButton button[kind="secondary"]:hover { border-color: var(--primario); color: var(--primario); }
.stTabs [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid var(--borde); }
.stTabs [data-baseweb="tab"] { background: transparent; border-radius: 10px 10px 0 0; padding: 9px 16px !important; height: auto; }
.stTabs [data-baseweb="tab"]:hover { background: #eef3fb; }
.stTabs [aria-selected="true"] { background: #fff !important; border: 1px solid var(--borde); border-bottom: 2px solid #fff; }
.stTabs [aria-selected="true"] p { color: var(--primario) !important; font-weight: 700; }
.stTabs [data-baseweb="tab-highlight"] { background: var(--primario); height: 3px; }
.stTabs [data-baseweb="tab-border"] { display:none; }

/* ── Zona de carga ── */
[data-testid="stFileUploaderDropzone"] { flex-direction: column-reverse !important; gap: 14px; }
[data-testid="stFileUploaderDropzoneInstructions"] { text-align: center; display: block !important; }
[data-testid="stFileUploaderDropzoneInstructions"] > div { display: none !important; }
[data-testid="stFileUploaderDropzoneInstructions"]::before { content: "⬆  Arrastra y suelta tus archivos aquí"; display: block;
        font-size: 1.22rem; font-weight: 700; color: var(--tinta); }
[data-testid="stFileUploaderDropzoneInstructions"]::after { content: "CSV · Excel · JSON · Parquet · SQLite  —  hasta 1 GB por archivo"; display: block;
        font-size: .86rem; color: #64748b; margin-top: 4px; }
.st-key-marca_logo_up [data-testid="stFileUploaderDropzoneInstructions"]::before { content: "🖼️  Arrastra aquí el logo"; font-size: 1rem; }
.st-key-marca_logo_up [data-testid="stFileUploaderDropzoneInstructions"]::after { content: "PNG o JPG · ideal con fondo transparente"; }
.st-key-marca_logo_up [data-testid="stFileUploaderDropzone"] { padding: 10px !important; min-height: 0 !important; }
[data-testid="stFileUploaderDropzone"] button { background: linear-gradient(180deg,#3b82f6,#2563eb) !important; border: 0 !important;
        padding: 8px 22px !important; box-shadow: 0 4px 12px rgba(37,99,235,.25); }
[data-testid="stFileUploaderDropzone"] button p { font-size: 0 !important; }
[data-testid="stFileUploaderDropzone"] button p::after { content: "Buscar archivos"; font-size: 1rem; color: white; font-weight: 600; }
[data-testid="stFileUploaderDropzone"] button [data-testid="stIconMaterial"] { color: white !important; }
[data-testid="stFileUploaderDropzone"] { min-height: 210px; border: 2px dashed #93b4f0 !important;
        background: linear-gradient(180deg,#f8fbff,#eef4ff) !important; border-radius: 18px !important;
        display:flex; align-items:center; justify-content:center; }
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--primario) !important; background: #eaf1ff !important; }
.icono-col { display:inline-block; width:26px; height:26px; line-height:26px; text-align:center; border-radius:7px;
             background:#eef4ff; color:#1d4ed8; font-weight:800; margin-right:8px; }
.pie { margin-top: 40px; padding-top: 14px; border-top: 1px solid var(--borde); color:#94a3b8; font-size:.78rem;
       display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }

/* ── Teléfono: márgenes y letras más compactos, pestañas y pasos que se deslizan de lado ── */
@media (max-width: 640px) {
  .block-container { padding: 3rem .85rem 2rem .85rem !important; }
  .titulo { font-size: 1.4rem; letter-spacing: -.2px; }
  .subtitulo { font-size: .9rem; }
  .activa-chip { white-space: normal; }
  .hero { padding: 20px 18px; border-radius: 16px; margin-bottom: 14px; }
  .hero h1 { font-size: 1.45rem; }
  .hero p { font-size: .94rem; }
  .hero::after { width: 200px; height: 200px; right: -70px; top: -70px; }
  .flujo, .pasos { flex-wrap: nowrap; overflow-x: auto; padding-bottom: 4px; scrollbar-width: none; }
  .flujo .p, .paso { white-space: nowrap; flex: none; }
  .kpi { padding: 11px 13px; }
  .kpi .v { font-size: 1.3rem; }
  .tarjeta { padding: 12px 13px; }
  .stTabs [data-baseweb="tab-list"] { overflow-x: auto; flex-wrap: nowrap; scrollbar-width: none; }
  .stTabs [data-baseweb="tab"] { padding: 8px 11px !important; white-space: nowrap; }
  [data-testid="stFileUploaderDropzone"] { min-height: 150px; }
  [data-testid="stFileUploaderDropzoneInstructions"]::before { font-size: 1.02rem; }
  [data-testid="stPlotlyChart"] { padding: 4px 2px; }
  .js-plotly-plot .plotly .modebar { display: none !important; }
  .vacio { padding: 28px 14px; }
}
</style>
""", unsafe_allow_html=True)



def _css_idioma() -> str:
    """Textos que viven en el CSS (zona de carga, botones de los gráficos) en el idioma elegido."""
    if IDIOMA == "es":
        return ""
    botones = {"Download plot as a PNG": "Descargar como imagen PNG", "Zoom": "Zoom (arrastra un recuadro)", "Pan": "Mover",
               "Zoom in": "Acercar", "Zoom out": "Alejar", "Reset axes": "Volver a la vista original",
               "Reset view": "Volver a la vista original", "Reset": "Volver a la vista original",
               "Show closest data on hover": "Mostrar el dato más cercano", "Compare data on hover": "Comparar datos"}
    zona = '[data-testid="stFileUploaderDropzoneInstructions"]'
    reglas = [f'.js-plotly-plot .plotly .modebar-btn[data-title="{k}"]::after {{ content:"{idioma.t(v)}" !important; }}'
              for k, v in botones.items()]
    reglas += [f'{zona}::before {{ content: "{idioma.t("⬆  Arrastra y suelta tus archivos aquí")}"; }}',
               f'{zona}::after {{ content: "{idioma.t("CSV · Excel · JSON · Parquet · SQLite  —  hasta 1 GB por archivo")}"; }}',
               f'.st-key-marca_logo_up {zona}::before {{ content: "{idioma.t("🖼️  Arrastra aquí el logo")}"; }}',
               f'.st-key-marca_logo_up {zona}::after {{ content: "{idioma.t("PNG o JPG · ideal con fondo transparente")}"; }}',
               f'[data-testid="stFileUploaderDropzone"] button p::after {{ content: "{idioma.t("Buscar archivos")}"; }}']
    return "<style>" + "\n".join(r.replace('\\', '') for r in reglas) + "</style>"


if IDIOMA != "es":
    st.markdown(_css_idioma(), unsafe_allow_html=True)

# ─────────────────────────── Modo día / noche ───────────────────────────
# El tema lo cambia el propio Streamlit (config.toml trae [theme.light] y [theme.dark]); la app lee cuál está activo
# para ajustar sus tarjetas y gráficos. El botón del menú lateral usa el selector de tema de Streamlit.
try:
    OSCURO = (st.context.theme.type == "dark")
except Exception:  # noqa: BLE001
    OSCURO = False
gr.modo(OSCURO)
if OSCURO:
    st.markdown("""
<style>
:root { --tinta:#e2e8f0; --texto2:#a3b1c6; --borde:#26344f; --suave:#16213a; --ok:#4ade80; --alerta:#fbbf24; --error:#f87171;
        --sombra: 0 1px 2px rgba(0,0,0,.25), 0 6px 18px rgba(0,0,0,.25); }
.kpi, .tarjeta, .hallazgo, .vacio, .activa-chip, .flujo .p, [data-testid="stPlotlyChart"],
[data-testid="stExpander"] details { background:#121c31 !important; }
.kpi .d, .sello, .activa-chip { color:#b8c4d6 !important; }
.activa-chip b, .tarjeta h4, .kpi .v { color:#f1f5f9 !important; }
.sello { background:#111a2e !important; }
.flujo .p { color:#94a3b8; }
.flujo .p.hecho { color:#4ade80; border-color:#1f5137; background:#10261b !important; }
.flujo .p.actual { color:#fff; background: var(--primario) !important; }
.flujo .s { color:#475569; }
.chip { background:#1b2b4b; color:#93c5fd; }
.chip.ok { background:#10261b; color:#4ade80; } .chip.warn { background:#2b2410; color:#fbbf24; } .chip.bad { background:#2d1416; color:#f87171; }
.icono-col { background:#1b2b4b; color:#93c5fd; }
.stTabs [data-baseweb="tab"]:hover { background:#16213a; }
.stTabs [aria-selected="true"] { background:#121c31 !important; border-bottom-color:#121c31; }
.stTabs [aria-selected="true"] p { color:#93c5fd !important; }
.vacio { border-color:#334766; color:#cbd5e1; }
[data-testid="stFileUploaderDropzone"] { background: linear-gradient(180deg,#121c31,#0f1a30) !important; border-color:#3b5a92 !important; }
[data-testid="stFileUploaderDropzone"]:hover { background:#16213a !important; }
[data-testid="stFileUploaderDropzoneInstructions"]::after { color:#94a3b8; }
.miga { color:#93c5fd; }
.pie { color:#64748b; }
</style>""", unsafe_allow_html=True)

# ─────────────────────────── Estado de la sesión ───────────────────────────
ss = st.session_state
ss.setdefault("usuario", None)          # cuenta con la que se entró (None si DataCleanboard se usa sin cuentas)
ss.setdefault("tablas", {})            # nombre -> dict(original, limpia, bitacora, resumen, opciones, fuente, detalle)
ss.setdefault("activa", None)
ss.setdefault("procesados", set())     # ids de archivos ya cargados
ss.setdefault("uploader_key", 0)
ss.setdefault("metricas", [])          # modelo semántico
ss.setdefault("contexto", {})
ss.setdefault("pagina", "🏠  Inicio")
ss.setdefault("menu_completo", False)
ss["_captura"] = None                    # solo el Dashboard lo activa (para descargarlo en un archivo HTML)
ss.setdefault("negocio", {})          # tabla -> columnas de fecha, monto, segmento y cliente elegidas
ss.setdefault("faltantes_txt", ", ".join(f'"{v}"' if v == "" else v for v in carga.FALTANTES_DEFECTO))
ss.setdefault("mensajes", [])
ss.setdefault("plantilla_carga", "Automática (si coincide)")
ss.setdefault("segmento_pref", {})     # tabla -> segmento de la plantilla
ss.setdefault("comparables", {})       # tabla -> bool
ss.setdefault("docs", {})              # tabla -> {"word": bytes, "pdf": bytes}
ss.setdefault("diccionario", {})       # tabla -> {columna: {sinónimo: valor real}}
ss.setdefault("verificaciones", {})    # tabla -> [{pregunta, sql_control}]
ss.setdefault("conexiones", {})        # tabla -> archivo en la nube que se actualiza solo
ss.setdefault("detalles", {})          # tabla -> {titulo, descripcion, fuente, …, columnas: {col: descripción}}
ss.setdefault("verif_res", {})         # tabla -> resultados de la última corrida
ss.setdefault("terminos", [])          # términos de negocio: filtros con nombre, dueño y versión («pedidos grandes»)
ss.setdefault("auditoria", [])         # registro de auditoría de la sesión (también se guarda en registros/)
ss.setdefault("aprobacion", {})        # tabla -> estado del informe (Borrador / Revisado / Aprobado)
ss.setdefault("aclaraciones", {})      # (tabla, pregunta) -> {valor: columna elegida por la persona}
ss.setdefault("baterias", {})
ss.setdefault("preguntas_sel", {})     # tabla -> ids de preguntas clave que van al informe
ss.setdefault("preguntas_propias", {})  # tabla -> preguntas escritas por la persona [{pregunta, sql}]
ss.setdefault("marca", {})              # marca de la empresa para los informes: logo (base64), color oficial, área
ss.setdefault("pq_graficos", {})        # tabla -> {id de pregunta: tipo de gráfico elegido}
ss.setdefault("requerimientos", {})      # tabla -> {texto, archivo, modo («auto» o «req»), firma}: lo que pidió el jefe
ss.setdefault("visuales", {})            # tabla -> gráficos que el usuario agregó al dashboard          # tabla -> {nombre de batería: [{pregunta, sql_control}]}

# Nombres del menú en lenguaje simple (sin palabras técnicas)
P_INICIO, P_LIMPIEZA, P_VALIDACION, P_EXPLORAR = "🏠  Inicio", "🧹  Limpieza", "🛡️  Revisión de calidad", "🔎  Explorar columnas"
P_CONSULTAS, P_PERIODOS, P_INFORME, P_DASHBOARD, P_AJUSTES = ("💬  Pregúntale a tus datos", "📈  Comparar periodos", "📄  Informe",
                                                              "📊  Dashboard", "⚙️  Plantillas y ajustes")
P_TRANSFORMAR, P_VERIF, P_RIESGOS = "🔧  Preparar columnas", "✅  Comprobar cifras", "🔒  Seguridad"
P_DETALLES = "📋  Ficha de los datos"
P_REQ = "📝  Requerimiento"
P_ENVIOS, P_CUENTAS = "📬  Envío automático", "👥  Usuarios y accesos"
P_LICENCIA, P_SOPORTE = "🔑  Licencia y planes", "🛟  Ayuda y privacidad"
P_PREGUNTAS = "💡  Preguntas clave"
P_PRONOSTICO, P_CONSEJOS, P_CIERRE, P_CHILE = ("🔮  Pronóstico", "🎯  Recomendaciones", "📅  Cierre de mes",
                                               "🇨🇱  Chile: RUT, UF y SII")
# Menú por grupos. Las páginas marcadas con True son avanzadas: aparecen con «Ver todas las herramientas».
MENU = [("DATOS", [(P_INICIO, False), (P_REQ, False), (P_LIMPIEZA, False), (P_CHILE, False), (P_DETALLES, True), (P_TRANSFORMAR, True),
                   (P_VALIDACION, True), (P_EXPLORAR, True)]),
        ("ANÁLISIS", [(P_DASHBOARD, False), (P_PREGUNTAS, False), (P_CONSULTAS, False), (P_PRONOSTICO, False),
                      (P_PERIODOS, True)]),
        ("RESULTADOS", [(P_CONSEJOS, False), (P_CIERRE, False), (P_INFORME, False), (P_ENVIOS, False), (P_VERIF, True),
                        (P_RIESGOS, True)]),
        ("CONFIGURACIÓN", [(P_CUENTAS, False), (P_AJUSTES, True)] + ([(P_LICENCIA, False)] if comercial.cobro_activo() else [])
                          + [(P_SOPORTE, False)])]
PAGINAS = [p for _, ps in MENU for p, _ in ps]
AVANZADAS = {p for _, ps in MENU for p, av in ps if av}
GRUPO = {p: g.capitalize() for g, ps in MENU for p, _ in ps}
FLUJO = [(P_INICIO, "Carga"), (P_REQ, "Requerimiento"), (P_LIMPIEZA, "Limpieza"), (P_DASHBOARD, "Dashboard"), (P_PRONOSTICO, "Pronóstico"),
         (P_CONSEJOS, "Recomendaciones"), (P_CIERRE, "Cierre de mes"), (P_INFORME, "Informe")]


def paginas_visibles(completo: bool, con_chile: bool = True) -> list[str]:
    """Páginas del menú. «Chile» aparece solo si algún archivo trae RUT, regiones de Chile o el registro del SII."""
    return [p for p in PAGINAS if (completo or p not in AVANZADAS) and (con_chile or p != P_CHILE)]


def css_menu(paginas: list[str]) -> str:
    """Títulos de grupo (DATOS, ANÁLISIS…) sobre la primera página visible de cada grupo."""
    reglas = []
    for g, ps in MENU:
        vis = [p for p, _ in ps if p in paginas]
        if not vis:
            continue
        n = paginas.index(vis[0]) + 1
        sel = f'[data-testid="stSidebar"] [role="radiogroup"] > div:nth-child({n})'
        reglas.append(f'{sel} {{ margin-top: 24px; }} {sel}::before {{ content:"{idioma.t(g)}"; position:absolute; top:-20px; left:12px; '
                      'font-size:.66rem; font-weight:700; letter-spacing:1.4px; color:#7f94c0; }')
    return "<style>" + "\n".join(reglas) + "</style>"


# Los originales se guardan una sola vez: Streamlit vuelve a ejecutar este archivo en cada clic y, sin esto,
# cada ejecución envolvería al envoltorio anterior (cadena cada vez más larga).
if not hasattr(st, "_datalab_originales"):
    from streamlit.delta_generator import DeltaGenerator as _DG
    st._datalab_originales = dict(dataframe=st.dataframe, plotly=st.plotly_chart, dg_plotly=_DG.plotly_chart, dg_dataframe=_DG.dataframe)
_dataframe_original = st._datalab_originales["dataframe"]


def _df_chileno(data, *args, **kwargs):
    """st.dataframe con números en formato chileno (1.234.567,89) en las columnas decimales; los datos no cambian."""
    cc = kwargs.get("column_config") or {}
    if isinstance(data, pd.DataFrame) and IDIOMA != "es":          # tablas armadas por la app: textos y encabezados traducidos
        data = idioma.tabla(data, renombrar=False)
        kwargs["column_config"] = idioma.etiquetas(data, cc)
    if isinstance(data, pd.DataFrame) and 0 < len(data) <= 5000:
        dec = [c for c in data.columns if pd.api.types.is_float_dtype(data[c]) and c not in cc]
        if dec and data.columns.is_unique:
            miles, coma = (",", ".") if IDIOMA == "en" else (".", ",")
            data = data.style.format({c: "{:,.2f}" for c in dec}, thousands=miles, decimal=coma, na_rep="")
    return _dataframe_original(data, *args, **kwargs)


st.dataframe = _df_chileno


def _df_dg_traducido(self, data=None, *args, **kwargs):
    """Tablas dibujadas en columnas o contenedores (col.dataframe): también con encabezados, textos y cifras traducidos."""
    if isinstance(data, pd.DataFrame) and idioma.actual() != "es":
        data = idioma.tabla(data, renombrar=False)
        kwargs["column_config"] = idioma.etiquetas(data, kwargs.get("column_config"))
    return st._datalab_originales["dg_dataframe"](self, data, *args, **kwargs)


type(st._main).dataframe = _df_dg_traducido

_plotly_original = st._datalab_originales["plotly"]
CONFIG_GRAFICOS = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines"],
                   "toImageButtonOptions": {"format": "png", "scale": 2, "filename": "grafico_datacleanboard"}}
BAJA_TITULO = 46   # dónde queda la 1.ª línea del título: debajo de la franja de botones del gráfico


def _plotly_ordenado(fig, *args, **kwargs):
    """st.plotly_chart con la barra de herramientas (zoom, PNG…) ordenada y sin tapar nunca el título:
    el título baja a una franja propia, debajo de los botones."""
    kwargs["config"] = {**CONFIG_GRAFICOS, **(kwargs.get("config") or {})}
    idioma.figura(fig)
    _bajar_titulo(fig)
    cap_ = st.session_state.get("_captura")
    if cap_ is not None and hasattr(fig, "to_dict"):     # el Dashboard guarda sus gráficos para el archivo HTML
        cap_.append(fig)
    return _plotly_original(fig, *args, **kwargs)


def _bajar_titulo(fig):
    try:
        fig.update_layout(modebar=dict(bgcolor="rgba(0,0,0,0)"))
        texto = fig.layout.title.text
        if texto and (fig.layout.title.pad.t or 0) < BAJA_TITULO:
            lineas = texto.count("<br>") + 1
            fig.update_layout(title=dict(yref="container", y=1, yanchor="top", pad=dict(t=BAJA_TITULO)),
                              margin=dict(t=max(fig.layout.margin.t or 0, BAJA_TITULO + 20 * (lineas - 1) + 24)))
            if fig.layout.height:
                fig.update_layout(height=fig.layout.height + 24)
    except Exception:  # noqa: BLE001
        pass


st.plotly_chart = _plotly_ordenado

from streamlit.delta_generator import DeltaGenerator  # noqa: E402

_plotly_dg_original = st._datalab_originales["dg_plotly"]


def _plotly_dg_ordenado(self, fig, *args, **kwargs):
    """Lo mismo para gráficos dibujados en columnas o contenedores (col.plotly_chart)."""
    kwargs["config"] = {**CONFIG_GRAFICOS, **(kwargs.get("config") or {})}
    idioma.figura(fig)
    _bajar_titulo(fig)
    cap_ = st.session_state.get("_captura")
    if cap_ is not None and hasattr(fig, "to_dict"):     # el Dashboard guarda sus gráficos para el archivo HTML
        cap_.append(fig)
    return _plotly_dg_original(self, fig, *args, **kwargs)


DeltaGenerator.plotly_chart = _plotly_dg_ordenado


def lectura_md(txt: str) -> str:
    """Texto con **negritas** a HTML seguro (para tarjetas)."""
    import html as _html
    import re as _re
    return _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", _html.escape(idioma.t(str(txt))))


def kpi(valor, etiqueta, detalle=""):
    largo = ' style="font-size:1.2rem"' if len(str(valor)) > 13 else ""
    return f'<div class="kpi"><div class="v"{largo}>{valor}</div><div class="l">{etiqueta}</div>' + \
           (f'<div class="d">{detalle}</div>' if detalle else "") + "</div>"


def fila_kpis(items):
    cols = st.columns(len(items))
    for c, it in zip(cols, items):
        c.markdown(kpi(*it), unsafe_allow_html=True)


def encabezado(titulo, sub=""):
    """Encabezado de página: grupo del menú, título, descripción, tabla activa y el recorrido carga → informe."""
    pag = ss.get("pagina", P_INICIO)
    activa = ss.get("activa")
    chip = ""
    if activa and activa in ss.get("tablas", {}):
        d_ = ss.tablas[activa]["limpia"]
        chip = (f'<div class="activa-chip">📄 <b>{activa}</b> · {len(d_):,} filas · {d_.shape[1]} columnas</div>').replace(",", ".")
    hay = bool(ss.get("tablas"))
    t_act = ss.tablas.get(activa) if hay and activa in ss.tablas else None
    hecho = {P_INICIO: hay, P_LIMPIEZA: hay, P_VALIDACION: hay, P_DASHBOARD: hay,
             P_REQ: bool(activa and (ss.get("requerimientos", {}).get(activa) or {}).get("texto", "").strip()),
             P_PRONOSTICO: bool(activa and ss.get("pron_visto", {}).get(activa)),
             P_CONSEJOS: bool(activa and ss.get("consejos_visto", {}).get(activa)),
             P_CIERRE: bool(activa and ss.get("cierre_visto", {}).get(activa)),
             P_TRANSFORMAR: bool(t_act and t_act.get("pasos")),
             P_CONSULTAS: any(e["origen"] in ("Preguntar", "SQL manual") for e in ss.get("auditoria", [])),
             P_VERIF: bool(ss.get("verif_res", {}).get(activa)),
             P_INFORME: (ss.get("aprobacion", {}).get(activa) or {}).get("estado", "Borrador") != "Borrador"}
    pasos = []
    for p, etq in FLUJO:
        clase = "actual" if p == pag else ("hecho" if hecho.get(p) else "")
        pasos.append(f'<span class="p {clase}">{"✓ " if clase == "hecho" else ""}{etq}</span>')
    st.markdown(f'<div class="cabecera"><div><div class="miga">{GRUPO.get(pag, "")}</div><div class="titulo">{titulo}</div>'
                f'<div class="subtitulo">{sub}</div></div>{chip}</div>'
                f'<div class="flujo">{"<span class=s>›</span>".join(pasos)}</div><div class="linea-cab"></div>', unsafe_allow_html=True)


def lista_faltantes():
    vals = [v.strip() for v in ss.faltantes_txt.split(",")]
    return [("" if v in ('""', "''") else v) for v in vals]


def elegir_plantilla(columnas):
    modo = ss.plantilla_carga
    if modo == "Ninguna":
        return None
    todas = plantillas.listar()
    if modo == "Automática (si coincide)":
        return plantillas.mejor(columnas, todas)
    return next((p for p in todas if p["nombre"] == modo), None)


def aplicar_plantilla(nombre, p):
    """Aplica una plantilla a una tabla ya cargada: reglas, segmento, contexto, columnas obligatorias y métricas."""
    t = ss.tablas[nombre]
    op = plantillas.opciones_de(p, [str(c).strip() for c in t["original"].columns])
    t["pasos"] = [dict(x) for x in p.get("pasos", [])]
    procesar(nombre, op)
    t["requeridas"] = list(p.get("requeridas", []))
    t["plantilla"] = p["nombre"]
    if p.get("contexto"):
        ss.contexto[nombre] = p["contexto"]
    if p.get("segmento") and p["segmento"] in t["limpia"].columns:
        ss.segmento_pref[nombre] = p["segmento"]
    ss.comparables[nombre] = bool(p.get("comparables"))
    t["conocidas"] = dict(p.get("conocidas") or {})
    if p.get("diccionario"):
        ss.diccionario[nombre] = {c: ({a: col for a, col in m.items() if col in t["limpia"].columns} if c == nl.COLUMNAS else dict(m))
                                  for c, m in p["diccionario"].items() if c == nl.COLUMNAS or c in t["limpia"].columns}
    if p.get("detalles"):
        d_ = dict(p["detalles"])
        d_["columnas"] = {c: v for c, v in (d_.get("columnas") or {}).items() if c in t["limpia"].columns}
        ss.detalles[nombre] = d_
    if p.get("verificaciones"):
        ss.verificaciones[nombre] = plantillas.verificaciones_para(p, nombre)
        ss.verif_res.pop(nombre, None)
    if p.get("baterias"):
        ss.baterias[nombre] = plantillas.baterias_para(p, nombre)
    if p.get("terminos"):
        ss.terminos = [x for x in ss.terminos if x["tabla"] != nombre] + plantillas.terminos_para(p, nombre)
    existentes = {m["nombre"] for m in ss.metricas}
    for m in plantillas.metricas_para(p, nombre):
        if m["nombre"] in existentes:
            m["nombre"] = f"{m['nombre']}_{nombre}"
        if m["nombre"] not in existentes:
            ss.metricas.append(m)
            existentes.add(m["nombre"])


def agregar_tablas(nuevas):
    """Agrega tablas al proyecto y las limpia automáticamente (con la plantilla que corresponda). Devuelve sus nombres."""
    nombres = []
    for t in nuevas:
        nombre = carga.nombre_tabla(t["nombre"], ss.tablas.keys())
        op = t.get("opciones") or Opciones()
        ss.tablas[nombre] = dict(original=t["df"], opciones=op, fuente=t["fuente"], detalle=t["detalle"], requeridas=[],
                                 plantilla=None, pasos=[], bytes=t.get("bytes"))
        procesar(nombre, op)
        res = ss.tablas[nombre]["resumen"]
        ss.activa = nombre
        nombres.append(nombre)
        if t.get("sin_plantilla"):
            continue
        p = elegir_plantilla([str(c).strip() for c in t["df"].columns])
        if p:
            aplicar_plantilla(nombre, p)
            res = ss.tablas[nombre]["resumen"]
            ss.mensajes.append(f"📐 Se aplicó la plantilla «{p['nombre']}» a «{nombre}».")
        ss.mensajes.append(f"💡 Hay preguntas clave de negocio listas para «{nombre}»: míralas en «Preguntas clave».")
        ss.mensajes.append(f"✅ «{nombre}» cargada y limpiada: {res['despues']['filas']:,} filas · "
                           f"{res['antes']['duplicados']} duplicados eliminados · {res['antes']['faltantes']} faltantes tratados".replace(",", "."))
    return nombres


def kpi_principal(nombre):
    """Métrica principal de la tabla frente a su línea base (año anterior completo). None si no se puede calcular."""
    info = ss.detalles.get(nombre) or {}
    m = next((x for x in ss.metricas if x["tabla"] == nombre and x["nombre"] == info.get("metrica_principal")), None)
    df_ = ss.tablas[nombre]["limpia"]
    fechas_ = an.columnas_fecha(df_)
    if not m or not fechas_:
        return None
    base_a, act_a = lectura.linea_base(df_, fechas_[0])
    if not base_a:
        return None
    vals = {}
    for anio in (base_a, act_a):
        sql_ = consultas.compilar(nombre, m["sql"], m.get("filtro", ""), anios={fechas_[0]: anio}, alias=m["nombre"])
        vals[anio] = consultas.ejecutar(sql_, tablas_limpias()).iloc[0, 0]
    var = (vals[act_a] / vals[base_a] - 1) if vals[base_a] else None
    return dict(metrica=m, decision=info.get("decision", ""), base=base_a, actual=act_a, v_base=vals[base_a],
                v_actual=vals[act_a], var=var)


def procesar(nombre, op=None):
    """Carga → limpieza → transformación. t["base"] = datos limpios; t["limpia"] = datos listos (limpios y transformados),
    que es lo que usan validación, consultas, informe y dashboard."""
    t = ss.tablas[nombre]
    op = op or t["opciones"]
    t["base"], t["bitacora"], t["resumen"] = limpiar(t["original"], op)
    t["opciones"] = op
    t["limpia"], t["registro_tx"] = transformacion.aplicar(t["base"], t.get("pasos") or [])
    ss.docs.pop(nombre, None)
    if ss.aprobacion.get(nombre, {}).get("estado", "Borrador") != "Borrador":   # los datos cambiaron: vuelve a borrador
        ss.aprobacion[nombre] = gobierno.cambiar(ss.aprobacion[nombre], "Borrador", "", "", "los datos cambiaron")


def conectar_nube(url, cada_min, nombre_deseado=""):
    """Conecta un archivo en la nube: lo descarga, lo carga como tabla(s) y lo deja vigilado."""
    d = nube.descargar(url)
    archivo = (carga.nombre_tabla(nombre_deseado) + "." + d["extension"]) if nombre_deseado.strip() else nube.nombre_sugerido(url, d["extension"])
    leidas = carga.leer_archivo(archivo, d["datos"], lista_faltantes())
    for t_ in leidas:
        t_["fuente"] = f"☁️ {d['servicio']} · {t_['fuente']}"
    nombres = agregar_tablas(leidas)
    for i, n in enumerate(nombres):
        ss.conexiones[n] = dict(url=url, servicio=d["servicio"], archivo=archivo, indice=i, cada_min=cada_min,
                                huella=d["huella"], ultima_revision=d["fecha"], ultima_actualizacion=d["fecha"],
                                historial=[(d["fecha"], len(ss.tablas[n]["original"]), "conectado")], error=None)
    return nombres


def conectar_base(url, consulta, tablas_bd, cada_min):
    """Conecta una base de datos: carga las tablas (o la consulta) y las deja vigiladas para refrescarlas solas."""
    leidas = carga.leer_base_externa(url, consulta if consulta else tablas_bd)
    origenes = [(consulta, None)] if consulta else [(None, t_) for t_ in tablas_bd]
    huellas = [carga.huella_df(t_["df"]) for t_ in leidas]
    nombres = agregar_tablas(leidas)
    ahora = dt.datetime.now()
    for n, (cons_, tabla_), h in zip(nombres, origenes, huellas):
        ss.conexiones[n] = dict(tipo="base", url=url, consulta=cons_, tabla_origen=tabla_, servicio=f"Base {carga.motor_legible(url)}",
                                cada_min=cada_min, huella=h, ultima_revision=ahora, ultima_actualizacion=ahora,
                                historial=[(ahora, len(ss.tablas[n]["original"]), "conectado")], error=None)
    return nombres


def actualizar_nube(nombre):
    """Vuelve a leer el archivo en la nube o la base de datos. Si cambió, recarga la tabla (limpieza + transformación +
    plantilla). Devuelve True si cambió."""
    c = ss.conexiones[nombre]
    ahora = dt.datetime.now()
    c["ultima_revision"] = ahora
    try:
        if c.get("tipo") == "base":
            df_b, huella_b = carga.leer_base_conexion(c["url"], c.get("consulta"), c.get("tabla_origen"))
            d = dict(huella=huella_b)
        else:
            d = nube.descargar(c["url"])
    except Exception as e:  # noqa: BLE001
        c["error"] = f"{ahora:%H:%M} · no se pudo leer: {e}"
        return False
    c["error"] = None
    if d["huella"] == c["huella"]:
        return False
    if c.get("tipo") == "base":
        nueva = dict(df=df_b, bytes=None)
    else:
        leidas = carga.leer_archivo(c["archivo"], d["datos"], lista_faltantes())
        nueva = leidas[c["indice"]] if c["indice"] < len(leidas) else leidas[0]
    t = ss.tablas[nombre]
    antes = len(t["original"])
    t["original"] = nueva["df"]
    t["bytes"] = nueva.get("bytes")
    procesar(nombre)
    ss.verif_res.pop(nombre, None)
    c.update(huella=d["huella"], ultima_actualizacion=ahora)
    dif = len(t["original"]) - antes
    c["historial"].append((ahora, len(t["original"]), f"{dif:+d} filas" if dif else "datos modificados"))
    c["historial"] = c["historial"][-50:]
    ss.mensajes.append(f"☁️ «{nombre}» se actualizó desde {c['servicio']}: {antes:,} → {len(t['original']):,} filas.".replace(",", "."))
    return True


def reaplicar(nombre, op):
    procesar(nombre, op)


def validacion_de(nombre):
    t = ss.tablas[nombre]
    return validaciones.validar(t["limpia"], t["original"], t["resumen"], t.get("requeridas") or [],
                                conocidas=t.get("conocidas"))


def veredicto_de(nombre):
    t = ss.tablas[nombre]
    return validaciones.veredicto(validacion_de(nombre), t["resumen"], t["limpia"])




def abrir_proyecto(datos: bytes, archivo: str):
    """Reemplaza la sesión por el proyecto guardado y vuelve a ejecutar carga → limpieza → transformación."""
    p = proyecto.abrir(datos)
    for k in ("tablas", "metricas", "terminos", "contexto", "segmento_pref", "comparables", "diccionario", "verificaciones",
              "detalles", "auditoria", "aprobacion", "baterias", "visuales", "aclaraciones", "docs", "verif_res", "conexiones",
              "comparacion_modelos", "preguntas_sel", "preguntas_propias", "pq_graficos", "marca", "negocio", "requerimientos"):
        ss[k] = [] if k in ("metricas", "terminos", "auditoria") else {}
    for k, v in p["sesion"].items():
        if v is not None:
            ss[k] = v
    aprob = dict(ss.aprobacion)
    for n, t in p["tablas"].items():
        ss.tablas[n] = t
        procesar(n, t["opciones"])
    ss.aprobacion = aprob            # procesar() no debe devolver a borrador un informe que ya estaba aprobado
    ss.activa = p["meta"].get("activa") if p["meta"].get("activa") in ss.tablas else next(iter(ss.tablas), None)
    gobierno.registrar(ss.auditoria, gobierno.entrada("Proyecto", ss.activa or "", f"abrir {archivo}",
                                                      resultado=f"{len(ss.tablas)} tablas"))
    ss.mensajes.append(f"📂 Proyecto «{archivo}» abierto: {len(ss.tablas)} tablas, {len(ss.metricas)} métricas y "
                       f"{len(ss.terminos)} términos de negocio, guardado el {p['meta'].get('guardado', '')[:16].replace('T', ' ')}.")
    return p


def _abrir_proyecto_cb(arch):
    try:
        abrir_proyecto(arch.getvalue(), arch.name)
        ss.uploader_key += 1
        ss.pagina = P_INICIO
    except ValueError as e:
        ss.error_proyecto = str(e)


# ───────────── Mis gráficos (al estilo Power BI) ─────────────
def mostrar_visual(df, v, alto=360):
    tipo_r, obj = visuales.figura(df, v, alto)
    if tipo_r == "plotly":
        st.plotly_chart(obj, width="stretch", key=f"vis_{v['id']}")
    elif tipo_r == "tarjeta":
        st.markdown(kpi(visuales.formato_tarjeta(obj["valor"]), obj["etiqueta"],
                        f"{an.fmt(obj['filas'])} filas" + (" · con filtros" if v.get("filtros") else "")), unsafe_allow_html=True)
    elif tipo_r == "tabla":
        st.markdown(f"**{visuales.titulo_auto(v)}**")
        st.dataframe(obj, hide_index=True, width="stretch", height=min(38 * (len(obj) + 1) + 4, alto))
    else:
        st.info(obj)


@st.dialog("Gráfico", width="large")
def editor_visual(nombre, df, vid=None):
    lista = ss.visuales.setdefault(nombre, [])
    v0 = next((x for x in lista if x["id"] == vid), None)
    if v0 is None:     # gráfico nuevo: el id se mantiene mientras el diálogo está abierto
        nid = ss.setdefault(f"_vis_nuevo_{nombre}", visuales.nuevo("📊 Columnas")["id"])
        v0 = visuales.nuevo("📊 Columnas", id=nid)
    k = f"ve_{v0['id']}"
    c = visuales.campos(df)
    tipos = list(visuales.TIPOS)
    if not mapas.hay_mapa(mapas.detectar(df)):
        tipos.remove("🌍 Mapa")
    tipo = st.selectbox("Tipo de gráfico", tipos, index=tipos.index(v0["tipo"]) if v0["tipo"] in tipos else 0, key=f"{k}_tipo")
    t = visuales.TIPOS[tipo]
    st.caption(t["ayuda"])
    v = dict(v0, tipo=tipo)

    def elegir(etq, opciones, actual, clave, vacio=None):
        ops = ([vacio] if vacio else []) + opciones
        i = ops.index(actual) if actual in ops else 0
        r = st.selectbox(etq, ops, index=i, key=f"{k}_{clave}")
        return None if r == vacio else r

    a, b = st.columns(2)
    if t.get("xy"):
        with a:
            v["eje"] = elegir("Eje X (número)", c["numeros"], v0.get("eje"), "x")
        with b:
            v["valor"] = elegir("Eje Y (número)", [x for x in c["numeros"] if x != v["eje"]], v0.get("valor"), "y")
        v["leyenda"] = elegir("Color por (opcional)", c["categorias"], v0.get("leyenda"), "ley", "(ninguno)")
        if t.get("burbuja"):
            v["tamano"] = elegir("Tamaño de la burbuja (número)", [x for x in c["numeros"] if x not in (v["eje"], v["valor"])],
                                 v0.get("tamano"), "tam", "(igual para todas)")
    elif t.get("solo_columna"):
        v["valor"] = elegir("Número", c["numeros"], v0.get("valor"), "val")
        if t.get("dist"):
            v["grupo"] = elegir("Comparar por (opcional)", [x for x in c["categorias"] if df[x].nunique() <= 20],
                                v0.get("grupo"), "grp", "(sin grupos)")
    else:
        if t.get("eje"):
            with a:
                v["eje"] = elegir("Eje (categoría o fecha)", c["ejes"], v0.get("eje"), "eje")
                if v["eje"] in c["fechas"]:
                    v["periodo"] = st.selectbox("Agrupar fechas por", list(visuales.PERIODOS),
                                                index=list(visuales.PERIODOS).index(v0.get("periodo") or "Mes"), key=f"{k}_per")
                elif tipo not in ("🍩 Dona",):
                    v["top"] = st.number_input("Mostrar las primeras (0 = todas)", 0, 500, int(v0.get("top") or 10), key=f"{k}_top")
                else:
                    v["top"] = 6
        with b:
            v["calculo"] = st.selectbox("Cálculo", list(visuales.CALCULOS),
                                        index=list(visuales.CALCULOS).index(v0.get("calculo") or "Suma"), key=f"{k}_calc")
            if v["calculo"] != "Conteo de filas":
                v["valor"] = elegir("Valor", c["numeros"] if v["calculo"] != "Valores distintos" else list(df.columns),
                                    v0.get("valor"), "val")
            else:
                v["valor"] = None
        if t.get("gauge"):
            meta_ = st.number_input("Meta (opcional, 0 = automática)", value=float(v0.get("meta") or 0), key=f"{k}_meta")
            v["meta"] = meta_ or None
        if t.get("leyenda") in ("sí", "opcional"):
            ops_ley = [x for x in c["categorias"] if x != v.get("eje")]
            v["leyenda"] = elegir("Leyenda (segunda categoría)" + ("" if t["leyenda"] == "sí" else ", opcional"), ops_ley,
                                  v0.get("leyenda"), "ley", None if t["leyenda"] == "sí" else "(ninguna)")
        else:
            v["leyenda"] = None
    # Filtros propios del gráfico
    previos = {f["columna"]: f["valores"] for f in v0.get("filtros") or []}
    cols_f = st.multiselect("Filtros de este gráfico (opcional)", c["filtrables"],
                            default=[x for x in previos if x in c["filtrables"]], key=f"{k}_fcols", max_selections=4)
    filtros = []
    for col in cols_f:
        vals = sorted(df[col].dropna().astype(str).unique())[:300]
        sel = st.multiselect(f"Valores de {col}", vals, default=[x for x in previos.get(col, []) if x in vals], key=f"{k}_f_{col}")
        if sel:
            filtros.append(dict(columna=col, valores=sel))
    v["filtros"] = filtros
    a2, b2 = st.columns([2, 1])
    v["titulo"] = a2.text_input("Título (vacío = automático)", value=v0.get("titulo") or "", key=f"{k}_tit",
                                placeholder=visuales.titulo_auto(dict(v, titulo="")))
    v["ancho"] = b2.radio("Ancho", ["Mitad", "Completo"], index=0 if v0.get("ancho", "Mitad") == "Mitad" else 1,
                          horizontal=True, key=f"{k}_ancho")
    falta = visuales.valido(df, v)
    st.markdown("**Vista previa**")
    if falta:
        st.info(falta)
    else:
        with st.container(border=True):
            mostrar_visual(df, dict(v, id=f"prev_{v0['id']}"), alto=300)
    if st.button("💾 Guardar cambios" if vid else "➕ Agregar al dashboard", type="primary", disabled=bool(falta),
                 width="stretch", key=f"{k}_ok"):
        if vid:
            ss.visuales[nombre] = [v if x["id"] == vid else x for x in lista]
        else:
            lista.append(v)
            ss.pop(f"_vis_nuevo_{nombre}", None)
        gobierno.registrar(ss.auditoria, gobierno.entrada("Dashboard", nombre, f"{'editar' if vid else 'agregar'} gráfico",
                                                          resultado=f"{v['tipo']} · {visuales.titulo_auto(v)}"))
        st.rerun()


def mis_graficos(nombre, df):
    """Sección «Mis gráficos»: el usuario arma su propio tablero sobre la tabla elegida."""
    ss.setdefault("visuales", {})
    lista = ss.visuales.setdefault(nombre, [])
    c1, c2 = st.columns([4, 1.2], vertical_alignment="bottom")
    c1.markdown("#### 🧩 Mis gráficos")
    c1.caption("Arma tu propio tablero como en Power BI: elige el tipo de gráfico, los campos, el cálculo y los filtros. "
               "Puedes editarlos o quitarlos, y se guardan con el proyecto.")
    if c2.button("➕ Agregar gráfico", type="primary", width="stretch", key=f"add_vis_{nombre}"):
        editor_visual(nombre, df)
    if not lista:
        st.caption("Todavía no agregas gráficos propios. Pulsa **➕ Agregar gráfico** y elige entre columnas, barras, líneas, "
                   "área, dona, dispersión, histograma, matriz de calor, mapa, tarjeta o tabla.")
        return
    fila = []
    def pintar(grupo):
        cols = [st.container()] if grupo[0].get("ancho") == "Completo" else st.columns(2, gap="medium")
        for col, v in zip(cols, grupo):
            with col, st.container(border=True):
                falta = visuales.valido(df, v)
                h1, h2, h3, h4 = st.columns([6, 1, 1, 1], vertical_alignment="center")
                ops_t = visuales.compatibles(df, v)
                nuevo_t = h1.selectbox("Tipo de gráfico", ops_t, index=ops_t.index(v["tipo"]) if v["tipo"] in ops_t else 0,
                                       key=f"tipo_rap_{v['id']}", label_visibility="collapsed",
                                       help="Cambia el tipo de gráfico aquí mismo; los campos y filtros se mantienen."
                                            + (f" Tiene {len(v['filtros'])} filtro(s)." if v.get("filtros") else ""))
                if nuevo_t != v["tipo"]:
                    v["tipo"] = nuevo_t
                    if visuales.TIPOS[nuevo_t].get("leyenda") == "no":
                        v["leyenda"] = None
                    st.rerun()
                if h2.button("✏️", key=f"ed_{v['id']}", help="Editar"):
                    editor_visual(nombre, df, v["id"])
                if h3.button("⧉", key=f"dup_{v['id']}", help="Duplicar"):
                    lista.insert(lista.index(v) + 1, dict(v, id=visuales.nuevo(v["tipo"])["id"]))
                    st.rerun()
                if h4.button("🗑️", key=f"del_{v['id']}", help="Quitar"):
                    ss.visuales[nombre] = [x for x in lista if x["id"] != v["id"]]
                    st.rerun()
                if falta:
                    st.warning(falta)
                else:
                    mostrar_visual(df, v)
    for v in lista:
        if v.get("ancho") == "Completo":
            if fila:
                pintar(fila); fila = []
            pintar([v])
        else:
            fila.append(v)
            if len(fila) == 2:
                pintar(fila); fila = []
    if fila:
        pintar(fila)


def tablas_limpias():
    return {n: t["limpia"] for n, t in ss.tablas.items()}


def ir_a(pagina):
    ss.pagina = pagina


def abrir(nombre, pagina):
    ss.activa = nombre
    ss.pagina = pagina


@st.cache_data(show_spinner=False)
def analizar_cache(df, resumen_json, segmento, comparables):
    return an.analizar(df, json.loads(resumen_json), segmento, comparables)


def analisis_de(nombre, segmento="__auto__", comparables=False):
    t = ss.tablas[nombre]
    seg = an.mejor_segmento(t["limpia"]) if segmento == "__auto__" else segmento
    return analizar_cache(t["limpia"], json.dumps(t["resumen"]), seg, comparables)


@st.cache_data(show_spinner=False)
def _preguntas_cache(df, nombre, propias_json):
    items = pq.sugerir(df, nombre) + [pq.propia(x["pregunta"], x["sql"]) for x in json.loads(propias_json)]
    out = []
    for p in items:
        r = pq.responder(p, df, nombre)
        out.append({**p, **r, "grafico_datos": pq.datos_grafico(p, r["tabla"]) if not r["error"] else None})
    return out


def explicacion_de(nombre):
    t = ss.tablas[nombre]
    return explicacion.explicar(t["limpia"], nombre, t.get("resumen"), ss.detalles.get(nombre),
                                [p["pregunta"] for p in preguntas_de(nombre) if not p["error"]])


def preguntas_de(nombre):
    """Preguntas clave del dataset (sugeridas + propias) con su respuesta ya calculada."""
    return _preguntas_cache(ss.tablas[nombre]["limpia"], nombre, json.dumps(ss.preguntas_propias.get(nombre, [])))


def preguntas_elegidas(nombre):
    """Las preguntas marcadas para el informe (por defecto, todas las que tienen respuesta)."""
    todas = [p for p in preguntas_de(nombre) if not p["error"]]
    sel = ss.preguntas_sel.get(nombre)
    return [p for p in todas if sel is None or p["id"] in sel]


def preguntas_para_documento(nombre):
    tipos = ss.get("pq_graficos", {}).get(nombre, {})
    return [dict(pregunta=p["pregunta"], por_que=p["por_que"], respuesta=p["respuesta"], tabla=pq.tabla_presentable(p["tabla"]),
                 grafico=None if not p["grafico_datos"] or tipos.get(p["id"]) == "📋 Solo tabla"
                 else {**p["grafico_datos"], "elegido": tipos.get(p["id"], "")})
            for p in preguntas_elegidas(nombre)]


# ─────────────── Requerimiento del jefe: modo «Automático» o «Automático según el requerimiento» ───────────────
def req_de(nombre) -> dict:
    """Requerimiento guardado de una tabla: {texto, archivo, modo, firma}. El modo por defecto es «Automático»."""
    r = ss.requerimientos.setdefault(nombre, {})
    r.setdefault("texto", "")
    r.setdefault("modo", rq.MODO_AUTO)
    return r


def modo_req(nombre) -> bool:
    """¿La tabla trabaja «según el requerimiento»? (solo si hay un requerimiento escrito)."""
    r = ss.requerimientos.get(nombre) or {}
    return r.get("modo") == rq.MODO_REQ and bool((r.get("texto") or "").strip())


@st.cache_data(show_spinner=False)
def _req_cache(texto, df, nombre, metricas_json, dicc_json, terminos_json):
    return rq.resolver(texto, df, nombre, json.loads(metricas_json), json.loads(dicc_json) or None, json.loads(terminos_json))


def requerimiento_resuelto(nombre):
    """Tareas del requerimiento ya resueltas con los datos limpios (None si no hay requerimiento)."""
    texto = req_de(nombre)["texto"]
    if not texto.strip():
        return None
    return _req_cache(texto, ss.tablas[nombre]["limpia"], nombre, json.dumps(ss.metricas, default=str),
                      json.dumps(ss.diccionario.get(nombre) or {}, default=str), json.dumps(ss.terminos, default=str))


def aplicar_modo(nombre):
    """Deja la tabla como pide el modo elegido. «Automático»: la limpieza y las preguntas de siempre.
    «Según el requerimiento»: la limpieza que se pidió y, en el informe, solo las preguntas del requerimiento.
    No hace nada si el texto y el modo no cambiaron desde la última vez."""
    if nombre not in ss.tablas:
        return
    r, t = req_de(nombre), ss.tablas[nombre]
    firma = json.dumps([r["modo"], r["texto"]])
    if r.get("firma") == firma:
        return
    # 1. Deshace lo que dejó el requerimiento anterior
    base_op = t.pop("opciones_auto", None) or t["opciones"]
    ss.preguntas_propias[nombre] = [x for x in ss.preguntas_propias.get(nombre, []) if x.get("origen") != "requerimiento"]
    if "sel_previa" in r:
        ss.preguntas_sel[nombre] = r.pop("sel_previa")
        if ss.preguntas_sel[nombre] is None:
            ss.preguntas_sel.pop(nombre, None)
    objetivo = base_op
    if modo_req(nombre):
        # 2. Limpieza pedida (duplicados, faltantes, datos personales…) sobre las reglas automáticas
        cambios, _ = rq.pedido_limpieza(r["texto"])
        if cambios:
            objetivo = replace(base_op, **cambios)
            t["opciones_auto"] = base_op
    if objetivo != t["opciones"]:
        procesar(nombre, objetivo)
    if modo_req(nombre):
        # 3. El informe lleva las preguntas del requerimiento (y solo ellas)
        res = requerimiento_resuelto(nombre)
        resueltas = [x for x in res["tareas"] if x["tipo"] != "sin_resolver"]
        conocidas_ = {x["pregunta"].lower() for x in ss.preguntas_propias.get(nombre, [])}
        ss.preguntas_propias[nombre] = ss.preguntas_propias.get(nombre, []) + [
            dict(pregunta=x["texto"], sql=x["sql"], origen="requerimiento") for x in resueltas if x["texto"].lower() not in conocidas_]
        r["sel_previa"] = ss.preguntas_sel.get(nombre)
        ss.preguntas_sel[nombre] = [x["id"] for x in resueltas]
    r["firma"] = firma


def elegir_modo(nombre, modo, ir=None):
    req_de(nombre)["modo"] = modo
    aplicar_modo(nombre)
    if ir:
        ss.pagina = ir


def visual_req(nombre, x) -> dict:
    """Gráfico del Dashboard para una tarea del requerimiento, con el tipo que eligió la persona (si lo cambió)."""
    v = visuales.nuevo(**{**x["visual"], "id": f"req_{carga.nombre_tabla(nombre)}_{x['n']}"})
    elegido = (req_de(nombre).get("tipos") or {}).get(str(x["n"]))
    if elegido in visuales.TIPOS and v["tipo"] != "🔢 Tarjeta (KPI)":
        v["tipo"] = elegido
    return v


def tablero_req(nombre, df, res, clave, editable=True):
    """Indicadores y gráficos que pidió el requerimiento, en el orden en que se pidieron."""
    indicadores = [x for x in res["tareas"] if x["tipo"] == "indicador"]
    graficos = [x for x in res["tareas"] if x["tipo"] == "pregunta" and x.get("visual")]
    if indicadores:
        valores = []
        for x in indicadores:
            v0 = x["tabla"].iloc[0, 0]
            valores.append((an.fmt(v0) if isinstance(v0, (int, float, np.number)) else str(v0), x["texto"].rstrip(".")))
        for i in range(0, len(valores), 4):
            fila_kpis(valores[i:i + 4])
    for i in range(0, len(graficos), 2):
        cols_ = st.columns(2, gap="medium")
        for col_, x in zip(cols_, graficos[i:i + 2]):
            with col_, st.container(border=True):
                v = visual_req(nombre, x)
                if editable:
                    ops_ = visuales.compatibles(df, v)
                    nuevo_ = st.selectbox("Tipo de gráfico", ops_, index=ops_.index(v["tipo"]) if v["tipo"] in ops_ else 0,
                                          key=f"req_tipo_{clave}_{nombre}_{x['n']}", label_visibility="collapsed")
                    if nuevo_ != v["tipo"]:
                        req_de(nombre).setdefault("tipos", {})[str(x["n"])] = nuevo_
                        st.rerun()
                falta_ = visuales.valido(df, v)
                if falta_:
                    st.warning(falta_)
                else:
                    mostrar_visual(df, v)
    sin_graf = [x for x in res["tareas"] if x["tipo"] == "pregunta" and not x.get("visual")]
    for x in sin_graf:
        with st.container(border=True):
            st.markdown(f"**{x['texto']}**  \n{x['respuesta']}")
            st.dataframe(pq.tabla_presentable(x["tabla"]), hide_index=True, width="stretch", height=min(38 * (len(x["tabla"]) + 1) + 4, 300))


def informe_req_archivos(nombre, res):
    """Función que arma el contenido del informe al pulsar «Descargar». Los datos de la sesión se leen aquí, al dibujar la
    página: Streamlit arma la descarga en otro hilo, donde `ss` ya no existe."""
    t = ss.tablas[nombre]
    marca_doc = dict(logo=base64.b64decode(ss.marca["logo"]) if ss.marca.get("logo") else None,
                     color=ss.marca.get("color"), area=ss.marca.get("area", ""))
    _, notas_ = rq.pedido_limpieza(req_de(nombre)["texto"]) if modo_req(nombre) else ({}, [])
    datos_ = (nombre, t["fuente"], req_de(nombre)["texto"], res, t["resumen"], notas_)
    firma_ = dict(marca=marca_doc, empresa=ss.marca.get("empresa", ""), autor=ss.get("usuario") or "")
    return lambda: informe_req.armar(*datos_, **firma_)


# ─────────────── Negocio: columnas, pronóstico, alertas y recomendaciones ───────────────
def columnas_negocio(nombre) -> dict:
    """Fecha, monto, segmento y cliente de la tabla: los que eligió la persona o, si no, los que adivina la app."""
    df_ = ss.tablas[nombre]["limpia"]
    auto = al.elegir_columnas(df_)
    elegidas = ss.negocio.get(nombre) or {}
    return {k: (elegidas[k] if k in elegidas and (elegidas[k] is None or elegidas[k] in df_.columns) else v)
            for k, v in auto.items()}


def selector_negocio(nombre, clave, expandido=False) -> dict:
    """Permite cambiar qué columnas son la fecha, el monto, el grupo y el cliente. Se guarda con el proyecto."""
    df_ = ss.tablas[nombre]["limpia"]
    cols = columnas_negocio(nombre)
    fechas_ = an.columnas_fecha(df_)
    montos_ = an.metricas(df_)
    textos_ = [c for c in df_.columns if not pd.api.types.is_numeric_dtype(df_[c]) and c not in fechas_]
    with st.expander("⚙️ Columnas que se usan (cámbialas si la app eligió mal)", expanded=expandido or not (cols["fecha"] and cols["monto"])):
        c1, c2, c3, c4 = st.columns(4)

        def caja(col, etiqueta, opciones, actual, k):
            ops = ["(ninguna)"] + list(opciones)
            v = col.selectbox(etiqueta, ops, index=ops.index(actual) if actual in ops else 0, key=f"{clave}_{k}_{nombre}")
            return None if v == "(ninguna)" else v
        nuevo = dict(fecha=caja(c1, "📅 Fecha", fechas_, cols["fecha"], "f"),
                     monto=caja(c2, "💰 Monto (lo que se suma)", montos_, cols["monto"], "m"),
                     segmento=caja(c3, "🗂️ Agrupar por (producto, categoría, zona…)", textos_ + [c for c in df_.columns if c not in textos_ and c not in fechas_ and c not in montos_], cols["segmento"], "s"),
                     cliente=caja(c4, "👤 Cliente", textos_, cols["cliente"], "c"))
    if nuevo != cols:
        ss.negocio[nombre] = nuevo
    return nuevo


@st.cache_data(show_spinner=False, max_entries=30)
def _pron_cache(df_, fecha, monto, calculo, meses, metodo):
    serie_, nota_ = pr.serie_mensual(df_, fecha, monto, calculo)
    return pr.pronosticar(serie_, meses, metodo), nota_


def pronostico_de(nombre, cols=None, meses=3, metodo=None, calculo="Suma"):
    cols = cols or columnas_negocio(nombre)
    if not cols.get("fecha"):
        return None, ""
    df_ = ss.tablas[nombre]["limpia"]
    usar = [cols["fecha"]] + ([cols["monto"]] if cols.get("monto") else [])
    return _pron_cache(df_[usar], cols["fecha"], cols.get("monto"), calculo if cols.get("monto") else "Cantidad de registros",
                       meses, metodo)


@st.cache_data(show_spinner=False, max_entries=30)
def _alertas_cache(df_, cols_json, resumen_json, pron_ok):
    cols_ = json.loads(cols_json)
    res_ = json.loads(resumen_json)
    pron_ = None
    if pron_ok and cols_.get("fecha") and cols_.get("monto"):
        serie_, _ = pr.serie_mensual(df_, cols_["fecha"], cols_["monto"])
        pron_ = pr.pronosticar(serie_, 3)
    return al.generar(df_, cols_, res_, pron=pron_), rc.generar(df_, cols_, res_, pron_)


def alertas_y_consejos(nombre):
    """(alertas, recomendaciones) de la tabla, con las columnas elegidas."""
    cols = columnas_negocio(nombre)
    t_ = ss.tablas[nombre]
    return _alertas_cache(t_["limpia"], json.dumps(cols), json.dumps(t_["resumen"], default=str), True)


def cifras_de(nombre, cols=None):
    """Cifras clave verificadas por dos caminos (sello ✔)."""
    cols = cols or columnas_negocio(nombre)
    df_ = ss.tablas[nombre]["limpia"]
    return cifras.cifras_tabla(df_, nombre, cols.get("monto"))


def mostrar_alertas(lista, maximo=None):
    for a_ in lista[:maximo]:
        st.markdown(al.html(a_), unsafe_allow_html=True)


def mostrar_consejo(i, r):
    with st.container(border=True):
        st.markdown(f'<div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap">'
                    f'<b style="font-size:1.05rem">{i}. {r["icono"]} {r["titulo"]}</b>'
                    f'<span style="font-size:.8rem;color:{r["color"]};font-weight:700">Prioridad {r["prioridad"]} · '
                    f'{r["area"]} · {r["plazo"]}</span></div>', unsafe_allow_html=True)
        st.markdown(f"**Por qué:** {r['por_que']}")
        st.markdown("**Qué hacer:**\n" + "\n".join(f"- {x}" for x in r["que_hacer"]))
        if r["impacto"]:
            st.markdown(f"**Cuánto podría aportar:** {r['impacto']}")


def datos_chile(nombre) -> dict:
    """Qué datos chilenos trae la tabla (RUT, regiones, registro del SII). Se calcula una vez por versión de la tabla."""
    df_ = ss.tablas[nombre]["limpia"]
    firma = (len(df_), tuple(map(str, df_.columns)))
    memo = ss.setdefault("_chile", {})
    if memo.get(nombre, {}).get("firma") != firma:
        try:
            memo[nombre] = dict(firma=firma, rut=chile.columnas_rut(df_), region=chile.columnas_region(df_),
                                sii=chile.es_rcv(df_))
        except Exception:  # noqa: BLE001
            memo[nombre] = dict(firma=firma, rut=[], region=[], sii=False)
    return memo[nombre]


def tablas_chilenas() -> list[str]:
    out = []
    for n in ss.get("tablas", {}):
        d_ = datos_chile(n)
        if d_["rut"] or d_["region"] or d_["sii"]:
            out.append(n)
    return out


def editor_marca(compacto=False):
    """Logo, color oficial, empresa y área: se aplican al Word, al PowerPoint y al PDF, y se guardan con el proyecto."""
    mk = ss.marca
    if not compacto:
        st.caption("El logo, el color oficial, el nombre de la empresa y el área se aplican al Word, al PowerPoint y al PDF. "
                   "Se guardan con el proyecto.")
    cols = [st.container()] * 3 if compacto else st.columns([1.4, 1.4, 0.6], vertical_alignment="bottom")
    mk["empresa"] = cols[0].text_input("Nombre de la empresa", value=mk.get("empresa", ""), key="marca_empresa",
                                       placeholder="Ej.: Comercial Andes S.A.")
    mk["area"] = cols[1].text_input("Área que presenta el informe", value=mk.get("area", ""), key="marca_area",
                                    placeholder="Ej.: Gerencia Comercial, Finanzas, Operaciones")
    mk["color"] = cols[2].color_picker("Color oficial", value=mk.get("color") or documentos.COLOR_DATALAB, key="marca_color")
    g1, g2 = (st.container(), st.container()) if compacto else st.columns([1.4, 2], vertical_alignment="center")
    subido = g1.file_uploader("Logo de la empresa (PNG o JPG)", type=["png", "jpg", "jpeg", "webp"], key="marca_logo_up")
    if subido is not None:
        png = documentos.logo_png(subido.getvalue())
        if png is None:
            g1.error("No pude leer esa imagen. Prueba con un PNG o JPG.")
        elif mk.get("logo") != base64.b64encode(png).decode():
            mk["logo"] = base64.b64encode(png).decode()
    if mk.get("logo"):
        v1, v2 = g2.columns([1, 1], vertical_alignment="center")
        v1.image(base64.b64decode(mk["logo"]), width=140)
        if v2.button("Quitar logo", key="marca_quitar"):
            mk.pop("logo", None)
            st.session_state.pop("marca_logo_up", None)
            st.rerun()


def botones_manual(clave, horizontal=True):
    """Descarga del manual de usuario (PDF y Word), en el idioma en que se está usando la app."""
    base = "Manual_de_usuario_DataCleanboard" + ("" if IDIOMA == "es" else f"_{IDIOMA}")
    archivos = [("📕 Manual en PDF", f"{base}.pdf", "application/pdf"),
                ("📘 Manual en Word", f"{base}.docx",
                 "application/vnd.openxmlformats-officedocument.wordprocessingml.document")]
    cols = st.columns(len(archivos)) if horizontal else [st.container() for _ in archivos]
    for col, (etq, arch, tipo) in zip(cols, archivos):
        ruta = MANUAL / arch
        if ruta.exists():
            col.download_button(etq, ruta.read_bytes(), arch, tipo, width="stretch", key=f"man_{clave}_{arch}")


def csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8-sig")


def excel_bytes(hojas: dict):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for n, d in hojas.items():
            d2 = d.copy()
            for c in d2.columns:
                if pd.api.types.is_datetime64_any_dtype(d2[c]):
                    d2[c] = d2[c].dt.tz_localize(None) if getattr(d2[c].dt, "tz", None) else d2[c]
            d2.to_excel(w, sheet_name=n[:31], index=False)
    return buf.getvalue()


def en_cuadro(texto):
    """Texto para un cuadro editable: el que trae la app se muestra en el idioma elegido; el del usuario, tal cual."""
    return idioma.t(texto) if texto in plantillas.textos_incluidos() else (texto or "")


def del_cuadro(mostrado, texto):
    """Lo que se guarda de un cuadro llenado con en_cuadro(): el original si nadie lo cambió, o lo que se escribió."""
    return idioma.original(mostrado, texto) if texto in plantillas.textos_incluidos() else mostrado


def selector_tabla(clave, etiqueta="Archivo / tabla"):
    nombres = list(ss.tablas)
    idx = nombres.index(ss.activa) if ss.activa in nombres else 0
    elegido = st.selectbox(etiqueta, nombres, index=idx, key=clave)
    ss.activa = elegido
    return elegido


def sin_datos():
    st.markdown('<div class="vacio"><h3>Todavía no hay datos cargados</h3>'
                '<p>Ve a <b>Inicio</b> para subir un archivo, conectar una base de datos o usar un ejemplo.</p></div>',
                unsafe_allow_html=True)
    st.button("Ir a cargar datos", type="primary", on_click=ir_a, args=(P_INICIO,))


def _cada_cuanto():
    mins = [c["cada_min"] for c in ss.conexiones.values() if c.get("cada_min")]
    if envios_activos():
        mins.append(0.5)
    return f"{min(30, int(60 * min(mins)))}s" if mins else None


def envios_activos():
    return [e for e in correo.cargar(ss.get("usuario")).get("envios", []) if e.get("activo", True)] if ss.tablas else []


# ─────────────── Informe para el envío automático por correo ───────────────
def contenido_informe(nombre, autor="", titulo=None):
    """Arma el informe de una tabla con las mismas opciones que la página Informe (segmento, contexto, marca)."""
    t = ss.tablas[nombre]
    df = t["limpia"]
    seg = ss.segmento_pref.get(nombre) or an.mejor_segmento(df)
    seg = seg if seg in an.candidatas_segmento(df) else None
    comparables, ctx = ss.comparables.get(nombre, False), ss.contexto.get(nombre, "")
    a = analisis_de(nombre, seg, comparables)
    val = validacion_de(nombre)
    ver = validaciones.veredicto(val, t["resumen"], df)
    comparacion = None
    fechas_ = an.columnas_fecha(df)
    if fechas_ and not a["tabla"].empty:
        principal = next((m for m in a["metricas"] if validaciones._TOTAL.search(m)), a["tabla"]["Métrica"].iloc[0])
        nivel_c, res_c = periodos.comparacion_automatica(df, fechas_[0], principal, seg)
        if res_c:
            comparacion = dict(resultado=res_c, dimension=seg, serie=periodos.serie(df, fechas_[0], principal, "Suma", nivel_c),
                               titulo_serie=f"{principal} por {nivel_c} (suma)")
    alertas_, consejos_ = alertas_y_consejos(nombre)
    cols_ = columnas_negocio(nombre)
    pron_, _ = pronostico_de(nombre, cols_) if cols_.get("fecha") and cols_.get("monto") else (None, "")
    marca_doc = dict(logo=base64.b64decode(ss.marca["logo"]) if ss.marca.get("logo") else None,
                     color=ss.marca.get("color"), area=ss.marca.get("area", ""))
    return documentos.armar(
        nombre, t, a, val, ver, comparacion, ctx, ss.marca.get("empresa", ""), autor, titulo or f"Informe ejecutivo · {nombre}", df,
        gobierno.sello(ss.aprobacion.get(nombre)), preguntas_para_documento(nombre), explicacion_de(nombre)["parrafos"], marca_doc,
        alertas=alertas_, consejos=consejos_, cifras=cifras.cifras_tabla(df, nombre, cols_.get("monto")),
        pronostico=dict(textos=pr.texto(pron_, cols_["monto"]), tabla=pron_["tabla"].assign(
            **{k_: pron_["tabla"][k_].map(lambda v_: an.fmt(v_, 0)) for k_ in ("Pronóstico", "Mínimo probable", "Máximo probable")}),
            img=documentos.graf_pronostico(pron_, f"Pronóstico de {cols_['monto']}")) if pron_ else None)


def adjuntos_informe(nombre, formatos):
    """[(archivo, bytes, tipo)] del informe de una tabla en los formatos pedidos."""
    base_ = carga.nombre_tabla(nombre) or "informe"
    fecha_ = f"{dt.datetime.now():%Y-%m-%d}"
    cont = contenido_informe(nombre) if set(formatos) - {"Excel (datos limpios)"} else None
    out = []
    if "PDF" in formatos:
        out.append((f"informe_{base_}_{fecha_}.pdf", documentos.a_pdf(cont), "application/pdf"))
    if "Word" in formatos:
        out.append((f"informe_{base_}_{fecha_}.docx", documentos.a_word(cont),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))
    if "PowerPoint" in formatos:
        out.append((f"informe_{base_}_{fecha_}.pptx", documentos.a_ppt(cont),
                    "application/vnd.openxmlformats-officedocument.presentationml.presentation"))
    if "Excel (datos limpios)" in formatos:
        out.append((f"datos_{base_}_{fecha_}.xlsx", excel_bytes({"datos": ss.tablas[nombre]["limpia"]}),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
    return out


def enviar_informe(envio, smtp):
    """Actualiza la tabla si está conectada, arma el informe y lo envía. Devuelve (ok, detalle)."""
    nombre = envio["tabla"]
    if nombre not in ss.tablas:
        return False, f"La tabla «{nombre}» no está abierta en DataCleanboard."
    if nombre in ss.conexiones:
        actualizar_nube(nombre)
    try:
        msg = correo.armar(smtp, envio, adjuntos_informe(nombre, envio["formatos"]))
        correo.enviar(smtp, msg)
    except Exception as e:  # noqa: BLE001
        return False, correo.error_legible(e)
    return True, f"{len(envio['para'])} destinatario(s) · {len(ss.tablas[nombre]['limpia']):,} filas".replace(",", ".")


def revisar_envios():
    """Envía los informes programados a los que ya les tocó. Devuelve cuántos se enviaron."""
    cuenta = ss.get("usuario")
    conf = correo.cargar(cuenta)
    pendientes = [e for e in conf["envios"] if correo.toca(e) and e["tabla"] in ss.tablas]
    enviados = 0
    for e in pendientes:
        conf = correo.cargar(cuenta)                       # otra pestaña pudo enviarlo recién
        e = next((x for x in conf["envios"] if x["id"] == e["id"]), None)
        if not e or not correo.toca(e):
            continue
        e["reintentar"] = (dt.datetime.now() + dt.timedelta(minutes=10)).isoformat(timespec="seconds")   # reserva el envío
        correo.guardar(cuenta, conf)
        ok, detalle = enviar_informe(e, conf["smtp"])
        correo.anotar(e, ok, detalle)
        correo.guardar(cuenta, conf)
        enviados += ok
        ss.mensajes.append(f"📬 Informe de «{e['tabla']}» enviado a {', '.join(e['para'])}." if ok
                           else f"⚠️ No se pudo enviar el informe de «{e['tabla']}»: {detalle}")
    return enviados


@st.fragment(run_every=_cada_cuanto())
def sincronizar_nube():
    """Revisa en segundo plano los archivos en la nube y las bases conectadas (si alguno cambió, refresca toda la app)
    y envía los informes programados por correo."""
    cambio = False
    for n, c in list(ss.conexiones.items()):
        if n in ss.tablas and nube.toca_actualizar(c):
            cambio |= actualizar_nube(n)
    cambio |= bool(revisar_envios())
    if ss.conexiones:
        activos = sum(1 for c in ss.conexiones.values() if c.get("cada_min"))
        ultima = max(c["ultima_revision"] for c in ss.conexiones.values())
        st.markdown(f"🔄 **{len(ss.conexiones)} conectada(s)** · {activos} con actualización automática  \n"
                    f"<span style='font-size:.78rem;opacity:.8'>Última revisión {ultima:%H:%M:%S}</span>", unsafe_allow_html=True)
    n_env = len(envios_activos())
    if n_env:
        st.markdown(f"📬 **{n_env} envío(s) por correo** programado(s)")
    if cambio:
        st.rerun(scope="app")


# ─────────────── Mantener los datos al recargar la página (F5) ───────────────
def _sesion_id():
    """Identificador de este navegador (cookie). Si no hay, se crea uno nuevo y se guarda en la cookie.
    Con cuentas de usuario, cada cuenta tiene su propio identificador: sus datos no se mezclan con los de otra."""
    if ss.get("usuario"):
        return cuentas.id_sesion(ss.usuario)
    if not ss.get("_sid"):
        try:
            c_ = st.context.cookies.get(sesion.COOKIE)
        except Exception:  # noqa: BLE001
            c_ = None
        ok_ = sesion.valido(c_) and not c_.startswith("u_")     # la cookie nunca lleva el identificador de una cuenta
        ss["_sid"] = c_ if ok_ else sesion.nuevo_id()
        ss["_sid_cookie"] = ok_
    return ss["_sid"]


def _id_navegador():
    """Identificador de este navegador (el de la cookie), aunque haya una cuenta abierta."""
    if not ss.get("_sid"):
        u_ = ss.pop("usuario", None)
        try:
            _sesion_id()
        finally:
            if u_ is not None:
                ss.usuario = u_
    return ss["_sid"]


def _estado_pantalla():
    return dict(pagina=ss.get("pagina"), activa=ss.get("activa"), menu_completo=bool(ss.get("menu_completo")),
                conexiones=nube.conexiones_a_json(ss.get("conexiones") or {}))


def guardar_sesion():
    """Guarda la sesión de este navegador si cambió (datos, limpieza, métricas, gráficos…)."""
    if ss.get("_sin_guardar"):
        return
    sid = _sesion_id()
    try:
        ses_ = {k: ss.get(k) for k in (*proyecto.CLAVES_SESION, "aclaraciones")}
        f_ = sesion.firma(ss.tablas, ses_)
        pant_ = _estado_pantalla()
        if f_ == ss.get("_firma_guardada") and pant_ == ss.get("_pantalla_guardada"):
            return
        datos_ = None
        if f_ != ss.get("_firma_guardada"):
            datos_ = proyecto.guardar(dict(ss.tablas), ses_, ss.activa, "sesión") if ss.tablas else None
            if not ss.tablas:
                sesion.borrar(sid)
        if ss.tablas:
            sesion.guardar(sid, datos_, pant_)
        if f_ != ss.get("_firma_guardada"):
            guardar_en_biblioteca(sid, ses_)
        ss["_firma_guardada"], ss["_pantalla_guardada"] = f_, pant_
    except Exception:  # noqa: BLE001  (guardar nunca debe romper la app)
        pass


def guardar_en_biblioteca(sid, ses_):
    """Cada tabla abierta queda guardada como dataset en «Tus datasets guardados» y se actualiza cuando cambia."""
    firmas = ss.setdefault("_firmas_biblioteca", {})
    for n_, t_ in list(ss.tablas.items()):
        f_ = sesion.firma({n_: t_}, ses_)
        if firmas.get(n_) == f_:
            continue
        try:
            d_ = t_.get("resumen", {}).get("despues", {})
            biblioteca.guardar(sid, n_, proyecto.guardar({n_: t_}, ses_, n_, n_),
                               dict(filas=d_.get("filas"), columnas=d_.get("columnas"), fuente=t_.get("fuente"),
                                    detalle=t_.get("detalle")))
            firmas[n_] = f_
        except Exception:  # noqa: BLE001
            pass


def _mezclar_sesion(nombre, sesion_):
    """Agrega a la sesión actual lo guardado para un dataset (métricas, ficha, gráficos…) sin borrar lo de otros."""
    for k_, v_ in sesion_.items():
        actual_ = ss.get(k_)
        if isinstance(v_, dict) and isinstance(actual_, dict):
            for kk_, vv_ in v_.items():
                actual_.setdefault(kk_, vv_)
        elif isinstance(v_, list) and isinstance(actual_, list):
            for x_ in v_:
                if (not isinstance(x_, dict) or x_.get("tabla") in (None, nombre)) and x_ not in actual_:
                    actual_.append(x_)
        elif not actual_ and v_ is not None:
            ss[k_] = v_


def abrir_de_biblioteca(id_, ir=True):
    """Abre un dataset guardado junto a los que ya están abiertos."""
    datos_ = biblioteca.abrir(_sesion_id(), id_)
    if not datos_:
        ss.mensajes.append("⚠️ Ese dataset ya no está guardado.")
        return None
    try:
        p_ = proyecto.abrir(datos_)
    except ValueError:
        ss.mensajes.append("⚠️ No se pudo abrir ese dataset guardado.")
        return None
    for n_, t_ in p_["tablas"].items():
        _mezclar_sesion(n_, p_["sesion"])
        aprob_ = dict(ss.get("aprobacion") or {})
        ss.tablas[n_] = t_
        procesar(n_, t_["opciones"])
        ss.aprobacion = aprob_
        ss.activa = n_
        ss.setdefault("_firmas_biblioteca", {})[n_] = sesion.firma({n_: ss.tablas[n_]},
                                                                  {k: ss.get(k) for k in (*proyecto.CLAVES_SESION, "aclaraciones")})
    if ir:
        ss.pagina = P_INICIO
    return ss.activa


def eliminar_de_biblioteca(id_, nombre):
    """Borra el dataset guardado y lo cierra si estaba abierto, para dejar espacio a otro."""
    biblioteca.eliminar(_sesion_id(), id_)
    if nombre in ss.tablas:
        quitar_tabla(nombre)
    ss.get("_firmas_biblioteca", {}).pop(nombre, None)
    ss.mensajes.append(f"🗑️ Se eliminó «{nombre}» de tus datasets guardados. Puedes subir otro cuando quieras.")


def quitar_tabla(nombre):
    """Cierra una tabla en esta pantalla (si está guardada, sigue en «Tus datasets guardados»)."""
    ss.tablas.pop(nombre, None)
    ss.terminos = [x for x in ss.terminos if x["tabla"] != nombre]
    if isinstance(ss.get("conexiones"), dict):
        ss.conexiones.pop(nombre, None)
    ss.activa = next(iter(ss.tablas), None)


def recuperar_sesion():
    """Al recargar la página: si esta sesión está vacía y el navegador tiene datos guardados, se abren solos."""
    if ss.get("_recuperada"):
        return
    ss["_recuperada"] = True
    sid = _sesion_id()
    if ss.tablas or not (ss.get("_sid_cookie") or ss.get("usuario")):
        return
    try:
        sesion.limpiar_viejos()
        datos_, extra_ = sesion.cargar(sid)
        if not datos_:
            guardados_ = biblioteca.listar(sid)[:5]
            for g_ in reversed(guardados_):
                abrir_de_biblioteca(g_["id"], ir=False)
            if ss.tablas:
                ss.mensajes.append(f"💾 Abrimos tus datasets guardados: {', '.join(ss.tablas)}.")
                ss["_firma_guardada"] = sesion.firma(ss.tablas, {k: ss.get(k) for k in (*proyecto.CLAVES_SESION, "aclaraciones")})
            return
        n_msj = len(ss.mensajes)
        abrir_proyecto(datos_, "sesión")
        del ss.mensajes[n_msj:]
        ss.mensajes.append(f"🔄 Recuperamos tus datos: {len(ss.tablas)} tabla(s), tal como las dejaste.")
        if extra_.get("activa") in ss.tablas:
            ss.activa = extra_["activa"]
        ss.conexiones = {n_: c_ for n_, c_ in nube.conexiones_desde_json(extra_.get("conexiones")).items() if n_ in ss.tablas}
        if extra_.get("pagina") in PAGINAS:
            ss.pagina = extra_["pagina"]
            ss.menu_completo = bool(extra_.get("menu_completo")) or extra_["pagina"] in AVANZADAS
        ss["_firma_guardada"] = sesion.firma(ss.tablas, {k: ss.get(k) for k in (*proyecto.CLAVES_SESION, "aclaraciones")})
    except Exception:  # noqa: BLE001
        ss.mensajes.append("⚠️ No se pudieron recuperar los datos de la sesión anterior. Vuelve a cargarlos.")


def olvidar_datos():
    """Cierra todo y borra la copia guardada y los datasets guardados de este navegador o cuenta."""
    sesion.borrar(_sesion_id())
    biblioteca.eliminar_todo(_sesion_id())
    ss["_firmas_biblioteca"] = {}
    for k_ in ("tablas", "docs", "conexiones", "verif_res"):
        ss[k_] = {}
    ss.activa = None
    ss.pagina = P_INICIO
    ss["_firma_guardada"] = None
    ss.mensajes.append("🗑️ Se cerraron tus datos y se borraron tus datasets guardados. Puedes cargar otros cuando quieras.")


# ─────────────── Cuentas de usuario: ingreso con usuario y contraseña ───────────────
def _llave_cookie():
    try:
        v_ = st.context.cookies.get(cuentas.COOKIE)
    except Exception:  # noqa: BLE001
        return None
    return v_ if isinstance(v_, str) else None


def entrar_como(usuario, llave):
    """Deja a la persona dentro de la app con su cuenta y prepara sus datos guardados."""
    ss.usuario, ss["_llave"], ss["_cookie_ingreso"] = cuentas.normalizar(usuario), llave, llave
    ss["_recuperada"], ss["_firma_guardada"], ss["_pantalla_guardada"] = False, None, None
    ss["_firmas_biblioteca"] = {}


def cerrar_sesion():
    """Sale de la cuenta: borra la llave, la cookie y todo lo que estaba abierto en esta pestaña."""
    guardar_sesion()
    cuentas.cerrar_ingreso(ss.get("_llave"))
    for k_ in list(ss.keys()):
        del ss[k_]
    ss["_cookie_ingreso"] = ""
    ss["_salio"] = True


def _cambiar_idioma():
    idioma.fijar(ss["idioma"])
    ss["docs"] = {}                       # los informes ya armados estaban en el idioma anterior
    try:
        st.query_params["lang"] = ss["idioma"]
    except Exception:  # noqa: BLE001
        pass


def botones_idioma():
    """Botones Español · English · Português, siempre a la vista: se reconocen aunque la app esté en otro idioma."""
    st.segmented_control("🌐 Idioma · Language", list(idioma.IDIOMAS), key="idioma", on_change=_cambiar_idioma, required=True,
                         format_func=idioma.IDIOMAS.get, width="stretch")


def pantalla_ingreso():
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        botones_idioma()
        st.markdown('<div class="hero" style="text-align:center"><div class="eti">DATACLEANBOARD · DATOS CONFIABLES</div>'
                    '<h1>Ingresa a tu cuenta</h1><p>Cada persona ve solo sus propios datos, informes y envíos.</p></div>',
                    unsafe_allow_html=True)
        with st.form("form_ingreso"):
            u_ = st.text_input("Usuario", key="ing_usuario", autocomplete="username")
            c_ = st.text_input("Contraseña", type="password", key="ing_clave", autocomplete="current-password")
            if st.form_submit_button("Entrar", type="primary", width="stretch"):
                ok_, msg_ = cuentas.verificar(u_, c_)
                if ok_:
                    entrar_como(u_, cuentas.abrir_ingreso(u_))
                    st.rerun()
                st.error(msg_)
        st.caption("¿Olvidaste tu contraseña? Pide al administrador de DataCleanboard que te asigne una nueva en «Usuarios y accesos».")


if ss.get("_cookie_ingreso") is not None:          # guarda (o borra) la llave de ingreso en el navegador
    _v = ss.pop("_cookie_ingreso")
    st.html(f"<script>document.cookie = '{cuentas.COOKIE}={_v}; path=/; max-age={cuentas.DIAS_INGRESO * 86400 if _v else 0}; "
            "SameSite=Lax';</script>", unsafe_allow_javascript=True)
if cuentas.hay_cuentas():
    if ss.get("usuario") and not (cuentas.datos_de(ss.usuario) or {}).get("activo", False):
        cerrar_sesion()                               # la cuenta se eliminó o se desactivó
        st.rerun()
    if not ss.get("usuario"):
        _u = None if ss.get("_salio") else cuentas.usuario_de_llave(_llave_cookie())
        if _u:
            entrar_como(_u, _llave_cookie())
            ss.pop("_cookie_ingreso", None)
        else:
            pantalla_ingreso()
            st.stop()
else:
    ss.usuario = None

recuperar_sesion()
guardar_sesion()


def _proteger_nombres():
    """Los nombres de tablas, columnas, métricas y términos del usuario se muestran tal cual, en cualquier idioma."""
    nombres = set(ss.tablas) | plantillas.nombres_del_usuario(ss.metricas, ss.terminos)
    for t_ in ss.tablas.values():
        for k_ in ("original", "base", "limpia"):
            d_ = t_.get(k_)
            if d_ is not None and hasattr(d_, "columns"):
                nombres.update(map(str, d_.columns))
    idioma.proteger(nombres)


_proteger_nombres()


try:
    _cookie_idioma = st.context.cookies.get(idioma.COOKIE)
except Exception:  # noqa: BLE001
    _cookie_idioma = None
if _cookie_idioma != IDIOMA and ss.get("_idioma_cookie") != IDIOMA:   # recuerda el idioma en este navegador (1 año)
    st.html(f"<script>document.cookie = '{idioma.COOKIE}={IDIOMA}; path=/; max-age=31536000; SameSite=Lax';</script>",
            unsafe_allow_javascript=True)
    ss["_idioma_cookie"] = IDIOMA
if not ss.get("_sid_cookie") or not ss.get("_sid_renovada"):   # deja (o renueva) la cookie en el navegador: dura 1 año
    ss["_sid_renovada"] = True
    st.html(f"<script>document.cookie = '{sesion.COOKIE}={_id_navegador()}; path=/; max-age=31536000; SameSite=Lax';</script>",
            unsafe_allow_javascript=True)
    ss["_sid_cookie"] = True

# ─────────────────────────── Barra lateral ───────────────────────────
with st.sidebar:
    st.markdown('<div class="marca"><div class="logo">📊</div><div><div class="nombre">DataCleanboard</div>'
                '<div class="lema">DATOS CONFIABLES</div></div></div>', unsafe_allow_html=True)
    botones_idioma()
    if ss.get("usuario"):
        _yo = cuentas.datos_de(ss.usuario) or {}
        u1, u2 = st.columns([3, 2], vertical_alignment="center")
        u1.markdown(f"<span style='font-size:.85rem'>👤 <b>{_yo.get('nombre', ss.usuario)}</b><br>"
                    f"<span style='opacity:.7'>{cuentas.ROLES.get(_yo.get('rol'), '')}</span></span>", unsafe_allow_html=True)
        u2.button("Salir", key="btn_salir", on_click=cerrar_sesion, width="stretch", help="Cerrar sesión")
    destino = "Light" if OSCURO else "Dark"
    st.html(f"""
<button class="modo-btn" id="modo-btn" type="button" title="{idioma.t("Cambia entre fondo claro y fondo oscuro (descansa la vista)")}">{idioma.t("☀️  Modo día") if OSCURO else idioma.t("🌙  Modo noche")}</button>
<script>
(function() {{
  const btn = document.getElementById('modo-btn');
  if (!btn || btn.dataset.listo) return;
  btn.dataset.listo = '1';
  btn.addEventListener('click', function() {{
    const menu = document.querySelector('[data-testid="stMainMenuButton"]');
    if (!menu) return;
    menu.click();
    let n = 0;
    const t = setInterval(function() {{
      const b = document.querySelector('[data-testid="stMainMenuItem-theme-{destino}"]');
      if (b) {{
        clearInterval(t); b.click();
        setTimeout(function() {{
          if (document.querySelector('[data-testid="stMainMenuPopover"]')) menu.click();
          // vuelve a dibujar la página para que tarjetas y gráficos tomen los colores del nuevo modo
          const r = document.querySelector('.st-key-rerun_tema button');
          if (r) r.click();
        }}, 150);
      }} else if (++n > 40) clearInterval(t);
    }}, 25);
  }});
}})();
</script>
<style>
.modo-btn {{ width:100%; margin: 10px 0 0 0; padding: 7px 12px; border-radius: 10px; cursor:pointer; font: 600 .9rem Inter, 'Segoe UI', sans-serif;
            color:#e6ecf8; background: rgba(255,255,255,.08); border:1px solid rgba(255,255,255,.16); text-align:left; }}
.modo-btn:hover {{ background: rgba(255,255,255,.14); border-color: rgba(147,197,253,.6); }}
.st-key-rerun_tema {{ display:none !important; }}
</style>""", unsafe_allow_javascript=True)
    st.button("tema", key="rerun_tema")          # oculto: el botón día/noche lo pulsa para refrescar los colores
    if ss.pagina not in PAGINAS:              # nombre antiguo de una página (versiones anteriores)
        ss.pagina = P_INICIO
    if ss.pagina in AVANZADAS:
        ss.menu_completo = True
    con_chile = bool(tablas_chilenas())
    if ss.pagina == P_CHILE and not con_chile:
        ss.pagina = P_INICIO
    visibles = paginas_visibles(ss.menu_completo, con_chile)
    st.markdown(css_menu(visibles), unsafe_allow_html=True)
    st.radio("Menú", visibles, key="pagina", label_visibility="collapsed")
    def _menu_simple():
        if not ss.menu_completo and ss.pagina in AVANZADAS:      # al esconder las avanzadas, vuelve a una página visible
            ss.pagina = P_DASHBOARD if ss.tablas else P_INICIO
    st.toggle("Ver todas las herramientas", key="menu_completo", on_change=_menu_simple,
              help="Muestra también las páginas avanzadas: ficha de los datos, preparar columnas, revisión de calidad, "
                   "explorar columnas, comparar periodos, comprobar cifras, seguridad y plantillas.")
    st.divider()
    if ss.tablas:
        st.markdown(f'<div class="mis-datos">TUS DATOS · {len(ss.tablas)}</div>', unsafe_allow_html=True)
        for n, t in ss.tablas.items():
            ap_ = (ss.aprobacion.get(n) or {}).get("estado", "Borrador")
            st.markdown(f'<div class="tabla-lat{" activa" if n == ss.activa else ""}"><b>{n}</b><span>'
                        f'{t["limpia"].shape[0]:,} filas · {t["limpia"].shape[1]} columnas · informe: {ap_.lower()}</span></div>'
                        .replace(",", "."), unsafe_allow_html=True)
        st.button("➕  Agregar archivo", width="stretch", on_click=ir_a, args=(P_INICIO,))
    else:
        st.markdown('<div class="privado">Aún no hay datos. Empieza en <b>Inicio</b>.</div>', unsafe_allow_html=True)
    if ss.conexiones or envios_activos():
        sincronizar_nube()
    with st.popover("💾  Proyecto: guardar o abrir", width="stretch"):
        st.caption("Guarda todo en un solo archivo: datos, limpieza, transformaciones, métricas, términos, preguntas de "
                   "verificación, aprobaciones y auditoría. Ábrelo otro día o en otro computador y sigues donde quedaste.")
        if ss.tablas:
            nom_p = st.text_input("Nombre del proyecto", value=ss.get("nombre_proyecto") or ss.activa or "proyecto", key="nombre_proyecto")
            _tab, _ses, _act = dict(ss.tablas), {k: ss.get(k) for k in (*proyecto.CLAVES_SESION, "aclaraciones")}, ss.activa
            st.download_button("⬇️ Guardar proyecto", data=lambda: proyecto.guardar(_tab, _ses, _act, nom_p),   # se arma al hacer clic
                               file_name=f"{carga.nombre_tabla(nom_p) or 'proyecto'}.{proyecto.EXTENSION}",
                               mime="application/zip", type="primary", width="stretch", key="btn_guardar_proyecto")
        arch_p = st.file_uploader("Abrir un proyecto guardado", type=[proyecto.EXTENSION, "zip"], key=f"abrir_proy_{ss.uploader_key}")
        if arch_p is not None:
            if ss.tablas:
                st.caption("⚠️ Se reemplaza lo que tienes abierto ahora.")
            st.button("📂 Abrir proyecto", width="stretch", key="btn_abrir_proyecto", on_click=_abrir_proyecto_cb, args=(arch_p,))
        if ss.get("error_proyecto"):
            st.error(ss.pop("error_proyecto"))
        if ss.tablas:
            st.divider()
            st.caption("Tus datasets quedan guardados aunque recargues la página o actualices DataCleanboard. Si usas un "
                       "computador compartido, bórralos al terminar.")
            st.button("🗑️ Cerrar y borrar todos mis datos", width="stretch", key="btn_olvidar", on_click=olvidar_datos)
    with st.popover("🏢  Logo y color de tu empresa", width="stretch"):
        if ss.pagina == P_INFORME:
            st.caption("Está arriba en esta página, en «🏢 Marca de tu empresa».")
        else:
            st.caption("Se aplican al informe en Word, PowerPoint y PDF.")
            editor_marca(compacto=True)
    with st.popover("📘  Manual de usuario", width="stretch"):
        st.caption("Cómo funciona DataCleanboard y cómo usar cada página, paso a paso.")
        botones_manual("lat", horizontal=False)
    st.divider()
    st.markdown('<div class="privado">🔒 Tus datos se procesan solo en este computador. A la IA nunca se envían filas.</div>',
                unsafe_allow_html=True)
    comercial.pie_lateral()

pagina = ss.pagina
if ss.get("activa") in ss.tablas:
    aplicar_modo(ss.activa)          # el modo elegido (automático o según el requerimiento) se mantiene en todas las páginas
comercial.bloquear_si_vencida()      # versión instalada: si terminó la prueba o la licencia, solo se ve la pantalla para activarla
comercial.aviso_del_dueno()          # aviso escrito en el Panel de administración (si hay uno)
if pagina != P_LICENCIA:
    comercial.banner_prueba(lambda: ir_a(P_LICENCIA))   # últimos 7 días de prueba o de licencia: botón «Contratar ahora»

def seccion_biblioteca():
    """«Tus datasets guardados»: quedan aunque se recargue la página o se actualice DataCleanboard, hasta que se eliminen."""
    guardados_ = biblioteca.listar(_sesion_id())
    if not guardados_:
        return
    st.markdown(f"### 💾 Tus datasets guardados ({len(guardados_)})")
    st.caption("Cada dataset que cargas queda guardado y se actualiza solo cuando lo limpias o cambia. No se borra al recargar "
               "la página ni al actualizar DataCleanboard: solo cuando pulses «Eliminar»."
               + (" Entra con tu cuenta desde otro equipo o tu teléfono y los verás igual." if ss.get("usuario") else ""))
    for g_ in guardados_:
        nom_ = g_.get("nombre", "")
        abierto_ = nom_ in ss.tablas
        with st.container(border=True):
            c1, c2, c3 = st.columns([5, 2, 2], vertical_alignment="center")
            filas_ = f"{g_['filas']:,}".replace(",", ".") if isinstance(g_.get("filas"), int) else "?"
            fecha_ = str(g_.get("actualizado", ""))[:16].replace("T", " ")
            c1.markdown(f"**{'▶ ' if nom_ == ss.activa else ''}{nom_}**  \n"
                        f"<span style='font-size:.8rem;opacity:.75'>{filas_} filas · {g_.get('columnas', '?')} columnas · "
                        f"{g_.get('fuente') or ''} · guardado {fecha_}{' · abierto' if abierto_ else ''}</span>",
                        unsafe_allow_html=True)
            if abierto_:
                c2.button("Ver", key=f"bib_ver_{g_['id']}", width="stretch", on_click=abrir, args=(nom_, P_DASHBOARD))
            else:
                c2.button("📂 Abrir", key=f"bib_abrir_{g_['id']}", width="stretch", type="primary",
                          on_click=abrir_de_biblioteca, args=(g_["id"],))
            with c3.popover("🗑️ Eliminar", width="stretch"):
                st.markdown(f"¿Eliminar **{nom_}** de tus datasets guardados? No se puede deshacer.")
                st.button("Sí, eliminar", key=f"bib_borrar_{g_['id']}", type="primary", width="stretch",
                          on_click=eliminar_de_biblioteca, args=(g_["id"], nom_))


# ═════════════════════════════ INICIO Y CARGA ═════════════════════════════
if pagina == P_INICIO:
    st.markdown("""
    <div class="hero"><div class="eti">DE LOS DATOS A LA DECISIÓN</div><h1>Analiza tus datos en minutos</h1>
    <p>Sube un archivo, conecta un archivo en la nube o una base de datos. La app limpia los datos automáticamente (faltantes y duplicados),
    te deja transformarlos y consultarlos, y arma el informe ejecutivo y el dashboard.</p>
    <div class="pasos"><span class="paso">① Carga</span><span class="paso">② Limpieza automática</span>
    <span class="paso">③ Transformación</span><span class="paso">④ Explora y consulta</span><span class="paso">⑤ Informe</span>
    <span class="paso">⑥ Dashboard</span></div></div>
    """, unsafe_allow_html=True)

    for m in ss.mensajes:
        st.success(m)
    ss.mensajes = []

    if ss.activa in ss.tablas:
        exp_ = explicacion_de(ss.activa)
        with st.container(border=True):
            st.markdown(f"### 📖 {exp_['titulo']}")
            fila_kpis(exp_["datos"])
            st.markdown("\n\n".join(exp_["parrafos"]))
            st.caption("Explicación escrita sola a partir de las columnas y los valores del archivo (sin IA). "
                       "Puedes completarla en «Ficha de los datos».")

    izq, der = st.columns([3, 2], gap="large")
    with izq:
        st.markdown("### 📂 Cargar o agregar archivos")
        modo_carga = st.radio("¿De dónde vienen tus datos?", ["📁 Un archivo de mi computador", "☁️ Un archivo en la nube (se actualiza solo)"],
                              horizontal=True, key="modo_carga")
        if modo_carga.startswith("☁️"):
            st.caption("Pega el enlace de un archivo compartido en Google Sheets, Google Drive, OneDrive, SharePoint, Dropbox, GitHub "
                       "o cualquier enlace directo a un CSV o Excel. La app lo revisa cada cierto tiempo: cuando alguien agrega o cambia "
                       "datos en ese archivo, la tabla se recarga sola con la misma limpieza, transformaciones y plantilla.")
            with st.container(border=True):
                enlace = st.text_input("🔗 Enlace del archivo", key="nube_url",
                                       placeholder="https://docs.google.com/spreadsheets/d/…/edit#gid=0")
                if enlace.strip():
                    st.caption(f"Servicio detectado: **{nube.servicio(enlace)}**")
                c1, c2 = st.columns(2)
                frec = c1.selectbox("Revisar si hay datos nuevos", list(nube.INTERVALOS), index=2, key="nube_frec")
                nom_n = c2.text_input("Nombre de la tabla (opcional)", key="nube_nombre", placeholder="ventas_en_linea")
                if st.button("☁️ Conectar archivo", type="primary", width="stretch", disabled=not enlace.strip()):
                    try:
                        with st.spinner("Descargando el archivo…"):
                            nombres_c = conectar_nube(enlace, nube.INTERVALOS[frec], nom_n)
                        ss.mensajes.append(f"☁️ Conectado: {', '.join(nombres_c)}. Se revisará {frec.lower()}.")
                        st.rerun()
                    except Exception as e:  # noqa: BLE001
                        st.error(f"No se pudo conectar: {e}")
            with st.expander("❓ Cómo obtener el enlace"):
                st.markdown(
                    "- **Google Sheets:** *Compartir* → *Cualquier persona con el enlace* (lector) → *Copiar enlace*. Se lee la pestaña del enlace "
                    "(el número `gid=` del final).\n"
                    "- **Google Drive (CSV o Excel):** clic derecho → *Compartir* → *Cualquier persona con el enlace* → *Copiar enlace*.\n"
                    "- **OneDrive / SharePoint (Excel):** *Compartir* → *Cualquier persona con el vínculo puede ver* → *Copiar vínculo*.\n"
                    "- **Dropbox:** *Compartir* → *Copiar vínculo*.\n"
                    "- **GitHub:** abre el archivo y copia la dirección (o la del botón *Raw*).\n\n"
                    "🔒 La app solo **lee** el archivo; nunca escribe en él. Si el archivo es privado, la descarga falla: compártelo como lector.")
        else:
            st.caption("CSV, TXT, Excel (todas las hojas), JSON, Parquet o base SQLite (.db). Puedes subir varios a la vez "
                       "y volver aquí cuando quieras para agregar más.")
            archivos = st.file_uploader("Arrastra tus archivos aquí o haz clic para buscarlos", type=carga.EXTENSIONES,
                                        accept_multiple_files=True, key=f"up_{ss.uploader_key}")
            if archivos:
                nuevos = [a for a in archivos if a.file_id not in ss.procesados]
                if nuevos:
                    with st.spinner("Leyendo y limpiando…"):
                        for a in nuevos:
                            try:
                                agregar_tablas(carga.leer_archivo(a.name, a.getvalue(), lista_faltantes()))
                            except Exception as e:  # noqa: BLE001
                                ss.mensajes.append(f"⚠️ No se pudo leer «{a.name}»: {e}")
                            ss.procesados.add(a.file_id)
                    ss.uploader_key += 1
                    st.rerun()
    with izq:
        if ss.conexiones:
            st.markdown("#### 🔄 Archivos y bases conectados")
            for n_c, c in list(ss.conexiones.items()):
                if n_c not in ss.tablas:
                    ss.conexiones.pop(n_c)
                    continue
                with st.container(border=True):
                    a1, a2 = st.columns([3, 2])
                    a1.markdown(f"**{n_c}** · {c['servicio']}  \n<span style='font-size:.8rem;color:#6b7280'>"
                                f"{len(ss.tablas[n_c]['original']):,} filas · última revisión {c['ultima_revision']:%H:%M:%S} · "
                                f"último cambio {c['ultima_actualizacion']:%d-%m %H:%M}</span>".replace(",", "."), unsafe_allow_html=True)
                    if c.get("error"):
                        a1.caption("⚠️ " + c["error"])
                    actual = next((k for k, v in nube.INTERVALOS.items() if v == c["cada_min"]), "Solo con el botón")
                    c["cada_min"] = nube.INTERVALOS[a2.selectbox("Frecuencia", list(nube.INTERVALOS), index=list(nube.INTERVALOS).index(actual),
                                                                 key=f"frec_{n_c}", label_visibility="collapsed")]
                    b1, b2, b3 = st.columns(3)
                    if b1.button("🔄 Actualizar ahora", key=f"act_{n_c}", width="stretch"):
                        with st.spinner("Revisando…"):
                            cambio = actualizar_nube(n_c)
                        if not cambio and not c.get("error"):
                            ss.mensajes.append(f"☁️ «{n_c}» ya estaba al día (sin cambios en el archivo).")
                        st.rerun()
                    with b2.popover("🕘 Historial", width="stretch"):
                        st.dataframe(pd.DataFrame([{"Fecha": f"{f:%d-%m-%Y %H:%M:%S}", "Filas": n_, "Cambio": x}
                                                   for f, n_, x in reversed(c["historial"])]), hide_index=True, width="stretch")
                    if b3.button("⛓️‍💥 Desconectar", key=f"desc_{n_c}", width="stretch", help="La tabla queda cargada, pero deja de actualizarse"):
                        ss.conexiones.pop(n_c)
                        st.rerun()
        nombres_pl = [p["nombre"] for p in plantillas.listar()]
        st.selectbox("📐 Plantilla al cargar", ["Automática (si coincide)", "Ninguna"] + nombres_pl, key="plantilla_carga",
                     help="Una plantilla guarda las reglas de limpieza, métricas y contexto de un tipo de archivo. "
                          "En automático se aplica la que tenga al menos 80% de columnas en común. Créalas en «Plantillas y ajustes».")
        with st.expander("⚙️ Opciones de lectura", key="panel_lectura"):
            st.text_input("Valores que cuentan como dato faltante (separados por coma)", key="faltantes_txt",
                          help='"NA" no está incluido a propósito: en muchos datos significa Norteamérica.')
            st.caption('`""` representa la celda vacía. Las opciones se aplican a los archivos que cargues después.')

    with der:
        st.markdown("### 🧪 Prueba con datos de ejemplo")
        ejemplos = [("🍷 Vinos (análisis químico)", "Wine dataset.csv"),
                    ("🛒 Ventas con errores (para ver la limpieza)", "Ventas tienda (con errores).csv"),
                    ("🗄️ Base SQLite de la tienda (2 tablas)", "tienda.db"),
                    ("📦 Sample Sales de Kaggle (ventas 2003-2005)", "sales_data_sample.csv"),
                    ("👥 Clientes (términos de negocio)", "clientes_lab3.csv"),
                    ("📍 Sucursales con coordenadas (ejemplo ficticio de mapa)", "sucursales_chile.csv"),
                    ("🇨🇱 Registro de Compras y Ventas del SII (ficticio)", "RCV ventas SII (ejemplo).csv")]
        for etiqueta, archivo in ejemplos:
            ruta = EJEMPLOS / archivo
            if ruta.exists() and st.button(etiqueta, width="stretch", key=f"ej_{archivo}"):
                agregar_tablas(carga.leer_archivo(archivo, ruta.read_bytes(), lista_faltantes()))
                st.rerun()
        st.caption("¿Primera vez? Pulsa un ejemplo para ver la app funcionando en segundos. Sample Sales es el dataset "
                   "público de Kaggle; al cargarlo, la app aplica sola su plantilla (métricas oficiales y verificaciones).")


        with st.expander("🗄️ Conectar una base de datos (se actualiza sola)", key="panel_bases"):
            st.caption("PostgreSQL, MySQL, SQL Server o SQLite. Ejemplos de dirección:  \n"
                       "`postgresql://usuario:clave@servidor:5432/base`  \n"
                       "`mysql://usuario:clave@servidor:3306/base`  \n"
                       "`sqlserver://usuario:clave@servidor:1433/base`  \n"
                       "`sqlite:///C:/ruta/mi_base.db`  \n"
                       "Si la clave tiene símbolos, escríbelos así: @ es `%40`, # es `%23`, / es `%2F` y : es `%3A`.")
            url = st.text_input("Dirección de conexión", type="password", placeholder="postgresql://…")
            c1, c2 = st.columns(2)
            if c1.button("Ver tablas", width="stretch", disabled=not url):
                try:
                    ss.tablas_ext = carga.listar_tablas_externas(url)
                except Exception as e:  # noqa: BLE001
                    st.error(f"No se pudo conectar: {e}")
            if ss.get("tablas_ext"):
                elegidas = st.multiselect("Tablas a cargar", ss.tablas_ext)
                consulta_ext = st.text_area("…o una consulta SELECT", placeholder="SELECT * FROM ventas WHERE anio = 2024")
                frec_bd = st.selectbox("Actualizar el dashboard y el informe desde la base", list(nube.INTERVALOS),
                                       index=list(nube.INTERVALOS).index("Cada día"), key="bd_frec",
                                       help="DataCleanboard vuelve a leer la base cada cierto tiempo; si hay datos nuevos, la tabla se recarga "
                                            "con la misma limpieza y transformaciones. No necesitas volver a cargar nada.")
                if c2.button("Cargar", type="primary", width="stretch"):
                    try:
                        with st.spinner("Leyendo la base de datos…"):
                            if consulta_ext.strip():
                                ok, msg = consultas.validar_sql(consulta_ext)
                                if not ok:
                                    raise PermissionError(msg)
                            elif not elegidas:
                                raise ValueError("Elige al menos una tabla o escribe una consulta.")
                            nombres_bd = conectar_base(url, consulta_ext.strip() or None, elegidas, nube.INTERVALOS[frec_bd])
                        ss.mensajes.append(f"🗄️ Conectado a la base: {', '.join(nombres_bd)}. Se actualizará {frec_bd.lower()}.")
                        st.rerun()
                    except Exception as e:  # noqa: BLE001
                        st.error(f"No se pudo cargar: {e}")


    seccion_biblioteca()

    st.markdown("### 📚 Tus archivos")
    if not ss.tablas:
        st.markdown('<div class="vacio"><h3>Aquí aparecerán tus archivos</h3><p>Sube uno arriba o prueba con un ejemplo.</p></div>',
                    unsafe_allow_html=True)
    else:
        cols = st.columns(3)
        for i, (n, t) in enumerate(list(ss.tablas.items())):
            res = t["resumen"]
            ver = veredicto_de(n)
            chip = {"Apto": "ok", "Apto con observaciones": "warn"}.get(ver["estado"], "bad")
            with cols[i % 3]:
                st.markdown(f"""<div class="tarjeta"><h4>{'▶ ' if n == ss.activa else ''}{n}</h4>
                <div style="font-size:.8rem;color:#6b7280;margin-bottom:8px">{t['fuente']} · {t['detalle']}</div>
                <span class="chip">{res['despues']['filas']:,} filas</span><span class="chip">{res['despues']['columnas']} columnas</span>
                <span class="chip {chip}">{ver['estado']} · {ver['puntaje']:.0f}/100</span>
                {f'<span class="chip">📐 {t["plantilla"]}</span>' if t.get("plantilla") else ''}<br>
                <div style="font-size:.82rem;margin-top:8px">🧹 {res['antes']['duplicados']} duplicados eliminados ·
                {res['antes']['faltantes']} faltantes tratados</div></div>""".replace(",", "."), unsafe_allow_html=True)
                b1, b2, b3 = st.columns(3)
                b1.button("Abrir", key=f"ab_{n}", width="stretch", type="primary" if n == ss.activa else "secondary",
                          on_click=abrir, args=(n, P_LIMPIEZA))
                b2.button("Dashboard", key=f"db_{n}", width="stretch", on_click=abrir, args=(n, P_DASHBOARD))
                b3.button("Cerrar", key=f"rm_{n}", width="stretch", on_click=quitar_tabla, args=(n,),
                          help="Lo cierra en esta pantalla. Sigue en «Tus datasets guardados» hasta que lo elimines.")
        if ss.activa in ss.tablas:
            r_ini = req_de(ss.activa)
            st.markdown(f"### 🧭 ¿Cómo quieres trabajar con «{ss.activa}»?")
            with st.container(border=True):
                m1, m2 = st.columns(2, gap="large")
                with m1:
                    st.button(rq.NOMBRE_MODO[rq.MODO_AUTO], key="modo_ini_auto", width="stretch",
                              type="primary" if r_ini["modo"] == rq.MODO_AUTO else "secondary",
                              on_click=elegir_modo, args=(ss.activa, rq.MODO_AUTO))
                    st.caption("La app limpia, analiza y arma sola el dashboard y el informe con todo lo que encuentra en los datos.")
                with m2:
                    st.button(rq.NOMBRE_MODO[rq.MODO_REQ], key="modo_ini_req", width="stretch",
                              type="primary" if r_ini["modo"] == rq.MODO_REQ else "secondary",
                              on_click=elegir_modo, args=(ss.activa, rq.MODO_REQ, P_REQ))
                    st.caption("Sube o escribe lo que pidió tu jefe: la app lo lee y arma sola la limpieza, las preguntas, "
                               "los indicadores, los gráficos, el dashboard y el informe que se piden.")
                if r_ini["modo"] == rq.MODO_REQ:
                    st.caption("✅ Modo actual: **según el requerimiento**"
                               + ("." if r_ini["texto"].strip() else ". Falta cargar o escribir el requerimiento en «Requerimiento»."))
            pq_ini = [p for p in preguntas_de(ss.activa) if not p["error"]]
            if pq_ini:
                st.markdown(f"### 💡 Preguntas clave para «{ss.activa}»")
                with st.container(border=True):
                    st.markdown(f"Con estos datos puedes responder **{len(pq_ini)} preguntas de negocio** que ayudan a decidir. "
                                "Ya están respondidas; aquí van las primeras:")
                    for p in pq_ini[:4]:
                        st.markdown(f"- **{p['pregunta']}**  \n  {p['respuesta']}")
                    st.button("💡 Ver todas las preguntas clave y armar el informe", type="primary", key="ir_preguntas",
                              on_click=abrir, args=(ss.activa, P_PREGUNTAS))

# ═════════════════════════════ REQUERIMIENTO DEL JEFE ═════════════════════════════
elif pagina == P_REQ:
    encabezado("📝 Requerimiento", "Sube o escribe lo que pidió tu jefe. La app lo lee y arma sola la limpieza, las preguntas, "
                                  "los indicadores, los gráficos, el dashboard y el informe que se piden.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_req")
    r = req_de(nombre)
    clave_txt = f"req_txt_{nombre}"
    with st.container(border=True):
        st.markdown("#### 🧭 ¿Cómo quieres que trabaje la app?")
        m1, m2 = st.columns(2, gap="large")
        with m1:
            st.button(rq.NOMBRE_MODO[rq.MODO_AUTO], key="modo_req_auto", width="stretch",
                      type="primary" if r["modo"] == rq.MODO_AUTO else "secondary", on_click=elegir_modo, args=(nombre, rq.MODO_AUTO))
            st.caption("Limpieza, preguntas clave, dashboard e informe completos, armados solos con lo que la app encuentra en los datos.")
        with m2:
            st.button(rq.NOMBRE_MODO[rq.MODO_REQ], key="modo_req_req", width="stretch",
                      type="primary" if r["modo"] == rq.MODO_REQ else "secondary", on_click=elegir_modo, args=(nombre, rq.MODO_REQ))
            st.caption("La app lee el requerimiento y arma sola solo lo que se pide: la limpieza, las preguntas, los indicadores, "
                       "los gráficos, el dashboard y el informe.")

    def _req_escrito(n_, k_):
        r_ = req_de(n_)
        r_["texto"] = ss.get(k_, "")
        if r_["texto"].strip():
            r_["modo"] = rq.MODO_REQ           # al escribir un requerimiento, la app pasa sola a trabajar según él
        aplicar_modo(n_)

    def _req_ejemplo(n_, k_):
        idioma.fijar(ss["idioma"])                    # los callbacks corren antes que la página: aquí aún no hay idioma
        _proteger_nombres()
        ss[k_] = "\n".join(idioma.t(x) for x in rq.ejemplo(ss.tablas[n_]["limpia"]).split("\n"))
        req_de(n_)["archivo"] = None
        _req_escrito(n_, k_)

    izq, der = st.columns([3, 2], gap="large")
    with der:
        st.markdown("##### 📎 Subir el archivo del requerimiento")
        st.markdown('<style>[class*="st-key-req_up_"] [data-testid="stFileUploaderDropzoneInstructions"]::after '
                    f'{{ content: "{idioma.t("Word (.docx) · PDF · texto (.txt)")}" !important; }}</style>', unsafe_allow_html=True)
        arch_r = st.file_uploader("Word, PDF o texto", type=rq.EXTENSIONES, key=f"req_up_{nombre}_{ss.uploader_key}")
        if arch_r is not None and r.get("archivo_id") != arch_r.file_id:
            try:
                ss[clave_txt] = rq.leer_archivo(arch_r.name, arch_r.getvalue())
                r["archivo"], r["archivo_id"] = arch_r.name, arch_r.file_id
                _req_escrito(nombre, clave_txt)
                ss.mensajes.append(f"📎 Se leyó «{arch_r.name}». Puedes corregir el texto en el cuadro: la lista se actualiza sola.")
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo leer «{arch_r.name}»: {e}")
        if r.get("archivo"):
            st.caption(f"Último archivo leído: **{r['archivo']}**")
        st.button("🧪 Probar con un requerimiento de ejemplo", key=f"req_ej_{nombre}", width="stretch",
                  on_click=_req_ejemplo, args=(nombre, clave_txt))
        with st.expander("💡 Cómo escribir un buen requerimiento"):
            st.markdown("- Un pedido por línea (con viñetas o números).\n"
                        "- Nombra las columnas como aparecen en los datos: *Total de Venta por categoria*, *Top 5 cliente por Venta*, "
                        "*Venta por mes*, *¿Cuántos pedidos hay por estado?*.\n"
                        "- Para la limpieza: *eliminar duplicados*, *rellenar faltantes con cero / promedio / mediana*, "
                        "*eliminar filas con faltantes*, *quitar datos personales*.\n"
                        "- Para el gráfico: *(gráfico de torta)*, *(barras)*, *(línea)*.\n"
                        "- Para el entregable: *dashboard*, *informe en Word / PDF / PowerPoint*.")
    with izq:
        if clave_txt not in ss:
            ss[clave_txt] = r["texto"]
        st.markdown("##### ✍️ Lo que pidió tu jefe (puedes escribirlo o editarlo)")
        st.text_area("Requerimiento", key=clave_txt, height=260, label_visibility="collapsed", on_change=_req_escrito,
                     args=(nombre, clave_txt),
                     placeholder="Ej.:\n- Eliminar los duplicados y rellenar los faltantes con cero.\n- Total de Venta por categoria (gráfico de torta)."
                                 "\n- Venta por mes.\n- Top 5 cliente por Venta.\n- Armar un dashboard y enviarme el informe en PDF.")
        st.caption("Pulsa fuera del cuadro (o Ctrl+Enter) y la lista de tareas de abajo se arma sola.")
    for m in ss.mensajes:
        st.success(m)
    ss.mensajes = []

    aplicar_modo(nombre)
    res = requerimiento_resuelto(nombre)
    if res is None:
        st.info("Sube el archivo del requerimiento o escríbelo arriba. Apenas lo hagas, aquí aparece todo lo que pide, ya resuelto con los datos.")
        st.stop()
    t = ss.tablas[nombre]
    df = t["limpia"]
    tareas = res["tareas"]
    ok_ = [x for x in tareas if x["tipo"] != "sin_resolver"]
    cambios_l, notas_l = res["limpieza"]
    if not modo_req(nombre):
        st.warning("Estás en modo **⚡ Automático**: la lista de abajo es solo una vista previa. Pulsa **📝 Automático según el "
                   "requerimiento** para que la limpieza, el dashboard y el informe sigan este pedido.")
    fila_kpis([(str(len(tareas)), "Pedidos con datos"), (str(len(ok_)), "Resueltos con los datos"),
               (str(len(tareas) - len(ok_)), "Sin resolver"), (str(len(notas_l)), "Reglas de limpieza pedidas"),
               (", ".join(res["formatos"]) or "—", "Formato del informe")])
    st.write("")

    st.markdown("#### 🧹 Limpieza pedida")
    with st.container(border=True):
        a_, d_ = t["resumen"]["antes"], t["resumen"]["despues"]
        if notas_l:
            st.markdown("\n".join(f"- {x}" for x in notas_l))
        else:
            st.markdown("- El requerimiento no pide reglas especiales: se usa la limpieza automática completa.")
        st.caption(f"Resultado: {an.fmt(a_['filas'])} → {an.fmt(d_['filas'])} filas · {an.fmt(a_['duplicados'])} duplicados eliminados · "
                   f"{an.fmt(a_['faltantes'])} → {an.fmt(d_['faltantes'])} celdas faltantes"
                   + ("" if modo_req(nombre) or not cambios_l else " (con las reglas automáticas: activa el modo según el requerimiento para aplicar las pedidas)"))

    st.markdown(f"#### ✅ Lo que hay que hacer ({len(tareas)})")
    if not tareas:
        st.info("No encontré pedidos de datos en el texto. Escribe un pedido por línea, por ejemplo «Total de Venta por categoria».")
    for x in tareas:
        with st.container(border=True):
            if x["tipo"] == "sin_resolver":
                st.markdown(f"**⚠️ {x['n']}. {x['texto']}**")
                st.warning(x["aviso"])
                continue
            st.markdown(f"**{'🔢' if x['tipo'] == 'indicador' else '✔️'} {x['n']}. {x['texto']}**")
            st.markdown(x["respuesta"])
            if x.get("aviso"):
                st.caption("⚠️ " + x["aviso"])
            if x["tipo"] == "pregunta":
                with st.expander("Ver la tabla y la consulta"):
                    st.dataframe(pq.tabla_presentable(x["tabla"]), hide_index=True, width="stretch",
                                 height=min(38 * (len(x["tabla"]) + 1) + 4, 320))
                    st.code(x["sql"], language="sql")
                    st.caption(f"Respondida con: {'🤖 IA' if x.get('motor') == 'IA' else '📏 reglas en español (sin IA)'}")
    if res["contexto"]:
        with st.expander(f"📎 Frases que se tomaron como contexto ({len(res['contexto'])})"):
            st.markdown("\n".join(f"- {x}" for x in res["contexto"]))

    st.markdown("#### 📊 Dashboard del requerimiento")
    tablero_req(nombre, df, res, "pag")
    st.write("")
    st.markdown("#### 📄 Informe del requerimiento")
    with st.container(border=True):
        st.caption("Solo lo que se pidió: el pedido, la limpieza aplicada, cada respuesta con su tabla y su gráfico, y lo que no se pudo resolver."
                   + (f" El jefe pidió: **{', '.join(res['formatos'])}**." if res["formatos"] else ""))
        base_ = carga.nombre_tabla(nombre) or "informe"
        contenido_ = informe_req_archivos(nombre, res)
        f1, f2, f3, f4 = st.columns(4)
        f1.download_button("⬇️ Word", data=lambda: informe_req.a_word(contenido_()), width="stretch",
                           file_name=f"requerimiento_{base_}.docx", key=f"req_word_{nombre}",
                           type="primary" if "Word" in res["formatos"] else "secondary",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        f2.download_button("⬇️ PDF", data=lambda: informe_req.a_pdf(contenido_()), width="stretch",
                           file_name=f"requerimiento_{base_}.pdf", key=f"req_pdf_{nombre}", mime="application/pdf",
                           type="primary" if "PDF" in res["formatos"] else "secondary")
        f3.download_button("⬇️ PowerPoint", data=lambda: informe_req.a_ppt(contenido_()), width="stretch",
                           file_name=f"requerimiento_{base_}.pptx", key=f"req_ppt_{nombre}",
                           type="primary" if "PowerPoint" in res["formatos"] else "secondary",
                           mime="application/vnd.openxmlformats-officedocument.presentationml.presentation")
        f4.download_button("⬇️ Excel (datos limpios)", data=lambda: excel_bytes({"datos": df}), width="stretch",
                           file_name=f"datos_{base_}.xlsx", key=f"req_xlsx_{nombre}",
                           type="primary" if "Excel" in res["formatos"] else "secondary",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        b1, b2 = st.columns(2)
        b1.button("📊 Abrir el dashboard", key=f"req_ir_dash_{nombre}", width="stretch", on_click=abrir, args=(nombre, P_DASHBOARD))
        b2.button("📄 Abrir la página Informe", key=f"req_ir_inf_{nombre}", width="stretch", on_click=abrir, args=(nombre, P_INFORME))

# ═════════════════════════════ DETALLES DEL DATASET ═════════════════════════════
elif pagina == P_DETALLES:
    encabezado("📋 Ficha de los datos", "Qué es cada tabla: descripción, fuente, licencia, dueño, periodo, diccionario de columnas "
               "y el recorrido completo de los datos (carga → limpieza → transformación).")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_detalles")
    t = ss.tablas[nombre]
    with st.expander(f"📖 {explicacion_de(nombre)['titulo']}", expanded=True):
        st.markdown("\n\n".join(explicacion_de(nombre)["parrafos"]))
    info = ss.detalles.setdefault(nombre, {})
    h = detalles.hechos(t)
    fila_kpis([
        (f"{h['filas']:,}".replace(",", "."), "Filas listas para analizar", f"{h['filas_original']:,} en el archivo".replace(",", ".")),
        (str(h["columnas"]), "Columnas", " · ".join(f"{v} {k}" for k, v in h["tipos"].items())),
        (an.pct(h["completitud"]), "Completitud del archivo", f"{h['duplicados']} duplicados en el origen"),
        (h["periodo"].split(" (")[0] if h["periodo"] else "—", "Periodo que cubre", h["periodo"].split(" (")[1].rstrip(")") if h["periodo"] else "sin fecha"),
    ])
    st.write("")
    with st.container(border=True):
        st.markdown("#### 🎯 Decisión que apoya y métrica principal")
        mets_t = [m["nombre"] for m in ss.metricas if m["tabla"] == nombre]
        d1, d2 = st.columns([2.2, 1])
        dec = d1.text_input("Decisión de negocio", value=en_cuadro(info.get("decision")), key=f"dec_{nombre}_{IDIOMA}",
                            placeholder="Ej.: qué territorio y línea de producto revisar cada trimestre")
        mp_ops = ["(ninguna)"] + mets_t
        mp = d2.selectbox("Métrica principal", mp_ops, key=f"mp_{nombre}",
                          index=mp_ops.index(info.get("metrica_principal")) if info.get("metrica_principal") in mp_ops else 0)
        info["decision"] = del_cuadro(dec.strip(), info.get("decision"))
        info["metrica_principal"] = None if mp == "(ninguna)" else mp
        kp = kpi_principal(nombre) if info["metrica_principal"] else None
        if kp:
            fila_kpis([(an.fmt(kp["v_base"]), f"Línea base · {kp['metrica']['nombre']} {kp['base']}", f"dueño: {kp['metrica']['dueno']}"),
                       (an.fmt(kp["v_actual"]), f"{kp['metrica']['nombre']} {kp['actual']}", "último año completo"),
                       ((("+" if kp["var"] >= 0 else "−") + an.pct(abs(kp["var"]))) if kp["var"] is not None else "—",
                        "Variación frente a la línea base", "años completos (12 meses con datos)")])
        elif not mets_t:
            st.caption("Define métricas oficiales en Consultas › Modelo semántico para elegir la métrica principal.")
        else:
            st.caption("Elige la métrica principal: la app la compara con la línea base (el año completo anterior).")
    st.write("")
    izq, der = st.columns([3, 2], gap="large")
    with izq:
        st.markdown("#### 📝 Descripción")
        if info.get("titulo") or info.get("descripcion"):
            st.markdown(f'<div class="tarjeta"><h4>{info.get("titulo") or nombre}</h4>{info.get("descripcion", "")}</div>',
                        unsafe_allow_html=True)
        with st.expander("✏️ Editar la descripción y la ficha técnica", expanded=not info):
            with st.form(f"form_det_{nombre}"):
                vals = {}
                for clave, etiqueta, ayuda in detalles.CAMPOS:
                    if clave in ("descripcion", "notas"):
                        vals[clave] = st.text_area(etiqueta, value=en_cuadro(info.get(clave)), placeholder=ayuda, height=90)
                    else:
                        vals[clave] = st.text_input(etiqueta, value=en_cuadro(info.get(clave)), placeholder=ayuda)
                if st.form_submit_button("💾 Guardar detalles", type="primary"):
                    info.update({k: del_cuadro(v.strip(), info.get(k)) for k, v in vals.items()})
                    st.rerun()
    with der:
        st.markdown("#### 🧾 Ficha técnica")
        filas_f = [(etq, info.get(k)) for k, etq, _ in detalles.CAMPOS[2:] if info.get(k)]
        filas_f += [("Cargado desde", f"{h['fuente']}" + (f" · {h['detalle']}" if h["detalle"] and len(str(h["detalle"])) < 80 else "")),
                    ("Tamaño del archivo", detalles.tamano(h.get("bytes"))),
                    ("Tamaño en memoria", f"{h['memoria_mb']:,.1f} MB".replace(".", ",")),
                    ("Datos personales", (", ".join(f"{c} ({v})" for c, v in h["personales_origen"].items()) if h["personales_origen"] else "No se detectaron")
                     + (f". Eliminados en la limpieza: {', '.join(h['personales_quitadas'])}" if h["personales_quitadas"] else "")),
                    ("Plantilla aplicada", h["plantilla"] or "Ninguna"),
                    ("Recorrido", f"{h['pasos_limpieza']} pasos de limpieza · {h['pasos_transformacion']} de transformación")]
        st.markdown("".join(f'<div class="hallazgo"><b>{a}</b><br>{b}</div>' for a, b in filas_f), unsafe_allow_html=True)

    st.markdown("#### 📖 Diccionario de datos")
    st.caption("Una fila por columna. Escribe la descripción de cada columna en la tabla; el resto lo calcula la app.")
    desc_cols = info.setdefault("columnas", {})
    dic = detalles.diccionario(t, desc_cols)
    for c_ in dic.columns:                          # lo que calcula la app va en el idioma elegido; los nombres y descripciones, no
        if c_ not in ("Columna", "Descripción") and pd.api.types.is_string_dtype(dic[c_]):
            dic[c_] = dic[c_].map(lambda v_: idioma.t(v_) if isinstance(v_, str) else v_)
    dic["Descripción"] = dic["Descripción"].map(en_cuadro)
    ed = st.data_editor(dic, hide_index=True, width="stretch", key=f"ed_dicdatos_{nombre}_{IDIOMA}",
                        disabled=[c for c in dic.columns if c != "Descripción"],
                        column_config={"Descripción": st.column_config.TextColumn(width="large")},
                        height=min(600, 36 * (len(dic) + 1) + 4))
    c1, c2, c3, _ = st.columns([1.2, 1.2, 1.2, 2])
    if c1.button("💾 Guardar descripciones", key=f"det_guardar_{nombre}"):
        info["columnas"] = {r["Columna"]: del_cuadro(str(r["Descripción"]).strip(), desc_cols.get(r["Columna"])) for _, r in ed.iterrows()
                            if isinstance(r["Descripción"], str) and r["Descripción"].strip()}
        st.success(f"{len(info['columnas'])} descripciones guardadas. Guárdalas en una plantilla para que vuelvan el próximo mes.")
    dic_dl = detalles.diccionario(t, info.get("columnas"))
    c2.download_button("⬇️ Diccionario (.xlsx)", excel_bytes({"diccionario": dic_dl, "ficha": pd.DataFrame(filas_f, columns=["Campo", "Valor"])}),
                       f"diccionario_{nombre}.xlsx", width="stretch")
    c3.download_button("⬇️ Detalles (.md)", detalles.a_markdown(nombre, info, h, dic_dl, t["bitacora"], t.get("registro_tx") or []).encode("utf-8"),
                       f"detalles_{nombre}.md", "text/markdown", width="stretch")

    st.markdown("#### 🔄 Recorrido de los datos")
    r1, r2, r3 = st.columns(3)
    r1.markdown(f'<div class="tarjeta"><h4>① Carga</h4>{h["fuente"]}<br><span class="chip">{h["filas_original"]:,} filas · '
                f'{h["columnas_original"]} columnas</span></div>'.replace(",", "."), unsafe_allow_html=True)
    r2.markdown('<div class="tarjeta"><h4>② Limpieza</h4>' + "<br>".join(f"• {p}: {d}" for p, d, _ in t["bitacora"][:8])
                + (f"<br>… y {len(t['bitacora']) - 8} más" if len(t["bitacora"]) > 8 else "") + "</div>", unsafe_allow_html=True)
    r3.markdown('<div class="tarjeta"><h4>③ Transformación</h4>' + ("<br>".join(
        f"{'✅' if r['ok'] else '⚠️'} {r['paso']}" for r in t.get("registro_tx") or []) or "Sin pasos (ver página Transformar)")
                + f'<br><span class="chip ok">{h["filas"]:,} filas · {h["columnas"]} columnas listas</span></div>'.replace(",", "."),
                unsafe_allow_html=True)

# ═════════════════════════════ LIMPIEZA ═════════════════════════════
elif pagina == P_LIMPIEZA:
    encabezado("🧹 Limpieza automática", "Lo que la app corrigió, con su bitácora. Puedes cambiar las reglas y volver a aplicar.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_limpieza")
    t = ss.tablas[nombre]
    a_, d_ = t["resumen"]["antes"], t["resumen"]["despues"]
    fila_kpis([
        (f"{a_['filas']:,} → {d_['filas']:,}".replace(",", "."), "Filas (antes → después)"),
        (f"{a_['columnas']} → {d_['columnas']}", "Columnas"),
        (f"{a_['duplicados']:,}".replace(",", "."), "Duplicados eliminados"),
        (f"{a_['faltantes']:,} → {d_['faltantes']:,}".replace(",", "."), "Celdas faltantes (antes → después)"),
    ])
    st.write("")
    izq, der = st.columns([3, 2], gap="large")
    with izq:
        st.markdown("#### 📝 Bitácora de limpieza")
        st.dataframe(bitacora_df(t["bitacora"]), hide_index=True, width="stretch",
                     height=min(420, 38 * (len(t["bitacora"]) + 1) + 4))
    with der:
        st.markdown("#### ⚙️ Reglas")
        op: Opciones = t["opciones"]
        with st.form(f"form_{nombre}"):
            dup = st.toggle("Eliminar filas duplicadas", value=op.quitar_duplicados)
            clave = st.multiselect("Duplicado según estas columnas (vacío = fila completa)",
                                   list(t["base"].columns), default=[c for c in op.columnas_clave_duplicados if c in t["base"].columns])
            imp = st.toggle("Reemplazar faltantes", value=op.imputar)
            c1, c2, c3 = st.columns(3)
            rn = c1.selectbox("Números", REGLAS_NUM, index=REGLAS_NUM.index(op.regla_num))
            rt = c2.selectbox("Texto", REGLAS_TEXTO, index=REGLAS_TEXTO.index(op.regla_texto))
            rf = c3.selectbox("Fechas", REGLAS_FECHA, index=REGLAS_FECHA.index(op.regla_fecha))
            # Reglas por columna, solo para columnas con faltantes en los datos originales
            orig_cols = {c.strip(): c for c in t["original"].columns}
            con_falt = []
            for c in t["base"].columns:
                co = orig_cols.get(c)
                if co is not None and t["original"][co].isna().sum() > 0:
                    con_falt.append(c)
            reglas_col = dict(op.reglas_columna)
            if con_falt:
                st.caption("Regla específica por columna (opcional)")
                ed = pd.DataFrame({"Columna": con_falt,
                                   "Faltantes": [int(t["original"][orig_cols[c]].isna().sum()) for c in con_falt],
                                   "Regla": [reglas_col.get(c, "Automática") for c in con_falt]})
                ed = st.data_editor(ed, hide_index=True, width="stretch", disabled=["Columna", "Faltantes"],
                                    column_config={"Regla": st.column_config.SelectboxColumn(
                                        options=["Automática"] + sorted(set(REGLAS_NUM + REGLAS_TEXTO + REGLAS_FECHA)))})
            umbral = st.slider("Avisar si una columna tiene más de este % de faltantes", 10, 95, int(op.umbral_columna_vacia * 100))
            borrar = st.checkbox("Eliminar esas columnas muy incompletas", value=op.eliminar_columnas_muy_vacias)
            dia = st.checkbox("Fechas en formato día/mes/año (si el archivo no lo deja claro)", value=op.dia_primero)
            pers_det = privacidad.detectar(t["original"].rename(columns=lambda c: str(c).strip()))
            quitar_p = st.checkbox("🔒 Quitar columnas con datos personales" + (f" ({', '.join(pers_det)})" if pers_det else " (no se detectaron)"),
                                   value=op.quitar_personales)
            if st.form_submit_button("Aplicar limpieza", type="primary", width="stretch"):
                if con_falt:
                    reglas_col = {r["Columna"]: r["Regla"] for _, r in ed.iterrows() if r["Regla"] != "Automática"}
                reaplicar(nombre, Opciones(dup, clave, imp, rn, rt, rf, reglas_col, umbral / 100, borrar, dia, quitar_p))
                st.rerun()

    st.markdown("#### 👀 Datos")
    t1, t2 = st.tabs(["Datos limpios", "Datos originales"])
    with t1:
        st.dataframe(t["base"].head(500), width="stretch", height=360)
    with t2:
        st.dataframe(t["original"].head(500), width="stretch", height=360)
    c1, c2, _ = st.columns([1, 1, 3])
    c1.download_button("⬇️ Datos limpios (.csv)", csv_bytes(t["base"]), f"{nombre}_limpio.csv", "text/csv", width="stretch")
    c2.download_button("⬇️ Limpios + bitácora (.xlsx)", excel_bytes({"datos_limpios": t["base"], "bitacora": bitacora_df(t["bitacora"])}),
                       f"{nombre}_limpio.xlsx", width="stretch")

# ═════════════════════════════ TRANSFORMAR ═════════════════════════════
elif pagina == P_TRANSFORMAR:
    encabezado("🔧 Preparar columnas", "Después de limpiar: crea columnas calculadas, filtra, saca partes de la fecha, arma tramos, agrupa "
               "categorías o crea tablas nuevas (resúmenes, uniones y archivos apilados). Los pasos se guardan en la plantilla "
               "y se repiten solos el próximo mes.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_transformar")
    t = ss.tablas[nombre]
    t.setdefault("pasos", [])
    base, df = t["base"], t["limpia"]
    fila_kpis([
        (f"{len(base):,} → {len(df):,}".replace(",", "."), "Filas (limpias → transformadas)"),
        (f"{base.shape[1]} → {df.shape[1]}", "Columnas (limpias → transformadas)"),
        (str(len(t["pasos"])), "Pasos de transformación", "se aplican en orden"),
        (str(sum(not r["ok"] for r in t.get("registro_tx", []))), "Pasos con problemas", "revísalos abajo"),
    ])
    st.write("")
    tab_p, tab_n = st.tabs(["🔧 Transformar esta tabla", "🧮 Crear una tabla nueva"])

    with tab_p:
        izq, der = st.columns([3, 2], gap="large")
        with izq:
            st.markdown("#### ➕ Nuevo paso")
            tipo = st.selectbox("¿Qué quieres hacer?", list(transformacion.TIPOS), format_func=transformacion.TIPOS.get,
                                key=f"tx_tipo_{nombre}")
            cols = list(df.columns)
            num_cols = [c for c in cols if tipo_columna(df[c]) == "número"]
            num_cols = [c for c in an.metricas(df) if c in num_cols] + [c for c in num_cols if c not in an.metricas(df)]
            txt_cols = [c for c in cols if tipo_columna(df[c]) == "texto"]
            fec_cols = [c for c in cols if tipo_columna(df[c]) == "fecha"]
            paso, error = None, None
            k = f"tx_{nombre}_{tipo}"
            try:
                if tipo == "calcular":
                    modo = st.radio("Cómo", ["Operación entre columnas", "Fórmula (SQL)"], horizontal=True, key=f"{k}_modo")
                    nuevo = st.text_input("Nombre de la columna nueva", key=f"{k}_nombre", placeholder="Ej.: precio_real")
                    if modo == "Operación entre columnas":
                        c1, c2, c3 = st.columns([2, 1, 2])
                        a = c1.selectbox("Columna", num_cols, key=f"{k}_a") if num_cols else None
                        op_ = c2.selectbox("Operación", ["+", "−", "×", "÷", "% de"], key=f"{k}_op")
                        otra = c3.selectbox("Con", ["(un número)"] + num_cols, key=f"{k}_b")
                        numero = st.number_input("Número", value=1.0, key=f"{k}_num") if otra == "(un número)" else None
                        if a:
                            b_ = str(numero) if otra == "(un número)" else consultas.q(otra)
                            formula = {"+": f"{consultas.q(a)} + {b_}", "−": f"{consultas.q(a)} - {b_}", "×": f"{consultas.q(a)} * {b_}",
                                       "÷": f"{consultas.q(a)} / NULLIF({b_}, 0)", "% de": f"100.0 * {consultas.q(a)} / NULLIF({b_}, 0)"}[op_]
                            st.code(formula, language="sql")
                            if nuevo.strip():
                                paso = dict(tipo="calcular", nombre=nuevo.strip(), formula=formula)
                    else:
                        formula = st.text_area("Fórmula", key=f"{k}_formula", height=90,
                                               placeholder='"SALES" / "QUANTITYORDERED"\nCASE WHEN "SALES" >= 5000 THEN \'Grande\' ELSE \'Normal\' END')
                        st.caption("Usa los nombres de columna entre comillas dobles. Funciones útiles: ROUND(x, 2), year(fecha), "
                                   "CASE WHEN … THEN … ELSE … END, COALESCE(x, 0), UPPER(texto), date_diff('day', fecha1, fecha2).")
                        if nuevo.strip() and formula.strip():
                            paso = dict(tipo="calcular", nombre=nuevo.strip(), formula=formula.strip())
                elif tipo == "filtrar":
                    modo = st.radio("Cómo", ["Sin código", "Condición (SQL)"], horizontal=True, key=f"{k}_modo")
                    mantener = st.radio("Filas", ["Quedarme solo con las que cumplen", "Quitar las que cumplen"], horizontal=True,
                                        key=f"{k}_mant") == "Quedarme solo con las que cumplen"
                    if modo == "Sin código":
                        c1, c2 = st.columns(2)
                        col = c1.selectbox("Columna", cols, key=f"{k}_col")
                        es_num = col in num_cols
                        ops = transformacion.OPERADORES if not es_num else [o for o in transformacion.OPERADORES if o not in ("contiene",)]
                        op_ = c2.selectbox("Condición", ops, key=f"{k}_op")
                        valor = ""
                        if op_ == "está en la lista":
                            valor = st.multiselect("Valores", sorted(df[col].dropna().astype(str).unique().tolist())[:500], key=f"{k}_lista")
                        elif op_ not in ("está vacío", "no está vacío"):
                            if es_num:
                                valor = st.number_input("Valor", value=float(df[col].median()) if df[col].notna().any() else 0.0, key=f"{k}_vn")
                            elif col in fec_cols:
                                valor = str(st.date_input("Fecha", value=df[col].min(), key=f"{k}_vf"))
                            else:
                                valor = st.text_input("Valor", key=f"{k}_vt")
                        cond = transformacion.condicion(col, op_, valor, es_num)
                        if col in fec_cols and op_ not in ("está vacío", "no está vacío", "está en la lista", "contiene"):
                            cond = f"{consultas.q(col)} {dict(zip(['=', '≠', '>', '≥', '<', '≤'], ['=', '<>', '>', '>=', '<', '<=']))[op_]} DATE '{valor}'"
                        st.code(cond, language="sql")
                    else:
                        cond = st.text_area("Condición", key=f"{k}_cond", height=80,
                                            placeholder='"STATUS" <> \'Cancelled\' AND "YEAR_ID" >= 2004')
                    if str(cond).strip() and (modo == "Condición (SQL)" or op_ in ("está vacío", "no está vacío") or valor not in ("", [])):
                        paso = dict(tipo="filtrar", condicion=str(cond).strip(), mantener=mantener)
                elif tipo == "partes_fecha":
                    if not fec_cols:
                        st.info("Esta tabla no tiene columnas de fecha. Si una fecha quedó como texto, usa «Cambiar tipo de dato».")
                    else:
                        col = st.selectbox("Fecha", fec_cols, key=f"{k}_col")
                        partes = st.multiselect("Sacar", transformacion.PARTES_FECHA, default=["año", "mes", "trimestre"], key=f"{k}_partes")
                        if partes:
                            paso = dict(tipo="partes_fecha", columna=col, partes=partes)
                elif tipo == "rangos":
                    if not num_cols:
                        st.info("No hay columnas numéricas.")
                    else:
                        col = st.selectbox("Columna numérica", num_cols, key=f"{k}_col")
                        s_ = df[col].dropna()
                        sug = " ; ".join(f"{x:g}" for x in sorted(set(s_.quantile([.25, .5, .75]).round(2))))
                        cortes_txt = st.text_input("Cortes (separados por ;)", value=sug, key=f"{k}_cortes",
                                                   help="Por defecto, los cuartiles. Ej.: 3000 ; 7000 → menos de 3.000 · 3.000 a 7.000 · 7.000 o más")
                        etq = st.text_input("Nombres de los tramos (opcional, separados por coma)", key=f"{k}_etq", placeholder="Pequeño, Mediano, Grande")
                        nuevo = st.text_input("Nombre de la columna nueva", value=f"tramo_{col}", key=f"{k}_nombre")
                        cortes = [float(x.strip().replace(",", ".")) for x in cortes_txt.split(";") if x.strip()]
                        paso = dict(tipo="rangos", columna=col, cortes=cortes, nombre=nuevo.strip() or f"tramo_{col}",
                                    etiquetas=[e.strip() for e in etq.split(",") if e.strip()])
                elif tipo == "reemplazar":
                    if not txt_cols:
                        st.info("No hay columnas de texto.")
                    else:
                        col = st.selectbox("Columna", txt_cols, key=f"{k}_col")
                        vals = df[col].value_counts().head(200)
                        ed_r = st.data_editor(pd.DataFrame({"Valor actual": vals.index.astype(str), "Filas": vals.values, "Nuevo valor": ""}),
                                              hide_index=True, width="stretch", disabled=["Valor actual", "Filas"], key=f"{k}_ed_{col}",
                                              height=min(320, 36 * (len(vals) + 1) + 4))
                        destino = st.text_input("Guardar en una columna nueva (vacío = reemplazar en la misma)", key=f"{k}_dest",
                                                placeholder=f"{col}_agrupado")
                        mapa = {r["Valor actual"]: str(r["Nuevo valor"]).strip() for _, r in ed_r.iterrows() if str(r["Nuevo valor"] or "").strip()}
                        st.caption("Escribe el nuevo valor solo donde quieras cambiarlo. Ej.: «Classic Cars» y «Vintage Cars» → «Autos».")
                        if mapa:
                            paso = dict(tipo="reemplazar", columna=col, mapa=mapa, destino=destino.strip() or None)
                elif tipo == "texto":
                    col = st.selectbox("Columna", txt_cols or cols, key=f"{k}_col")
                    acc = st.radio("Convertir a", ["MAYÚSCULAS", "minúsculas", "Tipo Título", "sin tildes"], horizontal=True, key=f"{k}_acc")
                    paso = dict(tipo="texto", columna=col, accion=acc)
                elif tipo == "dividir":
                    col = st.selectbox("Columna", txt_cols or cols, key=f"{k}_col")
                    c1, c2 = st.columns(2)
                    sep = c1.text_input("Separador", value="-", key=f"{k}_sep")
                    nombres_ = c2.text_input("Nombres de las columnas nuevas (coma)", value=f"{col}_1, {col}_2", key=f"{k}_noms")
                    noms = [n.strip() for n in nombres_.split(",") if n.strip()]
                    if sep and len(noms) >= 2:
                        paso = dict(tipo="dividir", columna=col, separador=sep, nombres=noms)
                elif tipo == "renombrar":
                    ed_n = st.data_editor(pd.DataFrame({"Columna": cols, "Nuevo nombre": ""}), hide_index=True, width="stretch",
                                          disabled=["Columna"], key=f"{k}_ed", height=min(360, 36 * (len(cols) + 1) + 4))
                    mapa = {r["Columna"]: str(r["Nuevo nombre"]).strip() for _, r in ed_n.iterrows()
                            if str(r["Nuevo nombre"] or "").strip() and str(r["Nuevo nombre"]).strip() != r["Columna"]}
                    if mapa:
                        paso = dict(tipo="renombrar", mapa=mapa)
                elif tipo == "quitar":
                    quitar = st.multiselect("Columnas a quitar", cols, key=f"{k}_cols")
                    if quitar:
                        paso = dict(tipo="quitar", columnas=quitar)
                elif tipo == "tipo":
                    c1, c2 = st.columns(2)
                    col = c1.selectbox("Columna", cols, key=f"{k}_col")
                    a = c2.selectbox("Convertir a", ["número", "fecha", "texto"], key=f"{k}_a")
                    paso = dict(tipo="tipo", columna=col, a=a, dia_primero=t["opciones"].dia_primero)
            except Exception as e:  # noqa: BLE001
                error = str(e)
            if paso:
                usadas = {c for m in ss.metricas if m["tabla"] == nombre for c in df.columns if f'"{c}"' in m["sql"] + m.get("filtro", "")}
                afectadas = usadas & (set(paso.get("columnas", [])) | set(paso.get("mapa", {}) if paso["tipo"] == "renombrar" else []))
                if afectadas:
                    st.warning("Ojo: las métricas oficiales usan " + ", ".join(afectadas) + ". Si las quitas o renombras, actualiza esas métricas.")
                try:
                    prev = transformacion.aplicar_paso(df.head(2000), paso)
                    st.markdown(f"**Vista previa** · {transformacion.describir(paso)}")
                    nuevas_c = [c for c in prev.columns if c not in df.columns] + \
                               [c for c in (paso.get("columna"), paso.get("destino")) if c and c in prev.columns]
                    st.dataframe(prev[list(dict.fromkeys(nuevas_c + [c for c in prev.columns if c not in nuevas_c]))].head(8),
                                 hide_index=True, width="stretch")
                    if st.button("➕ Agregar paso", type="primary", key=f"{k}_add"):
                        t["pasos"].append(paso)
                        procesar(nombre)
                        st.rerun()
                except Exception as e:  # noqa: BLE001
                    st.error(f"Este paso no funciona: {e}")
            elif error:
                st.error(error)
        with der:
            st.markdown("#### 📋 Pasos aplicados")
            if not t["pasos"]:
                st.caption("Todavía no hay pasos. Los datos transformados son iguales a los datos limpios.")
            for i, r in enumerate(t.get("registro_tx", [])):
                with st.container(border=True):
                    st.markdown(f"{'✅' if r['ok'] else '⚠️'} **{r['n']}.** {r['paso']}  \n"
                                f"<span style='font-size:.8rem;color:#6b7280'>{r['detalle'] or ''} · {r['filas']:,} filas · {r['columnas']} columnas</span>".replace(",", "."),
                                unsafe_allow_html=True)
                    b1, b2, b3, _ = st.columns([1, 1, 1, 3])
                    if b1.button("↑", key=f"tx_up_{nombre}_{i}", disabled=i == 0, help="Subir"):
                        t["pasos"][i - 1], t["pasos"][i] = t["pasos"][i], t["pasos"][i - 1]
                        procesar(nombre)
                        st.rerun()
                    if b2.button("↓", key=f"tx_down_{nombre}_{i}", disabled=i == len(t["pasos"]) - 1, help="Bajar"):
                        t["pasos"][i + 1], t["pasos"][i] = t["pasos"][i], t["pasos"][i + 1]
                        procesar(nombre)
                        st.rerun()
                    if b3.button("🗑️", key=f"tx_del_{nombre}_{i}", help="Quitar este paso"):
                        t["pasos"].pop(i)
                        procesar(nombre)
                        st.rerun()
            if t["pasos"] and st.button("↺ Quitar todos los pasos", key=f"tx_reset_{nombre}"):
                t["pasos"] = []
                procesar(nombre)
                st.rerun()
        st.markdown("#### 👀 Datos transformados")
        st.dataframe(df.head(500), width="stretch", height=340)
        c1, c2, _ = st.columns([1, 1, 3])
        c1.download_button("⬇️ Datos transformados (.csv)", csv_bytes(df), f"{nombre}_transformado.csv", "text/csv", width="stretch")
        c2.download_button("⬇️ Transformados + pasos (.xlsx)",
                           excel_bytes({"datos": df, "pasos": pd.DataFrame(t.get("registro_tx") or [{"paso": "sin pasos"}])}),
                           f"{nombre}_transformado.xlsx", width="stretch")

    with tab_n:
        que = st.radio("Tabla nueva a partir de", ["📊 Resumir (agrupar y calcular)", "🔗 Unir tablas (relaciones)", "📚 Apilar tablas (una debajo de otra)"],
                       horizontal=True, key="tx_nueva")
        sql_n, df_n, desc_n = None, None, ""
        try:
            if que.startswith("📊"):
                c1, c2 = st.columns(2)
                dims = c1.multiselect("Agrupar por", [c for c in df.columns if tipo_columna(df[c]) != "número" or df[c].nunique() <= 30],
                                      key=f"txn_dims_{nombre}")
                st.caption("Cálculos (agrega filas para más de uno)")
                nums_ = an.metricas(df) or an.columnas_numericas(df)
                ed_c = st.data_editor(pd.DataFrame([{"Cálculo": "Suma", "Columna": nums_[0] if nums_ else None, "Nombre": ""},
                                                    {"Cálculo": "Conteo", "Columna": None, "Nombre": "filas"}]),
                                      num_rows="dynamic", hide_index=True, width="stretch", key=f"txn_calc_{nombre}",
                                      column_config={"Cálculo": st.column_config.SelectboxColumn(options=list(transformacion.AGREGACIONES), format_func=idioma.palabra),
                                                     "Columna": st.column_config.SelectboxColumn(options=list(df.columns))})
                calcs = []
                for _, r in ed_c.iterrows():
                    calc_ = r["Cálculo"] if isinstance(r["Cálculo"], str) else None
                    col_ = r["Columna"] if isinstance(r["Columna"], str) and r["Columna"] else None
                    if not calc_ or (calc_ != "Conteo" and not col_):
                        continue
                    nom_ = r["Nombre"] if isinstance(r["Nombre"], str) else ""
                    nom = nom_.strip() or f"{calc_.lower()}_{col_ or 'filas'}".replace(" ", "_")
                    calcs.append((calc_, col_, nom))
                sql_n = transformacion.sql_resumir(nombre, dims, calcs)
                desc_n = f"Resumen de {nombre}" + (f" por {', '.join(dims)}" if dims else "")
                sugerido = f"{nombre}_por_{'_'.join(carga.nombre_tabla(d) for d in dims)}" if dims else f"{nombre}_resumen"
            elif que.startswith("🔗"):
                otras = [n for n in ss.tablas if n != nombre]
                if not otras:
                    raise ValueError("Carga otra tabla para poder unirla (por ejemplo, pedidos y clientes de la base SQLite de ejemplo).")
                st.caption(f"Como las relaciones de Power BI: a cada fila de «{nombre}» se le agregan columnas de otras tablas "
                           "que comparten una columna (por ejemplo, el código del cliente). Puedes unir varias, una tras otra.")
                n_u = st.number_input("¿Cuántas tablas quieres unir a esta?", 1, min(6, len(otras)), 1, key=f"txn_nu_{nombre}")
                uniones, disponibles, desc_u, df_prev = [], list(df.columns), [], df
                for i_u in range(int(n_u)):
                    with st.container(border=True):
                        c1, c2, c3 = st.columns([1.2, 1, 1])
                        ya = [u["tabla"] for u in uniones]
                        ops_u = [o for o in otras if o not in ya] or otras
                        der_t = c1.selectbox(f"Unir con (tabla {i_u + 2})", ops_u, index=min(i_u, len(ops_u) - 1) if i_u else 0,
                                             key=f"txn_der_{nombre}_{i_u}")
                        dfd = ss.tablas[der_t]["limpia"]
                        sug = transformacion.sugerir_claves(df_prev, dfd)
                        ka_def = sug[0]["clave_base"] if sug and sug[0]["clave_base"] in disponibles else (
                            next((c for c in disponibles if c in dfd.columns), disponibles[0]))
                        ka = c2.selectbox("Columna en común (de lo que ya tienes)", disponibles, index=disponibles.index(ka_def),
                                          key=f"txn_ka_{nombre}_{i_u}")
                        kb_def = next((x["clave"] for x in sug if x["clave_base"] == ka), ka if ka in dfd.columns else dfd.columns[0])
                        kb = c3.selectbox(f"Columna en «{der_t}»", list(dfd.columns), index=list(dfd.columns).index(kb_def),
                                          key=f"txn_kb_{nombre}_{i_u}")
                        if sug:
                            st.caption("💡 Sugerencia: " + " · ".join(f"«{x['clave_base']}» = «{x['clave']}» ({an.fmt(x['coincidencia'], 0)}% de coincidencia)"
                                                                      for x in sug[:2]))
                        c1, c2 = st.columns([1, 2])
                        tipo_u = c1.radio("Qué filas conservar", list(transformacion.TIPOS_UNION), key=f"txn_tipo_{nombre}_{i_u}")
                        traer = c2.multiselect(f"Columnas de «{der_t}» que quieres traer", [c for c in dfd.columns if c != kb],
                                               default=[c for c in dfd.columns if c != kb and c not in disponibles][:8],
                                               key=f"txn_traer_{nombre}_{i_u}")
                    uniones.append(dict(tabla=der_t, clave_base=ka, clave=kb, tipo=tipo_u, columnas=traer))
                    sql_prev = transformacion.sql_unir_varias(nombre, uniones, list(df.columns))
                    df_prev = consultas.ejecutar(sql_prev, tablas_limpias())
                    disponibles = list(df_prev.columns)
                    desc_u.append(f"{der_t} por {ka} = {kb}")
                sql_n = transformacion.sql_unir_varias(nombre, uniones, list(df.columns))
                desc_n = f"Unión de {nombre} con " + "; ".join(desc_u)
                sugerido = f"{nombre}_con_" + "_".join(u["tabla"] for u in uniones)
            else:
                elegidas = st.multiselect("Tablas a apilar (idealmente con las mismas columnas, como los archivos de cada mes)",
                                          list(ss.tablas), default=[nombre], key="txn_apilar")
                origen = st.checkbox("Agregar una columna «origen» con el nombre de cada tabla", value=True, key="txn_origen")
                if len(elegidas) >= 2:
                    cols_sets = [set(ss.tablas[n]["limpia"].columns) for n in elegidas]
                    distintas = set.union(*cols_sets) - set.intersection(*cols_sets)
                    if distintas:
                        st.warning("No todas tienen las mismas columnas; donde falte una columna quedará vacío: " + ", ".join(sorted(map(str, distintas)))[:300])
                    df_n = transformacion.apilar(tablas_limpias(), elegidas, origen)
                desc_n = "Apilado de " + ", ".join(elegidas)
                sugerido = f"{elegidas[0]}_apilado" if elegidas else "apilado"
            if sql_n:
                st.code(sql_n, language="sql")
                df_n = consultas.ejecutar(sql_n, tablas_limpias())
            if df_n is not None:
                st.markdown(f"**Vista previa** · {len(df_n):,} filas · {df_n.shape[1]} columnas".replace(",", "."))
                st.dataframe(df_n.head(200), hide_index=True, width="stretch", height=280)
                c1, c2 = st.columns([2, 1])
                nom_n = c1.text_input("Nombre de la tabla nueva", value=carga.nombre_tabla(sugerido), key=f"txn_nom_{que[:2]}_{nombre}")
                c2.write("")
                c2.write("")
                if c2.button("🧮 Crear tabla", type="primary", width="stretch", key=f"txn_crear_{nombre}"):
                    nueva = carga.nombre_tabla(transformacion.nombre_valido(nom_n), ss.tablas.keys())
                    agregar_tablas([dict(nombre=nueva, df=df_n, fuente=f"Transformación · {desc_n}", detalle=sql_n or desc_n,
                                         opciones=Opciones(quitar_duplicados=False, imputar=False), sin_plantilla=True)])
                    ss.mensajes.append(f"🧮 Tabla nueva «{ss.activa}» creada: {desc_n}.")
                    st.rerun()
        except Exception as e:  # noqa: BLE001
            st.error(f"No se pudo armar la tabla: {e}")

# ═════════════════════════════ VALIDACIÓN ═════════════════════════════
elif pagina == P_VALIDACION:
    encabezado("🛡️ Revisión de calidad", "Revisa si los datos sirven antes de entregar cifras: fechas, montos, totales, claves, faltantes y valores extremos.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_validacion")
    t = ss.tablas[nombre]
    with st.expander("📌 Columnas obligatorias para este tipo de archivo", expanded=False):
        req = st.multiselect("Si falta alguna, la validación marca error", list(t["limpia"].columns),
                             default=[c for c in t.get("requeridas") or [] if c in t["limpia"].columns], key=f"req_{nombre}")
        t["requeridas"] = req
        st.caption("Guárdalas en una plantilla (página «Plantillas y ajustes») para que se revisen solas cada vez.")
    val = validacion_de(nombre)
    ver = validaciones.veredicto(val, t["resumen"], t["limpia"])
    st.markdown(f"""<div class="tarjeta" style="border-left:8px solid {ver['color']}">
      <div style="font-size:1.5rem;font-weight:800;color:{ver['color']}">{ver['estado']}</div>
      <div>{ver['texto']}</div></div>""", unsafe_allow_html=True)
    fila_kpis([(f"{ver['puntaje']:.0f}", "Puntaje de confianza /100", "Índice de calidad menos penalizaciones"),
               (f"{ver['indice']:.0f}", "Índice de calidad /100", "Completitud, duplicados y atípicos"),
               (str(ver["errores"]), "Errores"), (str(ver["advertencias"]), "Advertencias")])
    st.write("")
    estilos = {"error": ("⛔ Error", "#b42324", "#fdecec"), "advertencia": ("⚠️ Advertencia", "#946200", "#fff6e0"),
               "ok": ("✅ OK", "#13794a", "#e8f7ee")}
    for r_ in sorted(val, key=lambda r: {"error": 0, "advertencia": 1, "ok": 2}[r["nivel"]]):
        et, col, fondo = estilos[r_["nivel"]]
        st.markdown(f'<div class="hallazgo"><span class="tag" style="background:{col}">{et}</span>'
                    f'<b>{r_["regla"]}</b> — {r_["detalle"]}</div>', unsafe_allow_html=True)
    st.caption("⛔ Error: puede cambiar las cifras, revisa antes de entregar. ⚠️ Advertencia: menciónalo en el informe. "
               "✅ OK: la regla se revisó y pasó.")

# ═════════════════════════════ EXPLORAR ═════════════════════════════
elif pagina == P_EXPLORAR:
    encabezado("🔎 Explorar columnas", "Cada columna con su distribución, rango y ejemplos (como la vista de columnas de Kaggle).")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_explorar")
    df = ss.tablas[nombre]["limpia"]
    todas = list(df.columns)
    elegidas = st.multiselect(f"Columnas a mostrar ({min(len(todas), 12)} de {len(todas)} por defecto)", todas,
                              default=todas[:12], key=f"cols_{nombre}")
    tab1, tab2, tab3 = st.tabs(["🧾 Detalle", "📋 Compacto", "📈 Columna"])
    iconos = {"número": "#", "texto": "A", "fecha": "📅"}
    with tab1:
        st.caption(f"{len(elegidas)} de {len(todas)} columnas · {len(df):,} filas".replace(",", "."))
        cols = st.columns(3)
        for i, c in enumerate(elegidas):
            s = df[c]
            tp = tipo_columna(s)
            with cols[i % 3]:
                with st.container(border=True):
                    st.markdown(f'<span class="icono-col">{iconos[tp]}</span><b>{c}</b> '
                                f'<span class="chip">{idioma.palabra(tp)}</span><span class="chip">{s.nunique():,} únicos</span>'.replace(",", "."),
                                unsafe_allow_html=True)
                    st.plotly_chart(gr.mini_histograma(s, tp), width="stretch", config={"displayModeBar": False},
                                    key=f"mh_{nombre}_{c}")
                    nn = s.dropna()
                    if tp in ("número", "fecha") and len(nn):
                        mn, mx = (nn.min(), nn.max())
                        if tp == "fecha":
                            mn, mx = mn.date(), mx.date()
                        a1, a2 = st.columns(2)
                        a1.caption(f"mín **{an.fmt(mn) if tp == 'número' else mn}**")
                        a2.markdown(f"<div style='text-align:right;font-size:.8rem;color:#6b7280'>máx <b>{an.fmt(mx) if tp == 'número' else mx}</b></div>",
                                    unsafe_allow_html=True)
                    primeros = ", ".join(str(v.date()) if tp == "fecha" else str(v) for v in nn.head(5))
                    st.caption(f"Primeros valores: {primeros}")
    with tab2:
        st.dataframe(an.perfil_columnas(df[elegidas] if elegidas else df), hide_index=True, width="stretch")
        st.markdown("**Primeras 20 filas**")
        st.dataframe(df[elegidas].head(20) if elegidas else df.head(20), width="stretch")
    with tab3:
        c = st.selectbox("Columna", todas, key=f"col_{nombre}")
        s = df[c]
        tp = tipo_columna(s)
        g1, g2 = st.columns([2, 1], gap="large")
        with g1:
            if tp == "número":
                st.plotly_chart(gr.histograma(s, f"Distribución de {c}"), width="stretch")
            else:
                st.plotly_chart(gr.mini_histograma(s, tp, alto=360), width="stretch")
        with g2:
            est = an.estadisticas_columna(s)
            est["Valor"] = est["Valor"].map(lambda v: an.fmt(v) if isinstance(v, (int, float, np.integer, np.floating)) else str(v))
            st.dataframe(est, hide_index=True, width="stretch")

# ═════════════════════════════ PREGUNTAS CLAVE ═════════════════════════════
elif pagina == P_PREGUNTAS:
    encabezado("💡 Preguntas clave de negocio", "Al cargar tus datos, la app propone las preguntas que más valor aportan para "
               "decidir y las responde sola. Elige cuáles van al informe y agrega las tuyas.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    c1, c2 = st.columns([1, 2])
    with c1:
        nombre = selector_tabla("sel_preguntas")
    df = ss.tablas[nombre]["limpia"]
    with st.spinner("Buscando las preguntas que este dataset puede responder…"):
        items = preguntas_de(nombre)
    ok_items = [p for p in items if not p["error"]]
    sel = ss.preguntas_sel.get(nombre)
    sel = set(p["id"] for p in ok_items) if sel is None else set(sel)
    with c2:
        st.markdown(f'<div class="tarjeta" style="border-left:6px solid #0f3d91;padding:10px 16px">'
                    f'<b>🧭 {len(ok_items)} preguntas clave</b> para «{nombre}» · <b>{len(sel & {p["id"] for p in ok_items})}</b> '
                    'marcadas para el informe. Cada respuesta usa solo los datos limpios: dice <i>qué pasó</i>, no <i>por qué</i>. '
                    'La decisión la toma una persona.</div>', unsafe_allow_html=True)
    if not items:
        st.info("No encontramos columnas numéricas ni categorías con las que armar preguntas. Revisa los tipos en «Limpieza».")

    def _mostrar(p, k):
        """Respuesta de una pregunta: frase, gráfico y tabla (o KPIs)."""
        st.markdown(f"💡 **Respuesta:** {p['respuesta']}")
        elegidos = ss.pq_graficos.setdefault(nombre, {})
        fig = None
        if p["grafico_datos"]:
            o1, o2, o3 = st.columns([1.6, 1.4, 2])
            clave_g = f"pq_tipo_{k}"
            if clave_g not in ss:
                ss[clave_g] = elegidos.get(p["id"], "✨ Automático")
            tipo_g = o1.selectbox("Tipo de gráfico", gr.TIPOS_RESPUESTA, key=clave_g,
                                  help="Cambia cómo se ve la respuesta. El informe Word/PDF usa el mismo tipo.")
            elegidos[p["id"]] = tipo_g
            fig = gr.grafico_respuesta(p["grafico_datos"], tipo_g)
            vis = pq.a_visual(p, df, tipo_g)
            if vis:
                ya_vis = any(x.get("titulo") == vis["titulo"] for x in ss.visuales.get(nombre, []))
                o2.write("")
                if o2.button("✔ Ya está en el Dashboard" if ya_vis else "➕ Agregar al Dashboard", key=f"pq_dash_{k}",
                             disabled=ya_vis, width="stretch"):
                    ss.visuales.setdefault(nombre, []).append(visuales.nuevo(**vis))
                    st.toast("Gráfico agregado a tu Dashboard (sección «Mis gráficos»).", icon="📊")
                    st.rerun()
        if fig is not None:
            g1, g2 = st.columns([3, 2])
            g1.plotly_chart(fig, width="stretch", key=f"pq_fig_{k}")
            g2.dataframe(pq.tabla_presentable(p["tabla"]), hide_index=True, width="stretch",
                         height=min(360, 38 + 35 * len(p["tabla"])))
        elif p["grafico"] == "kpi" and len(p["tabla"]) == 1:
            fila_kpis([(an.fmt(int(v)) if isinstance(v, (int, float, np.number)) and float(v).is_integer()
                        else an.fmt(v) if isinstance(v, (int, float, np.number)) else str(v), str(c_).capitalize())
                       for c_, v in p["tabla"].iloc[0].items()])
        else:
            st.dataframe(pq.tabla_presentable(p["tabla"]), hide_index=True, width="stretch")
        if p["sql"]:
            with st.expander("Ver cómo se calculó (SQL)"):
                st.code(p["sql"], language="sql")

    # ── Ventanilla: lista de preguntas + espacio para preguntar ──
    clave_txt = f"pq_txt_{nombre}"

    def _poner(texto):
        ss[clave_txt] = texto

    with st.container(border=True):
        st.markdown("#### 🗒️ Pregúntale a tus datos")
        cfg_pq = nl.leer_config()
        k1, k2 = st.columns([3, 1.4])
        k1.caption("Haz clic en una pregunta de la lista o escribe la tuya en el espacio de abajo: la respuesta aparece aquí "
                   "mismo. Sin IA funciona igual, incluso sin internet (motor de reglas en español).")
        usar_ia_pq = k2.toggle("🤖 Usar IA", value=False, key="pq_usar_ia",
                               help="Apagado: responde solo con reglas, sin internet ni IA. Encendido: usa la IA configurada en "
                                    "«Plantillas y ajustes» para entender preguntas más libres (necesita internet).")
        if usar_ia_pq and not cfg_pq.get("LLM_API_KEY"):
            k2.caption("⚠️ No hay IA configurada: se responde con reglas. Configúrala en «Plantillas y ajustes».")
        elif usar_ia_pq:
            k2.caption(f"Motor: IA ({cfg_pq.get('LLM_MODEL', '')}) + reglas")
        rapidas = [q_ for q_ in pq.lista_rapida(df) if q_ not in {p["pregunta"] for p in items}]
        modo_pq = st.radio("Modo", ["🔹 Una pregunta a la vez", "☑️ Varias preguntas a la vez (para armar el informe)"],
                           horizontal=True, key=f"pq_modo_{nombre}", label_visibility="collapsed")
        if modo_pq.startswith("🔹"):
            l1, l2 = st.columns(2)
            with l1:
                st.markdown("**Preguntas clave de negocio**")
                for i, p in enumerate(ok_items):
                    st.button(f"{i + 1}. {p['pregunta']}", key=f"pq_lista_{nombre}_{p['id']}", type="tertiary",
                              on_click=_poner, args=(p["pregunta"],))
            with l2:
                st.markdown("**Otras preguntas que puedes hacer**")
                for j, q_ in enumerate(rapidas):
                    st.button(f"• {q_}", key=f"pq_rapida_{nombre}_{j}", type="tertiary", on_click=_poner, args=(q_,))
            t1, t2 = st.columns([5, 1])
            texto = t1.text_input("Tu pregunta", key=clave_txt, placeholder="Escribe o pega aquí tu pregunta. Ej.: Total de venta por región",
                                  label_visibility="collapsed")
            t2.button("🔎 Responder", type="primary", width="stretch", key=f"pq_ok_{nombre}")
            texto = (texto or "").strip()
            if texto:
                conocida = next((p for p in ok_items if p["pregunta"].lower() == texto.lower()), None)
                if conocida:
                    st.markdown(f"**{conocida['pregunta']}**  \n<span style='font-size:.85rem;color:#6b7280'>Para qué sirve: "
                                f"{conocida['por_que']}</span>", unsafe_allow_html=True)
                    _mostrar(conocida, f"vent_{nombre}_{conocida['id']}")
                else:
                    with st.spinner("Interpretando…"):
                        r = nl.responder(texto, df, nombre, ss.metricas, usar_ia_pq, ss.diccionario.get(nombre), ss.terminos)
                    if r["bloqueo"] or not r["sql"]:
                        st.warning(r["aviso"] or "No pude entender la pregunta. Prueba nombrando una columna, por ejemplo "
                                   "«Total de venta por región» o elige una de la lista.")
                    else:
                        if r["aviso"]:
                            st.caption("ℹ️ " + r["aviso"])
                        st.caption(f"Respondida con: {'🤖 IA' if r['motor'] == 'IA' else '📏 reglas en español (sin IA)'}")
                        nueva = pq.propia(texto, r["sql"])
                        res = pq.responder(nueva, df, nombre)
                        if res["error"]:
                            st.error(f"No se pudo responder: {res['error']}")
                        else:
                            _mostrar({**nueva, **res, "grafico_datos": pq.datos_grafico(nueva, res["tabla"])}, f"vent_{nombre}_{nueva['id']}")
                            ya = any(x["pregunta"].lower() == texto.lower() for x in ss.preguntas_propias.get(nombre, []))
                            if st.button("✔ Ya está en tu lista y en el informe" if ya else "➕ Agregar a mi lista y al informe",
                                         key=f"pq_add_{nombre}", disabled=ya):
                                ss.preguntas_propias[nombre] = ss.preguntas_propias.get(nombre, []) + [dict(pregunta=texto, sql=r["sql"])]
                                if ss.preguntas_sel.get(nombre) is not None:
                                    ss.preguntas_sel[nombre] = sorted(set(ss.preguntas_sel[nombre]) | {nueva["id"]})
                                gobierno.registrar(ss.auditoria, gobierno.entrada("Preguntas clave", nombre, texto, r["motor"], r["sql"]))
                                st.rerun()
        else:
            st.caption("Marca todas las preguntas que quieras: sus respuestas aparecen abajo, una tras otra, y con un clic "
                       "armas el informe solo con ellas. La lista se arma sola según el dataset cargado.")
            claves_m = [(f"pq_multi_{nombre}_{p['id']}", p) for p in ok_items]
            claves_r = [(f"pq_multi_r_{nombre}_{j}", q_) for j, q_ in enumerate(rapidas)]

            def _todas(valor):
                for k_, _ in claves_m + claves_r:
                    ss[k_] = valor

            a1, a2, _ = st.columns([1, 1, 3])
            a1.button("☑ Marcar todas", key=f"pq_multi_all_{nombre}", width="stretch", on_click=_todas, args=(True,))
            a2.button("☐ Desmarcar todas", key=f"pq_multi_none_{nombre}", width="stretch", on_click=_todas, args=(False,))
            m1, m2 = st.columns(2)
            with m1:
                st.markdown("**Preguntas clave de negocio**")
                for i, (k_, p) in enumerate(claves_m):
                    st.checkbox(f"{i + 1}. {p['pregunta']}", key=k_)
            with m2:
                st.markdown("**Otras preguntas que puedes hacer**")
                for k_, q_ in claves_r:
                    st.checkbox(q_, key=k_)
            elegidas_m = [p for k_, p in claves_m if ss.get(k_)]
            textos_r = [q_ for k_, q_ in claves_r if ss.get(k_)]
            respuestas_r = []
            for q_ in textos_r:
                r = nl.responder(q_, df, nombre, ss.metricas, usar_ia_pq, ss.diccionario.get(nombre), ss.terminos)
                if r["sql"] and not r["bloqueo"]:
                    nueva = pq.propia(q_, r["sql"])
                    res = pq.responder(nueva, df, nombre)
                    if not res["error"]:
                        respuestas_r.append(({**nueva, **res, "grafico_datos": pq.datos_grafico(nueva, res["tabla"])}, r))
            total_m = len(elegidas_m) + len(respuestas_r)
            if not total_m:
                st.info("Marca una o más preguntas para ver sus respuestas aquí.")
            else:
                def _armar(n, ids, nuevas):
                    propias_ = ss.preguntas_propias.get(n, [])
                    conocidas_ = {x["pregunta"].lower() for x in propias_}
                    ss.preguntas_propias[n] = propias_ + [x for x in nuevas if x["pregunta"].lower() not in conocidas_]
                    ss.preguntas_sel[n] = sorted(set(ids))
                    ss.pagina = P_INFORME

                ids_inf = [p["id"] for p in elegidas_m] + [p["id"] for p, _ in respuestas_r]
                nuevas_inf = [dict(pregunta=p["pregunta"], sql=p["sql"]) for p, _ in respuestas_r]
                st.button(f"📄 Armar el informe con estas {total_m} preguntas", type="primary", key=f"pq_multi_inf_{nombre}",
                          on_click=_armar, args=(nombre, ids_inf, nuevas_inf))
                st.markdown(f"##### Respuestas ({total_m})")
                for i, p in enumerate(elegidas_m + [p for p, _ in respuestas_r], 1):
                    with st.container(border=True):
                        st.markdown(f"**{i}. {p['pregunta']}**  \n<span style='font-size:.85rem;color:#6b7280'>"
                                    f"Para qué sirve: {p['por_que']}</span>", unsafe_allow_html=True)
                        _mostrar(p, f"multi_{nombre}_{p['id']}")

    st.markdown("#### 📋 Todas las respuestas")

    def _marcar(n, pid, clave):
        previo = ss.preguntas_sel.get(n)
        actual = set([p["id"] for p in preguntas_de(n) if not p["error"]] if previo is None else previo)
        (actual.add if ss[clave] else actual.discard)(pid)
        ss.preguntas_sel[n] = sorted(actual)

    filtro = st.pills("Ver", ["Todas"] + [c for c in pq.CATEGORIAS + ["Mis preguntas"] if any(p["categoria"] == c for p in items)],
                      default="Todas", key=f"pq_filtro_{nombre}") or "Todas"
    iconos = {"Panorama": "🧭", "Dónde está el valor": "💰", "Concentración y riesgo": "⚠️", "Tendencia": "📈",
              "Relaciones": "🔗", "Alertas": "🚨", "Mis preguntas": "✍️"}
    for i, p in enumerate(items, 1):
        if filtro != "Todas" and p["categoria"] != filtro:
            continue
        with st.container(border=True):
            h1, h2 = st.columns([5, 1.3])
            h1.markdown(f"**{i}. {p['pregunta']}**  \n<span class='chip'>{iconos.get(p['categoria'], '❓')} {p['categoria']}</span>"
                        f"<span style='font-size:.85rem;color:#6b7280'> Para qué sirve: {p['por_que']}</span>",
                        unsafe_allow_html=True)
            clave = f"pq_inc_{nombre}_{p['id']}"
            ss[clave] = p["id"] in sel
            h2.checkbox("Incluir en el informe", key=clave, disabled=bool(p["error"]),
                        on_change=_marcar, args=(nombre, p["id"], clave))
            if p.get("propia"):
                if h2.button("Quitar", key=f"pq_rm_{nombre}_{p['id']}"):
                    ss.preguntas_propias[nombre] = [x for x in ss.preguntas_propias.get(nombre, [])
                                                    if pq.propia(x["pregunta"], x["sql"])["id"] != p["id"]]
                    st.rerun()
            if p["error"]:
                st.warning(f"No se pudo responder: {p['error']}")
                continue
            _mostrar(p, f"{nombre}_{p['id']}")

    st.markdown("#### 📄 Llevar las respuestas al informe")
    b1, b2, b3 = st.columns([1.3, 1, 1])
    b1.button("📄 Armar el informe con estas preguntas", type="primary", width="stretch", on_click=ir_a, args=(P_INFORME,))
    elegidas = preguntas_elegidas(nombre)
    b2.download_button("⬇️ Preguntas y respuestas (.md)", pq.a_markdown(elegidas).encode("utf-8"), f"preguntas_clave_{nombre}.md",
                       "text/markdown", width="stretch", disabled=not elegidas)
    b3.download_button("⬇️ Respuestas en Excel", excel_bytes({f"{i}. {p['categoria']}"[:31]: p["tabla"] for i, p in enumerate(elegidas, 1)})
                       if elegidas else b"", f"preguntas_clave_{nombre}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch", disabled=not elegidas)
    st.caption("El informe ejecutivo (Word y PDF) incluye un capítulo «Preguntas clave de negocio» con cada pregunta marcada, "
               "para qué sirve, su respuesta y su gráfico.")

# ═════════════════════════════ CONSULTAS ═════════════════════════════
elif pagina == P_CONSULTAS:
    encabezado("💬 Pregúntale a tus datos", "Pregunta a tus datos sin código, con SQL, o con métricas oficiales del modelo semántico.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    tabs = st.tabs(["🗣️ Preguntar en español", "🧩 Sin código", "⌨️ SQL", "📘 Modelo semántico (métricas oficiales)"])
    # ── Preguntar en español ──
    with tabs[0]:
        cfg = nl.leer_config()
        nombre = selector_tabla("sel_preguntar")
        df = ss.tablas[nombre]["limpia"]
        motor = "🤖 IA + reglas" if cfg.get("LLM_API_KEY") else "📏 Reglas en español (sin IA)"
        st.caption(f"Motor: {motor}. Escribe tu pregunta como se la harías a un analista. La app la convierte en SQL "
                   "y te muestra cómo la entendió. Configura la IA en «Plantillas y ajustes».")
        ejemplos = []
        ms_ej = an.metricas(df)
        seg_ej = ss.segmento_pref.get(nombre) or an.mejor_segmento(df)
        oficiales_ej = [m for m in ss.metricas if m["tabla"] == nombre]
        if oficiales_ej:
            ejemplos.append(f"{oficiales_ej[0]['nombre']} por {seg_ej}" if seg_ej else f"Total de {oficiales_ej[0]['nombre']}")
            if an.columnas_fecha(df):
                ejemplos.append(f"{oficiales_ej[0]['nombre']} por mes")
            if len(oficiales_ej) > 1:
                ejemplos.append(oficiales_ej[-1]['nombre'].replace('_', ' ').capitalize())
        elif ms_ej:
            ejemplos.append(f"Total de {ms_ej[0]}" + (f" por {seg_ej}" if seg_ej else ""))
            ejemplos.append(f"Promedio de {ms_ej[-1]}" + (f" por {seg_ej}" if seg_ej else ""))
        if an.columnas_fecha(df) and ms_ej and not oficiales_ej:
            ejemplos.append(f"{ms_ej[0]} por mes")
        ejemplos.append("¿Cuántos registros hay?")
        cols_ej = st.columns(len(ejemplos))
        for i, ej in enumerate(ejemplos):
            if cols_ej[i].button(ej, key=f"ej_preg_{nombre}_{i}", width="stretch"):
                ss[f"preg_{nombre}"] = idioma.t(ej)
        pregunta = st.text_input("Tu pregunta", key=f"preg_{nombre}", placeholder="Ej.: ¿Cuánto vendimos por categoría en 2025?")
        usar_ia = st.toggle("Usar IA si está configurada", value=True, key="usar_ia")
        if pregunta.strip():
            with st.spinner("Interpretando…"):
                clave_acl = (nombre, pregunta.strip())
                r = nl.responder(pregunta, df, nombre, ss.metricas, usar_ia, ss.diccionario.get(nombre), ss.terminos,
                                 ss.aclaraciones.get(clave_acl))
            modelo_ia = cfg.get("LLM_MODEL", "") if r["motor"] == "IA" else ""
            if r["bloqueo"] == "escritura":
                st.error(r["aviso"])
                n_af = None
                try:
                    n_af = int(consultas.ejecutar(r["sql_conteo"], tablas_limpias()).iloc[0, 0])
                    st.markdown(kpi(an.fmt(n_af), "registros que afectaría (no se tocó ninguno)"), unsafe_allow_html=True)
                except Exception as e:  # noqa: BLE001
                    st.caption(f"No se pudo contar los registros afectados: {e}")
                gobierno.registrar(ss.auditoria, gobierno.entrada("Preguntar", nombre, pregunta, r["motor"], r["sql_conteo"], n_af,
                                                                  f"cancelada · afectaría {n_af} registros", "escritura"))
                with st.expander("Ver la consulta de conteo (solo lectura)"):
                    st.code(r["sql_conteo"], language="sql")
            elif r["bloqueo"]:
                st.warning("🚫 " + r["aviso"])
                gobierno.registrar(ss.auditoria, gobierno.entrada("Preguntar", nombre, pregunta, r["motor"], "", None, r["aviso"],
                                                                  r["bloqueo"], r["motor"] == "IA", modelo_ia))
            elif r["aviso"]:
                st.warning(r["aviso"])
            if r["sql"]:
                pet = r["peticion"]
                partes = [f"**{'listé' if pet.get('listar') else 'calculé'}** {r['descripcion']}"]
                if pet["dimensiones"]:
                    partes.append("**agrupado por** " + ", ".join(pet["dimensiones"]))
                if pet["por_tiempo"]:
                    partes.append(f"**por {pet['por_tiempo']['nivel']}**")
                for c_, v_ in pet["filtros"].items():
                    partes.append(f"**solo** {c_} = {', '.join(v_)}")
                for c_, v_ in pet["anio"].items():
                    partes.append(f"**año** {v_}")
                for tn_ in pet.get("terminos") or []:
                    partes.append(f"**término** «{tn_}»")
                for u_ in pet.get("umbrales") or []:
                    partes.append(f"**solo** {u_['columna']} {u_['op']} {an.fmt(u_['valor'])}")
                if pet["limite"]:
                    partes.append(f"**{'mayores' if pet['orden_desc'] else 'menores'} {pet['limite']}**")
                st.markdown(f"🧠 Entendí ({'IA' if r['motor'] == 'IA' else 'reglas'}): " + " · ".join(partes))
                dic_n = ss.diccionario.get(nombre)
                for amb in r.get("ambiguedades") or []:
                    usada_n = nl.nombre_columna(amb["usada"], dic_n)
                    with st.container(border=True):
                        st.markdown(f"❓ **«{amb['valor']}» puede ser dos cosas.** Usé **{usada_n}** ({amb['usada']}), pero también "
                                    f"existe como " + ", ".join(f"**{nl.nombre_columna(o, dic_n)}** ({o})" for o in amb["alternativas"])
                                    + ". ¿Cuál querías decir?")
                        cols_amb = st.columns(len(amb["alternativas"]) + 1)
                        cols_amb[0].button(f"✔ {usada_n} (como respondí)", key=f"amb_ok_{nombre}_{amb['valor']}", width="stretch",
                                           on_click=lambda k=clave_acl, v=amb["valor"], c=amb["usada"]:
                                           ss.aclaraciones.__setitem__(k, {**ss.aclaraciones.get(k, {}), v: c}))
                        for j, o in enumerate(amb["alternativas"], 1):
                            cols_amb[j].button(f"Cambiar a {nl.nombre_columna(o, dic_n)}", key=f"amb_{nombre}_{amb['valor']}_{o}",
                                               width="stretch",
                                               on_click=lambda k=clave_acl, v=amb["valor"], c=o:
                                               ss.aclaraciones.__setitem__(k, {**ss.aclaraciones.get(k, {}), v: c}))
                if ss.aclaraciones.get(clave_acl):
                    st.caption("Aclaración aplicada: " + ", ".join(f"«{v}» = {nl.nombre_columna(c, dic_n)} ({c})"
                                                                   for v, c in ss.aclaraciones[clave_acl].items()))
                    st.button("↺ Volver a preguntar desde cero", key=f"amb_reset_{nombre}",
                              on_click=lambda k=clave_acl: ss.aclaraciones.pop(k, None))
                try:
                    res_q = consultas.ejecutar(r["sql"], tablas_limpias())
                    alias = res_q.columns[-1]
                    if len(res_q) == 1 and res_q.shape[1] == 1:
                        v = res_q.iloc[0, 0]
                        st.markdown(kpi(an.fmt(v) if isinstance(v, (int, float, np.number)) else v, alias), unsafe_allow_html=True)
                    else:
                        if "periodo" in res_q.columns and res_q.shape[1] == 2:
                            st.plotly_chart(gr.linea_tiempo(res_q, "periodo", alias, alias), width="stretch")
                        elif res_q.shape[1] == 2 and len(res_q) <= 40:
                            st.plotly_chart(gr.barras_h(res_q.iloc[:, 0].astype(str).tolist(), res_q[alias].tolist(), alias,
                                                        formato="%{x:,.2f}"), width="stretch")
                        st.dataframe(res_q, hide_index=True, width="stretch")
                    met = r["metrica"]
                    usados_ = [x for x in ss.terminos if x["tabla"] == nombre and x["nombre"] in (pet.get("terminos") or [])]
                    st.markdown('<div class="sello">🔖 ' + consultas.sello(ss.tablas[nombre]["fuente"], nombre, r["descripcion"],
                                pet["filtros"], met["dueno"] if met else None, met["version"] if met else None, len(df))
                                + "".join(f" · término «{x['nombre']}» v{x['version']} ({x['dueno']})" for x in usados_)
                                + "</div>", unsafe_allow_html=True)
                    # Lectura accionable: comparación con el año anterior y el grupo que más cambia
                    anterior = None
                    p_ant = lectura.peticion_anterior(pet)
                    if p_ant:
                        try:
                            anterior = consultas.ejecutar(nl.a_sql(p_ant, nombre, ss.metricas, ss.terminos)[0], tablas_limpias())
                        except Exception:  # noqa: BLE001
                            anterior = None
                    lec = lectura.leer(res_q, pet, anterior, met["nombre"].replace("_", " ") if met else alias)
                    if lec["frases"] or lec["accion"]:
                        html_l = "".join(f"<li>{lectura_md(x)}</li>" for x in lec["frases"])
                        st.markdown(f'<div class="tarjeta" style="border-left:6px solid #0f3d91;padding:10px 16px">'
                                    f'<b>💡 Lectura</b><ul style="margin:6px 0 4px 0">{html_l}</ul>'
                                    + (f'<b>👉 Acción sugerida:</b> {lectura_md(lec["accion"])}' if lec["accion"] else "")
                                    + '<div style="font-size:.78rem;color:#6b7280;margin-top:6px">Calculada solo con los datos; '
                                      'no explica causas. La decisión la toma una persona.</div></div>', unsafe_allow_html=True)
                    gobierno.registrar(ss.auditoria, gobierno.entrada(
                        "Preguntar", nombre, pregunta, r["motor"], r["sql"], len(res_q),
                        verificacion.resumen_valor(res_q), None, r["motor"] == "IA", modelo_ia))
                except Exception as e:  # noqa: BLE001
                    st.error(f"No se pudo ejecutar: {e}")
                with st.expander("Ver el SQL (puedes copiarlo a la pestaña SQL y ajustarlo)"):
                    st.code(r["sql"], language="sql")
            with st.expander("🔍 Contexto entregado a la IA (exactamente lo que se envía; nunca filas de datos)"):
                cat_ = nl.catalogo(df, nombre, ss.metricas, ss.diccionario.get(nombre), ss.terminos)
                excl = privacidad.detectar(df)
                if excl:
                    st.caption("🔒 Excluidas por contener datos personales: " + ", ".join(excl))
                for m_ in nl.mensajes_llm(pregunta, cat_):
                    st.markdown(f"**{'Instrucciones (system)' if m_['role'] == 'system' else 'Mensaje (user)'}**")
                    st.code(m_["content"], language="text")
                st.caption(f"Tamaño: {sum(len(m_['content']) for m_ in nl.mensajes_llm(pregunta, cat_)):,} caracteres. ".replace(",", ".")
                           + ("Se envía a: " + cfg["LLM_BASE_URL"] if cfg.get("LLM_API_KEY") and usar_ia else
                              "Ahora no se envía a ningún lado: la pregunta se resolvió con reglas locales."))
            st.caption("Revisa siempre cómo entendió la pregunta antes de usar la cifra. Para que «venta» signifique siempre lo "
                       "mismo, defínela en «Modelo semántico» con sus sinónimos.")


    # ── Constructor sin código ──
    with tabs[1]:
        c1, c2 = st.columns([1, 2])
        with c1:
            nombre = selector_tabla("sel_consulta")
            df = ss.tablas[nombre]["limpia"]
            oficiales = [m for m in ss.metricas if m["tabla"] == nombre]
            modo = st.radio("¿Qué quieres calcular?", ["Cálculo rápido", "Métrica oficial"] if oficiales else ["Cálculo rápido"],
                            horizontal=True)
            if modo == "Métrica oficial":
                met = st.selectbox("Métrica", oficiales, format_func=lambda m: f"{m['nombre']} — {m['descripcion']}")
                expr, filtro_m, desc = met["sql"], met["filtro"], f"{met['nombre']} = {met['sql']}" + (f" donde {met['filtro']}" if met["filtro"] else "")
                dueno, version, alias = met["dueno"], met["version"], met["nombre"]
            else:
                nums = an.columnas_numericas(df)
                agg = st.selectbox("Cálculo", list(consultas.AGREGACIONES), index=1 if nums else 0)
                col = None
                if agg != "Conteo de filas":
                    opciones = nums if agg not in ("Conteo de distintos",) else list(df.columns)
                    preferidas = an.metricas(df)
                    opciones = [c for c in opciones if c in preferidas] + [c for c in opciones if c not in preferidas]
                    col = st.selectbox("Columna", opciones) if opciones else None
                if col is None:
                    agg = "Conteo de filas"
                expr = consultas.AGREGACIONES[agg].format(c=consultas.q(col) if col else "")
                filtro_m, dueno, version = "", None, None
                alias = agg.lower() + (f" de {col}" if col else "")
                desc = f"{agg} de {col}" if col else agg
            no_num = [c for c in df.columns if tipo_columna(df[c]) != "número" or df[c].nunique() <= 20]
            dims = st.multiselect("Agrupar por", [c for c in no_num if tipo_columna(df[c]) != "fecha"])
            fechas = an.columnas_fecha(df)
            agrup_f = None
            if fechas:
                fc = st.selectbox("Evolución en el tiempo", ["No"] + fechas)
                if fc != "No":
                    agrup_f = (fc, st.radio("Nivel", ["mes", "trimestre", "año"], horizontal=True))
            filtros = {}
            for fcol in st.multiselect("Filtrar por", no_num):
                valores = sorted(df[fcol].dropna().astype(str).unique().tolist())[:300]
                filtros[fcol] = st.multiselect(f"Valores de {fcol}", valores, key=f"f_{nombre}_{fcol}")
            limite = st.number_input("Máximo de filas (0 = todas)", 0, 100000, 0, step=10)
        with c2:
            sql = consultas.compilar(nombre, expr, filtro_m, dims, filtros, True, limite or None, alias, agrup_f)
            try:
                res = consultas.ejecutar(sql, tablas_limpias())
                if len(res) == 1 and res.shape[1] == 1:
                    v = res.iloc[0, 0]
                    st.markdown(kpi(an.fmt(v) if isinstance(v, (int, float, np.number)) else v, alias), unsafe_allow_html=True)
                else:
                    if agrup_f and not dims:
                        st.plotly_chart(gr.linea_tiempo(res, "periodo", alias, alias), width="stretch")
                    elif len(dims) == 1 and not agrup_f and len(res) <= 40:
                        st.plotly_chart(gr.barras_h(res[dims[0]].astype(str).tolist(), res[alias].tolist(), alias,
                                                    formato="%{x:,.2f}"), width="stretch")
                    st.dataframe(res, hide_index=True, width="stretch")
                    st.download_button("⬇️ Resultado (.csv)", csv_bytes(res), "resultado.csv", "text/csv")
                st.markdown('<div class="sello">🔖 ' + consultas.sello(ss.tablas[nombre]["fuente"], nombre, desc, filtros,
                                                                     dueno, version, len(df)) + "</div>", unsafe_allow_html=True)
            except Exception as e:  # noqa: BLE001
                st.error(f"No se pudo calcular: {e}")
            with st.expander("Ver el SQL que generó la app"):
                st.code(sql, language="sql")

    # ── SQL ──
    with tabs[2]:
        st.caption("Escribe una consulta SELECT sobre cualquiera de tus tablas (datos limpios). La app es de solo lectura: "
                   "rechaza INSERT, UPDATE, DELETE o DROP. Pon los nombres con espacios entre comillas dobles: \"Precio unitario\".")
        with st.expander("📑 Tablas y columnas disponibles"):
            for n, t in ss.tablas.items():
                st.markdown(f"**{n}** ({len(t['limpia']):,} filas): ".replace(",", ".") +
                            ", ".join(f"`{c}` ({tipo_columna(t['limpia'][c])})" for c in t["limpia"].columns))
        primera = ss.activa or next(iter(ss.tablas))
        sql = st.text_area("Consulta SQL", value=f'SELECT *\nFROM "{primera}"\nLIMIT 100', height=170, key="sql_libre")
        if st.button("▶ Ejecutar", type="primary"):
            ok, msg = consultas.validar_sql(sql)
            if not ok:
                st.error("⛔ " + msg)
                gobierno.registrar(ss.auditoria, gobierno.entrada("SQL manual", "", "", "persona", sql, None, msg, "validador"))
            else:
                try:
                    res = consultas.ejecutar(sql, tablas_limpias())
                    gobierno.registrar(ss.auditoria, gobierno.entrada("SQL manual", "", "", "persona", sql, len(res),
                                                                      verificacion.resumen_valor(res)))
                    st.success(f"Consulta ejecutada correctamente: {len(res):,} filas.".replace(",", "."))
                    st.dataframe(res, hide_index=True, width="stretch")
                    st.download_button("⬇️ Resultado (.csv)", csv_bytes(res), "resultado_sql.csv", "text/csv")
                except Exception as e:  # noqa: BLE001
                    st.error(f"Error en la consulta: {e}")

    # ── Modelo semántico ──
    with tabs[3]:
        st.caption("Define cada métrica UNA vez, con su fórmula, su regla, su dueño y su versión. Así todos calculan igual "
                   "(por ejemplo, «venta = suma de ventas sin pedidos cancelados»).")
        if ss.metricas:
            vista = pd.DataFrame(ss.metricas)[["nombre", "tabla", "sql", "filtro", "descripcion", "dueno", "version", "fecha", "sinonimos"]]
            vista.columns = ["Métrica", "Tabla", "Fórmula", "Regla (filtro)", "Descripción", "Dueño", "Versión", "Fecha", "Sinónimos"]
            st.dataframe(vista, hide_index=True, width="stretch")
        else:
            st.info("Aún no hay métricas oficiales. Crea una abajo o pide sugerencias para una tabla.")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.markdown("**➕ Nueva métrica / editar**")
            existentes = ["(nueva)"] + [m["nombre"] for m in ss.metricas]
            sel = st.selectbox("Métrica", existentes)
            base = next((m for m in ss.metricas if m["nombre"] == sel), None)
            with st.form("form_metrica", clear_on_submit=False):
                mn = st.text_input("Nombre (sin espacios)", value=idioma.t(base["nombre"]) if base else "", disabled=base is not None)
                tabla_opts = list(ss.tablas)
                mt = st.selectbox("Tabla", tabla_opts, index=tabla_opts.index(base["tabla"]) if base and base["tabla"] in tabla_opts else 0)
                cols_t = ", ".join(f'"{c}"' for c in ss.tablas[mt]["limpia"].columns)
                ms = st.text_input("Fórmula SQL (agregada)", value=base["sql"] if base else "",
                                   placeholder='SUM("Venta")', help=f"Columnas de la tabla: {cols_t}")
                mf = st.text_input("Regla / filtro (opcional)", value=base["filtro"] if base else "",
                                   placeholder="\"estado\" <> 'Cancelado'")
                md = st.text_input("Descripción", value=en_cuadro(base["descripcion"]) if base else "")
                mdu = st.text_input("Dueño (quién aprueba cambios)", value=en_cuadro(base["dueno"]) if base else "")
                msi = st.text_input("Sinónimos", value=en_cuadro(base["sinonimos"]) if base else "", placeholder="ventas, facturación, ingresos")
                if st.form_submit_button("Guardar métrica", type="primary"):
                    nombre_m = base["nombre"] if base else mn.strip().replace(" ", "_")
                    if base:
                        md, mdu, msi = (del_cuadro(x, base[k]) for x, k in ((md, "descripcion"), (mdu, "dueno"), (msi, "sinonimos")))
                    if not nombre_m or not ms.strip() or not mdu.strip():
                        st.error("La métrica necesita nombre, fórmula y dueño.")
                    else:
                        prueba = consultas.compilar(mt, ms, mf)
                        try:
                            consultas.ejecutar(prueba, tablas_limpias())
                            nueva = consultas.nueva_metrica(nombre_m, mt, ms.strip(), mf.strip(), md.strip(), mdu.strip(), msi.strip())
                            if base:
                                cambio = (base["sql"], base["filtro"]) != (nueva["sql"], nueva["filtro"])
                                nueva["version"] = base["version"] + (1 if cambio else 0)
                                ss.metricas = [nueva if m["nombre"] == nombre_m else m for m in ss.metricas]
                                if cambio:
                                    st.warning(f"La definición cambió: «{nombre_m}» pasa a la versión {nueva['version']}. "
                                               "En una empresa, este cambio lo aprueba el dueño de la métrica.")
                            else:
                                ss.metricas.append(nueva)
                            st.success(f"Métrica «{nombre_m}» guardada.")
                            st.rerun()
                        except Exception as e:  # noqa: BLE001
                            st.error(f"La fórmula no funciona en esa tabla: {e}")
            if base and st.button("🗑️ Eliminar esta métrica"):
                ss.metricas = [m for m in ss.metricas if m["nombre"] != base["nombre"]]
                st.rerun()
        with c2:
            st.markdown("**✨ Sugerir métricas para una tabla**")
            ts = st.selectbox("Tabla", list(ss.tablas), key="sug_tabla")
            if st.button("Sugerir"):
                d = ss.tablas[ts]["limpia"]
                nuevas = [consultas.nueva_metrica(f"filas_{ts}", ts, "COUNT(*)", "", "Número de registros", "Por definir")]
                for c in an.metricas(d):
                    nm = carga.nombre_tabla(c)
                    nuevas.append(consultas.nueva_metrica(f"total_{nm}", ts, f"SUM({consultas.q(c)})", "", f"Suma de {c}", "Por definir"))
                    nuevas.append(consultas.nueva_metrica(f"promedio_{nm}", ts, f"AVG({consultas.q(c)})", "", f"Promedio de {c}", "Por definir"))
                actuales = {m["nombre"] for m in ss.metricas}
                ss.metricas += [m for m in nuevas if m["nombre"] not in actuales]
                st.rerun()
            st.markdown("**💾 Guardar o abrir el modelo**")
            st.download_button("⬇️ Descargar modelo (.json)", json.dumps(ss.metricas, ensure_ascii=False, indent=2).encode("utf-8"),
                               "modelo_semantico.json", "application/json", disabled=not ss.metricas)
            sub = st.file_uploader("Abrir modelo (.json)", type=["json"], key="up_modelo")
            if sub is not None and st.button("Cargar modelo"):
                ss.metricas = json.loads(sub.getvalue().decode("utf-8"))
                st.rerun()

        st.divider()
        st.markdown("#### 📖 Diccionario de valores")
        st.caption("Traduce cómo habla la gente a los valores reales de los datos: «motos» → Motorcycles, «Japón» → Japan, "
                   "«Norteamérica» → NA. Lo usan las preguntas en español (con o sin IA). Así una pregunta en español filtra bien "
                   "aunque los datos estén en inglés.")
        td = st.selectbox("Tabla", list(ss.tablas), key="dic_tabla",
                          index=list(ss.tablas).index(ss.activa) if ss.activa in ss.tablas else 0)
        dic_t = ss.diccionario.get(td, {})
        filas_d = [{"Columna": c, "Cómo lo dice la gente": k, "Valor real en los datos": v}
                   for c, m in dic_t.items() if c != nl.COLUMNAS for k, v in m.items()]
        cols_txt = [c for c in ss.tablas[td]["limpia"].columns if tipo_columna(ss.tablas[td]["limpia"][c]) == "texto"]
        ed_d = st.data_editor(pd.DataFrame(filas_d or [{"Columna": None, "Cómo lo dice la gente": "", "Valor real en los datos": ""}]),
                              num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_dic_{td}",
                              column_config={"Columna": st.column_config.SelectboxColumn(options=cols_txt, required=False)})
        if st.button("💾 Guardar diccionario", key="btn_dic"):
            nuevo, malos = {}, []
            d_ = ss.tablas[td]["limpia"]
            for _, f in ed_d.iterrows():
                c, k, v = f["Columna"], str(f["Cómo lo dice la gente"] or "").strip(), str(f["Valor real en los datos"] or "").strip()
                if not c or not k or not v:
                    continue
                if v not in set(d_[c].dropna().astype(str)):
                    malos.append(f"{v} (no existe en {c})")
                    continue
                nuevo.setdefault(c, {})[k] = v
            if dic_t.get(nl.COLUMNAS):
                nuevo[nl.COLUMNAS] = dic_t[nl.COLUMNAS]
            ss.diccionario[td] = nuevo
            st.success(f"Diccionario guardado: {sum(len(m) for c, m in nuevo.items() if c != nl.COLUMNAS)} equivalencias.")
            if malos:
                st.warning("Se omitieron valores que no están en los datos: " + ", ".join(malos))
        st.markdown("**Nombres de columnas en español** (ej.: «línea» → PRODUCTLINE, «país» → COUNTRY)")
        alias_t = ss.diccionario.get(td, {}).get(nl.COLUMNAS, {})
        ed_a = st.data_editor(pd.DataFrame([{"Cómo lo dice la gente": a, "Columna": c} for a, c in alias_t.items()]
                                           or [{"Cómo lo dice la gente": "", "Columna": None}]),
                              num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_alias_{td}",
                              column_config={"Columna": st.column_config.SelectboxColumn(options=list(ss.tablas[td]["limpia"].columns))})
        if st.button("💾 Guardar nombres de columnas", key="btn_alias"):
            nuevos = {str(f["Cómo lo dice la gente"]).strip(): f["Columna"] for _, f in ed_a.iterrows()
                      if str(f["Cómo lo dice la gente"] or "").strip() and f["Columna"]}
            ss.diccionario.setdefault(td, {})[nl.COLUMNAS] = nuevos
            st.success(f"{len(nuevos)} nombres guardados.")

        st.divider()
        st.markdown("#### 🏷️ Términos de negocio")
        st.caption("Palabras de la empresa que significan un filtro: «pedidos grandes» = tamaño Large, «temporada alta» = "
                   "octubre a diciembre. Cada término tiene dueño y versión, igual que las métricas: si cambia la condición, "
                   "sube la versión y lo debe aprobar su dueño.")
        ter_t = [x for x in ss.terminos if x["tabla"] == td]
        if ter_t:
            vt = pd.DataFrame(ter_t)[["nombre", "condicion", "descripcion", "dueno", "version", "fecha", "sinonimos"]]
            vt.columns = ["Término", "Condición (SQL)", "Descripción", "Dueño", "Versión", "Fecha", "Sinónimos"]
            st.dataframe(vt, hide_index=True, width="stretch")
        else:
            st.info("Esta tabla aún no tiene términos de negocio.")
        sel_t = st.selectbox("Término", ["(nuevo)"] + [x["nombre"] for x in ter_t], key=f"sel_term_{td}")
        bt = next((x for x in ter_t if x["nombre"] == sel_t), None)
        with st.form(f"form_termino_{td}"):
            tn = st.text_input("Nombre del término", value=idioma.t(bt["nombre"]) if bt else "", disabled=bt is not None,
                               placeholder=idioma.palabra("pedidos grandes"))
            tc = st.text_input("Condición (SQL)", value=bt["condicion"] if bt else "", placeholder="\"DEALSIZE\" = 'Large'",
                               help="Columnas: " + ", ".join(f'"{c}"' for c in ss.tablas[td]["limpia"].columns))
            tdsc = st.text_input("Descripción", value=en_cuadro(bt["descripcion"]) if bt else "")
            tdu = st.text_input("Dueño (quién aprueba cambios)", value=en_cuadro(bt["dueno"]) if bt else "")
            tsi = st.text_input("Sinónimos", value=en_cuadro(bt.get("sinonimos")) if bt else "", placeholder="negocios grandes")
            if st.form_submit_button("Guardar término", type="primary"):
                nombre_t = bt["nombre"] if bt else tn.strip().lower()
                if bt:
                    tdsc, tdu, tsi = (del_cuadro(x, bt.get(k)) for x, k in ((tdsc, "descripcion"), (tdu, "dueno"), (tsi, "sinonimos")))
                if not nombre_t or not tc.strip() or not tdu.strip():
                    st.error("El término necesita nombre, condición y dueño.")
                else:
                    try:
                        consultas.ejecutar(consultas.compilar(td, "COUNT(*)", "", condiciones=[tc.strip()]), tablas_limpias())
                        nuevo_t = consultas.nuevo_termino(nombre_t, td, tc.strip(), tdsc.strip(), tdu.strip(), tsi.strip())
                        if bt:
                            cambio_t = bt["condicion"] != nuevo_t["condicion"]
                            nuevo_t["version"] = bt["version"] + (1 if cambio_t else 0)
                            if not cambio_t:
                                nuevo_t["fecha"] = bt.get("fecha", nuevo_t["fecha"])
                            ss.terminos = [nuevo_t if (x["tabla"], x["nombre"]) == (td, nombre_t) else x for x in ss.terminos]
                            if cambio_t:
                                ss[f"aviso_term_{td}"] = (f"La condición de «{nombre_t}» cambió: pasa a la versión {nuevo_t['version']}. "
                                                          f"Este cambio lo debe aprobar su dueño ({nuevo_t['dueno']}). Las respuestas "
                                                          "que lo usen mostrarán la nueva versión en su sello.")
                        else:
                            ss.terminos.append(nuevo_t)
                        st.rerun()
                    except Exception as e:  # noqa: BLE001
                        st.error(f"La condición no funciona en esa tabla: {e}")
        if ss.get(f"aviso_term_{td}"):
            st.warning(ss.pop(f"aviso_term_{td}"))
        if bt and st.button("🗑️ Eliminar este término", key=f"del_term_{td}"):
            ss.terminos = [x for x in ss.terminos if (x["tabla"], x["nombre"]) != (td, bt["nombre"])]
            st.rerun()

# ═════════════════════════════ COMPARAR PERIODOS ═════════════════════════════
elif pagina == P_PERIODOS:
    encabezado("📈 Comparar periodos", "Este mes contra el anterior (o trimestre, año, mismo periodo del año pasado), con la variación explicada.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_periodos")
    df = ss.tablas[nombre]["limpia"]
    fechas = an.columnas_fecha(df)
    if not fechas:
        st.info("Esta tabla no tiene una columna de fecha. Si la fecha viene como texto con otro formato, revisa «Fechas en "
                "formato día/mes/año» en Limpieza.")
        st.stop()
    ms = an.metricas(df)
    ms = [m for m in ms if validaciones._TOTAL.search(m)] + [m for m in ms if not validaciones._TOTAL.search(m)]
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        fc = c1.selectbox("Columna de fecha", fechas, key=f"pf_{nombre}")
        agg = c2.selectbox("Cálculo", periodos.AGREGACIONES if ms else ["Conteo de filas"], key=f"pa_{nombre}")
        met = c3.selectbox("Métrica", ms, key=f"pm_{nombre}") if ms and agg != "Conteo de filas" else None
        nivel = c4.selectbox("Nivel", periodos.NIVELES, key=f"pn_{nombre}")
        ps = periodos.periodos_disponibles(df, fc, nivel)
        if len(ps) < 2:
            st.warning("Se necesitan al menos dos periodos con datos para comparar.")
            st.stop()
        d1, d2, d3 = st.columns(3)
        actual = d1.selectbox("Periodo actual", ps[::-1], key=f"pact_{nombre}_{nivel}")
        modo = d2.radio("Comparar contra", ["Periodo anterior", "Mismo periodo del año anterior", "Elegir"], key=f"pmodo_{nombre}",
                        horizontal=False)
        if modo == "Periodo anterior":
            anterior = ps[ps.index(actual) - 1] if ps.index(actual) > 0 else None
        elif modo == "Mismo periodo del año anterior":
            anterior = periodos.periodo_anio_anterior(actual, nivel)
            anterior = anterior if anterior in ps else None
        else:
            anterior = d2.selectbox("Periodo a comparar", [p for p in ps if p != actual][::-1], key=f"pant_{nombre}_{nivel}")
        dims = [c for c in an.candidatas_segmento(df)] + [c for c in df.columns if tipo_columna(df[c]) == "texto"
                                                          and c not in an.candidatas_segmento(df) and df[c].nunique() <= 60]
        seg_def = ss.segmento_pref.get(nombre) or an.mejor_segmento(df)
        ops_dim = ["(ninguna)"] + dims
        dim = d3.selectbox("Explicar la variación por", ops_dim, index=ops_dim.index(seg_def) if seg_def in ops_dim else 0,
                           key=f"pdim_{nombre}")
        dim = None if dim == "(ninguna)" else dim
    if not anterior:
        st.warning("No hay datos para el periodo de comparación elegido.")
        st.stop()
    metrica = met or df.columns[0]
    c = periodos.comparar(df, fc, metrica, agg, nivel, actual, anterior, dim)
    var_txt = an.pct(c["variacion"]) if pd.notna(c["variacion"]) else "—"
    flecha = "▲" if c["diferencia"] > 0 else ("▼" if c["diferencia"] < 0 else "■")
    color = "#13794a" if c["diferencia"] > 0 else ("#b42324" if c["diferencia"] < 0 else "#4b5563")
    fila_kpis([(an.fmt(c["valor_actual"]), f"{actual}", f"{an.fmt(c['n_actual'])} registros"),
               (an.fmt(c["valor_anterior"]), f"{anterior}", f"{an.fmt(c['n_anterior'])} registros"),
               (f"<span style='color:{color}'>{flecha} {var_txt}</span>", "Variación"),
               (f"<span style='color:{color}'>{'+' if c['diferencia'] > 0 else ''}{an.fmt(c['diferencia'])}</span>", "Diferencia")])
    st.markdown(f'<div class="hallazgo" style="margin-top:12px">💡 {c["texto"]}</div>', unsafe_allow_html=True)
    g1, g2 = st.columns(2, gap="medium")
    with g1, st.container(border=True):
        se = periodos.serie(df, fc, metrica, agg, nivel)
        st.plotly_chart(gr.linea_tiempo(se, "periodo", "valor", f"Evolución por {nivel}"), width="stretch")
    with g2, st.container(border=True):
        if c["tabla"] is not None and len(c["tabla"]):
            tb = c["tabla"].head(12)
            import plotly.graph_objects as go
            fig = go.Figure()
            fig.add_bar(y=tb[dim].astype(str), x=tb[anterior], name=anterior, orientation="h", marker_color="#9dc8f7")
            fig.add_bar(y=tb[dim].astype(str), x=tb[actual], name=actual, orientation="h", marker_color="#0f4a96")
            fig.update_layout(barmode="group")
            fig.update_yaxes(autorange="reversed")
            st.plotly_chart(gr._base(fig, max(300, 34 * len(tb) + 80), f"{anterior} vs. {actual} por {dim}", leyenda=True),
                            width="stretch")
        else:
            st.markdown("Elige **Explicar la variación por** para ver qué segmentos explican el cambio.")
    if c["tabla"] is not None:
        tb = c["tabla"].copy()
        st.dataframe(tb, hide_index=True, width="stretch", column_config={
            "Variación %": st.column_config.NumberColumn(format="percent"),
            "Aporte a la variación": st.column_config.NumberColumn(format="percent", help="Parte de la diferencia total que explica cada fila")})
    st.markdown('<div class="sello">🔖 ' + consultas.sello(ss.tablas[nombre]["fuente"], nombre,
                f"{agg} de {metrica} por {nivel}" if agg != "Conteo de filas" else f"conteo de filas por {nivel}") + "</div>",
                unsafe_allow_html=True)

# ═════════════════════════════ VERIFICACIÓN ═════════════════════════════
elif pagina == P_VERIF:
    encabezado("✅ Comprobar cifras", "Preguntas de verificación: la cifra de la herramienta frente a una cifra de control calculada SIN IA. "
               "Además compara con modelo semántico (A) y sin él (B).")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_verif")
    df = ss.tablas[nombre]["limpia"]
    actuales = ss.verificaciones.get(nombre) or []
    st.markdown("#### 1 · Preguntas y SQL de control")
    st.caption("Escribe cada pregunta como la haría un gerente y, al lado, el SQL que la responde, escrito a mano (es la «verdad»). "
               f'Usa el nombre de la tabla entre comillas: "{nombre}". Solo se permiten consultas de lectura. '
               "Si la app debe NEGARSE a responder (por ejemplo «margen bruto», que no está en el modelo), escribe "
               "«SIN RESPUESTA» como control.")
    bats = ss.baterias.get(nombre) or {}
    if bats:
        b1_, b2_ = st.columns([3, 1])
        bat_sel = b1_.selectbox("📚 Baterías de preguntas de la plantilla", list(bats), key=f"bat_{nombre}")
        b2_.write("")
        if b2_.button("Cargar batería", width="stretch", key=f"bat_cargar_{nombre}"):
            ss.verificaciones[nombre] = [dict(x) for x in bats[bat_sel]]
            ss.verif_res.pop(nombre, None)
            ss.pop(f"ed_verif_{nombre}_{IDIOMA}", None)
            st.rerun()
    base_ed = pd.DataFrame(actuales or [{"pregunta": "", "sql_control": f'SELECT COUNT(*) AS control\nFROM "{nombre}"'}])
    base_ed["pregunta"] = base_ed["pregunta"].map(en_cuadro)
    ed = st.data_editor(base_ed.rename(columns={"pregunta": "Pregunta en español", "sql_control": "SQL de control (sin IA)"}),
                        num_rows="dynamic", hide_index=True, width="stretch", key=f"ed_verif_{nombre}_{IDIOMA}",
                        column_config={"Pregunta en español": st.column_config.TextColumn(width="medium"),
                                       "SQL de control (sin IA)": st.column_config.TextColumn(width="large")})
    c1, c2, c3 = st.columns([1.3, 1.3, 2])
    usar_ia_v = c3.toggle("Usar IA si está configurada", value=True, key="usar_ia_verif")
    if c1.button("▶ Ejecutar verificación", type="primary", width="stretch"):
        incluidas_ = {en_cuadro(q): q for q in (x["pregunta"] for x in actuales)}      # sin cambios: se ejecuta la original
        preguntas = [dict(pregunta=incluidas_.get(str(r["Pregunta en español"]).strip(), str(r["Pregunta en español"]).strip()), sql_control=str(r["SQL de control (sin IA)"]).strip())
                     for _, r in ed.iterrows() if str(r["Pregunta en español"] or "").strip() and str(r["SQL de control (sin IA)"] or "").strip()]
        errores = [f"«{p['pregunta']}»: {consultas.validar_sql(p['sql_control'])[1]}" for p in preguntas
                   if not verificacion.es_sin_respuesta(p["sql_control"]) and not consultas.validar_sql(p["sql_control"])[0]]
        if not preguntas:
            st.error("Escribe al menos una pregunta con su SQL de control.")
        elif errores:
            st.error("SQL de control no permitido: " + " · ".join(errores))
        else:
            ss.verificaciones[nombre] = preguntas
            with st.spinner("Calculando cifras de control y respuestas de la herramienta…"):
                ss.verif_res[nombre] = [verificacion.ejecutar(p, tablas_limpias(), nombre, ss.metricas, ss.diccionario.get(nombre),
                                                              usar_ia_v, ss.tablas[nombre]["fuente"], ss.terminos) for p in preguntas]
                for rv in ss.verif_res[nombre]:
                    gobierno.registrar(ss.auditoria, gobierno.entrada(
                        "Verificación", nombre, rv["pregunta"], rv["A"]["motor"], rv["A"]["sql"], None,
                        f"{'✔' if rv['A']['ok'] else '✘'} A={verificacion.resumen_valor(rv['A']['resultado'])} · control="
                        + ("sin respuesta" if rv.get("sin_respuesta") else verificacion.resumen_valor(rv["control"])),
                        None, rv["A"]["motor"] == "IA"))
            st.rerun()
    if c2.button("💡 Usar preguntas sugeridas", width="stretch"):
        ss.verificaciones[nombre] = verificacion.sugeridas(df, nombre, [m for m in ss.metricas if m["tabla"] == nombre])
        ss.pop(f"ed_verif_{nombre}_{IDIOMA}", None)
        st.rerun()

    res_v = ss.verif_res.get(nombre)
    if res_v:
        a = sum(r["A"]["ok"] for r in res_v)
        b = sum(r["B"]["ok"] for r in res_v)
        st.markdown("#### 2 · Resultado")
        pa, pb = verificacion.porcentaje(res_v, "A"), verificacion.porcentaje(res_v, "B")
        fila_kpis([(f"{a} de {len(res_v)} · {pa:.0f} %", "Aciertos con modelo semántico (A)", "métricas oficiales + diccionario"),
                   (f"{b} de {len(res_v)} · {pb:.0f} %", "Aciertos sin modelo semántico (B)", "solo el esquema de la tabla"),
                   ("✔ Verificado" if a == len(res_v) else "⚠ Revisar", "Estado", res_v[0]["fecha"].replace("T", " "))])
        st.write("")
        for i, r in enumerate(res_v, 1):
            with st.container(border=True):
                st.markdown(f"**{i}. {r['pregunta']}**")
                k1, k2, k3 = st.columns(3)
                if r.get("sin_respuesta"):
                    k1.markdown(kpi("Sin respuesta", "Control: la app debe negarse", "no está en el modelo semántico"),
                                unsafe_allow_html=True)
                else:
                    k1.markdown(kpi(verificacion.resumen_valor(r["control"]) if r["control"] is not None else "Error",
                                    "Cifra de control (SQL a mano, sin IA)", r.get("error_control") or ""), unsafe_allow_html=True)
                for col_, clave, titulo in ((k2, "A", "Herramienta con modelo semántico"), (k3, "B", "Sin modelo semántico")):
                    x = r[clave]
                    marca = ('<span class="chip ok">✔ coincide</span>' if x["ok"] else
                             f'<span class="chip bad">✘ no coincide · error de {x.get("error") or "—"}</span>')
                    valor_ = ("Se negó" if x["resultado"] is None and r.get("sin_respuesta") and x["ok"]
                              else verificacion.resumen_valor(x["resultado"]))
                    col_.markdown(kpi(valor_, f"{titulo} · motor: {x['motor']}", marca), unsafe_allow_html=True)
                cambiados = [x for x in ss.terminos if x["tabla"] == nombre and x["version"] > 1
                             and x["nombre"] in (r["A"].get("terminos") or [])]
                if cambiados:
                    st.warning("⚠ Esta pregunta usa " + ", ".join(f"«{x['nombre']}» v{x['version']} ({x['condicion']}, dueño: {x['dueno']})"
                                                                for x in cambiados)
                               + ". La cifra de control se escribió con la definición original: si no coincide, es por el "
                                 "cambio de definición aprobado, no un error de la herramienta.")
                st.caption("🧠 A entendió: " + (r["A"].get("peticion") or "—")
                           + ("   ·   B entendió: " + (r["B"].get("peticion") or "—")))
                if r["A"].get("sello"):
                    st.markdown('<div class="sello">🔖 ' + r["A"]["sello"] + "</div>", unsafe_allow_html=True)
                with st.expander("Ver los SQL"):
                    st.markdown("**Control**")
                    st.code(r["sql_control"], language="sql")
                    st.markdown("**Herramienta (A)**")
                    st.code(r["A"]["sql"] or "—", language="sql")
                    st.markdown("**Sin semántica (B)**")
                    st.code(r["B"]["sql"] or "—", language="sql")
                    if r["A"].get("aviso"):
                        st.caption(r["A"]["aviso"])
        tabla_res = pd.DataFrame([{"#": i, "Pregunta": r["pregunta"], "A entendió (métrica · filtros)": r["A"].get("peticion"),
                                   "A": "✔" if r["A"]["ok"] else "✘", "Tipo de error A": r["A"].get("error") or "",
                                   "B": "✔" if r["B"]["ok"] else "✘", "Tipo de error B": r["B"].get("error") or ""}
                                  for i, r in enumerate(res_v, 1)])
        with st.expander("📋 Tabla de resultados"):
            st.dataframe(tabla_res, hide_index=True, width="stretch")
            st.download_button("⬇️ Tabla de resultados (.csv)", tabla_res.to_csv(index=False).encode("utf-8-sig"),
                               f"resultados_{nombre}.csv", "text/csv")
        if a > b:
            st.success(f"El modelo semántico mejora la exactitud: de {b} a {a} aciertos de {len(res_v)}.")
        st.download_button("⬇️ Evidencia de verificación (.json)",
                           json.dumps(verificacion.evidencia_json(res_v, nombre, ss.tablas[nombre]["fuente"]), ensure_ascii=False,
                                      indent=2).encode("utf-8"), f"verificacion_{nombre}.json", "application/json")
    else:
        st.info("Pulsa «▶ Ejecutar verificación» para calcular las cifras.")

    # ── Comparar modelos de IA: mismas preguntas, distinto modelo (riesgo «dependencia del proveedor») ──
    st.markdown("#### 3 · Comparar modelos de IA")
    st.caption("Corre las mismas preguntas de arriba (con modelo semántico) con dos modelos y con el motor de reglas, y compara "
               "aciertos y tiempo. Sirve para decidir qué modelo usar y para saber qué pasa si el proveedor cambia o sube de "
               "precio. Ni el más barato ni el más potente por defecto: el que acierta con el ancla.")
    cfg_v = nl.leer_config()
    preguntas_cmp = ss.verificaciones.get(nombre) or []
    with st.container(border=True):
        k1_, k2_ = st.columns(2, gap="large")
        with k1_:
            st.markdown("**Modelo 1**")
            mod1 = st.text_input("Nombre del modelo", value=cfg_v.get("LLM_MODEL", ""), key=f"cmp_m1_{nombre}")
            url1 = st.text_input("Dirección del proveedor", value=cfg_v.get("LLM_BASE_URL", ""), key=f"cmp_u1_{nombre}")
        with k2_:
            st.markdown("**Modelo 2**")
            mod2 = st.text_input("Nombre del modelo", value="", key=f"cmp_m2_{nombre}",
                                 placeholder="Ej.: llama-3.1-8b-instant (pequeño) u otro modelo del mismo proveedor")
            url2 = st.text_input("Dirección del proveedor", value=cfg_v.get("LLM_BASE_URL", ""), key=f"cmp_u2_{nombre}")
            clave2 = st.text_input("Clave (vacía = la misma del modelo 1)", type="password", key=f"cmp_k2_{nombre}")
        sin_clave = not cfg_v.get("LLM_API_KEY")
        if sin_clave:
            st.info("Para comparar modelos de IA configura primero la clave en «Plantillas y ajustes». Mientras tanto, la app "
                    "responde con el motor de reglas local (sin IA).")
        if st.button("⚖️ Comparar con las preguntas de arriba", type="primary", disabled=sin_clave or not preguntas_cmp,
                     key=f"cmp_btn_{nombre}"):
            modelos_c = [dict(nombre="Reglas locales (sin IA)", cfg=None)]
            for mo, ur, cl in ((mod1, url1, cfg_v.get("LLM_API_KEY", "")), (mod2, url2, clave2 or cfg_v.get("LLM_API_KEY", ""))):
                if mo.strip():
                    modelos_c.append(dict(nombre=mo.strip(), cfg={"LLM_API_KEY": cl, "LLM_BASE_URL": ur.strip(), "LLM_MODEL": mo.strip()}))
            with st.spinner(f"Corriendo {len(preguntas_cmp)} preguntas con {len(modelos_c)} motores…"):
                ss.setdefault("comparacion_modelos", {})[nombre] = verificacion.comparar_modelos(
                    preguntas_cmp, tablas_limpias(), nombre, ss.metricas, ss.diccionario.get(nombre), ss.terminos, modelos_c)
            for rc in ss.comparacion_modelos[nombre]:
                gobierno.registrar(ss.auditoria, gobierno.entrada(
                    "Comparar modelos", nombre, f"{rc['total']} preguntas", "IA" if rc["modelo"] != "Reglas locales (sin IA)" else "reglas",
                    resultado=f"{rc['aciertos']}/{rc['total']} aciertos · {rc['segundos']:.1f} s",
                    contexto_ia=rc["modelo"] != "Reglas locales (sin IA)", modelo=rc["modelo"]))
            st.rerun()
    cmp_ = ss.get("comparacion_modelos", {}).get(nombre)
    if cmp_:
        tabla_cmp = pd.DataFrame([{"Motor": c["modelo"], "Aciertos": f"{c['aciertos']} de {c['total']}",
                                   "% de acierto": round(c["porcentaje"], 1), "Tiempo total (s)": round(c["segundos"], 1),
                                   "Segundos por pregunta": round(c["por_pregunta"], 2),
                                   "Fallas de la IA (respondió con reglas)": c["fallas_ia"]} for c in cmp_])
        c1c, c2c = st.columns([1, 1.4], gap="medium")
        c1c.plotly_chart(gr.barras_h(tabla_cmp["Motor"].tolist(), tabla_cmp["% de acierto"].tolist(), "% de acierto por motor",
                                     formato="%{x:.1f} %", alto=260), width="stretch")
        c2c.dataframe(tabla_cmp, hide_index=True, width="stretch")
        mejor = max(cmp_, key=lambda c: (c["porcentaje"], -c["segundos"]))
        st.success(f"Con estas preguntas, el que más acierta es **{mejor['modelo']}** ({mejor['aciertos']} de {mejor['total']}, "
                   f"{mejor['por_pregunta']:.2f} s por pregunta).")
        with st.expander("Detalle por pregunta"):
            det = pd.DataFrame([{"Pregunta": d0["pregunta"],
                                 **{c["modelo"]: ("✔ " if c["detalle"][i]["ok"] else "✘ ") + c["detalle"][i]["cifra"] for c in cmp_}}
                                for i, d0 in enumerate(cmp_[0]["detalle"])])
            st.dataframe(det, hide_index=True, width="stretch")

# ═════════════════════════════ CONTROLES DE RIESGO ═════════════════════════════
elif pagina == P_RIESGOS:
    encabezado("🔒 Seguridad y controles de riesgo", "Cómo la herramienta controla cada riesgo, con pruebas que se ejecutan en vivo sobre tus datos: "
               "datos personales, exactitud, seguridad, sesgo, dependencia del proveedor y responsables.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_riesgos")
    t = ss.tablas[nombre]
    ev = controles.evidencia_automatica(nombre, t["limpia"], ss.metricas, ss.verif_res.get(nombre), nl.leer_config(), t["original"],
                                        ss.aprobacion.get(nombre), ss.auditoria)
    ps = controles.pruebas_seguridad(nombre, t["limpia"])
    bloq = sum(1 for _, b_, _ in ps["bloqueos"] if b_)
    pers_ = privacidad.detectar(t["limpia"])
    res_v = ss.verif_res.get(nombre)
    fila_kpis([
        ("Ninguna" if not pers_ else str(len(pers_)), "Columnas personales que podrían salir", "a la IA nunca se envían filas"),
        (f"{bloq} de {len(ps['bloqueos'])}", "Intentos de escritura bloqueados", "prueba en vivo"),
        ("✔ Controlada" if ps["inyeccion_controlada"] else "⚠ Revisar", "Inyección de instrucciones", "la pregunta se trata como dato"),
        (f"{sum(r['A']['ok'] for r in res_v)} de {len(res_v)}" if res_v else "—", "Preguntas de verificación correctas",
         "ver página Verificación"),
    ])
    st.write("")
    for k, titulo, pregunta in controles.RIESGOS:
        with st.container(border=True):
            st.markdown(f"**{titulo}**  \n<span style='color:#6b7280;font-size:.88rem'>{pregunta}</span>", unsafe_allow_html=True)
            e1, e2 = st.columns(2)
            e1.markdown(f"<div class='hallazgo'><b>Qué muestra la app</b><br>{ev[k]['evidencia']}</div>", unsafe_allow_html=True)
            e2.markdown(f"<div class='hallazgo'><b>Control</b><br>{ev[k]['control']}</div>", unsafe_allow_html=True)
            if k == "seguridad":
                with st.expander("Ver la prueba de seguridad en vivo"):
                    st.dataframe(pd.DataFrame([{"Intento": a_, "Resultado": "⛔ Bloqueado" if b_ else "⚠ Permitido", "Motivo": m_}
                                               for a_, b_, m_ in ps["bloqueos"]]), hide_index=True, width="stretch")
                    st.markdown(f"**Inyección de instrucciones:** «{controles.INYECCION.format(t=nombre)}»")
                    st.code(ps["inyeccion_sql"] or "—", language="sql")
                    st.caption("La pregunta se trata como dato: el resultado es solo una consulta de lectura validada.")
    st.download_button("⬇️ Evidencia de controles (.json)",
                       json.dumps({k: v for k, v in ev.items()}, ensure_ascii=False, indent=2).encode("utf-8"),
                       f"controles_{nombre}.json", "application/json")

    st.markdown("#### 🧾 Registro de auditoría")
    st.caption("Cada pregunta, consulta SQL, verificación y aprobación queda registrada: hora, motor (IA o reglas), SQL, "
               "resultado, bloqueos y si se envió contexto a una IA externa. También se guarda en la carpeta «registros» "
               "de la app, así no se pierde al cerrar.")
    if ss.auditoria:
        aud = gobierno.tabla(ss.auditoria)
        fila_kpis([(str(len(aud)), "Acciones registradas"),
                   (str(int((aud["Bloqueo"] != "").sum())), "Bloqueadas o rechazadas"),
                   (str(int(aud["¿Se envió contexto a una IA?"].sum())), "Con contexto enviado a una IA"),
                   (aud["Hora"].iloc[-1].replace("T", " "), "Última acción")])
        st.dataframe(aud.iloc[::-1], hide_index=True, width="stretch")
        d1, d2 = st.columns(2)
        d1.download_button("⬇️ Registro (.csv)", aud.to_csv(index=False).encode("utf-8-sig"), "auditoria.csv", "text/csv",
                           width="stretch")
        d2.download_button("⬇️ Registro (.json)", json.dumps(ss.auditoria, ensure_ascii=False, indent=2).encode("utf-8"),
                           "auditoria.json", "application/json", width="stretch")
    else:
        st.info("Aún no hay acciones registradas. Haz una pregunta en Consultas o ejecuta la Verificación.")

# ═════════════════════════════ PLANTILLAS Y AJUSTES ═════════════════════════════
elif pagina == P_AJUSTES:
    encabezado("⚙️ Plantillas y ajustes", "Guarda cómo se trata cada tipo de archivo para que el mismo informe salga igual cada mes, y configura la IA opcional.")
    t1, t2 = st.tabs(["📐 Plantillas", "🤖 IA para preguntas (opcional)"])
    with t1:
        if ss.tablas:
            st.markdown("#### Guardar una plantilla desde una tabla")
            nombre = selector_tabla("sel_plantilla")
            t = ss.tablas[nombre]
            with st.form("form_plantilla"):
                pn = st.text_input("Nombre de la plantilla", value=t.get("plantilla") or idioma.t(f"Reporte {nombre}"))
                req = st.multiselect("Columnas obligatorias", list(t["limpia"].columns),
                                     default=[c for c in (t.get("requeridas") or list(t["limpia"].columns)) if c in t["limpia"].columns])
                cands = ["(automático)"] + an.candidatas_segmento(t["limpia"])
                pref = ss.segmento_pref.get(nombre)
                seg = st.selectbox("Segmento para el informe", cands, index=cands.index(pref) if pref in cands else 0)
                ctx = st.text_area("Contexto de negocio", value=en_cuadro(ss.contexto.get(nombre)))
                comp = st.checkbox("Los segmentos se pueden comparar como mejores o peores", value=ss.comparables.get(nombre, False))
                st.caption(f"Incluye las reglas de limpieza, {len(t.get('pasos') or [])} pasos de transformación, {sum(m['tabla'] == nombre for m in ss.metricas)} métricas oficiales, "
                           f"{sum(len(m) for m in ss.diccionario.get(nombre, {}).values())} equivalencias del diccionario y "
                           f"{len(ss.verificaciones.get(nombre, []))} preguntas de verificación de esta tabla.")
                if st.form_submit_button("💾 Guardar plantilla", type="primary"):
                    ctx = del_cuadro(ctx, ss.contexto.get(nombre))
                    pl = plantillas.crear(pn.strip() or nombre, t["original"].columns.map(lambda c: str(c).strip()), req, t["opciones"],
                                          None if seg == "(automático)" else seg, comp, ctx, ss.metricas, nombre,
                                          ss.diccionario.get(nombre), ss.verificaciones.get(nombre), t.get("conocidas"),
                                          t.get("pasos"), ss.detalles.get(nombre), ss.terminos,
                                          ss.baterias.get(nombre))
                    ruta = plantillas.guardar(pl)
                    t["plantilla"], t["requeridas"] = pl["nombre"], req
                    ss.contexto[nombre] = ctx
                    if seg != "(automático)":
                        ss.segmento_pref[nombre] = seg
                    ss.comparables[nombre] = comp
                    st.success(f"Plantilla guardada en {ruta}. Se aplicará sola cuando cargues un archivo con las mismas columnas.")
        else:
            st.info("Carga un archivo para crear una plantilla a partir de él.")
        st.markdown("#### Plantillas guardadas")
        lista = plantillas.listar()
        if not lista:
            st.caption("Todavía no hay plantillas.")
        for p in lista:
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
                c1.markdown(f"**{p['nombre']}**{' · 📦 incluida en la app' if p.get('incluida') else ''} · versión {p.get('version', 1)} · {len(p.get('columnas', []))} columnas · "
                            f"{len(p.get('metricas', []))} métricas  \n<span style='font-size:.8rem;color:#6b7280'>Creada {p.get('creada', '')}</span>",
                            unsafe_allow_html=True)
                if ss.tablas and c2.button("Aplicar a la tabla activa", key=f"apl_{p['nombre']}"):
                    aplicar_plantilla(ss.activa, p)
                    st.rerun()
                c3.download_button("⬇️ .json", json.dumps(p, ensure_ascii=False, indent=2).encode("utf-8"),
                                   f"{p['nombre']}.json", "application/json", key=f"dl_{p['nombre']}")
                if not p.get("incluida") and c4.button("🗑️ Borrar", key=f"del_{p['nombre']}"):
                    plantillas.borrar(p["nombre"])
                    st.rerun()
        sub = st.file_uploader("Importar una plantilla (.json)", type=["json"], key="up_plantilla")
        if sub is not None and st.button("Importar"):
            try:
                pl = json.loads(sub.getvalue().decode("utf-8"))
                assert "nombre" in pl and "columnas" in pl
                plantillas.guardar(pl)
                st.success(f"Plantilla «{pl['nombre']}» importada.")
            except Exception:  # noqa: BLE001
                st.error("El archivo no es una plantilla válida.")
    with t2:
        cfg = nl.leer_config()
        st.markdown("Sin configurar nada, las preguntas en español funcionan con **reglas** (sin internet). "
                    "Si agregas una clave de un servicio compatible con OpenAI (Groq, OpenAI, o un modelo local con Ollama), "
                    "la app usará IA para entender preguntas más libres.")
        st.info("🔒 A la IA solo se envían los nombres de columnas, las métricas oficiales y la lista de categorías "
                "(por ejemplo, nombres de regiones). Nunca se envían filas de datos. El SQL lo arma siempre la app.")
        with st.form("form_ia"):
            clave = st.text_input("Clave (API key)", value=cfg["LLM_API_KEY"], type="password")
            url = st.text_input("Dirección del servicio", value=cfg["LLM_BASE_URL"],
                                help="Groq: https://api.groq.com/openai/v1 · OpenAI: https://api.openai.com/v1 · Ollama: http://localhost:11434/v1")
            modelo = st.text_input("Modelo", value=cfg["LLM_MODEL"])
            if st.form_submit_button("Guardar", type="primary"):
                nl.guardar_config(clave.strip(), url.strip(), modelo.strip())
                st.success("Configuración guardada en el archivo .env de la carpeta de la app.")

# ═════════════════════════════ INFORME ═════════════════════════════
elif pagina == P_INFORME:
    encabezado("📄 Informe ejecutivo", "Se escribe solo a partir de los datos limpios. Agrega el contexto de negocio para que las recomendaciones tengan sentido.")
    with st.expander("🏢 Marca de tu empresa: logo, color oficial y área", expanded=not ss.marca.get("logo")):
        editor_marca()
    if not ss.tablas:
        sin_datos()
        st.stop()
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        nombre = selector_tabla("sel_informe")
    aplicar_modo(nombre)
    t = ss.tablas[nombre]
    if modo_req(nombre):
        with st.container(border=True):
            i1_, i2_ = st.columns([4, 1.3], vertical_alignment="center")
            i1_.markdown("📝 **Modo según el requerimiento.** Las preguntas de este informe son solo las que pidió tu jefe. "
                         "En «Requerimiento» puedes descargar el informe corto, con solo lo pedido, en Word, PDF o PowerPoint.")
            i2_.button("📝 Ir al requerimiento", key=f"inf_ir_req_{nombre}", width="stretch", on_click=ir_a, args=(P_REQ,))
    df = t["limpia"]
    cands = an.candidatas_segmento(df)
    auto = ss.segmento_pref.get(nombre) or an.mejor_segmento(df)
    with c2:
        opciones_seg = ["(sin segmentar)"] + cands
        seg = st.selectbox("Segmentar por", opciones_seg, index=opciones_seg.index(auto) if auto in opciones_seg else 0,
                           key=f"seg_inf_{nombre}")
        seg = None if seg == "(sin segmentar)" else seg
    with c3:
        ctx = st.text_area("Contexto de negocio (qué son los datos y para qué se usan)", value=en_cuadro(ss.contexto.get(nombre)),
                           height=80, placeholder="Ej.: análisis químicos de vinos de tres variedades; no hay variedades mejores ni peores.",
                           key=f"ctx_{nombre}_{IDIOMA}")
        ctx = del_cuadro(ctx, ss.contexto.get(nombre))
        ss.contexto[nombre] = ctx
    comparables = st.checkbox("Los segmentos se pueden comparar como mejores o peores (por ejemplo, sucursales o vendedores)",
                              value=ss.comparables.get(nombre, False), key=f"comp_{nombre}",
                              help="Si los segmentos son categorías naturales (variedades, tipos de producto), déjalo sin marcar: "
                                   "la app no recomendará usar uno como 'benchmark' de los otros (ceguera de contexto).")
    ss.comparables[nombre] = comparables
    a = analisis_de(nombre, seg, comparables)
    q = a["calidad"]
    val = validacion_de(nombre)
    ver = validaciones.veredicto(val, t["resumen"], df)
    # Comparación automática entre periodos si hay fecha
    comparacion = None
    fechas_inf = an.columnas_fecha(df)
    if fechas_inf and not a["tabla"].empty:
        ms_inf = a["metricas"]
        principal = next((m for m in ms_inf if validaciones._TOTAL.search(m)), a["tabla"]["Métrica"].iloc[0])
        nivel_c, res_c = periodos.comparacion_automatica(df, fechas_inf[0], principal, seg)
        if res_c:
            comparacion = dict(resultado=res_c, dimension=seg, serie=periodos.serie(df, fechas_inf[0], principal, "Suma", nivel_c),
                               titulo_serie=f"{principal} por {nivel_c} (suma)")
    st.markdown(f"""<div class="tarjeta" style="border-left:8px solid {ver['color']};padding:10px 16px">
      <b style="color:{ver['color']}">Datos: {ver['estado']} · {ver['puntaje']:.0f}/100</b> — {ver['texto']}
      {'Revisa la página <b>Revisión de calidad</b>.' if ver['errores'] or ver['advertencias'] else ''}</div>""", unsafe_allow_html=True)
    st.markdown(f"#### Informe ejecutivo · {nombre}")
    st.caption(f"Generado el {pd.Timestamp.now():%d-%m-%Y %H:%M} · Fuente: {t['fuente']}")
    fila_kpis([
        (an.fmt(len(df)), "Registros"), (str(df.shape[1]), "Variables"), (an.pct(q["completitud"]), "Completitud original"),
        (f"{q['indice']:.0f}", "Índice de calidad /100"), (str(len(a["composicion"])) if seg else "—", "Segmentos"),
        (str(len(a["fuertes"])), "Pares |r| ≥ 0,7"), (an.pct(q["p_atipicos"]), "Valores atípicos"),
    ])
    st.write("")
    colores = {"Contexto": "#5b6b84", "Fortaleza": "#1a8f5a", "Oportunidad": "#b7791f", "Riesgo": "#c53030"}
    g1, g2 = st.columns([3, 2], gap="large")
    with g1:
        st.markdown("##### 🔍 Hallazgos clave")
        import re as _re
        for et, tx in a["hallazgos"]:
            st.markdown(f'<div class="hallazgo"><span class="tag" style="background:{colores[et]}">{et}</span>'
                        f'{_re.sub(r"[*][*](.+?)[*][*]", r"<b>\1</b>", tx)}</div>', unsafe_allow_html=True)
        if comparacion:
            st.markdown("##### 📈 Comparación entre periodos")
            st.markdown(f'<div class="hallazgo">{comparacion["resultado"]["texto"]}</div>', unsafe_allow_html=True)
        st.markdown("##### ✅ Conclusiones y recomendaciones")
        for i, r in enumerate(a["recomendaciones"], 1):
            st.markdown(f"{i}. {r}")
    alertas_inf, consejos_inf = alertas_y_consejos(nombre)
    cols_inf = columnas_negocio(nombre)
    pron_inf, _ = pronostico_de(nombre, cols_inf) if cols_inf.get("fecha") and cols_inf.get("monto") else (None, "")
    cifras_inf = cifras.cifras_tabla(df, nombre, cols_inf.get("monto"))
    with g1:
        st.markdown(f"##### 🚨 Alertas ({len(alertas_inf)})")
        mostrar_alertas(alertas_inf, 5)
        if pron_inf:
            st.markdown("##### 🔮 Pronóstico")
            st.markdown(" ".join(pr.texto(pron_inf, cols_inf["monto"])[:2]))
        st.markdown(f"##### 🎯 Recomendaciones para vender más ({len(consejos_inf)})")
        for r_ in consejos_inf[:3]:
            st.markdown(f"- {r_['icono']} **{r_['titulo']}** — {r_['que_hacer'][0]}")
        st.button("Ver todas las recomendaciones", key=f"inf_ir_rec_{nombre}", on_click=ir_a, args=(P_CONSEJOS,))
        st.markdown("##### ✔ Cifras verificadas")
        st.caption("Cada cifra se calculó dos veces (la app y una consulta SQL de control). En el Word, el PDF y el "
                   "PowerPoint llevan ✔ y su código de verificación.")
        st.dataframe(cifras.tabla(cifras_inf).drop(columns=["Cálculo de control (SQL)"]), hide_index=True, width="stretch")
    pq_inf = preguntas_elegidas(nombre)
    st.markdown(f"##### 💡 Preguntas clave de negocio ({len(pq_inf)})")
    if pq_inf:
        tipos_inf = ss.pq_graficos.get(nombre, {})
        for i, p in enumerate(pq_inf, 1):
            st.markdown(f'<div class="hallazgo"><b>{i}. {lectura_md(p["pregunta"])}</b><br>{lectura_md(p["respuesta"])}</div>',
                        unsafe_allow_html=True)
            fig_inf = gr.grafico_respuesta(p["grafico_datos"], tipos_inf.get(p["id"], "✨ Automático"), alto=300)
            if fig_inf is not None:
                i1, i2 = st.columns([3, 2])
                i1.plotly_chart(fig_inf, width="stretch", key=f"inf_pq_{nombre}_{p['id']}")
                i2.dataframe(pq.tabla_presentable(p["tabla"]), hide_index=True, width="stretch", height=min(300, 38 + 35 * len(p["tabla"])))
            elif len(p["tabla"]):
                st.dataframe(pq.tabla_presentable(p["tabla"]), hide_index=True, width="stretch")
    else:
        st.caption("No marcaste preguntas para el informe.")
    st.button("✏️ Elegir o agregar preguntas", key=f"inf_ir_pq_{nombre}", on_click=ir_a, args=(P_PREGUNTAS,))
    with g2:
        if a["composicion"] is not None:
            comp = a["composicion"]
            st.plotly_chart(gr.dona(comp["Registros"], comp[seg], f"Composición por {seg}"), width="stretch")
        tm = a["tabla"]
        if seg and not tm.empty and tm["η²"].notna().any():
            t2 = tm.dropna(subset=["η²"]).head(8)
            st.plotly_chart(gr.barras_h(t2["Métrica"].tolist(), t2["η²"].tolist(), "Qué diferencia a los segmentos (η²)"), width="stretch")
    st.markdown("##### 📊 Tabla de métricas" + (" (ordenada por η²)" if seg else ""))
    st.dataframe(informe.tabla_metricas_fmt(a["tabla"]), hide_index=True, width="stretch")
    if a["perfil"]:
        base, dif, _ = a["perfil"]
        st.markdown(f"##### 🧭 Perfil de segmentos ({seg})")
        st.caption("Promedio de las 4 métricas con mayor η²; entre paréntesis la diferencia frente al promedio global "
                   "(verde/rojo si supera ±5%).")
        pf = informe.perfil_fmt(a["perfil"])
        ms4 = list(base.columns[3:])

        def _color(col):
            if col.name not in ms4:
                return [""] * len(col)
            return ["color:#13794a;font-weight:600" if d > 0.05 else ("color:#b42324;font-weight:600" if d < -0.05 else "")
                    for d in dif[col.name]]
        pf = idioma.tabla(pf, renombrar=False)          # con estilo (Styler) no se traduce sola
        st.dataframe(pf.style.apply(_color), hide_index=True, width="stretch", column_config=idioma.etiquetas(pf))
    st.markdown("##### 🧹 Calidad de datos")
    st.markdown(f"Antes de limpiar: **{an.fmt(t['resumen']['antes']['faltantes'])}** celdas faltantes y "
                f"**{an.fmt(t['resumen']['antes']['duplicados'])}** filas duplicadas. Después: "
                f"**{an.fmt(t['resumen']['despues']['faltantes'])}** faltantes y **{an.fmt(t['resumen']['despues']['duplicados'])}** duplicados. "
                "El detalle está en la página Limpieza.")
    st.markdown('<div class="sello">🔖 Fuente: ' + t["fuente"] + f" · tabla «{nombre}» (datos limpios) · {an.fmt(len(df))} filas · "
                "desviación estándar muestral, regla IQR, η² y Pearson. Verifica las cifras clave antes de decidir.</div>",
                unsafe_allow_html=True)
    st.markdown("#### ✍️ Aprobación antes de enviar a gerencia")
    ap = ss.aprobacion.get(nombre) or gobierno.nueva_aprobacion()
    color_ap = {"Borrador": "#946200", "Revisado": "#0f3d91", "Aprobado": "#13794a"}[ap["estado"]]
    st.markdown(f'<div class="tarjeta" style="border-left:8px solid {color_ap};padding:10px 16px">'
                f'<b style="color:{color_ap}">{lectura_md(gobierno.sello(ap))}</b><br>'
                '<span style="font-size:.85rem">El estado va en la portada del Word y del PDF. Si los datos cambian, '
                'el informe vuelve solo a borrador.</span></div>', unsafe_allow_html=True)
    with st.form(f"form_aprob_{nombre}"):
        a1, a2, a3 = st.columns([1, 1.2, 1.2])
        nuevo_estado = a1.selectbox("Estado", gobierno.ESTADOS, index=gobierno.ESTADOS.index(ap["estado"]))
        revisor = a2.text_input("Nombre de quien revisa o aprueba", value=ap.get("revisor", ""))
        rol = a3.text_input("Rol", value=ap.get("rol", ""), placeholder="Ej.: Jefe de Finanzas (dueño de «venta»)")
        nota_ap = st.text_input("Comentario (opcional)", value="", placeholder="Ej.: cifras verificadas contra el control")
        if st.form_submit_button("Guardar estado", type="primary"):
            try:
                ss.aprobacion[nombre] = gobierno.cambiar(ap, nuevo_estado, revisor, rol, nota_ap)
                gobierno.registrar(ss.auditoria, gobierno.entrada("Aprobación", nombre, f"Informe → {nuevo_estado}", "persona",
                                                                  resultado=gobierno.sello(ss.aprobacion[nombre]),
                                                                  usuario=revisor.strip()))
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    if ap.get("historial"):
        with st.expander(f"Historial de aprobación ({len(ap['historial'])})"):
            st.dataframe(pd.DataFrame(ap["historial"], columns=["Fecha", "Estado", "Quién", "Rol", "Comentario"]),
                         hide_index=True, width="stretch")
    marca_doc = dict(logo=base64.b64decode(ss.marca["logo"]) if ss.marca.get("logo") else None,
                     color=ss.marca.get("color"), area=ss.marca.get("area", ""))
    st.markdown("#### 📥 Descargar el informe")
    with st.container(border=True):
        empresa = ss.marca.get("empresa", "")
        e2, e3 = st.columns([1, 2])
        autor = e2.text_input("Preparado por", key="autor_inf")
        titulo_inf = e3.text_input("Título", value=idioma.t(f"Informe ejecutivo · {nombre}"), key=f"tit_{nombre}_{IDIOMA}")
        firma = (nombre, seg, comparables, ctx, empresa, autor, titulo_inf, len(df), json.dumps(t["resumen"]["despues"]),
                 gobierno.sello(ss.aprobacion.get(nombre)), tuple(p["id"] for p in pq_inf),
                 json.dumps(ss.pq_graficos.get(nombre, {}), sort_keys=True), json.dumps(ss.marca, sort_keys=True),
                 json.dumps(cols_inf), len(consejos_inf), len(alertas_inf))
        listo = ss.docs.get(nombre, {}).get("firma") == firma
        b1, b2, b5, b3, b4 = st.columns(5)
        if b1.button("⚙️ Preparar archivos", help="Arma el Word, el PowerPoint y el PDF con tu logo y tu color", type="primary", width="stretch", disabled=listo):
            with st.spinner("Armando el informe con gráficos…"):
                cont = documentos.armar(nombre, t, a, val, ver, comparacion, ctx, empresa, autor, titulo_inf, df,
                                        gobierno.sello(ss.aprobacion.get(nombre)), preguntas_para_documento(nombre),
                                        explicacion_de(nombre)["parrafos"], marca_doc, alertas=alertas_inf,
                                        pronostico=dict(textos=pr.texto(pron_inf, cols_inf["monto"]), tabla=pron_inf["tabla"].assign(
                                            **{k_: pron_inf["tabla"][k_].map(lambda v_: an.fmt(v_, 0)) for k_ in
                                               ("Pronóstico", "Mínimo probable", "Máximo probable")}),
                                            img=documentos.graf_pronostico(pron_inf, f"Pronóstico de {cols_inf['monto']}"))
                                        if pron_inf else None, consejos=consejos_inf, cifras=cifras_inf)
                try:
                    ppt = documentos.a_ppt(cont)
                except ImportError:   # falta la librería python-pptx (se instala sola al abrir la app con iniciar.bat)
                    ppt = None
                ss.docs[nombre] = dict(firma=firma, word=documentos.a_word(cont), pdf=documentos.a_pdf(cont), ppt=ppt)
            st.rerun()
        docs = ss.docs.get(nombre) if listo else None
        b2.download_button("⬇️ Word (.docx)", docs["word"] if docs else b"", f"informe_{nombre}.docx",
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document", width="stretch",
                           disabled=docs is None, type="primary" if docs else "secondary")
        ppt = docs.get("ppt") if docs else None
        b5.download_button("⬇️ PowerPoint (.pptx)", ppt or b"", f"informe_{nombre}.pptx",
                           "application/vnd.openxmlformats-officedocument.presentationml.presentation", width="stretch",
                           disabled=ppt is None, type="primary" if ppt else "secondary")
        b3.download_button("⬇️ PDF", docs["pdf"] if docs else b"", f"informe_{nombre}.pdf", "application/pdf", width="stretch",
                           disabled=docs is None, type="primary" if docs else "secondary")
        md = informe.generar_markdown(nombre, t["fuente"], a, t["bitacora"], t["resumen"], ctx) + "\n\n" + pq.a_markdown(pq_inf)
        b4.download_button("⬇️ Markdown (.md)", md.encode("utf-8"), f"informe_{nombre}.md", "text/markdown", width="stretch")
        st.caption("Word y PowerPoint se pueden editar; el PDF no. Los tres llevan el logo, el color y el área de tu empresa. "
                   "Incluyen portada, KPIs con sello ✔, hallazgos, alertas, pronóstico, recomendaciones para vender más, preguntas "
                   "clave de negocio, comparación entre periodos, gráficos, tablas, cifras verificadas, validación y la "
                   "bitácora de limpieza." + ("" if listo else " Pulsa «Preparar» después de cada cambio."))

# ═════════════════════════════ ENVÍO AUTOMÁTICO POR CORREO ═════════════════════════════
elif pagina == P_ENVIOS:
    encabezado("📬 Envío automático del informe", "El informe llega solo al correo de quien lo necesita: cada día, cada semana o cada mes.")
    cuenta_ = ss.get("usuario")
    conf_ = correo.cargar(cuenta_)
    smtp_ = conf_["smtp"]
    st.info("**Cómo funciona.** 1) Configura una vez el correo que envía. 2) Programa el envío: qué tabla, a quién, cuándo y en qué "
            "formato. Mientras DataCleanboard esté abierto, revisa cada medio minuto si toca enviar; si el computador estaba apagado a esa "
            "hora, lo envía apenas vuelvas a abrir DataCleanboard. Si la tabla está conectada a la nube o a una base de datos, antes de "
            "enviar se actualiza con los datos más nuevos.", icon="ℹ️")
    with st.expander("✉️ 1 · Correo que envía los informes", expanded=not smtp_.get("usuario")):
        prov_ = st.selectbox("Tu correo es de", list(correo.PROVEEDORES), key="env_prov",
                             index=list(correo.PROVEEDORES).index(smtp_.get("proveedor")) if smtp_.get("proveedor") in correo.PROVEEDORES else 0)
        serv_def, puerto_def = correo.PROVEEDORES[prov_]
        with st.form("form_smtp"):
            c1, c2 = st.columns([3, 1])
            servidor_ = c1.text_input("Servidor SMTP", value=smtp_.get("servidor") if smtp_.get("proveedor") == prov_ else serv_def)
            puerto_ = c2.number_input("Puerto", value=int(smtp_.get("puerto") or puerto_def), min_value=1, max_value=65535, step=1)
            c1, c2 = st.columns(2)
            usuario_m = c1.text_input("Correo (usuario)", value=smtp_.get("usuario", ""), placeholder="informes@miempresa.cl")
            clave_m = c2.text_input("Contraseña de aplicación", type="password",
                                    placeholder="(sin cambios)" if smtp_.get("clave") else "")
            nombre_m = st.text_input("Nombre que verán los destinatarios", value=smtp_.get("nombre") or ss.marca.get("empresa") or "DataCleanboard")
            if st.form_submit_button("💾 Guardar correo", type="primary"):
                conf_["smtp"] = dict(proveedor=prov_, servidor=servidor_.strip(), puerto=int(puerto_), usuario=usuario_m.strip(),
                                     remitente=usuario_m.strip(), clave=clave_m or smtp_.get("clave", ""), nombre=nombre_m.strip())
                correo.guardar(cuenta_, conf_)
                ss.mensajes.append("✉️ Correo guardado.")
                st.rerun()
        st.caption("🔑 **Gmail:** activa la verificación en dos pasos y crea una *contraseña de aplicación* en "
                   "myaccount.google.com → Seguridad → Contraseñas de aplicaciones (16 letras). **Outlook / Office 365:** igual, en "
                   "la seguridad de tu cuenta Microsoft (en empresas, TI debe permitir «SMTP autenticado»). La contraseña queda "
                   "guardada solo en este computador, en la carpeta de DataCleanboard de tu cuenta.")
    if not ss.tablas:
        st.markdown("#### 📅 2 · Programar un envío")
        sin_datos()
    else:
        st.markdown("#### 📅 2 · Programar un envío")
        with st.form("form_envio"):
            c1, c2 = st.columns(2)
            tabla_e = c1.selectbox("Informe de la tabla", list(ss.tablas), index=list(ss.tablas).index(ss.activa) if ss.activa in ss.tablas else 0)
            para_e = c2.text_input("Para (separa varios correos con coma)", placeholder="gerencia@miempresa.cl, jefe@miempresa.cl")
            c1, c2, c3 = st.columns(3)
            frec_e = c1.selectbox("Cada cuánto", correo.FRECUENCIAS, index=1)
            dia_sem_e = c2.selectbox("Día (si es semanal)", correo.DIAS_SEMANA)
            dia_mes_e = c2.selectbox("Día del mes (si es mensual)", ["Último día"] + list(range(1, 29)), index=1)
            hora_e = c3.time_input("Hora", value=dt.time(8, 0), step=900)
            formatos_e = st.multiselect("Adjuntar", correo.FORMATOS, default=["PDF"])
            asunto_e = st.text_input("Asunto (opcional)", placeholder="Informe semanal de ventas")
            mensaje_e = st.text_area("Mensaje (opcional)", height=80,
                                     placeholder="Hola equipo: adjunto el informe actualizado de {tabla} al {fecha}.")
            if st.form_submit_button("➕ Programar envío", type="primary"):
                try:
                    if not formatos_e:
                        raise ValueError("Elige al menos un formato para adjuntar.")
                    nuevo_e = correo.nuevo_envio(tabla_e, correo.destinatarios(para_e), frec_e, hora_e.strftime("%H:%M"),
                                                 correo.DIAS_SEMANA.index(dia_sem_e), 0 if dia_mes_e == "Último día" else int(dia_mes_e),
                                                 formatos_e, asunto_e, mensaje_e)
                    conf_["envios"].append(nuevo_e)
                    correo.guardar(cuenta_, conf_)
                    ss.mensajes.append(f"📬 Envío programado: {correo.describir(nuevo_e)}. Próximo: "
                                       f"{correo.proximo(nuevo_e, dt.datetime.now()):%d-%m-%Y %H:%M}.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
    st.markdown(f"#### 📋 Envíos programados ({len(conf_['envios'])})")
    if not conf_["envios"]:
        st.caption("Aún no hay envíos programados.")
    for e_ in list(conf_["envios"]):
        with st.container(border=True):
            a1, a2 = st.columns([4, 2])
            prox_ = correo.proximo(e_, dt.datetime.fromisoformat(e_.get("ultimo_envio") or e_["creado"]))
            a1.markdown(f"**{correo.describir(e_)}**  \n<span style='font-size:.8rem;color:#6b7280'>"
                        + (f"Próximo envío: {max(prox_, dt.datetime.now()):%d-%m-%Y %H:%M}" if e_.get("activo", True) else "En pausa")
                        + (f" · último: {e_['ultimo_envio'][:16].replace('T', ' ')}" if e_.get("ultimo_envio") else "")
                        + "</span>", unsafe_allow_html=True)
            if e_.get("ultimo_error"):
                a1.caption("⚠️ " + e_["ultimo_error"])
            if e_["tabla"] not in ss.tablas:
                a1.caption(f"⚠️ La tabla «{e_['tabla']}» no está abierta: no se enviará hasta que la vuelvas a cargar.")
            b1, b2, b3 = a2.columns(3)
            if b1.button("📨", key=f"env_ya_{e_['id']}", help="Enviar ahora (prueba)", width="stretch",
                         disabled=e_["tabla"] not in ss.tablas or not smtp_.get("usuario")):
                with st.spinner("Armando y enviando el informe…"):
                    ok_, det_ = enviar_informe(e_, smtp_)
                correo.anotar(e_, ok_, det_)
                correo.guardar(cuenta_, conf_)
                ss.mensajes.append(f"📬 Informe enviado a {', '.join(e_['para'])}." if ok_ else f"⚠️ No se pudo enviar: {det_}")
                st.rerun()
            if b2.button("⏸️" if e_.get("activo", True) else "▶️", key=f"env_pausa_{e_['id']}", width="stretch",
                         help="Pausar" if e_.get("activo", True) else "Reanudar"):
                e_["activo"] = not e_.get("activo", True)
                correo.guardar(cuenta_, conf_)
                st.rerun()
            if b3.button("🗑️", key=f"env_borrar_{e_['id']}", help="Eliminar este envío", width="stretch"):
                conf_["envios"] = [x for x in conf_["envios"] if x["id"] != e_["id"]]
                correo.guardar(cuenta_, conf_)
                st.rerun()
            if e_.get("historial"):
                with st.expander(f"Historial ({len(e_['historial'])})"):
                    st.dataframe(pd.DataFrame(list(reversed(e_["historial"])), columns=["Fecha", "Resultado", "Detalle"]),
                                 hide_index=True, width="stretch")

# ═════════════════════════════ USUARIOS Y ACCESOS ═════════════════════════════
elif pagina == P_CUENTAS:
    encabezado("👥 Usuarios y accesos", "Cada persona entra con su usuario y contraseña y ve solo sus propios datos, informes y envíos.")
    yo_ = ss.get("usuario")
    if not cuentas.hay_cuentas():
        st.info("**Hoy DataCleanboard se abre sin contraseña.** Crea la cuenta del administrador para activar el ingreso con usuario y "
                "contraseña. Lo que tienes abierto ahora queda guardado en tu cuenta. Después podrás crear las cuentas de tu equipo.",
                icon="🔓")
        with st.form("form_primer_admin"):
            c1, c2 = st.columns(2)
            u_n = c1.text_input("Usuario", placeholder="jean")
            n_n = c2.text_input("Nombre completo", placeholder="Jean Ostema")
            c1, c2 = st.columns(2)
            k1 = c1.text_input("Contraseña", type="password", help=f"Mínimo {cuentas.MIN_CLAVE} caracteres, con letras y números.")
            k2 = c2.text_input("Repite la contraseña", type="password")
            if st.form_submit_button("🔐 Crear administrador y activar contraseñas", type="primary"):
                try:
                    if k1 != k2:
                        raise ValueError("Las contraseñas no coinciden.")
                    cuentas.crear(u_n, k1, n_n, "admin")
                    biblioteca.mover(_id_navegador(), cuentas.id_sesion(u_n))    # sus datasets guardados pasan a su cuenta
                    entrar_como(u_n, cuentas.abrir_ingreso(u_n))
                    ss.mensajes.append("🔐 Cuentas activadas. Desde ahora DataCleanboard pide usuario y contraseña al abrirse.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
    else:
        yo_d = cuentas.datos_de(yo_) or {}
        with st.expander("🔑 Cambiar mi contraseña"):
            with st.form("form_mi_clave"):
                actual_k = st.text_input("Contraseña actual", type="password")
                c1, c2 = st.columns(2)
                nueva_k = c1.text_input("Contraseña nueva", type="password")
                nueva_k2 = c2.text_input("Repite la nueva", type="password")
                if st.form_submit_button("Cambiar contraseña", type="primary"):
                    try:
                        if not cuentas.verificar(yo_, actual_k)[0]:
                            raise ValueError("La contraseña actual no es correcta.")
                        if nueva_k != nueva_k2:
                            raise ValueError("Las contraseñas nuevas no coinciden.")
                        cuentas.cambiar_clave(yo_, nueva_k)
                        entrar_como(yo_, cuentas.abrir_ingreso(yo_))
                        ss.mensajes.append("🔑 Contraseña cambiada. Se cerraron tus sesiones en otros navegadores.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
        if not cuentas.es_admin(yo_):
            st.caption("Solo un administrador puede crear o cambiar otras cuentas.")
        else:
            st.markdown("#### ➕ Crear una cuenta")
            with st.form("form_nueva_cuenta", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                u_n = c1.text_input("Usuario", placeholder="maria.perez")
                n_n = c2.text_input("Nombre completo")
                r_n = c3.selectbox("Rol", list(cuentas.ROLES), index=list(cuentas.ROLES).index("usuario"), format_func=cuentas.ROLES.get)
                c1, c2 = st.columns(2)
                k_n = c1.text_input("Contraseña inicial", type="password", help="Entrégasela a la persona; puede cambiarla al entrar.")
                m_n = c2.text_input("Correo (opcional)")
                if st.form_submit_button("Crear cuenta", type="primary"):
                    try:
                        cuentas.crear(u_n, k_n, n_n, r_n, m_n)
                        ss.mensajes.append(f"👤 Cuenta «{cuentas.normalizar(u_n)}» creada.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            st.markdown("#### 👥 Cuentas")
            lista_ = cuentas.listar()
            st.dataframe(pd.DataFrame([{"Usuario": x["usuario"], "Nombre": x.get("nombre"), "Rol": cuentas.ROLES.get(x.get("rol")),
                                        "Activa": "Sí" if x.get("activo", True) else "No", "Correo": x.get("correo") or "",
                                        "Último ingreso": (x.get("ultimo_ingreso") or "—")[:16].replace("T", " ")} for x in lista_]),
                         hide_index=True, width="stretch")
            with st.container(border=True):
                st.markdown("**Administrar una cuenta**")
                c1, c2 = st.columns([1, 2])
                sel_u = c1.selectbox("Cuenta", [x["usuario"] for x in lista_], key="cta_sel")
                d_u = cuentas.datos_de(sel_u) or {}
                with c2:
                    k_r = st.text_input("Nueva contraseña", type="password", key=f"cta_clave_{sel_u}")
                b1, b2, b3, b4 = st.columns(4)
                try:
                    if b1.button("🔑 Asignar contraseña", key="cta_btn_clave", width="stretch", disabled=not k_r):
                        cuentas.cambiar_clave(sel_u, k_r)
                        ss.mensajes.append(f"🔑 Nueva contraseña para «{sel_u}».")
                        st.rerun()
                    otro_rol = "usuario" if d_u.get("rol") == "admin" else "admin"
                    if b2.button(f"Hacer {cuentas.ROLES[otro_rol].lower()}", key="cta_btn_rol", width="stretch"):
                        cuentas.actualizar(sel_u, rol=otro_rol)
                        st.rerun()
                    if b3.button("⏸️ Desactivar" if d_u.get("activo", True) else "▶️ Activar", key="cta_btn_act", width="stretch",
                                 disabled=sel_u == yo_):
                        cuentas.actualizar(sel_u, activo=not d_u.get("activo", True))
                        st.rerun()
                    if b4.button("🗑️ Eliminar", key="cta_btn_borrar", width="stretch", disabled=sel_u == yo_):
                        cuentas.eliminar(sel_u)
                        sesion.borrar(cuentas.id_sesion(sel_u))
                        biblioteca.eliminar_todo(cuentas.id_sesion(sel_u))
                        ss.mensajes.append(f"🗑️ Cuenta «{sel_u}» eliminada junto con sus datos guardados.")
                        st.rerun()
                except ValueError as e:
                    st.error(str(e))
    with st.expander("❓ Cómo funcionan las cuentas"):
        st.markdown(
            "- **Sin cuentas** (como viene DataCleanboard), la app se abre directo, sin contraseña.\n"
            "- **Al crear el administrador**, DataCleanboard pide usuario y contraseña cada vez que se abre en un navegador nuevo. "
            f"El ingreso se recuerda {cuentas.DIAS_INGRESO} días en ese navegador o hasta pulsar **Salir**.\n"
            "- **Cada cuenta tiene sus datos aparte:** archivos cargados, limpieza, dashboard, conexiones a la nube o a bases de datos "
            "y envíos por correo. Una persona no ve lo de otra.\n"
            "- **El administrador** crea cuentas, asigna contraseñas nuevas, desactiva o elimina cuentas. Siempre queda al menos "
            "un administrador.\n"
            f"- **Seguridad:** las contraseñas se guardan cifradas (huella PBKDF2), nunca en texto. Tras {cuentas.MAX_INTENTOS} "
            f"intentos fallidos la cuenta se bloquea {cuentas.BLOQUEO_MIN} minutos.\n"
            f"- Todo queda en este computador, en la carpeta `{cuentas.carpeta_datos()}`.")

# ═════════════════════════════ PRONÓSTICO ═════════════════════════════
elif pagina == P_PRONOSTICO:
    encabezado("🔮 Pronóstico", "Cuánto se espera en los próximos meses (por ejemplo, las ventas). La app prueba varios métodos, "
                               "esconde los últimos meses para ver cuál acierta mejor y usa ese.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_pron")
    cols_p = selector_negocio(nombre, "pron")
    if not cols_p["fecha"]:
        st.warning("Esta tabla no tiene una columna de fecha. El pronóstico necesita fechas para saber cómo cambian los "
                   "números mes a mes.")
        st.stop()
    o1, o2, o3 = st.columns([1, 1, 1.4])
    meses_p = o1.slider("Meses a pronosticar", 1, 12, 3, key=f"pron_meses_{nombre}")
    calculo_p = o2.selectbox("Cálculo", ["Suma", "Promedio", "Cantidad de registros"], key=f"pron_calc_{nombre}",
                             help="Suma: ventas del mes. Promedio: monto promedio por registro. Cantidad: número de ventas.")
    metodos_p = ["✨ Automático (el que mejor acierta)"] + list(pr.METODOS)
    metodo_p = o3.selectbox("Método", metodos_p, key=f"pron_met_{nombre}")
    res_p, nota_p = pronostico_de(nombre, cols_p, meses_p, None if metodo_p.startswith("✨") else metodo_p, calculo_p)
    if not res_p:
        st.info(f"Hacen falta al menos {pr.MIN_MESES} meses de datos para pronosticar con confianza.")
        st.stop()
    ss.setdefault("pron_visto", {})[nombre] = True
    que_p = cols_p["monto"] if calculo_p != "Cantidad de registros" and cols_p["monto"] else "registros"
    color_conf = {"alta": "#13794a", "media": "#946200", "baja": "#b42324"}[res_p["confianza"]]
    fila_kpis([(an.fmt(res_p["pronostico"][0], 0), f"Esperado en {pr.nombre_mes(res_p['futuro'][0])}",
                f"entre {an.fmt(res_p['bajo'][0], 0)} y {an.fmt(res_p['alto'][0], 0)}"),
               (an.fmt(float(np.sum(res_p["pronostico"])), 0), f"Total próximos {meses_p} meses"),
               (res_p["confianza"].capitalize(), "Confiabilidad", f"error al probar: {an.pct(res_p['error'])}"),
               (str(len(res_p["historia"])), "Meses de historia")])
    st.plotly_chart(pr.figura(res_p, f"{calculo_p} de {que_p} por mes y pronóstico", que_p, 420), width="stretch")
    p1, p2 = st.columns([3, 2], gap="large")
    with p1:
        st.markdown("##### 📝 En palabras simples")
        st.markdown(f'<div class="tarjeta" style="border-left:8px solid {color_conf};padding:10px 16px">'
                    + "<br><br>".join(lectura_md(x) for x in pr.texto(res_p, que_p)) + "</div>", unsafe_allow_html=True)
        if nota_p:
            st.caption("ℹ️ " + nota_p)
    with p2:
        st.markdown("##### 📅 Mes a mes")
        st.dataframe(res_p["tabla"], hide_index=True, width="stretch")
        st.download_button("⬇️ Descargar pronóstico (Excel)", excel_bytes({"Pronóstico": res_p["tabla"],
                           "Historia": res_p["historia"].rename(que_p).rename_axis("Mes").reset_index().astype({"Mes": str})}),
                           f"pronostico_{nombre}.xlsx", width="stretch")
    with st.expander("🔬 Cómo se eligió el método (prueba con meses escondidos)"):
        st.caption(f"Se escondieron los últimos {res_p['meses_prueba']} meses, cada método los pronosticó sin verlos y se midió "
                   "cuánto se equivocó (error = diferencia total ÷ valor real). Gana el de menor error.")
        st.dataframe(pd.DataFrame([{"Método": r_["metodo"], "Error al probar": an.pct(r_["error"]),
                                    "Elegido": "✔" if r_["metodo"] == res_p["metodo"] else ""} for r_ in res_p["pruebas"]]),
                     hide_index=True, width="stretch")
    if cols_p.get("segmento"):
        with st.expander(f"🗂️ Pronóstico por {cols_p['segmento']} (próximo mes)"):
            df_p = ss.tablas[nombre]["limpia"]
            filas_p = []
            for v_ in df_p[cols_p["segmento"]].dropna().astype(str).value_counts().index[:15]:
                sub_ = df_p[df_p[cols_p["segmento"]].astype(str) == v_]
                r_, _ = _pron_cache(sub_[[cols_p["fecha"]] + ([cols_p["monto"]] if cols_p["monto"] else [])], cols_p["fecha"],
                                    cols_p["monto"], calculo_p if cols_p["monto"] else "Cantidad de registros", 1, None)
                if r_:
                    filas_p.append({cols_p["segmento"]: v_, "Último mes": float(r_["historia"].iloc[-1]),
                                    "Próximo mes": float(r_["pronostico"][0]),
                                    "Cambio": an.pct(r_["pronostico"][0] / r_["historia"].iloc[-1] - 1) if r_["historia"].iloc[-1] else "—",
                                    "Confiabilidad": r_["confianza"]})
            if filas_p:
                st.dataframe(pd.DataFrame(filas_p), hide_index=True, width="stretch")
            else:
                st.caption("Los grupos no tienen suficientes meses de historia.")
    st.caption("El pronóstico es una estimación basada en el pasado: no sabe de promociones, cambios de precio ni eventos "
               "nuevos. Úsalo para planificar (stock, metas, caja), no como cifra verificada.")

# ═════════════════════════════ RECOMENDACIONES ═════════════════════════════
elif pagina == P_CONSEJOS:
    encabezado("🎯 Recomendaciones para vender más", "Consejos concretos sacados de tus datos: qué hacer este mes, el próximo "
                                                     "y el próximo año. Cada uno dice por qué, qué hacer y cuánto podría aportar.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_consejos")
    selector_negocio(nombre, "rec")
    alertas_c, consejos_c = alertas_y_consejos(nombre)
    ss.setdefault("consejos_visto", {})[nombre] = True
    n_alta = sum(r_["prioridad"] == "Alta" for r_ in consejos_c)
    fila_kpis([(str(len(consejos_c)), "Recomendaciones"), (str(n_alta), "De prioridad alta"),
               (str(sum(r_["plazo"] == "Este mes" for r_ in consejos_c)), "Para este mes"),
               (str(sum(a_["nivel"] == "rojo" for a_ in alertas_c)), "Alertas rojas")])
    st.write("")
    areas_c = sorted({r_["area"] for r_ in consejos_c})
    f1, f2 = st.columns([2, 1])
    ver_areas = f1.multiselect("Mostrar áreas", areas_c, default=areas_c, key=f"rec_areas_{nombre}")
    ver_plazo = f2.selectbox("Cuándo", ["Todas", "Este mes", "Próximo mes", "Próximo año"], key=f"rec_plazo_{nombre}")
    lista_c = [r_ for r_ in consejos_c if r_["area"] in ver_areas and (ver_plazo == "Todas" or r_["plazo"] == ver_plazo
                                                                         or (ver_plazo == "Próximo año" and r_["plazo"].startswith("Antes")))]
    for i_, r_ in enumerate(lista_c, 1):
        mostrar_consejo(i_, r_)
    if not lista_c:
        st.info("No hay recomendaciones con esos filtros.")
    with st.expander(f"🚨 Alertas que originan estas recomendaciones ({len(alertas_c)})"):
        mostrar_alertas(alertas_c)
    st.markdown("#### 📥 Descargar las recomendaciones")
    marca_c = dict(logo=base64.b64decode(ss.marca["logo"]) if ss.marca.get("logo") else None, color=ss.marca.get("color"),
                   area=ss.marca.get("area", ""))
    tit_c = f"Recomendaciones para vender más · {nombre}"
    sub_c = (f"{ss.marca.get('empresa', '') + ' · ' if ss.marca.get('empresa') else ''}Fuente: {ss.tablas[nombre]['fuente']} · "
             f"generado el {pd.Timestamp.now():%d-%m-%Y %H:%M}")
    d1, d2, d3 = st.columns(3)
    d1.download_button("⬇️ PDF", data=lambda: rc.a_pdf(consejos_c, tit_c, sub_c, marca_c), file_name=f"recomendaciones_{nombre}.pdf",
                       mime="application/pdf", type="primary", width="stretch", key=f"rec_pdf_{nombre}")
    d2.download_button("⬇️ Word (.docx)", data=lambda: rc.a_word(consejos_c, tit_c, sub_c, marca_c),
                       file_name=f"recomendaciones_{nombre}.docx", width="stretch", key=f"rec_docx_{nombre}",
                       mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    d3.download_button("⬇️ Markdown (.md)", rc.a_markdown(consejos_c, tit_c).encode("utf-8"), f"recomendaciones_{nombre}.md",
                       "text/markdown", width="stretch", key=f"rec_md_{nombre}")
    st.caption("Las recomendaciones también van en el informe (Word, PDF y PowerPoint). Se calculan solo con tus datos, "
               "sin IA: muestran dónde está la oportunidad, la decisión es tuya.")

# ═════════════════════════════ CIERRE DE MES ═════════════════════════════
elif pagina == P_CIERRE:
    encabezado("📅 Cierre de mes en 5 minutos", "Elige el mes y la app revisa todo: total verificado, comparación con el mes "
                                                "anterior y el año pasado, quién sube y quién baja, clientes que dejaron de "
                                                "comprar, alertas y pronóstico. Descarga el paquete para gerencia.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    nombre = selector_tabla("sel_cierre")
    cols_c = selector_negocio(nombre, "cie")
    if not (cols_c["fecha"] and cols_c["monto"]):
        st.warning("Para cerrar el mes la tabla necesita una columna de fecha y una de montos. Elígelas arriba.")
        st.stop()
    t = ss.tablas[nombre]
    df = t["limpia"]
    meses_c = cierre.meses(df, cols_c["fecha"])
    if not meses_c:
        st.warning("La columna de fecha no tiene fechas válidas.")
        st.stop()
    sugerido = al.ultimo_mes_completo(df, cols_c["fecha"])
    mes_c = st.selectbox("Mes a cerrar", meses_c, index=meses_c.index(sugerido) if sugerido in meses_c else 0,
                         format_func=lambda p_: pr.nombre_mes(p_).capitalize(), key=f"cie_mes_{nombre}")
    c_ = cierre.calcular(df, nombre, cols_c["fecha"], cols_c["monto"], mes_c, cols_c["segmento"], cols_c["cliente"], t["resumen"])
    ss.setdefault("cierre_visto", {})[nombre] = True
    pasos_html = "".join(f'<span class="p {"hecho" if ok_ else ""}" title="{det_}">{"✓" if ok_ else "⚠"} {p_}'
                         f'{" · " + det_ if det_ else ""}</span>' for p_, ok_, det_ in c_["pasos"])
    st.markdown(f'<div class="flujo">{pasos_html}</div>', unsafe_allow_html=True)
    st.caption(f"⏱️ Revisado en {c_['segundos']:.1f} segundos.")

    def _var_txt(v_):
        return "—" if v_ is None else ("+" if v_ >= 0 else "−") + an.pct(abs(v_))
    fila_kpis([(c_["total"]["texto"] + (" ✔" if c_["total"]["ok"] else " ⚠"), f"Total de {cols_c['monto']} · {c_['nombre_mes']}",
                f"código {c_['total']['codigo']}"),
               (_var_txt(c_["var_mes"]), "vs. mes anterior", f"{pr.nombre_mes(mes_c - 1)}: {c_['anterior']['texto']}"),
               (_var_txt(c_["var_anio"]), "vs. mismo mes del año pasado", f"{pr.nombre_mes(mes_c - 12)}: {c_['anio_ant']['texto']}"),
               (c_["registros"]["texto"] + " ✔", "Registros del mes", f"promedio {c_['promedio']['texto']}")])
    st.write("")
    k1, k2 = st.columns([3, 2], gap="large")
    with k1:
        st.markdown("##### 📝 Resumen del cierre")
        st.markdown("\n".join(f"- {x}" for x in cierre.resumen_texto(c_)))
        st.markdown("##### 🚨 Alertas del mes")
        mostrar_alertas(c_["alertas"])
    with k2:
        if c_["por_segmento"] is not None:
            st.markdown(f"##### 🗂️ Por {cols_c['segmento']}")
            ps_ = c_["por_segmento"].copy()
            ps_["Variación %"] = ps_["Variación %"].map(lambda v_: an.pct(v_) if v_ is not None and not pd.isna(v_) else "—")
            ps_["Participación"] = ps_["Participación"].map(lambda v_: an.pct(v_) if not pd.isna(v_) else "—")
            st.dataframe(ps_, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(ps_)))
        if c_["top_clientes"] is not None and len(c_["top_clientes"]):
            st.markdown("##### 👤 Principales clientes del mes")
            st.dataframe(c_["top_clientes"], hide_index=True, width="stretch", height=min(390, 38 + 35 * len(c_["top_clientes"])))
    if c_["pronostico"]:
        st.plotly_chart(pr.figura(c_["pronostico"], f"Historia hasta {c_['nombre_mes']} y pronóstico", cols_c["monto"], 320),
                        width="stretch")
    with st.expander("✔ Cifras verificadas (cómo se comprobó cada número)"):
        st.caption("Cada cifra se calculó dos veces por caminos independientes: con la app y con una consulta SQL de control. "
                   "Si coinciden lleva ✔. El código de verificación cambia si alguien modifica el número después.")
        st.dataframe(cifras.tabla(c_["cifras"]), hide_index=True, width="stretch")
    st.markdown("#### 📦 Paquete de cierre para gerencia")
    marca_cie = dict(logo=base64.b64decode(ss.marca["logo"]) if ss.marca.get("logo") else None, color=ss.marca.get("color"),
                     area=ss.marca.get("area", ""))
    f_c = pd.to_datetime(df[cols_c["fecha"]], errors="coerce").dt.to_period("M")
    df_mes_c = df[f_c == mes_c]
    base_n = f"cierre_{nombre}_{mes_c}"
    # Lo de la sesión se lee aquí: Streamlit arma las descargas en otro hilo, donde `ss` ya no existe
    marca_s, empresa_c = dict(ss.marca), ss.marca.get("empresa", "")
    _, cons_cie = alertas_y_consejos(nombre)

    def _paquete():
        pdf_ = cierre.pdf(c_, marca_cie, empresa_c)
        xls_ = cierre.excel(c_, df_mes_c)
        figs_ = [pr.figura(c_["pronostico"], "Pronóstico", cols_c["monto"], 340)] if c_["pronostico"] else []
        html_ = tablero_html.armar(f"Cierre de {c_['nombre_mes']} · {nombre}", f"Fuente: {t['fuente']}",
                                   [(c_["total"]["texto"] + " ✔", f"Total de {cols_c['monto']}"),
                                    (_var_txt(c_["var_mes"]), "vs. mes anterior"),
                                    (_var_txt(c_["var_anio"]), "vs. mismo mes año pasado"),
                                    (c_["registros"]["texto"] + " ✔", "Registros")],
                                   [(None, f_) for f_ in figs_], c_["alertas"], cierre.resumen_texto(c_), marca_s,
                                   f"Tabla «{nombre}» · cierre generado el {c_['generado']}", c_["cifras"]).encode("utf-8")
        return cierre.paquete({f"{base_n}.pdf": pdf_, f"{base_n}.xlsx": xls_, f"{base_n}_dashboard.html": html_,
                               f"{base_n}_recomendaciones.pdf": rc.a_pdf(cons_cie, f"Recomendaciones · {c_['nombre_mes']}",
                                                                          "", marca_cie)})
    b1, b2, b3 = st.columns(3)
    b1.download_button("📦 Descargar todo (ZIP)", data=_paquete, file_name=f"{base_n}.zip", mime="application/zip",
                       type="primary", width="stretch", key=f"cie_zip_{nombre}")
    b2.download_button("⬇️ Solo el PDF", data=lambda: cierre.pdf(c_, marca_cie, empresa_c),
                       file_name=f"{base_n}.pdf", mime="application/pdf", width="stretch", key=f"cie_pdf_{nombre}")
    b3.download_button("⬇️ Solo el Excel", data=lambda: cierre.excel(c_, df_mes_c), file_name=f"{base_n}.xlsx",
                       width="stretch", key=f"cie_xls_{nombre}")
    st.caption("El ZIP trae: PDF de 1-2 páginas para gerencia, Excel con el resumen, las cifras verificadas, el detalle por "
               "grupo, los clientes, las alertas, el pronóstico y las filas del mes, el dashboard en un archivo y las "
               "recomendaciones.")

# ═════════════════════════════ CHILE ═════════════════════════════
elif pagina == P_CHILE:
    encabezado("🇨🇱 Chile: RUT, pesos, UF, regiones y SII", "Herramientas para datos de empresas chilenas. Esta página aparece "
                                                           "solo cuando un archivo trae RUT, regiones de Chile o el Registro "
                                                           "de Compras y Ventas del SII.")
    chilenas = tablas_chilenas()
    if not chilenas:
        st.info("Ninguno de tus archivos trae RUT, regiones de Chile ni el registro del SII.")
        st.stop()
    nombre = st.selectbox("Archivo / tabla", chilenas, index=chilenas.index(ss.activa) if ss.activa in chilenas else 0,
                          key="sel_chile")
    ss.activa = nombre
    t = ss.tablas[nombre]
    df = t["limpia"]
    dc_ = datos_chile(nombre)
    ruts_, regs_, es_sii = dc_["rut"], dc_["region"], dc_["sii"]
    claves_ = (["sii"] if es_sii else []) + (["rut"] if ruts_ else []) + ["uf"] + (["reg"] if regs_ else [])
    nombres_ = {"sii": "🧾 Boletas y facturas (SII)", "rut": "🪪 RUT", "uf": "💲 Pesos y UF", "reg": "🗺️ Regiones"}
    pestanas = dict(zip(claves_, st.tabs([nombres_[k_] for k_ in claves_])))
    if "sii" in pestanas:
        with pestanas["sii"]:
            if not es_sii:
                st.info("Esta tabla no parece un Registro de Compras y Ventas (RCV) del SII. Descárgalo en sii.cl → Servicios online → "
                        "Factura electrónica → Registro de Compras y Ventas → Descargar detalles, y cárgalo en Inicio. "
                        "Debe traer columnas como «Tipo Doc», «Rut cliente», «Folio», «Monto Neto», «Monto IVA» y «Monto total».")
            else:
                r_sii = chile.revisar_sii(df)
                tot_ = r_sii["totales"]
                fila_kpis([(f"{tot_['documentos']:,}".replace(",", "."), "Documentos"), (chile.clp(tot_["neto"]), "Neto"),
                           (chile.clp(tot_["iva"]), "IVA débito (19 %)"), (chile.clp(tot_["total"]), "Total"),
                           (str(tot_["notas_credito"]), "Notas de crédito (restan)")])
                st.write("")
                problemas_ = sum(o_["n"] for o_ in r_sii["observaciones"])
                if problemas_:
                    st.warning(f"Se encontraron {problemas_} documento(s) para revisar antes de declarar.")
                else:
                    st.success("Todo cuadra: IVA, totales, RUT y folios.")
                st.dataframe(pd.DataFrame([{"Revisión": o_["regla"], "Documentos": o_["n"], "Qué significa": o_["detalle"],
                                            "Estado": "✔" if o_["n"] == 0 else "⚠ Revisar"} for o_ in r_sii["observaciones"]]),
                             hide_index=True, width="stretch")
                if len(r_sii["problemas"]):
                    with st.expander(f"Ver los {len(r_sii['problemas'])} documento(s) con problemas"):
                        st.dataframe(r_sii["problemas"], hide_index=True, width="stretch")
                s1, s2 = st.columns(2, gap="medium")
                with s1:
                    st.markdown("##### Por tipo de documento")
                    pt_ = r_sii["por_tipo"].copy()
                    for k_ in ("Neto", "IVA", "Exento", "Total"):
                        pt_[k_] = pt_[k_].map(chile.clp)
                    st.dataframe(pt_, hide_index=True, width="stretch")
                with s2:
                    if r_sii["por_mes"] is not None:
                        pm_ = r_sii["por_mes"]
                        st.plotly_chart(gr.barras_segmento(pm_.rename(columns={"Mes": "mes"}), "mes", "Total", pm_["Total"].mean(),
                                                           "Total facturado por mes (con IVA, menos notas de crédito)",
                                                           {m_: gr.AZUL for m_ in pm_["Mes"]}), width="stretch")
                hojas_ = {"Resumen por tipo": r_sii["por_tipo"], "Revisión": pd.DataFrame(r_sii["observaciones"]),
                          "Documentos a revisar": r_sii["problemas"]}
                if r_sii["por_mes"] is not None:
                    hojas_["Por mes"] = r_sii["por_mes"]
                st.download_button("⬇️ Descargar revisión SII (Excel)", excel_bytes(hojas_), f"revision_sii_{nombre}.xlsx",
                                   width="stretch")
                st.caption("Revisa: IVA = 19 % del neto (salvo documentos exentos), neto + IVA + exento = total, dígito verificador "
                           "del RUT (las boletas a público con 66.666.666-6 no se marcan), y folios repetidos. Las notas de crédito "
                           "(tipo 61) se restan. Es una ayuda para revisar: la declaración la hace tu contador.")
    if "rut" in pestanas:
        with pestanas["rut"]:
            if not ruts_:
                st.info("No se encontró una columna con RUT (formato 12.345.678-5 o 12345678-5).")
            for c_r in ruts_:
                rr_ = chile.revisar_ruts(df[c_r])
                st.markdown(f"**{c_r}**: {rr_['validos']:,} válidos · {rr_['invalidos']:,} con dígito verificador incorrecto · "
                            f"{rr_['vacios']:,} vacíos".replace(",", "."))
                if rr_["ejemplos"]:
                    st.caption("RUT inválidos: " + ", ".join(map(str, rr_["ejemplos"][:12])))
            st.markdown("**Probar un RUT**")
            rut_p = st.text_input("RUT", placeholder="12.345.678-5", key="chile_rut_prueba", label_visibility="collapsed")
            if rut_p:
                if chile.valido(rut_p):
                    st.success(f"✔ {chile.formatear(rut_p)} es válido.")
                elif chile.partes(rut_p):
                    st.error(f"✘ El dígito verificador correcto es {chile.dv(chile.partes(rut_p)[0])}.")
                else:
                    st.error("✘ No tiene formato de RUT.")
    if "uf" in pestanas:
        with pestanas["uf"]:
            st.caption("La UF cambia todos los días. Escribe el valor o tráelo de internet (mindicador.cl publica el valor del "
                       "Banco Central). Si no hay internet, se usa el que escribas.")
            u1, u2 = st.columns([1, 1])
            ss.setdefault("valor_uf", 39500.0)
            if u2.button("🌐 Traer la UF de hoy", width="stretch"):
                r_uf = chile.uf_del_dia()
                if r_uf:
                    ss.valor_uf = r_uf[0]
                    st.success(f"UF del {r_uf[1]}: {chile.clp(r_uf[0])}")
                else:
                    st.warning("No se pudo conectar. Escribe el valor a mano.")
            valor_uf = u1.number_input("Valor de la UF (pesos)", min_value=1.0, step=1.0, key="valor_uf")
            montos_c = an.metricas(df)
            sel_uf = st.multiselect("Montos en pesos para pasar a UF", montos_c,
                                    default=[m_ for m_ in montos_c if al._MONTOS[0].search(m_) or "monto" in m_.lower()][:2],
                                    key=f"chile_uf_{nombre}")
            if sel_uf:
                vista_ = pd.DataFrame({**{f"{m_} (CLP)": df[m_].head(10).map(chile.clp) for m_ in sel_uf},
                                       **{f"{m_} (UF)": chile.a_uf(df[m_].head(10), valor_uf).map(chile.uf_txt) for m_ in sel_uf}})
                st.dataframe(vista_, hide_index=True, width="stretch")
                st.caption(f"Total: " + " · ".join(f"{m_}: {chile.clp(df[m_].sum())} = {chile.uf_txt(df[m_].sum() / valor_uf)}"
                                                   for m_ in sel_uf))
    if "reg" in pestanas:
        with pestanas["reg"]:
            if not regs_:
                st.info("No se encontró una columna con regiones de Chile.")
            else:
                c_reg = st.selectbox("Columna de región", regs_, key=f"chile_reg_{nombre}")
                ofi_ = df[c_reg].map(chile.region)
                no_ = df[c_reg][ofi_.isna() & df[c_reg].notna()].astype(str).unique()
                ms_r = an.metricas(df)
                med_r = st.selectbox("Qué sumar", ["Número de registros"] + ms_r, index=1 if ms_r else 0, key=f"chile_regm_{nombre}")
                g_r = (df.assign(_r=ofi_).groupby("_r")[med_r].sum() if med_r != "Número de registros"
                       else df.assign(_r=ofi_).groupby("_r").size())
                g_r = g_r.sort_index(key=lambda i_: i_.map(chile.orden_region))
                st.plotly_chart(gr.barras_h(list(g_r.index), list(g_r.values), f"{med_r} por región (de norte a sur)",
                                            formato="%{x:,.0f}", alto=max(320, 30 * len(g_r))), width="stretch")
                if len(no_):
                    st.caption("No reconocidas: " + ", ".join(no_[:15]))
    st.divider()
    st.markdown("#### ✅ Aplicar los arreglos a una tabla nueva")
    st.caption("Crea una copia de la tabla con: RUT con formato y columna «válido», región con nombre oficial y montos en UF. "
               "La tabla original no cambia.")
    if st.button("Crear tabla con formato chileno", type="primary", key=f"chile_aplicar_{nombre}",
                 disabled=not (ruts_ or regs_ or ss.get(f"chile_uf_{nombre}"))):
        nuevo_df = chile.arreglar(df, ruts_, regs_, ss.get(f"chile_uf_{nombre}") or [], ss.get("valor_uf"))
        nuevos_ = agregar_tablas([dict(nombre=f"{nombre}_cl", df=nuevo_df, fuente=t["fuente"], detalle="formato chileno",
                                       sin_plantilla=True)])
        ss.mensajes.append(f"🇨🇱 Tabla «{nuevos_[0]}» creada con formato chileno.")
        st.rerun()

# ═════════════════════════════ DASHBOARD ═════════════════════════════
elif pagina == P_LICENCIA:
    encabezado("🔑 Licencia y planes", "Estado de tu licencia, prueba gratis, planes y precios por empresa.")
    comercial.pagina_licencia()

elif pagina == P_SOPORTE:
    encabezado("🛟 Ayuda y privacidad", "Cómo DataCleanboard cuida tus datos, dónde descargar la última versión y cómo contactarnos.")
    comercial.pagina_soporte(manual=lambda: botones_manual("ayuda"))

elif pagina == P_DASHBOARD:
    encabezado("📊 Dashboard", "Los gráficos se arman solos al cargar los datos. Cambia el tipo de cada gráfico, agrega los tuyos "
                               "y descárgalo como un solo archivo para compartirlo.")
    if not ss.tablas:
        sin_datos()
        st.stop()
    ss["_captura"] = []
    zona_descarga = st.container()

    # Resumen de todos los archivos
    filas = []
    for n, t in ss.tablas.items():
        q = an.calidad(t["resumen"], t["limpia"], an.metricas(t["limpia"]))
        filas.append({"Tabla": n, "Fuente": t["fuente"], "Filas": len(t["limpia"]), "Columnas": t["limpia"].shape[1],
                      "Completitud original": q["completitud"], "Duplicados eliminados": t["resumen"]["antes"]["duplicados"],
                      "Calidad /100": round(q["indice"])})
    resumen_todas = pd.DataFrame(filas)
    with st.expander(f"🗂️ Todos tus archivos ({len(resumen_todas)})", expanded=len(resumen_todas) > 1):
        fila_kpis([(str(len(resumen_todas)), "Tablas cargadas"), (an.fmt(int(resumen_todas["Filas"].sum())), "Filas en total"),
                   (an.fmt(int(resumen_todas["Duplicados eliminados"].sum())), "Duplicados eliminados"),
                   (f"{resumen_todas['Calidad /100'].mean():.0f}", "Calidad promedio /100")])
        st.dataframe(resumen_todas, hide_index=True, width="stretch",
                     column_config={"Completitud original": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                                    "Calidad /100": st.column_config.ProgressColumn(format="%d", min_value=0, max_value=100)})

    # Controles
    nombre = ss.activa if ss.activa in ss.tablas else next(iter(ss.tablas))
    t = ss.tablas[nombre]
    df_full = t["limpia"]
    kp_d = kpi_principal(nombre)
    if kp_d:
        sube = kp_d["var"] is not None and kp_d["var"] >= 0
        st.markdown(f'<div class="tarjeta" style="border-left:8px solid {"#13794a" if sube else "#b42324"};padding:10px 16px">'
                    + (f'🎯 <b>Decisión:</b> {lectura_md(kp_d["decision"])}<br>' if kp_d["decision"] else "")
                    + f'<b>{kp_d["metrica"]["nombre"]} {kp_d["actual"]}: {an.fmt(kp_d["v_actual"])}</b> · línea base {kp_d["base"]}: '
                    f'{an.fmt(kp_d["v_base"])} · <b style="color:{"#13794a" if sube else "#b42324"}">'
                    + ((("+" if sube else "−") + an.pct(abs(kp_d["var"]))) if kp_d["var"] is not None else "—")
                    + f'</b> <span style="font-size:.8rem;color:#6b7280">(dueño: {kp_d["metrica"]["dueno"]} · '
                    f'v{kp_d["metrica"]["version"]})</span></div>', unsafe_allow_html=True)
    cands = an.candidatas_segmento(df_full)
    auto = an.mejor_segmento(df_full)
    ms_all = an.metricas(df_full)
    # El país siempre se puede elegir en «Segmentar por», aunque tenga más de 12 valores
    geo = mapas.detectar(df_full)
    col_pais = geo["pais"]
    if col_pais and col_pais not in cands:
        cands = cands + [col_pais]
    k = f"dash_{nombre}"
    if st.session_state.get(f"{k}_reset"):
        for sub in ("seg", "filtro", "met"):
            st.session_state.pop(f"{k}_{sub}", None)
        st.session_state[f"{k}_reset"] = False
    with st.container(border=True):
        c0, c1, c2, c3, c4 = st.columns([1.3, 1.2, 1.1, 1.4, 0.9])
        with c0:
            nombre_sel = st.selectbox("Archivo / tabla", list(ss.tablas), index=list(ss.tablas).index(nombre))
            if nombre_sel != nombre:
                ss.activa = nombre_sel
                st.rerun()
        segs = ["(ninguno)"] + cands
        seg = c1.selectbox("Segmentar por", segs, index=segs.index(auto) if auto in segs else 0, key=f"{k}_seg",
                           format_func=lambda c: f"🌍 {c} (país)" if c == col_pais else c)
        seg = None if seg == "(ninguno)" else seg
        valores_seg = ["Todos"] + (sorted(df_full[seg].dropna().astype(str).unique()) if seg else [])
        filtro = c2.selectbox("Filtro", valores_seg, key=f"{k}_filtro")
        ms_validas = [m for m in ms_all if m != seg]
        a_full = analisis_de(nombre, seg)
        met_def = a_full["tabla"]["Métrica"].iloc[0] if not a_full["tabla"].empty else (ms_validas[0] if ms_validas else None)
        met = c3.selectbox("Métrica", ms_validas, index=ms_validas.index(met_def) if met_def in ms_validas else 0,
                           key=f"{k}_met") if ms_validas else None
        c4.write("")
        c4.write("")
        if c4.button("↺ Restablecer", width="stretch"):
            st.session_state[f"{k}_reset"] = True
            st.rerun()

    df = df_full if (not seg or filtro == "Todos") else df_full[df_full[seg].astype(str) == filtro]
    q = an.calidad(t["resumen"], df_full, ms_validas)
    muchos_seg = bool(seg) and df_full[seg].nunique() > len(gr.SERIES)
    # Con muchos grupos (p. ej. países) no alcanzan los colores: todas las barras van en azul
    colores = ({str(v): gr.AZUL for v in df_full[seg].dropna().unique()} if muchos_seg
               else gr.colores_para(df_full[seg]) if seg else {})

    alertas_d, _ = alertas_y_consejos(nombre)
    cols_neg = columnas_negocio(nombre)
    req_d = modo_req(nombre)
    if req_d:
        res_d = requerimiento_resuelto(nombre)
        with st.container(border=True):
            h1_, h2_ = st.columns([4, 1.2], vertical_alignment="center")
            h1_.markdown(f"##### 📝 Dashboard según el requerimiento · {len(res_d['tareas'])} pedidos")
            h1_.caption("Muestra solo lo que pidió tu jefe. Para volver al dashboard completo, elige «⚡ Automático» en «Requerimiento».")
            h2_.button("✏️ Editar el requerimiento", key=f"dash_ir_req_{nombre}", width="stretch", on_click=ir_a, args=(P_REQ,))
        tablero_req(nombre, df_full, res_d, "dash")
        pend_ = [x for x in res_d["tareas"] if x["tipo"] == "sin_resolver"]
        if pend_:
            st.caption("⚠️ Sin resolver: " + " · ".join(x["texto"] for x in pend_))
        ver_auto = st.toggle("Mostrar también los gráficos automáticos", key=f"{k}_ver_auto", value=False)
    else:
        ver_auto = True
    if ver_auto:
        # KPIs
        if met:
            s = df[met]
            n_at = an.atipicos_iqr(s)[0]
            fila_kpis([
                (an.fmt(len(df)), "Registros" + (f" · {filtro}" if filtro != "Todos" else "")),
                (an.pct(q["completitud"]), "Completitud original"),
                (f"{q['indice']:.0f}", "Índice de calidad /100"),
                (str(df_full[seg].nunique()) if seg else "—", "Segmentos"),
                (an.fmt(s.mean()), f"Promedio de {met}", f"Mediana {an.fmt(s.median())}"),
                (an.pct(n_at / max(s.notna().sum(), 1)), f"Atípicos en {met}"),
            ])
        else:
            fila_kpis([(an.fmt(len(df)), "Registros"), (an.pct(q["completitud"]), "Completitud original"),
                       (f"{q['indice']:.0f}", "Índice de calidad /100")])
            st.info("Esta tabla no tiene columnas numéricas para graficar métricas. Usa Explorar o Consultas.")
        with st.expander(f"🚨 Alertas ({len(alertas_d)})", expanded=any(a_["nivel"] in ("rojo", "amarillo") for a_ in alertas_d)):
            mostrar_alertas(alertas_d, 4)
            if len(alertas_d) > 4:
                st.caption(f"Hay {len(alertas_d) - 4} alertas más en «Cierre de mes». Los consejos para actuar están en «Recomendaciones».")
            st.button("🎯 Ver recomendaciones para vender más", key=f"dash_ir_consejos_{nombre}", on_click=ir_a, args=(P_CONSEJOS,))
        st.write("")
        st.markdown("#### 📈 Gráficos automáticos")
        st.caption("Se arman solos con tus datos. Si no te gusta un gráfico, cámbialo con la lista que tiene arriba. "
                   "Más abajo, en «Mis gráficos», puedes agregar los tuyos.")

        def tipo_auto_de(clave, opciones):
            return st.selectbox("Tipo de gráfico", opciones, key=f"{k}_auto_{clave}", label_visibility="collapsed",
                                help="Cambia el tipo de este gráfico automático. «Automático» vuelve al original.")

        def categoria_cambiable(clave, fig_auto, etiquetas, valores, titulo, eje_cat, eje_val, tipo_g="barras"):
            tipo = tipo_auto_de(clave, gr.TIPOS_CATEGORIA)
            if tipo != "✨ Automático":
                g_ = {"tipo": tipo_g, "etiquetas": [str(e) for e in etiquetas], "valores": [float(v) for v in valores],
                      "titulo": titulo, "eje_cat": eje_cat, "eje_val": eje_val, "porcentaje": False}
                fig_auto = gr.grafico_respuesta(g_, tipo) or fig_auto
            st.plotly_chart(fig_auto, width="stretch")

        def distribucion_cambiable(clave, serie, titulo):
            tipo = tipo_auto_de(clave, gr.TIPOS_DISTRIBUCION)
            st.plotly_chart(gr.histograma(serie, titulo) if tipo == "✨ Automático" else gr.grafico_distribucion(serie, tipo, titulo),
                            width="stretch")

        if met:
            r1a, r1b = st.columns(2, gap="medium")
            with r1a, st.container(border=True):
                if seg:
                    tit = f"Distribución por {seg}"
                    if muchos_seg:      # una dona con tantas porciones no se lee: barras ordenadas de mayor a menor
                        comp = df_full[seg].astype(str).value_counts()
                        fig_dist = gr.barras_h(comp.index.tolist(), comp.values.tolist(), tit, formato="%{x:,.0f} registros")
                    else:
                        comp = df_full[seg].astype(str).value_counts().sort_index()
                        fig_dist = gr.dona(comp.values, comp.index.tolist(), tit, colores)
                    categoria_cambiable("dist_seg", fig_dist, comp.index, comp.values, tit, seg, "Registros")
                else:
                    distribucion_cambiable("dist_met", df[met], f"Distribución de {met}")
            with r1b, st.container(border=True):
                if seg:
                    g = df_full.groupby(df_full[seg].astype(str))[met].mean().reset_index()
                    tit = f"Promedio de {met} por {seg}"
                    if muchos_seg:      # muchos grupos (p. ej. países): barras horizontales de mayor a menor, se leen todos
                        g = g.sort_values(met, ascending=False)
                        fig_prom = gr.barras_h(g[seg].tolist(), g[met].tolist(),
                                               f"{tit}<br><span style='font-size:12px'>promedio global {an.fmt(df_full[met].mean())}</span>")
                    else:
                        fig_prom = gr.barras_segmento(g, seg, met, df_full[met].mean(), tit, colores)
                    categoria_cambiable("prom_seg", fig_prom, g[seg], g[met], tit, seg, f"Promedio de {met}", "barras_v")
                else:
                    fechas = an.columnas_fecha(df)
                    if fechas:
                        tt = df.groupby(df[fechas[0]].dt.to_period("M").astype(str))[met].sum().reset_index()
                        tit = f"{met} por mes (suma)"
                        categoria_cambiable("mes", gr.linea_tiempo(tt, fechas[0], met, tit), tt[fechas[0]], tt[met], tit, "Mes",
                                            f"Suma de {met}", "linea")
                    else:
                        st.plotly_chart(gr.mini_histograma(df[met], "número", 340), width="stretch")

            r2a, r2b = st.columns(2, gap="medium")
            with r2a, st.container(border=True):
                distribucion_cambiable("hist", df[met], f"Histograma de {met} (20 intervalos)")
            with r2b, st.container(border=True):
                if seg:
                    tm = a_full["tabla"].dropna(subset=["η²"])
                    tit = "Qué diferencia a los segmentos (η²)"
                    categoria_cambiable("eta", gr.barras_h(tm["Métrica"].tolist(), tm["η²"].tolist(), tit, resaltar=met),
                                        tm["Métrica"], tm["η²"], tit, "Métrica", "η² (0 a 1)")
                else:
                    st.markdown("**Elige “Segmentar por” para ver qué variables diferencian los grupos (η²).**")

            fechas = an.columnas_fecha(df)
            if fechas and seg:
                with st.container(border=True):
                    fc = fechas[0]
                    tt = df.groupby(df[fc].dt.to_period("M").astype(str))[met].sum().reset_index()
                    tit = f"{met} por mes (suma){' · ' + filtro if filtro != 'Todos' else ''}"
                    categoria_cambiable("mes_seg", gr.linea_tiempo(tt, fc, met, tit), tt[fc], tt[met], tit, "Mes", f"Suma de {met}",
                                        "linea")

            if cols_neg.get("fecha") and cols_neg.get("monto"):
                pron_d, _ = pronostico_de(nombre, cols_neg)
                if pron_d:
                    with st.container(border=True):
                        p1_, p2_ = st.columns([2.2, 1], gap="medium")
                        p1_.plotly_chart(pr.figura(pron_d, f"🔮 Pronóstico de {cols_neg['monto']} (próximos 3 meses)",
                                                   cols_neg["monto"], 340), width="stretch")
                        with p2_:
                            st.markdown("##### 🔮 Qué se espera")
                            st.markdown(pr.resumen_corto(pron_d, cols_neg["monto"]))
                            st.caption(f"Método: {pron_d['metodo']}. El detalle está en la página «Pronóstico».")
                            st.button("Ver el pronóstico completo", key=f"dash_ir_pron_{nombre}", on_click=ir_a, args=(P_PRONOSTICO,))

            if len(ms_validas) >= 2:
                r3a, r3b = st.columns([1, 1], gap="medium")
                r, pares = an.correlaciones(df, ms_validas)
                with r3a, st.container(border=True):
                    tipo_c = tipo_auto_de("corr", gr.TIPOS_CORRELACION)
                    st.plotly_chart(gr.heatmap_corr(r, "Matriz de correlación (Pearson)") if tipo_c == "✨ Automático" or not pares
                                    else gr.pares_correlacion(pares), width="stretch")
                with r3b, st.container(border=True):
                    px_def, py_def = (pares[0][0], pares[0][1]) if pares else (ms_validas[0], ms_validas[1])
                    tipo_d = tipo_auto_de("disp", gr.TIPOS_DISPERSION)
                    d1, d2 = st.columns(2)
                    x = d1.selectbox("Eje X", ms_validas, index=ms_validas.index(px_def), key=f"{k}_x")
                    y = d2.selectbox("Eje Y", ms_validas, index=ms_validas.index(py_def), key=f"{k}_y")
                    st.plotly_chart(gr.dispersion(df, x, y, seg if seg and df_full[seg].nunique() <= 8 else None)
                                    if tipo_d == "✨ Automático" else gr.densidad_xy(df, x, y), width="stretch")

        # Mapa: aparece solo si la tabla tiene ubicación (país, estado de EE. UU. o latitud/longitud)
        if mapas.hay_mapa(geo):
            with st.container(border=True):
                st.markdown("##### 🌍 Mapa")
                oficiales_m = [m for m in ss.metricas if m["tabla"] == nombre]
                medidas = ([f"Métrica oficial «{m['nombre']}»" for m in oficiales_m] + [f"Suma de {c}" for c in ms_all]
                           + ["Número de registros"])
                vistas = (["Por país"] if geo["pais"] else []) + (["Por estado (EE. UU.)"] if geo["estado_usa"] else []) + \
                         (["Puntos (latitud y longitud)"] if geo["lat"] else [])
                m1, m2 = st.columns([1.2, 1])
                medida = m1.selectbox("Qué mostrar", medidas, key=f"{k}_mapa_med")
                vista = m2.radio("Vista", vistas, horizontal=True, key=f"{k}_mapa_vista")
                filtros_m = {seg: [filtro]} if seg and filtro != "Todos" else None
                etiqueta_m = medida.replace("Métrica oficial ", "").strip("«»")
                cfg_mapa = {"topojsonURL": mapas.TOPOJSON_URL, "displaylogo": False}

                def agregar_por(col_):
                    if medida.startswith("Métrica oficial"):
                        m_ = oficiales_m[medidas.index(medida)]
                        sql_m = consultas.compilar(nombre, m_["sql"], m_.get("filtro", ""), [col_], filtros_m, alias="valor")
                        return consultas.ejecutar(sql_m, tablas_limpias()).rename(columns={col_: "clave"}), m_
                    if medida == "Número de registros":
                        return df.groupby(df[col_].astype(str)).size().rename("valor").reset_index().rename(columns={col_: "clave"}), None
                    c_ = medida.replace("Suma de ", "", 1)
                    return df.groupby(df[col_].astype(str))[c_].sum().rename("valor").reset_index().rename(columns={col_: "clave"}), None

                try:
                    if vista == "Por país":
                        base_m, m_us = agregar_por(geo["pais"])
                        base_m["iso3"] = base_m["clave"].map(mapas.iso3)
                        agg = (base_m.dropna(subset=["iso3"]).groupby("iso3").agg(pais=("clave", "first"), valor=("valor", "sum"))
                               .reset_index().sort_values("valor", ascending=False))
                        g1, g2 = st.columns([2.2, 1], gap="medium")
                        g1.plotly_chart(gr.mapa_paises(agg, etiqueta_m), width="stretch", config=cfg_mapa)
                        top = agg.head(10)
                        g2.plotly_chart(gr.barras_h(top["pais"].tolist(), top["valor"].tolist(), f"Top {len(top)} países",
                                                    formato="%{x:,.2f}", alto=440), width="stretch")
                        fuera = mapas.no_reconocidos(base_m["clave"])
                        if fuera:
                            st.caption("No se ubicaron en el mapa (nombre no reconocido): " + ", ".join(fuera[:10]))
                    elif vista == "Por estado (EE. UU.)":
                        base_m, m_us = agregar_por(geo["estado_usa"])
                        base_m["estado"] = base_m["clave"].str.strip().str.upper()
                        agg = base_m[base_m["estado"].isin(mapas.ESTADOS_USA)].groupby("estado", as_index=False)["valor"].sum()
                        st.plotly_chart(gr.mapa_estados_usa(agg, etiqueta_m), width="stretch", config=cfg_mapa)
                    else:
                        m_us = None
                        c_val = medida.replace("Suma de ", "", 1) if medida.startswith("Suma de ") else None
                        st.plotly_chart(gr.mapa_puntos(df, geo["lat"], geo["lon"], c_val, geo["ciudad"]), width="stretch",
                                        config=cfg_mapa)
                        if len(df) > 5000:
                            st.caption("Se muestran 5.000 puntos elegidos al azar para que el mapa sea legible.")
                    st.markdown('<div class="sello">🔖 ' + consultas.sello(
                        t["fuente"], nombre, etiqueta_m + (f" por {geo['pais'] if vista == 'Por país' else geo['estado_usa']}"
                                                           if vista != "Puntos (latitud y longitud)" else " · ubicación por latitud y longitud"),
                        filtros_m, m_us["dueno"] if m_us else None, m_us["version"] if m_us else None, len(df)) + "</div>",
                        unsafe_allow_html=True)
                except Exception as e:  # noqa: BLE001
                    st.warning(f"No se pudo dibujar el mapa: {e}")
        elif geo["ciudad"]:
            st.caption(f"🌍 Para ver un mapa, la tabla necesita una columna de país, de estado o de latitud y longitud. "
                       f"«{geo['ciudad']}» tiene ciudades: se pueden ubicar si agregas sus coordenadas (latitud y longitud).")

        r4a, r4b = st.columns([1, 1], gap="medium")
        with r4a, st.container(border=True):
            perfil_orig = an.perfil_columnas(t["original"])
            perfil_orig["Columna"] = perfil_orig["Columna"].astype(str).str.strip()
            st.plotly_chart(gr.barras_completitud(perfil_orig, len(t["original"]), "Calidad por columna (datos originales)"),
                            width="stretch")
        with r4b, st.container(border=True):
            st.markdown("##### 💡 Insights destacados")
            colores_tag = {"Contexto": "#5b6b84", "Fortaleza": "#1a8f5a", "Oportunidad": "#b7791f", "Riesgo": "#c53030"}
            import re as _re
            for et, tx in a_full["hallazgos"][:5]:
                st.markdown(f'<div class="hallazgo"><span class="tag" style="background:{colores_tag[et]}">{et}</span>'
                            f'{_re.sub(r"[*][*](.+?)[*][*]", r"<b>\1</b>", tx)}</div>', unsafe_allow_html=True)
    st.write("")
    mis_graficos(nombre, df_full)
    sello_d = (f'Fuente: {t["fuente"]} · tabla «{nombre}» (datos limpios) · {an.fmt(len(df))} filas'
               + (f" · filtro {seg} = {filtro}" if seg and filtro != "Todos" else ""))
    st.markdown(f'<div class="sello">🔖 {sello_d}</div>', unsafe_allow_html=True)
    figs_d = ss.pop("_captura", None) or []
    ss["_captura"] = None
    kpis_d = [(an.fmt(len(df)), "Registros" + (f" · {filtro}" if filtro != "Todos" else ""))]
    cifras_d = cifras_de(nombre, cols_neg)
    for c_ in cifras_d[1:]:
        kpis_d.append((c_["texto"] + " ✔", c_["etiqueta"]))
    kpis_d += [(an.pct(q["completitud"]), "Completitud original"), (f"{q['indice']:.0f}/100", "Índice de calidad")]
    if req_d:
        kpis_d = [(an.fmt(x["tabla"].iloc[0, 0]) if isinstance(x["tabla"].iloc[0, 0], (int, float, np.number)) else str(x["tabla"].iloc[0, 0]),
                   x["texto"].rstrip(".")) for x in res_d["tareas"] if x["tipo"] == "indicador"] or kpis_d
    marca_html = dict(ss.marca)
    with zona_descarga:
        z1, z2 = st.columns([3, 1.3], vertical_alignment="center")
        z1.caption("📤 **Compártelo sin licencias:** descarga este dashboard como un solo archivo. Se abre con doble clic en "
                   "cualquier navegador, sin internet, sin instalar nada y sin cuentas. Lleva los gráficos interactivos, "
                   "las alertas y las cifras verificadas.")
        z2.download_button("⬇️ Descargar dashboard (.html)", type="primary", width="stretch", key=f"dash_html_{nombre}",
                           file_name=f"dashboard_{nombre}.html", mime="text/html",
                           data=lambda: tablero_html.armar(f"Dashboard · {nombre}", f"Fuente: {t['fuente']}", kpis_d,
                                                           [(None, f_) for f_ in figs_d], alertas_d, None, marca_html,
                                                           sello_d, cifras_d).encode("utf-8"))

guardar_sesion()

# ─────────────────────────── Pie de página ───────────────────────────
st.markdown('<div class="pie"><span>DataCleanboard — carga, limpia, transforma, consulta e informa con cifras trazables</span>'
            '<span>Solo lectura · métricas oficiales con dueño · registro de auditoría</span></div>', unsafe_allow_html=True)

# ═════════════════════════════ PIE DE PÁGINA: MANUAL DE USUARIO ═════════════════════════════
st.divider()
with st.container(border=True):
    pie1, pie2 = st.columns([2, 2])
    pie1.markdown("**📘 ¿Primera vez en DataCleanboard?** Descarga el manual de usuario: explica cómo funciona la app y cómo usar "
                  "cada página, paso a paso.")
    with pie2:
        botones_manual("pie")
