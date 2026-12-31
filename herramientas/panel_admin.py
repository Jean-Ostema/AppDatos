"""Panel de administración de DataCleanboard: la página web y la aplicación, con usuario y contraseña.

Se abre con «panel_admin.bat» (o: streamlit run herramientas/panel_admin.py --server.port 8599).
Solo funciona en el computador donde se abre (no queda visible en internet) y NO va en el instalador.
"""
from __future__ import annotations

import datetime as dt
import difflib
import html
import re
import sys
from urllib.parse import quote
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import panel as P  # noqa: E402
import analitica as A  # noqa: E402

st.set_page_config(page_title="Panel de administración · DataCleanboard", page_icon="🛠️", layout="wide")

LOGO = P.RAIZ / "static" / "marca" / "datalab_256.png"
WEB = "https://datacleanboard.com/"
CREAR_TOKEN = "https://github.com/settings/personal-access-tokens/new"

PAG_INICIO, PAG_WEB_DASH, PAG_DASH, PAG_CLI, PAG_CONTACTOS, PAG_WEB, PAG_PORT, PAG_CONT, PAG_NOS, PAG_BLOG, PAG_TEXTOS, PAG_APP, PAG_LIC, PAG_PUB, PAG_USU, PAG_CUENTA = (
    "Inicio", "Dashboard de la web", "Dashboard de clientes", "Clientes y pagos", "Contactos de la web", "Datos, precios y contacto",
    "Portada y consultor", "Contenido de la web", "Quiénes somos y diferencias", "Artículos y noticias", "Novedades y textos legales", "Ajustes de la app", "Licencias",
    "Publicar", "Usuarios del panel", "Mi perfil")
# Menú agrupado por área, con íconos de Material (se ven igual en todos los computadores)
GRUPOS = {
    "General": [PAG_INICIO],
    "Dashboards": [PAG_WEB_DASH, PAG_DASH],
    "Negocio": [PAG_CLI, PAG_CONTACTOS, PAG_LIC],
    "Página web": [PAG_WEB, PAG_PORT, PAG_CONT, PAG_NOS, PAG_BLOG, PAG_TEXTOS, PAG_PUB],
    "Aplicación": [PAG_APP],
    "Cuenta": [PAG_USU, PAG_CUENTA],
}
ICONOS = {
    PAG_INICIO: ":material/space_dashboard:", PAG_WEB_DASH: ":material/insights:", PAG_DASH: ":material/monitoring:", PAG_CLI: ":material/groups:", PAG_CONTACTOS: ":material/contact_mail:",
    PAG_LIC: ":material/key:", PAG_WEB: ":material/sell:", PAG_CONT: ":material/article:", PAG_BLOG: ":material/newspaper:", PAG_NOS: ":material/diversity_3:", PAG_PORT: ":material/home:",
    PAG_TEXTOS: ":material/gavel:", PAG_PUB: ":material/rocket_launch:", PAG_APP: ":material/tune:",
    PAG_USU: ":material/manage_accounts:", PAG_CUENTA: ":material/person:",
}
DESTINO = {"web": PAG_WEB, "lic": PAG_LIC, "app": PAG_APP, "pub": PAG_PUB}
PAGINAS = {
    "admin": [PAG_INICIO, PAG_WEB_DASH, PAG_DASH, PAG_CLI, PAG_CONTACTOS, PAG_WEB, PAG_PORT, PAG_CONT, PAG_NOS, PAG_BLOG, PAG_TEXTOS, PAG_PUB, PAG_APP, PAG_LIC, PAG_USU, PAG_CUENTA],
    "editor": [PAG_INICIO, PAG_WEB_DASH, PAG_WEB, PAG_PORT, PAG_CONT, PAG_NOS, PAG_BLOG, PAG_TEXTOS, PAG_PUB, PAG_CUENTA],
    "cobranza": [PAG_INICIO, PAG_DASH, PAG_CLI, PAG_CONTACTOS, PAG_CUENTA],
}
AZUL, VERDE, AMBAR, ROJO, GRIS = "#2563eb", "#047857", "#b45309", "#b91c1c", "#64748b"
COLOR_SITUACION = {"Al día": VERDE, "Por vencer": AMBAR, "Atrasado": ROJO, "En prueba": AZUL, "Pausado": GRIS, "Cancelado": GRIS}
ICONO_SITUACION = {"Al día": "✅ Al día", "Por vencer": "⏳ Por vencer", "Atrasado": "🔴 Atrasado",
                   "En prueba": "🧪 En prueba", "Pausado": "⏸️ Pausado", "Cancelado": "✖️ Cancelado"}


# Colores de las tarjetas en modo día y en modo noche (el fondo de cada modo está en .streamlit/config.toml)
COLORES = {
    False: {"tarjeta": "#ffffff", "borde": "#e3e8f1", "suave": "#64748b", "rol-texto": "#1d4ed8", "rol-fondo": "#dbeafe",
            "ok-fondo": "#d1fae5", "ok-texto": "#047857", "no-fondo": "#fef3c7", "no-texto": "#b45309"},
    True: {"tarjeta": "#16213a", "borde": "#26344f", "suave": "#94a3b8", "rol-texto": "#bfdbfe", "rol-fondo": "#1e3a74",
           "ok-fondo": "#064e3b", "ok-texto": "#6ee7b7", "no-fondo": "#4a3410", "no-texto": "#fcd34d"},
}


def oscuro() -> bool:
    try:
        return st.context.theme.type == "dark"
    except Exception:          # noqa: BLE001 (pruebas sin navegador)
        return False


def estilo() -> str:
    variables = "; ".join(f"--{k}: {v}" for k, v in COLORES[oscuro()].items())
    return ESTILO.replace("<style>", "<style>\n:root { " + variables + "; }", 1)


ESTILO = """
<style>
/* Contenido: más aire y títulos sobrios */
.block-container { padding-top: 2.2rem; max-width: 1280px; }
h1 { font-size: 1.85rem !important; letter-spacing: -.02em; }
h2, h3 { letter-spacing: -.01em; }
/* Indicadores como tarjetas */
[data-testid="stMetric"] { background: var(--tarjeta); border: 1px solid var(--borde);
  border-radius: 14px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }
[data-testid="stMetricLabel"] p { color: var(--suave); font-weight: 600; font-size: .85rem; }
[data-testid="stMetricValue"] { font-weight: 750; font-size: 1.75rem; }
/* Bloques con borde como tarjetas blancas */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) { background: var(--tarjeta); }
/* Menú lateral */
section[data-testid="stSidebar"] .nav-grupo { font-size: .7rem; font-weight: 700; letter-spacing: .09em;
  text-transform: uppercase; color: #7f93bb; margin: 14px 0 2px 6px; }
section[data-testid="stSidebar"] .stButton { margin-bottom: -10px; }
section[data-testid="stSidebar"] .stButton button { justify-content: flex-start; width: 100%; padding: 6px 10px;
  border-radius: 9px; min-height: 2.2rem; }
section[data-testid="stSidebar"] .stButton button > div { justify-content: flex-start; }
section[data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"],
section[data-testid="stSidebar"] [data-testid="stBaseLinkButton-tertiary"] { color: #c7d4ee; justify-content: flex-start; padding: 6px 10px; }
section[data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"]:hover { background: rgba(255,255,255,.07); color: #fff; }
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] { background: #1e3a74; border-color: #1e3a74; color: #fff; }
.perfil { display: flex; align-items: center; gap: 10px; padding: 10px 6px 4px; }
section[data-testid="stSidebar"] [data-testid="stBaseLinkButton-tertiary"], section[data-testid="stSidebar"] [data-testid="stBaseLinkButton-tertiary"] > div { justify-content: flex-start !important; width: 100%; }
.avatar { border-radius: 50%; object-fit: cover; flex: none; box-shadow: 0 0 0 2px var(--tarjeta), 0 2px 8px rgba(15,23,42,.18); }
.avatar.ini { background: #2563eb; color: #fff; display: grid; place-items: center; font-weight: 700; }
.persona { display: flex; gap: 14px; align-items: center; }
.persona b { display: block; font-size: 1rem; }
.persona .rol { display: inline-block; font-size: .72rem; font-weight: 700; color: var(--rol-texto); background: var(--rol-fondo);
  border-radius: 999px; padding: 1px 8px; margin: 2px 0 4px; }
.persona small { display: block; color: var(--suave); font-size: .8rem; line-height: 1.35; }
.perfil .ini { width: 34px; height: 34px; border-radius: 50%; background: #2563eb; color: #fff; display: grid;
  place-items: center; font-weight: 700; }
.perfil b { display: block; color: #fff; font-size: .92rem; line-height: 1.2; }
.perfil span { color: #93a7cf; font-size: .78rem; }
/* Lista «listo para vender» */
.check { display: flex; gap: 12px; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid var(--borde); }
.check:last-child { border-bottom: 0; }
.check .m { flex: none; width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center;
  font-size: .8rem; font-weight: 800; }
.check .m.ok { background: var(--ok-fondo); color: var(--ok-texto); }
.check .m.no { background: var(--no-fondo); color: var(--no-texto); }
.check b { font-weight: 650; }
.check.hecho b { color: var(--suave); text-decoration: line-through; }
.check small { display: block; color: var(--suave); }
/* Interruptor día / noche */
.modo-switch { display: flex; gap: 2px; padding: 3px; border-radius: 999px; background: var(--tarjeta);
  border: 1px solid var(--borde); width: 100%; }
.modo-switch button { flex: 1; border: 0; background: transparent; border-radius: 999px; padding: 5px 8px; cursor: pointer;
  font: 600 .82rem Inter, 'Segoe UI', sans-serif; color: var(--suave); white-space: nowrap; }
.modo-switch button:hover { color: inherit; }
.modo-switch button.activo { background: #2563eb; color: #fff; box-shadow: 0 1px 3px rgba(15,23,42,.25); cursor: default; }
section[data-testid="stSidebar"] .modo-switch { background: rgba(255,255,255,.07); border-color: rgba(255,255,255,.14); margin-top: 6px; }
section[data-testid="stSidebar"] .modo-switch button { color: #c7d4ee; }
[class*="st-key-rerun_tema"] { display: none !important; }
/* Portada de «Mi perfil» */
.hero { background: var(--tarjeta); border: 1px solid var(--borde); border-radius: 16px; overflow: hidden; margin-bottom: 14px; }
.hero-portada { height: 92px; background: linear-gradient(120deg, #1e3a8a 0%, #2563eb 55%, #38bdf8 100%); }
.hero-cuerpo { display: flex; gap: 20px; padding: 0 24px 20px; align-items: flex-start; }
.hero-foto { margin-top: -48px; }
.hero-foto .avatar { box-shadow: 0 0 0 4px var(--tarjeta), 0 6px 18px rgba(15,23,42,.22); }
.hero-texto { padding-top: 10px; min-width: 0; }
.hero-texto h2 { margin: 0 !important; padding: 0 !important; font-size: 1.45rem !important; }
.rol-chip { display: inline-block; vertical-align: middle; font-size: .72rem; font-weight: 700; color: var(--rol-texto);
  background: var(--rol-fondo); border-radius: 999px; padding: 2px 9px; margin-left: 6px; letter-spacing: 0; }
.hero-sub { color: var(--suave); font-weight: 600; margin: 2px 0 8px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chips span { font-size: .8rem; border: 1px solid var(--borde); border-radius: 999px; padding: 2px 10px; }
.chips a { text-decoration: none; }
.hero .bio { margin: 10px 0 0; max-width: 70ch; line-height: 1.5; }
@media (max-width: 640px) { .hero-cuerpo { flex-direction: column; gap: 6px; } }
/* Migas (dónde estoy) y títulos de sección */
.migas { font-size: .78rem; font-weight: 600; color: var(--suave); letter-spacing: .02em; margin-bottom: -6px; }
.migas b { color: #2563eb; }
.seccion { display: flex; align-items: center; gap: 8px; font-size: .78rem; font-weight: 750; letter-spacing: .08em;
  text-transform: uppercase; color: var(--suave); margin: 22px 0 6px; }
.seccion::after { content: ""; flex: 1; height: 1px; background: var(--borde); }
/* Pestañas como píldoras */
.stTabs [role="tablist"] { gap: 6px; flex-wrap: wrap; border-bottom: 0 !important; box-shadow: none !important; padding-bottom: 4px; }
.stTabs [data-testid="stTab"] { background: var(--tarjeta); border: 1px solid var(--borde); border-radius: 999px;
  padding: 6px 14px !important; height: auto; margin: 0 !important; }
.stTabs [data-testid="stTab"]:hover { border-color: #93c5fd; }
.stTabs [data-testid="stTab"][aria-selected="true"] { background: #2563eb; border-color: #2563eb; }
.stTabs [data-testid="stTab"][aria-selected="true"] p { color: #fff !important; }
.stTabs [role="tablist"] + div:empty, .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }
/* Indicadores: se levantan un poco al pasar el mouse */
[data-testid="stMetric"] { transition: box-shadow .15s, transform .15s; }
[data-testid="stMetric"]:hover { box-shadow: 0 6px 18px rgba(15,23,42,.08); transform: translateY(-1px); }
[data-testid="stMetricLabel"] p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
/* Tablas y tarjetas con bordes más suaves */
[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px !important; }
.stButton button, .stDownloadButton button, .stLinkButton a { border-radius: 10px; }
/* Bienvenida */
.bienvenida { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 6px; }
.bienvenida small { color: var(--suave); font-size: .9rem; }
</style>
"""


def dinero(v) -> str:
    mon = P.producto().get("moneda", "CLP")
    if mon == "CLP":
        return "$" + f"{float(v or 0):,.0f}".replace(",", ".")
    return f"{mon} {float(v or 0):,.2f}"


def _grafico(fig, alto=300, leyenda=False):
    fig.update_layout(height=alto, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="rgba(0,0,0,0)",
                      paper_bgcolor="rgba(0,0,0,0)", showlegend=bool(leyenda),
                      legend=leyenda if isinstance(leyenda, dict) else dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
                      font=dict(size=13, color="#e2e8f0" if oscuro() else "#0f172a"))
    fig.update_yaxes(gridcolor="rgba(100,116,139,.18)", zeroline=False)
    fig.update_xaxes(showgrid=False)
    for tr in fig.data:
        if getattr(tr, "orientation", None) == "h" and len(tr.x):
            fig.update_xaxes(range=[0, max(tr.x) * 1.45], showticklabels=False)
            tr.cliponaxis = False
    _grafico.n = getattr(_grafico, "n", 0) + 1       # cada gráfico con su clave: el mismo gráfico puede salir en dos pestañas
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"g{_grafico.n}")


def aviso(msj: str, tipo: str = "success") -> None:
    st.session_state["_aviso"] = (tipo, msj)


def mostrar_aviso() -> None:
    if "_aviso" in st.session_state:
        tipo, msj = st.session_state.pop("_aviso")
        getattr(st, tipo)(msj)


# ─────────────────────────── Ingreso ───────────────────────────
def pantalla_primer_usuario() -> None:
    st.title("Panel de administración de DataCleanboard")
    st.info("Es la primera vez que se abre el panel. Crea tu usuario de administrador. "
            "La contraseña no se guarda en ninguna parte: solo una huella cifrada para comprobarla.")
    with st.form("primer_usuario"):
        nombre = st.text_input("Tu nombre", key="pu_nombre")
        usuario = st.text_input("Usuario (para entrar)", key="pu_usuario")
        c1 = st.text_input("Contraseña (mínimo 8, con letras y números)", type="password", key="pu_c1")
        c2 = st.text_input("Repite la contraseña", type="password", key="pu_c2")
        if st.form_submit_button("Crear mi usuario", type="primary"):
            if c1 != c2:
                st.error("Las contraseñas no son iguales.")
            else:
                try:
                    P.crear_usuario(usuario, c1, nombre, "admin")
                    P.anotar(usuario.strip().lower(), "Creó el primer usuario del panel")
                    st.session_state["usuario"] = P.ingresar(usuario, c1)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))


def pantalla_ingreso() -> None:
    _, der = st.columns([5, 1.2])
    with der:
        selector_modo("ingreso")
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        if LOGO.exists():
            st.image(str(LOGO), width=72)
        st.title("Panel de administración")
        st.caption("DataCleanboard · página web y aplicación")
        with st.form("ingreso"):
            usuario = st.text_input("Usuario", key="in_usuario")
            clave = st.text_input("Contraseña", type="password", key="in_clave")
            if st.form_submit_button("Entrar", type="primary", use_container_width=True):
                try:
                    st.session_state["usuario"] = P.ingresar(usuario, clave)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        st.caption("¿Olvidaste la contraseña? Otro administrador puede ponerte una nueva en «Usuarios del panel».")


# ─────────────────────────── Páginas ───────────────────────────
def ir_a(pagina: str) -> None:
    st.session_state["pagina"] = pagina


def lista_para_vender(u: dict, prod: dict) -> None:
    """Qué falta para que un cliente pueda contratar solo, sin escribirte primero."""
    puntos = [x for x in P.lista_para_vender(prod) if DESTINO[x["donde"]] in PAGINAS[u["rol"]]]
    if not puntos:
        return
    hechos = sum(x["ok"] for x in puntos)
    with st.container(border=True):
        c1, c2 = st.columns([3, 1])
        c1.subheader("¿Listo para vender?")
        c1.caption("Cuando todo esté marcado, un cliente puede ver el precio, pagar y recibir su licencia sin escribirte primero.")
        c2.metric("Avance", f"{hechos} de {len(puntos)}")
        st.progress(hechos / len(puntos))
        for i, x in enumerate(puntos):
            a, b = st.columns([6, 1], vertical_alignment="center")
            a.markdown(f'<div class="check{" hecho" if x["ok"] else ""}"><div class="m {"ok" if x["ok"] else "no"}">'
                       f'{"✓" if x["ok"] else "!"}</div><div><b>{x["tarea"]}</b><small>{x["detalle"]}</small></div></div>',
                       unsafe_allow_html=True)
            if not x["ok"]:
                b.button("Ir", key=f"ir_{i}", on_click=ir_a, args=(DESTINO[x["donde"]],), use_container_width=True)


MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DIAS_ES = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def seccion(texto: str) -> None:
    st.markdown(f'<div class="seccion">{texto}</div>', unsafe_allow_html=True)


def pagina_inicio(u: dict) -> None:
    hoy = dt.date.today()
    st.title(f"Hola, {u['nombre']} 👋")
    st.caption(f"{DIAS_ES[hoy.weekday()].capitalize()} {hoy.day} de {MESES_ES[hoy.month - 1]} de {hoy.year} · así está DataCleanboard hoy.")
    prod = P.producto()
    lic = P.licencias_emitidas()
    if u["rol"] in ("admin", "cobranza"):
        seccion("💼 Negocio")
        k = P.indicadores()
        c = st.columns(4)
        c[0].metric("Clientes activos", k["activos"])
        c[1].metric("Ingreso mensual", dinero(k["ingreso_mensual"]))
        c[2].metric("Cobrado este mes", dinero(k["cobrado_mes"]))
        c[3].metric("Atrasados", k["atrasados"], f"deben {dinero(k['deuda'])}" if k["atrasados"] else None, delta_color="inverse")
        st.button("Ver el dashboard de clientes", icon=":material/monitoring:", on_click=ir_a, args=(PAG_DASH,), key="ini_dash")
        if u["rol"] == "cobranza":
            return
    seccion("🌐 Página web · últimos 7 días")
    try:
        r = _datos_web(7, False, A.codigo(), hash(A.clave_api()))
    except Exception:  # noqa: BLE001  (sin internet: el inicio igual se abre)
        r = None
    c = st.columns(4)
    if r and A.configurado():
        var = r["variacion"]
        c[0].metric("👥 Visitas", _numero(r["visitas"]), None if var is None else f"{var:+.0f}% vs. semana anterior")
        c[1].metric("⬇️ Descargas desde la web", _numero(r["clics_descarga"]), f"{_pct(r['conversion'])} de las visitas", delta_color="off")
    else:
        c[0].metric("👥 Visitas", "—", help="Abre el Dashboard de la web → Configurar para empezar a contar las visitas.")
        c[1].metric("⬇️ Descargas desde la web", "—")
    c[2].metric("🆕 Cuentas creadas", _numero(r["cuentas"]) if r and A.configurado() else "—",
                help="Personas que crearon su cuenta en la web en estos 7 días.")
    pagina_top = A.principal(r["paginas"], "pagina")[0] if r else "—"
    c[3].metric("📄 Página más vista", pagina_top)
    b = st.columns([1.3, 1.1, 1.1, 2])
    b[0].button("Abrir el dashboard de la web", icon=":material/insights:", type="primary", on_click=ir_a, args=(PAG_WEB_DASH,), key="ini_web")
    b[1].link_button("Ver la página web", WEB, icon=":material/open_in_new:")
    if prod.get("descarga"):
        b[2].link_button("Bajar el instalador", prod["descarga"], icon=":material/download:")
    seccion("🧩 Aplicación y licencias")
    c = st.columns(4)
    c[0].metric("Versión de la app", prod.get("version", "—"))
    c[1].metric("Cobro de licencias", "Activo" if prod.get("cobro_activo") else "Apagado")
    c[2].metric("Licencias vigentes", sum(x["estado"] in ("Vigente", "Vence pronto") for x in lic))
    c[3].metric("Vencen en 30 días", sum(x["estado"] == "Vence pronto" for x in lic))
    lista_para_vender(u, prod)
    st.subheader("Últimos cambios")
    b = P.bitacora(15)
    if b:
        st.dataframe(pd.DataFrame(b), hide_index=True, use_container_width=True)
    else:
        st.caption("Todavía no hay cambios anotados.")


def pagina_dashboard(u: dict) -> None:
    st.title("Dashboard de clientes")
    filas = P.resumen_clientes()
    if not filas:
        st.info("Todavía no hay clientes. Agrégalos en «Clientes y pagos» y aquí verás quién paga, quién no y cuánto entra cada mes.")
        return
    k = P.indicadores()
    c = st.columns(4)
    c[0].metric("Clientes activos", k["activos"], help=f"Además hay {k['en_prueba']} en prueba y {k['cancelados']} cancelados.")
    c[1].metric("Ingreso mensual recurrente", dinero(k["ingreso_mensual"]), help="Suma de lo que pagan los clientes activos, llevado a un mes.")
    c[2].metric("Cobrado este mes", dinero(k["cobrado_mes"]))
    c[3].metric("Cobrado este año", dinero(k["cobrado_anio"]))
    c = st.columns(4)
    c[0].metric("✅ Al día", k["al_dia"])
    c[1].metric("⏳ Vencen en 7 días", k["por_vencer"])
    c[2].metric("🔴 Atrasados", k["atrasados"])
    c[3].metric("Deuda total", dinero(k["deuda"]))

    izq, der = st.columns([1.6, 1])
    with izq, st.container(border=True):
        st.markdown("**Ingresos de los últimos 12 meses**")
        ing = pd.DataFrame(P.ingresos_por_mes(12))
        meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
        ing["etiqueta"] = [f"{meses[int(m[5:7]) - 1]} {m[2:4]}" for m in ing["mes"]]
        fig = go.Figure(go.Bar(x=ing["etiqueta"], y=ing["monto"], marker_color=AZUL, marker_cornerradius=4,
                               hovertemplate="%{x}<br>%{customdata}<extra></extra>",
                               customdata=[dinero(v) for v in ing["monto"]]))
        _grafico(fig)
    with der, st.container(border=True):
        st.markdown("**¿Quién paga y quién no?**")
        orden = ["Al día", "Por vencer", "Atrasado", "En prueba", "Pausado", "Cancelado"]
        cuenta = pd.Series([f["situacion"] for f in filas]).value_counts().reindex(orden).dropna()
        fig = go.Figure(go.Bar(y=[ICONO_SITUACION[x] for x in cuenta.index], x=cuenta.values, orientation="h",
                               marker_color=[COLOR_SITUACION[x] for x in cuenta.index], marker_cornerradius=4,
                               text=cuenta.values.astype(int), textposition="outside",
                               hovertemplate="%{y}: %{x} cliente(s)<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
        _grafico(fig)

    izq, der = st.columns(2)
    activos = pd.DataFrame([f for f in filas if f["estado"] == "Activo"])
    with izq, st.container(border=True):
        st.markdown("**Ingreso mensual por plan**")
        if activos.empty:
            st.caption("Sin clientes activos.")
        else:
            activos["mensual"] = activos.apply(lambda r: float(r["precio"] or 0) / P.CICLOS.get(r["ciclo"], 1), axis=1)
            por_plan = activos.assign(plan=activos["plan"].replace("", "Sin plan")).groupby("plan")["mensual"].sum().sort_values()
            fig = go.Figure(go.Bar(y=por_plan.index, x=por_plan.values, orientation="h", marker_color=AZUL, marker_cornerradius=4,
                                   text=[dinero(v) for v in por_plan.values], textposition="outside",
                                   hovertemplate="%{y}: %{text} al mes<extra></extra>"))
            _grafico(fig, 240)
    with der, st.container(border=True):
        st.markdown("**Clientes por país**")
        pais = pd.Series([f.get("pais") or "Sin país" for f in filas]).value_counts().sort_values()
        fig = go.Figure(go.Bar(y=pais.index, x=pais.values, orientation="h", marker_color=AZUL, marker_cornerradius=4,
                               text=pais.values, textposition="outside", hovertemplate="%{y}: %{x}<extra></extra>"))
        _grafico(fig, 240)

    st.subheader("🔴 Atrasados y por vencer")
    pendientes = [f for f in filas if f["situacion"] in ("Atrasado", "Por vencer")]
    if not pendientes:
        st.success("Nadie está atrasado. ¡Todos al día!")
    else:
        tabla_cobro(pendientes)


def tabla_cobro(filas: list[dict]) -> None:
    moneda = P.producto().get("moneda", "CLP")
    for f in sorted(filas, key=lambda x: x["dias"]):
        with st.container(border=True):
            c1, c2, c3 = st.columns([2.2, 1.4, 1.6])
            venc = dt.date.fromisoformat(f["pagado_hasta"]).strftime("%d-%m-%Y")
            c1.markdown(f"**{f['empresa']}** · {f.get('plan') or 'sin plan'}  \n{ICONO_SITUACION[f['situacion']]} · "
                        + (f"venció el {venc} ({-f['dias']} días)" if f["situacion"] == "Atrasado" else f"vence el {venc}"))
            c2.markdown(f"**{dinero(f['deuda'] or f['precio'])}**  \n" + (f"{f['periodos_debe']} período(s) sin pagar"
                                                                          if f["situacion"] == "Atrasado" else "próximo pago"))
            msj = P.mensaje_cobro(f, moneda)
            wa = P.L.enlace_whatsapp(f.get("telefono", ""), msj)
            if wa:
                c3.link_button("💬 Recordar por WhatsApp", wa, use_container_width=True)
            if f.get("correo"):
                c3.link_button("✉️ Recordar por correo", f"mailto:{f['correo']}?subject={quote('Pago DataCleanboard')}&body={quote(msj)}",
                               use_container_width=True)


def _form_cliente(clave: str, c: dict, u: dict) -> None:
    planes = [p.get("nombre", p["id"]) for p in P.producto().get("planes", [])]
    with st.form(clave, clear_on_submit=not c):
        c1, c2, c3 = st.columns(3)
        empresa = c1.text_input("Empresa *", c.get("empresa", ""))
        contacto = c2.text_input("Persona de contacto", c.get("contacto", ""))
        pais = c3.text_input("País", c.get("pais", P.producto().get("pais", "")))
        correo = c1.text_input("Correo", c.get("correo", ""))
        telefono = c2.text_input("Teléfono / WhatsApp", c.get("telefono", ""), placeholder="+56 9 1234 5678")
        opciones = planes + ([c["plan"]] if c.get("plan") and c["plan"] not in planes else []) + ["Otro"]
        plan = c3.selectbox("Plan", opciones, index=opciones.index(c["plan"]) if c.get("plan") in opciones else 0)
        ciclo = c1.selectbox("Paga cada", list(P.CICLOS), index=list(P.CICLOS).index(c.get("ciclo", "mensual")),
                             format_func=lambda x: {"mensual": "Mes", "trimestral": "Trimestre", "semestral": "Semestre", "anual": "Año"}[x])
        precio = c2.number_input("Precio por período", 0.0, None, float(c.get("precio") or 0), step=1000.0, format="%.0f")
        inicio = c3.date_input("Inicio del servicio", dt.date.fromisoformat(c["inicio"]) if c.get("inicio") else dt.date.today(),
                               format="DD/MM/YYYY")
        estado = c1.selectbox("Estado", P.ESTADOS_CLIENTE, index=P.ESTADOS_CLIENTE.index(c.get("estado", "Activo")))
        notas = st.text_area("Notas", c.get("notas", ""), height=70)
        if st.form_submit_button("💾 Guardar cliente", type="primary"):
            try:
                P.guardar_cliente(u["usuario"], {"id": c.get("id"), "empresa": empresa, "contacto": contacto, "pais": pais,
                                                 "correo": correo, "telefono": telefono, "plan": plan, "ciclo": ciclo,
                                                 "precio": precio, "inicio": inicio.isoformat(), "estado": estado, "notas": notas})
                aviso(f"Cliente «{empresa.strip()}» guardado.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))


def pagina_clientes(u: dict) -> None:
    st.title("Clientes y pagos")
    st.caption("Tu lista de clientes, lo que paga cada uno y hasta cuándo está pagado. Queda solo en este computador.")
    t1, t_web, t2, t3, t4, t5 = st.tabs(["📋 Clientes", "🆕 Cuentas de la web", "➕ Agregar cliente", "💵 Registrar pago",
                                      "🧾 Historial de pagos", "📣 Cobrar"])
    with t_web:
        cuentas_web(u)
    filas = P.resumen_clientes()
    with t1:
        if not filas:
            st.caption("Todavía no hay clientes. Agrégalos en «➕ Agregar cliente».")
        else:
            c1, c2 = st.columns([2, 1])
            buscar = c1.text_input("Buscar", placeholder="Empresa, contacto o correo", label_visibility="collapsed")
            situ = c2.multiselect("Situación", list(ICONO_SITUACION), placeholder="Todas las situaciones",
                                  format_func=ICONO_SITUACION.get, label_visibility="collapsed")
            vista = [f for f in filas if (not situ or f["situacion"] in situ)
                     and (not buscar or buscar.lower() in f"{f['empresa']} {f['contacto']} {f['correo']}".lower())]
            df = pd.DataFrame([{"Empresa": f["empresa"], "Contacto": f["contacto"], "Plan": f["plan"],
                                "Precio": dinero(f["precio"]) + " / " + f["ciclo"].replace("mensual", "mes").replace("anual", "año"),
                                "Situación": ICONO_SITUACION[f["situacion"]],
                                "Pagado hasta": dt.date.fromisoformat(f["pagado_hasta"]).strftime("%d-%m-%Y"),
                                "Debe": dinero(f["deuda"]) if f["deuda"] else "—", "Total pagado": dinero(f["total_pagado"]),
                                "Correo": f["correo"], "Teléfono": f["telefono"], "País": f["pais"]} for f in vista])
            st.dataframe(df, hide_index=True, use_container_width=True)
            st.download_button("⬇️ Descargar clientes (CSV para Excel)", P.exportar_clientes_csv(), "clientes_datacleanboard.csv", "text/csv")
            st.divider()
            st.markdown("**Editar o borrar un cliente**")
            ids = {f["id"]: f["empresa"] for f in filas}
            cid = st.selectbox("Cliente", list(ids), format_func=ids.get, key="cli_editar")
            _form_cliente(f"editar_{cid}", P.cliente(cid), u)
            if st.checkbox(f"Quiero borrar a «{ids[cid]}» y todos sus pagos", key=f"conf_borrar_{cid}"):
                if st.button("🗑️ Borrar cliente"):
                    P.borrar_cliente(u["usuario"], cid)
                    aviso(f"Cliente «{ids[cid]}» borrado.")
                    st.rerun()
    with t2:
        _form_cliente("nuevo_cliente", {}, u)
    with t3:
        if not filas:
            st.caption("Primero agrega un cliente.")
        else:
            ids = {f["id"]: f for f in filas}
            cid = st.selectbox("Cliente", list(ids), format_func=lambda x: f"{ids[x]['empresa']} · {ICONO_SITUACION[ids[x]['situacion']]}",
                               key="pago_cli")
            f = ids[cid]
            nombre_ciclo = {"mensual": "mes(es)", "trimestral": "trimestre(s)", "semestral": "semestre(s)", "anual": "año(s)"}[f["ciclo"]]
            st.caption(f"Pagado hasta el {dt.date.fromisoformat(f['pagado_hasta']):%d-%m-%Y}. Precio: {dinero(f['precio'])} por {f['ciclo'].replace('mensual','mes').replace('anual','año')}.")
            with st.form(f"pago_{cid}", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                periodos = c1.number_input(f"¿Cuántos {nombre_ciclo} paga?", 0, 60, max(f["periodos_debe"], 1))
                monto = c2.number_input("Monto recibido", 0.0, None, float(f["precio"] or 0) * max(f["periodos_debe"], 1),
                                        step=1000.0, format="%.0f")
                fecha = c3.date_input("Fecha del pago", dt.date.today(), format="DD/MM/YYYY")
                medio = c1.selectbox("Medio de pago", P.MEDIOS)
                nota = c2.text_input("Nota (n° de boleta, comprobante…)")
                planilla = P.destino_registro().startswith("https://script.google.com/") and bool(P.clave_registro())
                mandar = c3.checkbox("📧 Enviar comprobante por correo", value=planilla and "@" in str(f.get("correo")),
                                     disabled=not planilla,
                                     help="Se envía al correo del cliente (con copia para ti) desde tu planilla de Google, "
                                          "con el detalle del pago y un PDF." if planilla else
                                          "Conecta primero la planilla de Google en «Datos, precios y contacto».")
                if st.form_submit_button("💵 Registrar pago", type="primary"):
                    try:
                        pago = P.registrar_pago(u["usuario"], cid, monto, fecha.isoformat(), periodos, medio, nota)
                    except ValueError as e:
                        st.error(str(e))
                    else:
                        texto = f"Pago de {dinero(monto)} registrado para {f['empresa']}."
                        if mandar:
                            try:
                                numero = P.enviar_comprobante(f, pago, P.producto().get("moneda", "CLP"))
                                P.marcar_comprobante(pago["id"], numero)
                                texto += f" Comprobante {numero} enviado a {f['correo']}."
                            except ValueError as e:
                                texto += f" No se pudo enviar el comprobante: {e}"
                        aviso(texto, "success" if "No se pudo" not in texto else "warning")
                        st.rerun()
    with t4:
        pg = P.pagos()
        if not pg:
            st.caption("Todavía no hay pagos registrados.")
        else:
            nombres = {c["id"]: c["empresa"] for c in P.clientes()}
            df = pd.DataFrame([{"Fecha": p["fecha"], "Cliente": nombres.get(p["cliente_id"], "?"), "Monto": float(p["monto"]),
                                "Meses que cubre": p["meses"], "Medio": p["medio"], "Nota": p["nota"],
                                "Comprobante": p.get("comprobante", "—"), "id": p["id"]}
                               for p in sorted(pg, key=lambda x: x["fecha"], reverse=True)])
            st.dataframe(df.drop(columns="id").assign(Monto=df["Monto"].map(dinero)), hide_index=True, use_container_width=True)
            st.download_button("⬇️ Descargar pagos (CSV para Excel)", df.drop(columns="id").to_csv(index=False, sep=";").encode("utf-8-sig"),
                               "pagos_datacleanboard.csv", "text/csv")
            with st.expander("📧 Enviar o reenviar el comprobante de un pago"):
                pid_c = st.selectbox("Pago", df["id"], key="pago_comprobante", format_func=lambda x: " · ".join(
                    str(v) for v in df.loc[df["id"] == x, ["Fecha", "Cliente", "Monto"]].iloc[0].map(lambda v: dinero(v) if isinstance(v, float) else v)))
                if st.button("📧 Enviar comprobante"):
                    pago = next(p for p in pg if p["id"] == pid_c)
                    cli = P.cliente(pago["cliente_id"]) or {}
                    try:
                        numero = P.enviar_comprobante(cli, pago, P.producto().get("moneda", "CLP"))
                        P.marcar_comprobante(pid_c, numero)
                        aviso(f"Comprobante {numero} enviado a {cli.get('correo')}.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            with st.expander("Borrar un pago anotado por error"):
                pid = st.selectbox("Pago", df["id"], format_func=lambda x: " · ".join(
                    str(v) for v in df.loc[df["id"] == x, ["Fecha", "Cliente", "Monto"]].iloc[0].map(lambda v: dinero(v) if isinstance(v, float) else v)))
                if st.button("🗑️ Borrar este pago"):
                    P.borrar_pago(u["usuario"], pid)
                    aviso("Pago borrado.")
                    st.rerun()
    with t5:
        st.caption("Botones para enviar un recordatorio de pago ya escrito, por WhatsApp o correo.")
        pendientes = [f for f in filas if f["situacion"] in ("Atrasado", "Por vencer")]
        if not pendientes:
            st.success("Nadie está atrasado ni por vencer en los próximos 7 días.")
        else:
            tabla_cobro(pendientes)


def cuentas_web(u: dict) -> None:
    st.caption("Las personas que crearon su cuenta en la página web antes de descargar o contratar. "
               "Pásalas a tus clientes para hacerles seguimiento y cobrarles.")
    if not P.destino_registro().startswith("https://script.google.com/"):
        st.info("Todavía no conectas la planilla de Google. Hazlo en «Datos, precios y contacto» → «Cuentas de la página web».")
        return
    if st.button("🔄 Traer cuentas nuevas", type="primary") or "cuentas_web" not in st.session_state:
        try:
            datos = P.leer_planilla()
            st.session_state["cuentas_web"], st.session_state["pagos_web"] = datos["cuentas"], datos["pagos"]
            st.session_state.pop("cuentas_web_error", None)
        except ValueError as e:
            st.session_state["cuentas_web"], st.session_state["pagos_web"] = [], []
            st.session_state["cuentas_web_error"] = str(e)
    if st.session_state.get("cuentas_web_error"):
        st.error(st.session_state["cuentas_web_error"])
        return
    cuentas = st.session_state["cuentas_web"]
    pagos_web = st.session_state.get("pagos_web") or []
    if pagos_web:
        with st.expander(f"🧾 Comprobantes enviados ({len(pagos_web)}) · Mercado Pago automático y los del panel"):
            st.dataframe(pd.DataFrame([{"Fecha": p["fecha"], "Comprobante": p.get("comprobante"), "Cliente": p.get("empresa"),
                                        "Monto": p.get("monto"), "Moneda": p.get("moneda"), "Medio": p.get("medio"),
                                        "Origen": p.get("origen"), "Enviado a": p.get("enviado_a")} for p in pagos_web]),
                         hide_index=True, use_container_width=True)
    if cuentas or pagos_web:
        borrar_filas_web(cuentas, pagos_web)
    if not cuentas:
        st.caption("Todavía nadie ha creado una cuenta.")
        return
    lista = P.clientes()
    nuevas = [c for c in cuentas if not P.cuenta_ya_es_cliente(c, lista)]
    situacion = [P.situacion_cuenta(c) for c in cuentas]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Cuentas", len(cuentas))
    c2.metric("En prueba", situacion.count("En prueba"), help="Confirmaron su correo y están en sus días gratis.")
    c3.metric("Prueba terminada", situacion.count("Prueba terminada"), help="Se acabaron sus días gratis y no han pagado: escríbeles para ofrecerles el plan.")
    c4.metric("Sin confirmar correo", situacion.count("Correo sin confirmar"))
    c5.metric("Sin pasar a clientes", len(nuevas))
    df = pd.DataFrame([{"Fecha": c["fecha"], "Situación": s, "Tipo": c.get("tipo"), "Empresa": c.get("empresa"), "Plan elegido": c.get("plan"),
                        "Moneda": c.get("moneda"), "Contacto": c.get("nombre"),
                        "Correo": c.get("correo"), "Teléfono": c.get("telefono"), "Rubro": c.get("rubro"),
                        "Personas": c.get("tamano"), "Ciudad": c.get("ciudad"), "País": c.get("pais"),
                        "Estado": c.get("estado"),
                        "Correo confirmado": "✅ Sí" if c.get("confirmado") in (True, "TRUE", "true") else "No",
                        "Medio de pago": "✅ Registrado" if c.get("pago_registrado") in (True, "TRUE", "true") else "—",
                        "Cobro automático": "Sí" if c.get("cobro_automatico") else "No",
                        "Ya es cliente": "No" if c in nuevas else "Sí"} for c, s in zip(cuentas, situacion)])
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.download_button("⬇️ Descargar cuentas (CSV para Excel)", P.exportar_cuentas_csv(cuentas), "cuentas_web_datacleanboard.csv", "text/csv")
    if nuevas:
        st.divider()
        st.markdown("**Hacer seguimiento**")
        ids = {i: c for i, c in enumerate(nuevas)}
        i = st.selectbox("Cuenta", list(ids), format_func=lambda x: f"{ids[x].get('empresa')} · {ids[x].get('nombre')} · {ids[x]['fecha']}",
                         key="cw_cuenta")
        c = ids[i]
        b1, b2, b3 = st.columns(3)
        if b1.button("➕ Pasar a clientes", use_container_width=True):
            try:
                P.cuenta_a_cliente(u["usuario"], c)
                aviso(f"«{c.get('empresa')}» quedó en tus clientes (en prueba).")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
        saludo = (f"Hola {str(c.get('nombre') or '').split(' ')[0]}, te escribimos de DataCleanboard. Vimos que creaste tu cuenta para "
                  f"{c.get('empresa')}. ¿Pudiste instalarlo? Si quieres, te ayudamos a cargar tus datos y armar tu primer informe.")
        wa = P.L.enlace_whatsapp(c.get("telefono", ""), saludo)
        if wa:
            b2.link_button("💬 Escribir por WhatsApp", wa, use_container_width=True)
        if c.get("correo"):
            b3.link_button("✉️ Escribir por correo", f"mailto:{c['correo']}?subject={quote('Tu cuenta de DataCleanboard')}&body={quote(saludo)}",
                           use_container_width=True)


def borrar_filas_web(cuentas: list, pagos_web: list) -> None:
    """Borra de la planilla de Google las cuentas o comprobantes de prueba (las de «PRUEBA» vienen marcadas)."""
    prueba = lambda f: P.es_fila_de_prueba(f)  # noqa: E731
    n = sum(map(prueba, cuentas)) + sum(map(prueba, pagos_web))
    with st.expander(f"🗑️ Borrar filas de prueba de la planilla{f' ({n} de prueba)' if n else ''}"):
        st.caption("Borra la fila completa de la planilla de Google. No se puede deshacer. "
                   "Las cuentas y comprobantes con «PRUEBA» en el nombre o un correo de ejemplo ya vienen marcados.")
        op_c = {str(c.get("id")): f"{c.get('empresa') or '—'} · {c.get('correo') or 'sin correo'} · {c.get('fecha')}"
                for c in cuentas if c.get("id")}
        op_p = {str(p.get("comprobante")): f"{p.get('comprobante')} · {p.get('empresa') or '—'} · {p.get('monto')} {p.get('moneda') or ''}"
                for p in pagos_web if p.get("comprobante")}
        sel_c = st.multiselect("Cuentas", list(op_c), format_func=op_c.get, key="bw_cuentas",
                               default=[str(c.get("id")) for c in cuentas if prueba(c) and str(c.get("id")) in op_c])
        sel_p = st.multiselect("Comprobantes (hoja «Pagos»)", list(op_p), format_func=op_p.get, key="bw_pagos",
                               default=[str(p.get("comprobante")) for p in pagos_web if prueba(p) and str(p.get("comprobante")) in op_p])
        seguro = st.checkbox("Sí, quiero borrar estas filas para siempre", key="bw_seguro")
        if st.button("🗑️ Borrar de la planilla", disabled=not (seguro and (sel_c or sel_p))):
            try:
                total = (P.borrar_filas_planilla("cuentas", sel_c) if sel_c else 0) + \
                        (P.borrar_filas_planilla("pagos", sel_p) if sel_p else 0)
                st.session_state.pop("cuentas_web", None)
                aviso(f"Se borraron {total} fila(s) de la planilla.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))


# ─────────────────────────── Contactos del formulario de la web ───────────────────────────
ICONO_ESTADO_CONTACTO = {"Nuevo": "🆕 Nuevo", "Respondido": "💬 Respondido", "Es cliente": "✅ Es cliente", "Descartado": "✖️ Descartado"}
FORMSPREE = "https://formspree.io/forms"


def pagina_contactos(u: dict) -> None:
    st.title("Contactos de la web")
    st.caption("Las personas que escribieron en el formulario de contacto de la página: quiénes son, qué necesitan y en qué va "
               "cada una. Los datos quedan en tu planilla de Google, nunca en la página web ni en GitHub.")
    if not P.destino_registro().startswith("https://script.google.com/"):
        st.info("Primero conecta la planilla de Google en «Datos, precios y contacto» → «Cuentas de la página web». "
                f"Mientras tanto, los mensajes están en [Formspree → Submissions]({FORMSPREE}).", icon=":material/info:")
        return
    arriba = st.columns([1, 3], vertical_alignment="center")
    if arriba[0].button("Traer mensajes nuevos", icon=":material/refresh:", type="primary", use_container_width=True) \
            or "contactos_web" not in st.session_state:
        try:
            st.session_state["contactos_web"] = P.traer_contactos()
            st.session_state.pop("contactos_web_error", None)
        except ValueError as e:
            st.session_state["contactos_web"], st.session_state["contactos_web_error"] = [], str(e)
    if st.session_state.get("contactos_web_error"):
        st.error(st.session_state["contactos_web_error"])
        return
    contactos = st.session_state["contactos_web"]
    if contactos is None:
        st.warning("**Falta un paso: actualizar el script de tu planilla de Google** (una sola vez, 3 minutos). Tu planilla "
                   "todavía no guarda los mensajes del formulario.", icon=":material/update:")
        st.markdown(
            "1. Abre tu planilla de cuentas → **Extensiones → Apps Script**.\n"
            "2. Borra todo y pega el archivo **herramientas/registro_google.gs** de tu carpeta (botón de abajo). "
            "**Antes de pegar, copia tu CLAVE_PANEL** (y MP_ACCESS_TOKEN si lo usas) y vuelve a ponerla en el código nuevo.\n"
            "3. **Implementar → Gestionar implementaciones → ✏️ editar → Versión: «Nueva versión» → Implementar.** "
            "La dirección /exec sigue igual: no hay que cambiar nada en la web.\n"
            "4. Vuelve aquí y pulsa **Traer mensajes nuevos**.\n\n"
            f"Los mensajes que llegaron antes de este cambio siguen en [Formspree → Submissions]({FORMSPREE}).")
        if P.SCRIPT_REGISTRO.exists():
            st.download_button("Descargar registro_google.gs", P.SCRIPT_REGISTRO.read_bytes(), "registro_google.gs",
                               "text/plain", icon=":material/download:")
        return
    arriba[1].caption(f"Los mensajes anteriores al {dt.date(2026, 12, 31):%d-%m-%Y} siguen solo en [Formspree]({FORMSPREE}). "
                      "El aviso por correo de cada mensaje nuevo te sigue llegando.")
    if not contactos:
        st.info("Todavía nadie ha escrito por el formulario. Cuando alguien lo haga, aparecerá aquí con sus datos.", icon=":material/inbox:")
        return
    hoy = dt.date.today()
    estados = [c["estado"] for c in contactos]
    semana = sum(c["fecha"][:10] >= (hoy - dt.timedelta(days=6)).isoformat() for c in contactos)
    k = st.columns(4)
    k[0].metric("📨 Mensajes", len(contactos))
    k[1].metric("🆕 Por responder", estados.count("Nuevo"), help="Escribieron y todavía no los marcas como respondidos.")
    k[2].metric("📅 Últimos 7 días", semana)
    k[3].metric("✅ Ya son clientes", estados.count("Es cliente"))

    f1, f2 = st.columns([1, 2])
    ver = f1.multiselect("Mostrar", P.ESTADOS_CONTACTO, default=["Nuevo", "Respondido", "Es cliente"], key="ct_ver")
    buscar = f2.text_input("Buscar", placeholder="Nombre, empresa, correo o palabra del mensaje", key="ct_buscar").strip().lower()
    vista = [c for c in contactos if c["estado"] in ver and
             (not buscar or buscar in " ".join(str(c.get(x, "")) for x in ("nombre", "empresa", "correo", "telefono", "mensaje", "motivo")).lower())]
    st.dataframe(pd.DataFrame([{"Fecha": c["fecha"], "Estado": ICONO_ESTADO_CONTACTO.get(c["estado"], c["estado"]),
                                "Nombre": c.get("nombre"), "Empresa": c.get("empresa"), "Correo": c.get("correo"),
                                "Teléfono": c.get("telefono"), "Motivo": c.get("motivo"), "Mensaje": c.get("mensaje"),
                                "Nota": c.get("nota")} for c in vista],
                              columns=["Fecha", "Estado", "Nombre", "Empresa", "Correo", "Teléfono", "Motivo", "Mensaje", "Nota"]),
                 hide_index=True, use_container_width=True,
                 column_config={"Mensaje": st.column_config.TextColumn(width="large")})
    st.download_button("Descargar contactos (CSV para Excel)", P.exportar_contactos_csv(vista), "contactos_web_datacleanboard.csv",
                       "text/csv", icon=":material/download:")
    if not vista:
        return

    st.subheader("Responder y hacer seguimiento")
    ids = {c["id"]: c for c in vista if c.get("id")}
    cid = st.selectbox("Contacto", list(ids), key="ct_sel",
                       format_func=lambda i: f"{ids[i]['fecha']} · {ids[i].get('nombre') or '—'} · {ids[i].get('empresa') or ids[i].get('correo')}")
    c = ids[cid]
    izq, der = st.columns([1.4, 1])
    with izq, st.container(border=True):
        st.markdown(f"**{html.escape(c.get('nombre') or '—')}**" + (f" · {html.escape(c['empresa'])}" if c.get("empresa") else ""))
        st.caption(" · ".join(x for x in (c.get("correo"), c.get("telefono"), c.get("motivo"), f"idioma {c['idioma']}" if c.get("idioma") else "") if x))
        st.text(c.get("mensaje") or "")
        nombre = (c.get("nombre") or "").split(" ")[0]
        saludo = f"Hola {nombre}, gracias por escribirnos a DataCleanboard. "
        b = st.columns(2)
        if c.get("correo"):
            b[0].link_button("Responder por correo", f"mailto:{c['correo']}?subject={quote('Re: ' + (c.get('motivo') or 'Tu mensaje a DataCleanboard'))}"
                             f"&body={quote(saludo)}", icon=":material/mail:", use_container_width=True)
        wa = P.enlace_whatsapp(c.get("telefono"), saludo)
        if wa:
            b[1].link_button("Escribir por WhatsApp", wa, icon=":material/chat:", use_container_width=True)
    with der, st.container(border=True):
        with st.form(f"ct_form_{cid}"):
            estado = st.selectbox("Estado", P.ESTADOS_CONTACTO, index=P.ESTADOS_CONTACTO.index(c["estado"]) if c["estado"] in P.ESTADOS_CONTACTO else 0,
                                  format_func=ICONO_ESTADO_CONTACTO.get)
            nota = st.text_area("Nota (solo para ti)", value=c.get("nota") or "", placeholder="Ej.: le mandé la demo, llamar el lunes")
            if st.form_submit_button("Guardar", type="primary", use_container_width=True):
                try:
                    P.cambiar_contacto(cid, estado, nota)
                    P.anotar(u["usuario"], f"Contacto {cid}: {estado}")
                    st.session_state.pop("contactos_web", None)
                    aviso("Contacto actualizado.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        ya = P.cuenta_ya_es_cliente({"correo": c.get("correo"), "empresa": c.get("empresa") or "\0"})
        if st.button("Pasar a clientes", icon=":material/person_add:", disabled=ya, use_container_width=True,
                     help="Ya está en «Clientes y pagos»." if ya else "Lo agrega a «Clientes y pagos» en prueba, para seguirlo y cobrarle."):
            try:
                P.contacto_a_cliente(u["usuario"], c)
                P.cambiar_contacto(cid, "Es cliente")
                st.session_state.pop("contactos_web", None)
                aviso(f"{c.get('empresa') or c.get('nombre')} quedó en «Clientes y pagos». Completa su plan y precio allí.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    with st.expander("🗑️ Borrar mensajes de prueba"):
        st.caption("Borra la fila completa de la planilla de Google. No se puede deshacer.")
        op = {i: f"{x['fecha']} · {x.get('nombre') or '—'} · {x.get('correo')}" for i, x in ids.items()}
        sel = st.multiselect("Mensajes", list(op), format_func=op.get, key="ct_borrar")
        seguro = st.checkbox("Sí, quiero borrar estos mensajes para siempre", key="ct_seguro")
        if st.button("Borrar de la planilla", icon=":material/delete:", disabled=not (seguro and sel)):
            try:
                n = P.borrar_filas_planilla("contactos", sel)
                st.session_state.pop("contactos_web", None)
                aviso(f"Se borraron {n} mensaje(s).")
                st.rerun()
            except ValueError as e:
                st.error(str(e))


def pagina_contenido(u: dict) -> None:
    st.title("Contenido de la web")
    st.caption("Lo que explica en detalle qué hace DataCleanboard. Agrega, cambia o borra filas como en Excel "
               "(la fila vacía de abajo sirve para agregar; para borrar, marca la fila y pulsa la papelera). "
               "Escribe en español: al publicar, el inglés y el portugués se traducen solos.")
    prod = P.producto()
    st.subheader("Cómo funciona, paso a paso")
    det = pd.DataFrame([{"Ícono": d.get("icono", ""), "Título": d.get("titulo", ""), "Texto": d.get("texto", ""),
                         "Puntos (separados por ;)": "; ".join(d.get("puntos", []))} for d in prod.get("detalle", [])],
                       columns=["Ícono", "Título", "Texto", "Puntos (separados por ;)"])
    det = st.data_editor(det, num_rows="dynamic", use_container_width=True, hide_index=True, key="ed_detalle",
                         column_config={"Ícono": st.column_config.TextColumn(width="small"),
                                        "Texto": st.column_config.TextColumn(width="large")})
    st.subheader("Preguntas frecuentes")
    faq = pd.DataFrame([{"Pregunta": q.get("pregunta", ""), "Respuesta": q.get("respuesta", "")}
                        for q in prod.get("preguntas_frecuentes", [])], columns=["Pregunta", "Respuesta"])
    faq = st.data_editor(faq, num_rows="dynamic", use_container_width=True, hide_index=True, key="ed_faq",
                         column_config={"Respuesta": st.column_config.TextColumn(width="large")})
    st.subheader("Funciones (las 6 tarjetas de arriba)")
    st.caption("Esas tarjetas están traducidas a inglés y portugués dentro de la página, por eso no se editan aquí.")
    if st.button("💾 Guardar contenido", type="primary"):
        txt = lambda v: "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()  # noqa: E731
        prod["detalle"] = [{"icono": txt(r["Ícono"]), "titulo": txt(r["Título"]), "texto": txt(r["Texto"]),
                            "puntos": [x.strip() for x in txt(r["Puntos (separados por ;)"]).split(";") if x.strip()]}
                           for _, r in det.iterrows() if txt(r["Título"])]
        prod["preguntas_frecuentes"] = [{"pregunta": txt(r["Pregunta"]), "respuesta": txt(r["Respuesta"])}
                                        for _, r in faq.iterrows() if txt(r["Pregunta"])]
        P.guardar_producto(prod)
        P.anotar(u["usuario"], "Editó el contenido de la página web (paso a paso y preguntas)")
        aviso("Guardado en este computador. Ve a «Publicar» para subirlo a la página web.")
        st.rerun()


NUEVO = "➕ Escribir un artículo o noticia nueva"


def pagina_portada(u: dict) -> None:
    st.title("Portada y consultor")
    st.caption("Lo primero que ve quien entra a la página: la frase principal, el ejemplo animado de preguntas y la "
               "sección «Tu consultor de datos». Escribe en simple, sin palabras técnicas. Basta con escribir en "
               "español: al publicar, el inglés y el portugués se traducen solos. Luego pulsa «Publicar».")
    idioma = st.radio("Idioma", list(P.IDIOMAS), format_func=P.IDIOMAS.get, horizontal=True, key="po_idioma")
    x = P.portada().get(idioma) or {}
    c = x.get("consultor") or {}
    k = f"po_{idioma}_"
    txt = lambda v: "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()  # noqa: E731
    with st.form(k + "form"):
        st.subheader("Arriba de todo")
        eti = st.text_input("Texto pequeño sobre la frase", x.get("eti", ""), key=k + "eti")
        titulo = st.text_area("Frase principal (la más grande)", x.get("titulo", ""), height=70, key=k + "tit")
        formatos = st.text_input("Línea pequeña con los tipos de archivo", x.get("formatos", ""), key=k + "for")
        bajada = st.text_area("Frase de apoyo", x.get("bajada", ""), height=80, key=k + "baj")
        c1, c2 = st.columns(2)
        boton = c1.text_input("Texto del botón", x.get("boton", ""), key=k + "bot")
        archivo = c2.text_input("Nombre del archivo del ejemplo", x.get("demo_archivo", ""), key=k + "arch")
        pasos = (x.get("demo_pasos") or []) + ["", "", ""]
        cc = st.columns(3)
        demo_pasos = [cc[i].text_input(f"Paso {i + 1} del ejemplo", pasos[i], key=k + f"paso{i}") for i in range(3)]
        st.markdown("**Preguntas que aparecen solas en el ejemplo** (con su respuesta)")
        preg = pd.DataFrame([{"Pregunta": q.get("pregunta", ""), "Respuesta": q.get("respuesta", "")} for q in x.get("preguntas", [])],
                            columns=["Pregunta", "Respuesta"])
        preg = st.data_editor(preg, num_rows="dynamic", use_container_width=True, hide_index=True, key=k + "preg")
        st.subheader("Tu consultor de datos")
        cs_titulo = st.text_input("Título", c.get("titulo", ""), key=k + "ct")
        cs_sub = st.text_area("Texto", c.get("sub", ""), height=70, key=k + "cs")
        puntos = st.text_area("Lo que hace (una línea por punto)", "\n".join(c.get("puntos", [])), height=130, key=k + "cp")
        st.markdown("**Ejemplo** (que se note que es un ejemplo: las cifras reales las calcula la app con los datos de cada cliente)")
        ej = st.text_input("Título del ejemplo", c.get("ejemplo_titulo", ""), key=k + "ce")
        alerta = st.text_input("🔔 Alerta", c.get("alerta", ""), key=k + "ca")
        causa = st.text_input("🔍 Por qué pasó", c.get("causa", ""), key=k + "cc")
        pron = st.text_input("🔮 Pronóstico", c.get("pronostico", ""), key=k + "cpr")
        consejos = st.text_area("💡 Qué hacer para vender más (una línea por consejo)", "\n".join(c.get("consejos", [])),
                                height=110, key=k + "cco")
        nota = st.text_input("Nota bajo el ejemplo", c.get("nota", ""), key=k + "cn")
        if st.form_submit_button("💾 Guardar", type="primary"):
            try:
                P.guardar_portada(u["usuario"], idioma, {
                    "eti": eti, "titulo": titulo, "formatos": formatos, "bajada": bajada, "boton": boton, "demo_archivo": archivo,
                    "demo_pasos": demo_pasos,
                    "preguntas": [{"pregunta": txt(r["Pregunta"]), "respuesta": txt(r["Respuesta"])} for _, r in preg.iterrows()],
                    "consultor": {"titulo": cs_titulo, "sub": cs_sub, "puntos": puntos.splitlines(), "ejemplo_titulo": ej,
                                  "alerta": alerta, "causa": causa, "pronostico": pron, "consejos": consejos.splitlines(),
                                  "nota": nota}})
                aviso(f"Guardado ({P.IDIOMAS[idioma].lower()}). Ve a «Publicar» para subirlo a la página web.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    st.link_button("Ver la portada", WEB, icon=":material/open_in_new:")


def pagina_nosotros(u: dict) -> None:
    st.title("Quiénes somos y diferencias")
    st.caption("Lo que se ve en la página «Nosotros» (nosotros.html) y en el bloque «Por qué DataCleanboard» de la portada "
               "(las 4 primeras diferencias). Basta con escribir en español: al publicar, el inglés y el portugués "
               "se traducen solos. Luego pulsa «Publicar».")
    idioma = st.radio("Idioma", list(P.IDIOMAS), format_func=P.IDIOMAS.get, horizontal=True, key="nos_idioma")
    d = P.nosotros()
    x = d.get(idioma) or {}
    k = f"nos_{idioma}_"
    txt = lambda v: "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()  # noqa: E731

    def tabla_tarjetas(nombre: str, titulo: str) -> pd.DataFrame:
        st.subheader(titulo)
        df = pd.DataFrame([{"Ícono": i.get("icono", ""), "Título": i.get("titulo", ""), "Texto": i.get("texto", "")}
                           for i in x.get(nombre, [])], columns=["Ícono", "Título", "Texto"])
        return st.data_editor(df, num_rows="dynamic", use_container_width=True, hide_index=True, key=k + nombre,
                              column_config={"Ícono": st.column_config.TextColumn(width="small"),
                                             "Texto": st.column_config.TextColumn(width="large")})

    with st.form(k + "form"):
        st.subheader("Quiénes somos")
        c1, c2 = st.columns([1, 3])
        quienes_titulo = c1.text_input("Título", x.get("quienes_titulo", ""), key=k + "qt")
        quienes_texto = c2.text_area("Quiénes somos", x.get("quienes_texto", ""), height=120, key=k + "q")
        c1, c2 = st.columns([1, 3])
        que_hacemos = c1.text_input("Título", x.get("que_hacemos", ""), key=k + "ht")
        que_hacemos_texto = c2.text_area("Qué hacemos", x.get("que_hacemos_texto", ""), height=90, key=k + "h")
        c1, c2 = st.columns(2)
        mision = c1.text_area("Misión", x.get("mision", ""), height=100, key=k + "m")
        vision = c2.text_area("Visión", x.get("vision", ""), height=100, key=k + "v")
        valores = tabla_tarjetas("valores", "Lo que nos guía (valores)")
        diferencias = tabla_tarjetas("diferencias", "Qué nos hace diferentes")
        st.subheader("Comparación con otras herramientas")
        st.caption("Escribe solo lo que se pueda comprobar en la página oficial de cada herramienta, y revisa los precios de vez en cuando.")
        cols = (x.get("columnas") or ["", "DataCleanboard", "Power BI", "Tableau", "Excel a mano"]) + [""] * 5
        cc = st.columns(4)
        nombres = [cc[i - 1].text_input(f"Columna {i + 1}", cols[i], key=k + f"col{i}") for i in range(1, 5)]
        comp = pd.DataFrame([dict(zip(["Aspecto", "c1", "c2", "c3", "c4"], (f + [""] * 5)[:5])) for f in x.get("comparacion", [])],
                            columns=["Aspecto", "c1", "c2", "c3", "c4"])
        comp = st.data_editor(comp, num_rows="dynamic", use_container_width=True, hide_index=True, key=k + "comp",
                              column_config={f"c{i}": st.column_config.TextColumn(nombres[i - 1] or f"Columna {i + 1}")
                                             for i in range(1, 5)})
        cuando = st.text_area("¿Cuándo conviene otra herramienta? (para que la comparación sea justa)", x.get("cuando_otros", ""),
                              height=100, key=k + "c")
        nota = st.text_area("Nota bajo la tabla (fecha de los precios y marcas)", x.get("nota_fuentes", ""), height=70, key=k + "n")
        servicios = tabla_tarjetas("servicios", "Nuestros servicios")
        if st.form_submit_button("💾 Guardar", type="primary"):
            lista = lambda df: [{"icono": txt(r["Ícono"]), "titulo": txt(r["Título"]), "texto": txt(r["Texto"])}  # noqa: E731
                                for _, r in df.iterrows()]
            try:
                P.guardar_nosotros(u["usuario"], idioma, {
                    "quienes_titulo": quienes_titulo, "quienes_texto": quienes_texto, "que_hacemos": que_hacemos,
                    "que_hacemos_texto": que_hacemos_texto, "mision": mision, "vision": vision, "cuando_otros": cuando,
                    "nota_fuentes": nota, "valores": lista(valores), "diferencias": lista(diferencias),
                    "servicios": lista(servicios), "columnas": [""] + nombres,
                    "comparacion": [[txt(r[c]) for c in ["Aspecto", "c1", "c2", "c3", "c4"]] for _, r in comp.iterrows()]})
                aviso(f"Guardado ({P.IDIOMAS[idioma].lower()}). Ve a «Publicar» para subirlo a la página web.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    st.link_button("Ver la página «Nosotros»", f"{WEB}nosotros.html", icon=":material/open_in_new:")


def pagina_blog(u: dict) -> None:
    st.title("Artículos y noticias")
    st.caption("Lo que aparece en el blog de la página web (blog.html) y en la portada (los 3 más recientes). "
               "Basta con escribir en español: si dejas vacío inglés o portugués, se traducen solos al publicar. "
               "Al guardar queda en este computador; luego pulsa «Publicar».")
    d = P.blog()
    arts, cats = d["articulos"], d["categorias"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Publicados", sum(1 for a in arts if a.get("publicado", True)))
    c2.metric("Borradores", sum(1 for a in arts if not a.get("publicado", True)))
    c3.metric("Artículos", sum(1 for a in arts if a.get("tipo") == "articulo"))
    c4.metric("Noticias", sum(1 for a in arts if a.get("tipo") == "noticia"))
    t1, t2 = st.tabs(["✍️ Escribir y editar", "🏷️ Temas"])
    with t1:
        if arts:
            st.dataframe(pd.DataFrame([{
                "Fecha": a.get("fecha", ""), "Tipo": P.TIPOS_ARTICULO.get(a.get("tipo"), ""),
                "Título": (a.get("es") or {}).get("titulo", ""), "Tema": (cats.get(a.get("categoria")) or {}).get("es", a.get("categoria", "")),
                "Estado": "✅ Publicado" if a.get("publicado", True) else "📝 Borrador",
                "Idiomas": " ".join(k.upper() for k in P.IDIOMAS if (a.get(k) or {}).get("titulo")),
                "Destacado": "⭐" if a.get("destacado") else ""} for a in arts]),
                hide_index=True, use_container_width=True)
        ids = [a["id"] for a in arts]
        titulos = {a["id"]: f"{a.get('fecha', '')} · {(a.get('es') or {}).get('titulo', a['id'])}" for a in arts}
        if "ar_ir_a" in st.session_state:                  # tras guardar o borrar, se elige solo
            st.session_state["ar_elegido"] = st.session_state.pop("ar_ir_a")
        if st.session_state.get("ar_elegido") not in [NUEVO] + ids:
            st.session_state.pop("ar_elegido", None)
        elegido = st.selectbox("¿Qué quieres hacer?", [NUEVO] + ids, format_func=lambda x: x if x == NUEVO else "✏️ Editar: " + titulos[x],
                               key="ar_elegido")
        a = next((x for x in arts if x["id"] == elegido), None) or {}
        k = f"ar_{a.get('id', 'nuevo')}_"
        lista_cats = list(cats) or [""]
        with st.form(k + "form"):
            c1, c2, c3 = st.columns([1.2, 1, 1.4])
            tipo = c1.radio("Tipo", list(P.TIPOS_ARTICULO), format_func=P.TIPOS_ARTICULO.get, horizontal=True, key=k + "tipo",
                            index=list(P.TIPOS_ARTICULO).index(a.get("tipo", "articulo")) if a.get("tipo") in P.TIPOS_ARTICULO else 0)
            try:
                f0 = dt.date.fromisoformat(a.get("fecha", ""))
            except ValueError:
                f0 = dt.date.today()
            fecha = c2.date_input("Fecha", f0, key=k + "fecha", format="DD/MM/YYYY")
            categoria = c3.selectbox("Tema", lista_cats, key=k + "cat", format_func=lambda x: (cats.get(x) or {}).get("es", x or "(sin tema)"),
                                     index=lista_cats.index(a["categoria"]) if a.get("categoria") in lista_cats else 0)
            c1, c2, c3 = st.columns([1, 1.4, 2.4])
            icono = c1.text_input("Ícono (emoji)", a.get("icono", "📘"), key=k + "icono", max_chars=4)
            autor = c2.text_input("Autor", a.get("autor", "Equipo DataCleanboard"), key=k + "autor")
            imagen = c3.text_input("Imagen de portada (opcional)", a.get("imagen", ""), key=k + "img",
                                   placeholder="https://…/foto.jpg", help="Vacío: se muestra el ícono sobre un fondo de color.")
            c1, c2 = st.columns(2)
            publicado = c1.toggle("Publicado (visible en la web)", bool(a.get("publicado", True)), key=k + "pub",
                                  help="Apagado = borrador: se guarda, pero no aparece en la página.")
            destacado = c2.checkbox("Destacado (va grande, arriba del blog)", bool(a.get("destacado")), key=k + "dest")
            st.markdown("**Texto** · Markdown: `## Subtítulo`, `**negrita**`, `*cursiva*`, listas con `- ` y enlaces `[texto](https://…)`")
            textos = {}
            for idioma, tab in zip(P.IDIOMAS, st.tabs([f"{v}{' (obligatorio)' if i == 'es' else ''}" for i, v in P.IDIOMAS.items()])):
                x = a.get(idioma) or {}
                with tab:
                    textos[idioma] = {
                        "titulo": st.text_input("Título", x.get("titulo", ""), key=k + idioma + "t"),
                        "resumen": st.text_area("Resumen (1 o 2 frases; se ve en la tarjeta)", x.get("resumen", ""), height=80, key=k + idioma + "r"),
                        "cuerpo": st.text_area("Texto completo", x.get("cuerpo", ""), height=340, key=k + idioma + "c"),
                    }
            if st.form_submit_button("💾 Guardar", type="primary"):
                try:
                    art = P.guardar_articulo(u["usuario"], {"tipo": tipo, "fecha": fecha.isoformat(), "categoria": categoria,
                                                            "icono": icono, "imagen": imagen, "autor": autor, "publicado": publicado,
                                                            "destacado": destacado, **textos}, a.get("id"))
                    st.session_state["ar_ir_a"] = art["id"]
                    aviso(f"Guardado «{art['es']['titulo']}». Ve a «Publicar» para subirlo a la página web.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        if a:
            with st.expander("👁️ Vista previa (lo guardado, en español)"):
                es = a.get("es") or {}
                st.markdown(f"### {es.get('titulo', '')}\n\n*{es.get('resumen', '')}*\n\n{es.get('cuerpo', '')}")
            c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
            c1.link_button("Ver en la página web", f"{WEB}blog.html?a={quote(a['id'])}", icon=":material/open_in_new:",
                           help="Se ve con los cambios después de publicar.")
            seguro = c2.checkbox("Sí, borrarlo", key=k + "borrar_ok")
            if c2.button("🗑️ Borrar", key=k + "borrar", disabled=not seguro):
                P.borrar_articulo(u["usuario"], a["id"])
                st.session_state["ar_ir_a"] = NUEVO
                aviso("Borrado. Ve a «Publicar» para quitarlo también de la página web.", "info")
                st.rerun()
    with t2:
        st.caption("Los temas sirven para filtrar el blog. Agrega una fila para crear uno nuevo; la clave es una palabra corta sin espacios.")
        tabla = pd.DataFrame([{"Clave": key, "Español": v.get("es", ""), "Inglés": v.get("en", ""), "Portugués": v.get("pt", "")}
                              for key, v in cats.items()], columns=["Clave", "Español", "Inglés", "Portugués"])
        tabla = st.data_editor(tabla, num_rows="dynamic", use_container_width=True, hide_index=True, key="ed_temas")
        if st.button("💾 Guardar temas", type="primary"):
            txt = lambda v: "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()  # noqa: E731
            P.guardar_categorias(u["usuario"], {txt(r["Clave"]) or txt(r["Español"]): {"es": txt(r["Español"]), "en": txt(r["Inglés"]),
                                                                                      "pt": txt(r["Portugués"])} for _, r in tabla.iterrows()})
            aviso("Temas guardados. Ve a «Publicar» para subirlos a la página web.")
            st.rerun()


def pagina_web(u: dict) -> None:
    st.title("Datos, precios y contacto")
    st.caption("Estos datos se ven en la página web y dentro de la app (Licencia y planes, Ayuda). "
               "Al guardar quedan en este computador; luego pulsa «Publicar» para subirlos a la web.")
    prod = P.producto()
    s = prod.setdefault("soporte", {})
    c1, c2 = st.columns([3, 1], vertical_alignment="center")
    tc_txt = f"{float(prod.get('tipo_cambio_usd') or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    c1.caption(f"Clientes fuera de {prod.get('pais') or 'tu país'} ven los precios en dólares. "
               f"Tipo de cambio guardado: {tc_txt} por US$.")
    if prod.get("moneda", "CLP") == "CLP" and c2.button("🔄 Usar el dólar de hoy", use_container_width=True):
        try:
            prod["tipo_cambio_usd"] = P.tipo_cambio_dolar()
            P.guardar_producto(prod)
            aviso(f"Dólar de hoy: ${prod['tipo_cambio_usd']:.2f}. Pulsa «Publicar» para llevarlo a la web.")
            st.rerun()
        except ValueError as e:
            st.error(str(e))
    with st.form("web"):
        st.subheader("Producto")
        c1, c2 = st.columns(2)
        nombre = c1.text_input("Nombre", prod.get("nombre", ""))
        lema = c2.text_input("Lema", prod.get("lema", ""))
        empresa = c1.text_input("Empresa", prod.get("empresa", ""))
        pais = c2.text_input("País", prod.get("pais", ""))
        st.subheader("Contacto y soporte")
        c1, c2, c3 = st.columns(3)
        correo = c1.text_input("Correo de soporte", s.get("correo", ""))
        whatsapp = c2.text_input("WhatsApp (con código de país, ej. +56 9 1234 5678)", s.get("whatsapp", ""))
        horario = c3.text_input("Horario de atención", s.get("horario", ""))
        telefono = c1.text_input("Teléfono", s.get("telefono", ""))
        direccion = c2.text_input("Dirección (opcional)", s.get("direccion", ""))
        st.subheader("Redes sociales")
        st.caption("Pega el enlace de cada red. Las que queden vacías no aparecen en la página.")
        redes = prod.get("redes") or {}
        nombres_redes = {"facebook": "Facebook", "instagram": "Instagram", "youtube": "YouTube", "tiktok": "TikTok",
                         "linkedin": "LinkedIn", "x": "X (Twitter)"}
        cols = st.columns(3)
        nuevas_redes = {k: cols[i % 3].text_input(v, redes.get(k, ""), placeholder=f"https://www.{k}.com/…")
                        for i, (k, v) in enumerate(nombres_redes.items())}
        st.subheader("Formulario de contacto")
        co = prod.get("contacto") or {}
        texto_contacto = st.text_area("Texto sobre el formulario", co.get("texto", ""), height=70)
        motivos = st.text_area("Motivos que la persona puede elegir (uno por línea)", "\n".join(co.get("motivos", [])), height=110)
        formulario = st.text_input("Dirección del formulario (opcional)", co.get("formulario", ""),
                                   placeholder="https://formspree.io/f/…",
                                   help="Vacío: al enviar, se abre el correo (o WhatsApp) de la persona con el mensaje listo. "
                                        "Con una dirección de Formspree, los mensajes te llegan directo a tu correo.")
        st.caption("Para recibir los mensajes directo en tu correo: crea un formulario gratis en "
                   "[formspree.io](https://formspree.io), copia su dirección (empieza con https://formspree.io/f/) y pégala arriba.")
        st.subheader("Cuentas de la página web (registro obligatorio)")
        st.caption("Antes de descargar, probar gratis o contratar, cada persona crea su cuenta con los datos de su empresa "
                   "o negocio. Pega aquí la dirección de tu planilla de Google para recibir esas cuentas y verlas en "
                   "«Clientes y pagos» → «🆕 Cuentas de la web».")
        reg = prod.get("registro") or {}
        c1, c2 = st.columns(2)
        destino_reg = c1.text_input("Dirección de la planilla de Google (termina en /exec)", reg.get("destino", ""),
                                    placeholder="https://script.google.com/macros/s/…/exec",
                                    help="También sirve un formulario de Formspree, pero así las personas no pueden volver a "
                                         "entrar con su contraseña y el panel no puede leer las cuentas.")
        clave_reg = c2.text_input("Clave del panel (la misma de CLAVE_PANEL en el script)", P.clave_registro(), type="password",
                                  help="Queda solo en este computador. Sirve para que el panel lea la lista de cuentas.")
        st.subheader("Aviso en la página web")
        aviso_web = st.text_input("Franja amarilla arriba de la página (vacío = sin aviso)", (prod.get("avisos") or {}).get("web", ""),
                                  placeholder="Ej.: Lanzamiento: 20% de descuento en el plan anual hasta fin de mes")
        st.subheader("Planes y precios")
        monedas = ["CLP", "USD", "EUR", "PEN", "COP", "MXN", "ARS"]
        c1, c2 = st.columns(2)
        moneda = c1.selectbox("Moneda (en tu país)", monedas, index=monedas.index(prod.get("moneda", "CLP"))
                              if prod.get("moneda", "CLP") in monedas else 0)
        tipo_cambio = c2.number_input("Tipo de cambio: cuántos de tu moneda vale 1 dólar", 0.0, None,
                                      float(prod.get("tipo_cambio_usd") or 0), step=1.0, format="%.2f",
                                      help="Fuera de tu país la web muestra los precios en dólares. Si un plan no tiene "
                                           "precio en dólares, se calcula con este tipo de cambio. Actualízalo con el botón "
                                           "«Usar el dólar de hoy», arriba de este formulario.")
        iva_act = prod.get("iva") or {}
        modos_iva = {"incluido": "Mis precios ya incluyen el IVA", "suma": "Mis precios son netos: sumar el IVA"}
        c1, c2 = st.columns(2)
        iva_tasa = c1.number_input("IVA (%) para clientes de tu país (0 = sin IVA)", 0.0, 50.0,
                                   float(iva_act.get("tasa", 19) or 0), step=1.0, format="%.0f",
                                   help="En Chile es 19 %. Solo se aplica a clientes de tu país que pagan en tu moneda; "
                                        "a clientes de otros países no se les cobra IVA chileno.")
        iva_modo = c2.radio("Tus precios", list(modos_iva), format_func=modos_iva.get, horizontal=True,
                            index=1 if iva_act.get("modo") == "suma" else 0)
        st.caption(P.texto_iva({"tasa": iva_tasa, "modo": iva_modo}, prod.get("planes", [])))
        planes = prod.get("planes", [])
        for i, p in enumerate(planes):
            with st.container(border=True):
                st.markdown(f"**Plan {p.get('nombre', p.get('id'))}**")
                c1, c2, c3, c4 = st.columns(4)
                p["nombre"] = c1.text_input("Nombre del plan", p.get("nombre", ""), key=f"pl_n{i}")
                p["precio_mes"] = c2.number_input("Precio mensual (0 = a convenir)", 0, None, int(p.get("precio_mes") or 0),
                                                  step=1000, key=f"pl_m{i}")
                p["precio_anio"] = c3.number_input("Precio anual (0 = a convenir)", 0, None, int(p.get("precio_anio") or 0),
                                                   step=1000, key=f"pl_a{i}")
                p["usuarios"] = c4.number_input("Computadores (0 = ilimitados)", 0, None, int(p.get("usuarios") or 0),
                                                key=f"pl_u{i}")
                c1, c2, c3, c4 = st.columns(4)
                p["precio_mes_usd"] = c1.number_input("Precio mensual en US$ (0 = calcular)", 0.0, None,
                                                      float(p.get("precio_mes_usd") or 0), step=1.0, key=f"pl_mu{i}")
                p["precio_anio_usd"] = c2.number_input("Precio anual en US$ (0 = calcular)", 0.0, None,
                                                       float(p.get("precio_anio_usd") or 0), step=1.0, key=f"pl_au{i}")
                p["pago_mes_usd"] = c3.text_input("Enlace de pago mensual en US$", p.get("pago_mes_usd", ""), key=f"pl_pmu{i}",
                                                  placeholder="PayPal, Lemon Squeezy, Paddle…")
                p["pago_anio_usd"] = c4.text_input("Enlace de pago anual en US$", p.get("pago_anio_usd", ""), key=f"pl_pau{i}",
                                                   placeholder="https://…")
                p["incluye"] = [x.strip() for x in st.text_area("Qué incluye (una línea por punto)",
                                                                "\n".join(p.get("incluye", [])), key=f"pl_i{i}").splitlines() if x.strip()]
                c1, c2, c3 = st.columns([2, 2, 1], vertical_alignment="bottom")
                p["pago_mes"] = c1.text_input("Enlace de pago mensual", p.get("pago_mes", ""), key=f"pl_pm{i}",
                                              placeholder="https://mpago.la/…  o  https://buy.stripe.com/…")
                p["pago_anio"] = c2.text_input("Enlace de pago anual", p.get("pago_anio", ""), key=f"pl_pa{i}",
                                               placeholder="https://mpago.la/…")
                p["destacado"] = c3.checkbox("Plan recomendado", bool(p.get("destacado")), key=f"pl_d{i}",
                                             help="Se muestra con la etiqueta «Más elegido» en la web.")
        st.caption("**Enlace de pago:** créalo en Mercado Pago («Link de pago»), Flow («Cobro por enlace») o Stripe "
                   "(«Payment link») con el precio del plan. Los botones «Contratar» de la web y de la app llevan ahí. "
                   "**Antes de descargar, cada persona registra su medio de pago** con el enlace de su plan: usa un enlace "
                   "de **suscripción con 14 días gratis** (Mercado Pago → Suscripciones → plan con «período de prueba»; "
                   "Stripe o PayPal con «trial») y pon como página de regreso "
                   "`https://datacleanboard.com/registro.html?pago=ok`. Si el plan no tiene enlace, se descarga sin ese paso. "
                   "**Cobro automático:** si pegas un enlace de suscripción (Mercado Pago → «Suscripciones», Flow → "
                   "«Suscripciones» o Stripe con precio recurrente), el cliente queda pagando solo cada mes o año. "
                   "Vacío: el botón abre WhatsApp o el correo con el mensaje «Quiero contratar el plan …». "
                   "**Clientes de otros países:** ven el precio en dólares y pagan con el enlace en US$ (PayPal, Lemon "
                   "Squeezy, Paddle o Stripe); si está vacío, usan el enlace en pesos y su banco convierte el cobro.")
        st.subheader("Enlaces")
        c1, c2 = st.columns(2)
        descarga = c1.text_input("Enlace de descarga del instalador", prod.get("descarga", ""))
        en_linea = c2.text_input("Enlace de la app en línea (https; también activa la versión para teléfono. Vacío = no se muestra)", prod.get("app_en_linea", ""))
        malos = [f"{p.get('nombre')} ({k})" for p in planes for k in ("pago_mes", "pago_anio", "pago_mes_usd", "pago_anio_usd")
                 if str(p.get(k) or "").strip() and not P.enlace_valido(p.get(k))]
        if st.form_submit_button("💾 Guardar", type="primary"):
            if destino_reg.strip() and not P.enlace_registro_valido(destino_reg):
                st.error("La dirección de las cuentas debe empezar con https://script.google.com/ (o https://formspree.io/).")
                return
            if malos:
                st.error("Estos enlaces de pago no son válidos (deben empezar con https://): " + ", ".join(malos))
                return
            prod.update(nombre=nombre.strip(), lema=lema.strip(), empresa=empresa.strip(), pais=pais.strip(),
                        moneda=moneda, tipo_cambio_usd=round(float(tipo_cambio), 2),
                        iva={"tasa": round(float(iva_tasa), 2), "modo": iva_modo}, descarga=descarga.strip(), app_en_linea=en_linea.strip(), planes=planes)
            prod["soporte"] = {"correo": correo.strip(), "whatsapp": whatsapp.strip(), "horario": horario.strip(),
                               "telefono": telefono.strip(), "direccion": direccion.strip()}
            prod["redes"] = {k: v.strip() for k, v in nuevas_redes.items()}
            prod["contacto"] = {"formulario": formulario.strip(), "texto": texto_contacto.strip(),
                                "motivos": [x.strip() for x in motivos.splitlines() if x.strip()]}
            prod.setdefault("avisos", {})["web"] = aviso_web.strip()
            prod["registro"] = {**reg, "destino": destino_reg.strip()}
            P.guardar_clave_registro(clave_reg)
            P.guardar_producto(prod)
            P.anotar(u["usuario"], "Editó los datos de la página web")
            aviso("Guardado en este computador. Ve a «Publicar» para subirlo a la página web.")
            st.rerun()
    ayuda_planilla_cuentas()


def ayuda_planilla_cuentas() -> None:
    with st.expander("📋 Cómo crear la planilla de Google para las cuentas (5 minutos, una sola vez)"):
        st.markdown(
            "1. Crea una planilla nueva en [sheets.google.com](https://sheets.google.com), por ejemplo «Cuentas DataCleanboard».\n"
            "2. Menú **Extensiones → Apps Script**. Borra lo que aparece y pega el código de abajo.\n"
            "3. Cambia `CLAVE_PANEL` por una frase larga que solo tú conozcas y pégala también aquí arriba.\n"
            "4. **Implementar → Nueva implementación → Aplicación web**. Ejecutar como: *Yo*. Acceso: *Cualquier persona*.\n"
            "5. Copia la «URL de la aplicación web» (termina en `/exec`), pégala arriba, guarda y pulsa **Publicar**.\n\n"
            "Cada cuenta nueva queda como una fila de la planilla y te llega un correo. La contraseña se guarda protegida: "
            "nadie puede leerla.")
        codigo = P.SCRIPT_REGISTRO.read_text(encoding="utf-8") if P.SCRIPT_REGISTRO.exists() else ""
        st.download_button("⬇️ Descargar el código (registro_google.gs)", codigo.encode("utf-8"), "registro_google.gs", "text/plain")
        st.code(codigo, language="javascript")


def pagina_textos(u: dict) -> None:
    st.title("Novedades y textos legales")
    st.caption("Se escriben en Markdown: **negrita**, *cursiva*, y listas con «- » al inicio de la línea.")
    nombres = {"docs/novedades.md": "Novedades de la versión", "docs/privacidad.md": "Política de privacidad",
               "docs/terminos.md": "Términos de uso"}
    for rel, tab in zip(nombres, st.tabs(list(nombres.values()))):
        with tab:
            actual = P.leer_texto(rel)
            c1, c2 = st.columns(2)
            nuevo = c1.text_area("Texto", actual, height=460, key=f"tx_{rel}", label_visibility="collapsed")
            with c2.container(border=True, height=460):
                st.markdown(nuevo)
            if st.button("💾 Guardar", key=f"g_{rel}", type="primary", disabled=nuevo.strip() == actual.strip()):
                P.guardar_texto(rel, nuevo)
                P.anotar(u["usuario"], f"Editó {nombres[rel]}")
                aviso("Guardado en este computador. Ve a «Publicar» para subirlo a la página web.")
                st.rerun()


def pagina_app(u: dict) -> None:
    st.title("Ajustes de la app")
    prod = P.producto()
    st.caption("Estos ajustes van dentro del instalador. Las copias ya instaladas los reciben cuando instalan la versión nueva.")
    with st.form("app"):
        c1, c2 = st.columns(2)
        version = c1.text_input("Versión (ej. 2.1.0)", prod.get("version", ""))
        dias = c2.number_input("Días de prueba gratis", 0, 365, int(prod.get("prueba_dias", 14)))
        cobro = st.toggle("Pedir licencia en la versión instalada (cobro activo)", bool(prod.get("cobro_activo")),
                          help="Apagado: todos usan la app sin clave. Encendido: tras la prueba gratis, piden una clave de licencia.")
        avisos = prod.get("avisos") or {}
        aviso_app = st.text_area("Aviso dentro de la app (vacío = sin aviso)", avisos.get("app", ""), height=80,
                                 help="Aparece arriba de todas las páginas de DataCleanboard. En la app en línea se ve apenas publicas; "
                                      "en la instalada, con la próxima versión del instalador.")
        tipos = {"info": "📢 Información", "success": "🎉 Buena noticia", "warning": "⚠️ Importante"}
        aviso_tipo = st.radio("Tipo de aviso", list(tipos), format_func=tipos.get, horizontal=True,
                              index=list(tipos).index(avisos.get("app_tipo", "info")) if avisos.get("app_tipo") in tipos else 0)
        if cobro and not P.hay_llave():
            st.warning("Ojo: no encuentro la llave privada en este computador, así que no podrías emitir licencias.")
        if st.form_submit_button("💾 Guardar", type="primary"):
            prod.update(version=version.strip().lstrip("vV"), prueba_dias=int(dias), cobro_activo=bool(cobro))
            prod.setdefault("avisos", {}).update(app=aviso_app.strip(), app_tipo=aviso_tipo)
            P.guardar_producto(prod)
            P.anotar(u["usuario"], f"Ajustes de la app: versión {prod['version']}, prueba {dias} días, "
                                   f"cobro {'activo' if cobro else 'apagado'}")
            aviso("Guardado. Publica los cambios y después crea una versión nueva del instalador (abajo).")
            st.rerun()

    st.divider()
    st.subheader("📦 Publicar una versión nueva del instalador")
    st.markdown("GitHub arma el instalador con lo último publicado, lo **prueba en un Windows real** y lo deja en el "
                "enlace fijo de descarga. Tarda unos 15 minutos.")
    if not P.token():
        st.info("Primero conecta GitHub en «Publicar».")
        return
    try:
        ult = P.ultima_version_publicada()
        st.caption(f"Última versión publicada: **{ult.get('version', 'ninguna')}** {('(' + ult['fecha'] + ')') if ult.get('fecha') else ''}")
    except ValueError as e:
        st.caption(str(e))
    with st.form("version"):
        v = st.text_input("Número de la versión nueva", prod.get("version", ""))
        notas = st.text_area("Notas para los clientes", P.leer_texto("docs/novedades.md"), height=200)
        confirmo = st.checkbox("Confirmo: quiero publicar esta versión para todos los clientes")
        if st.form_submit_button("📦 Publicar versión", type="primary"):
            if not confirmo:
                st.error("Marca la casilla de confirmación.")
            else:
                try:
                    url = P.publicar_version(u["usuario"], v, notas)
                    aviso(f"Listo. GitHub está armando el instalador: [ver la versión]({url}). Tarda unos 15 minutos.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))


def pagina_licencias(u: dict) -> None:
    st.title("Licencias")
    prod = P.producto()
    if not prod.get("cobro_activo"):
        st.info("El cobro está apagado: la app no pide licencia. Puedes emitirlas igual y quedarán listas.")
    t1, t2, t3 = st.tabs(["Emitir una licencia", "Licencias emitidas", "Revisar una clave"])
    with t1:
        if not P.hay_llave():
            try:
                P.llave_privada()
            except ValueError as e:
                st.error(str(e))
            st.caption("Copia el archivo llave_privada.txt (de tu respaldo) en la carpeta licencias_privado.")
        else:
            planes = {p["id"]: p.get("nombre", p["id"]) for p in prod.get("planes", [])}
            lista_cli = {c["id"]: c for c in P.clientes()}
            elegido = st.selectbox("Cliente (opcional, rellena los datos)", [""] + list(lista_cli),
                                   format_func=lambda x: lista_cli[x]["empresa"] if x else "— Escribir a mano —")
            base = lista_cli.get(elegido, {})
            with st.form("emitir"):
                c1, c2 = st.columns(2)
                empresa = c1.text_input("Nombre de la empresa", base.get("empresa", ""), key=f"em_emp_{elegido}")
                correo = c2.text_input("Correo de la empresa (opcional)", base.get("correo", ""), key=f"em_cor_{elegido}")
                plan = c1.selectbox("Plan", list(planes), format_func=planes.get)
                meses = c2.number_input("Meses", 1, 120, 12)
                if st.form_submit_button("🔑 Emitir licencia", type="primary"):
                    try:
                        st.session_state["_ultima_lic"] = P.emitir_licencia(u["usuario"], empresa, plan, meses, correo)
                    except ValueError as e:
                        st.error(str(e))
            r = st.session_state.get("_ultima_lic")
            if r:
                st.success(f"Licencia {r['plan']} para **{r['empresa']}**, vigente hasta el {r['vence']}. "
                           "Envíale esta clave completa:")
                st.code(r["clave"], language=None)
    with t2:
        filas = P.licencias_emitidas()
        if not filas:
            st.caption("Todavía no hay licencias emitidas en este computador.")
        else:
            df = pd.DataFrame(filas)[["fecha", "empresa", "correo", "plan", "vence", "dias", "estado", "clave"]]
            df.columns = ["Emitida", "Empresa", "Correo", "Plan", "Vence", "Días que quedan", "Estado", "Clave"]
            st.dataframe(df, hide_index=True, use_container_width=True)
            st.download_button("⬇️ Descargar (CSV)", df.to_csv(index=False, sep=";").encode("utf-8-sig"),
                               "licencias_emitidas.csv", "text/csv")
    with t3:
        clave = st.text_area("Pega una clave DL2-…")
        if clave.strip():
            try:
                d = P.L.leer_clave(clave)
                st.success(f"Válida · {d['empresa']} · plan {d['plan']} · vence {d['vence']}")
                st.json(d)
            except ValueError as e:
                st.error(f"No es válida: {e}")


def pagina_publicar(u: dict) -> None:
    st.title("Publicar en la página web")
    tok = P.token()
    with st.expander("🔗 Conexión con GitHub" + (" (conectado)" if tok else " (falta conectar)"), expanded=not tok):
        st.markdown(
            f"1. Abre [crear clave de acceso en GitHub]({CREAR_TOKEN}) (entra con tu cuenta de GitHub).\n"
            "2. Nombre: *Panel DataCleanboard*. Vencimiento: 1 año.\n"
            "3. En *Repository access* elige **Only select repositories** → **appdatos**.\n"
            "4. En *Permissions* → *Repository permissions* → **Contents: Read and write**.\n"
            "5. Pulsa *Generate token*, copia la clave (empieza con `github_pat_`) y pégala aquí.\n\n"
            "La clave queda solo en este computador (carpeta licencias_privado), nunca en GitHub.")
        nuevo = st.text_input("Clave de acceso de GitHub", type="password")
        if st.button("Conectar", disabled=not nuevo.strip()):
            try:
                login = P.probar_token(nuevo)
                P.guardar_token(nuevo)
                P.anotar(u["usuario"], "Conectó GitHub")
                aviso("GitHub conectado" + (f" como {login}" if login else "") + ".")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    if not tok:
        return
    try:
        elegidos = {k[len("choque_"):]: v for k, v in st.session_state.items() if str(k).startswith("choque_") and v}
        cambios = P.pendientes(prefiero=elegidos)
    except ValueError as e:
        st.error(str(e))
        return
    def hacer(accion, listo) -> None:
        try:
            aviso(listo(accion()))
            st.rerun()
        except ValueError as e:
            st.error(str(e))

    def diferencias(titulo: str, antes: str, despues: str) -> None:
        with st.expander(titulo):
            dif = difflib.unified_diff(antes.splitlines(), despues.splitlines(), "publicado", "tu cambio", lineterm="", n=1)
            st.code("\n".join(dif) or "(archivo nuevo)", language="diff")

    atrasados = [c for c in cambios if c["estado"] == P.ATRASADO]
    propios = [c for c in cambios if c["estado"] != P.ATRASADO]
    if not cambios:
        st.success(f"Todo está publicado. La página web está al día: [{WEB}]({WEB})")
    if atrasados:
        st.warning(f"**Tu copia está atrasada.** La web tiene {len(atrasados)} archivo(s) más nuevos que este computador: "
                   + ", ".join(c["archivo"] for c in atrasados) + ". No son cambios tuyos y no se publicarán.",
                   icon=":material/update:")
        if st.button("⬇️ Actualizar mi copia", type="secondary" if propios else "primary"):
            hacer(lambda: P.actualizar_copia(u["usuario"]), lambda h: "Tu copia está al día: " + ", ".join(h) + ".")
    if propios:
        st.write(f"Hay **{len(propios)}** archivo(s) con cambios tuyos sin publicar:")
        for c in propios:
            if c["choques"]:
                st.warning(f"**{c['archivo']}** cambió aquí y también en la web, en: {', '.join(c['choques'][:8])}. "
                           "Elige qué queda en esos puntos; el resto de los cambios se conserva.", icon=":material/call_split:")
                st.radio("¿Qué versión queda?", ["mio", "web"], index=None, horizontal=True, key=f"choque_{c['archivo']}",
                         format_func={"mio": "La mía", "web": "La publicada"}.get)
            diferencias(c["archivo"] + (" (también cambió en la web: se unen los dos)" if c["estado"] in (P.UNIDO, P.CHOQUE) else ""),
                        c["publicado"], c["nuevo"])
        falta = any(c["estado"] == P.CHOQUE for c in propios)
        if st.button("🚀 Publicar ahora", type="primary", disabled=falta):
            hacer(lambda: P.publicar(u["usuario"], prefiero=elegidos),
                  lambda h: f"Publicado: {', '.join(h)}. La página web se actualiza en 1 o 2 minutos. "
                            "El inglés y el portugués se traducen solos y aparecen unos minutos después." if h
                  else "Quedó lo que ya estaba publicado.")
        st.divider()
        with st.expander("Descartar mis cambios"):
            st.caption("Borra lo que editaste aquí y no publicaste, y deja este computador igual a la web.")
            seguro = st.checkbox("Sí, quiero perder mis cambios sin publicar")
            if st.button("Descartar y traer lo publicado", disabled=not seguro):
                hacer(lambda: P.traer_publicado(u["usuario"]), lambda h: "Este computador quedó igual a la web.")


# ─────────────────────────── Dashboard de la página web ───────────────────────────
# Colores por categoría (orden fijo, validado para daltonismo), en modo día y noche
SERIES = {False: ["#257de0", "#f47230", "#00b894", "#f2a600"], True: ["#338ced", "#e76624", "#00a888", "#d28e05"]}
COLOR_PLATAFORMA = {"Windows": 0, "Mac (chip Apple)": 1, "Mac (Intel)": 2, "Mac": 1, "Otro archivo": 3}


def _serie(i: int) -> str:
    return SERIES[oscuro()][i % 4]


def _numero(v) -> str:
    return f"{int(round(float(v or 0))):,}".replace(",", ".")


def _pct(v, dec=1) -> str:
    return "—" if v is None else f"{v:.{dec}f}".replace(".", ",") + " %"


@st.cache_data(ttl=600, show_spinner=False)
def _datos_web(dias: int, ejemplo: bool, codigo: str, huella: int) -> dict:   # noqa: ARG001 (codigo y huella: llave del caché)
    return A.datos_ejemplo(dias) if ejemplo else A.resumen(dias)


def _barras(df: pd.DataFrame, etiqueta: str, valor: str, alto: int | None = None, color: str | None = None, maximo: int = 10,
            sufijo: str = "visitas") -> None:
    if df.empty or not df[valor].sum():
        st.caption("Todavía no hay datos en este período.")
        return
    d = df.groupby(etiqueta, as_index=False)[valor].sum().sort_values(valor, ascending=False).head(maximo).iloc[::-1]
    total = df[valor].sum()
    fig = go.Figure(go.Bar(y=d[etiqueta], x=d[valor], orientation="h", marker_color=color or AZUL, marker_cornerradius=4,
                           text=[f"{_numero(v)} · {v / total * 100:.0f}%" for v in d[valor]], textposition="outside",
                           hovertemplate="%{y}<br>%{x:,} " + sufijo + "<extra></extra>"))
    _grafico(fig, alto or max(180, 34 * len(d) + 30))


def _dona(df: pd.DataFrame, etiqueta: str, valor: str = "visitas", alto: int = 260) -> None:
    """Hasta 4 partes con colores fijos; el resto se junta en «Otros»."""
    if df.empty or not df[valor].sum():
        st.caption("Todavía no hay datos en este período.")
        return
    g = df.groupby(etiqueta)[valor].sum().sort_values(ascending=False)
    if len(g) > 4:
        g = pd.concat([g.iloc[:3], pd.Series({"Otros": g.iloc[3:].sum()})])
    fig = go.Figure(go.Pie(labels=g.index, values=g.values, hole=.62, sort=False, direction="clockwise",
                           marker=dict(colors=[_serie(i) for i in range(len(g))],
                                       line=dict(color=COLORES[oscuro()]["tarjeta"], width=2)),
                           textinfo="percent", textposition="inside", texttemplate="<b>%{percent:.0%}</b>",
                           insidetextfont=dict(color="#ffffff"),
                           hovertemplate="%{label}<br>%{value:,} (%{percent:.1%})<extra></extra>"))
    _grafico(fig, alto, leyenda=dict(orientation="v", yanchor="middle", y=.5, x=1.0, xanchor="left"))


def _tabla(df: pd.DataFrame, columnas: dict, valor: str | None = None, alto: int | None = None) -> None:
    if df.empty:
        st.caption("Sin filas en este período.")
        return
    d = df[list(columnas)].rename(columns=columnas)
    conf = {}
    if valor:
        total = df[valor].sum() or 1
        d["% del total"] = df[valor] / total * 100
        conf["% del total"] = st.column_config.ProgressColumn("% del total", format="%.1f %%", min_value=0, max_value=100)
    st.dataframe(d, hide_index=True, use_container_width=True, column_config=conf, height=alto or "auto")


def _kpi(col, titulo: str, valor: str, detalle: str | None = None, ayuda: str | None = None, delta_color: str = "normal") -> None:
    col.metric(titulo, valor, detalle, help=ayuda, delta_color=delta_color)


def pagina_dashboard_web(u: dict) -> None:
    st.title("Dashboard de la página web")
    st.caption("Cuántas personas visitan la web, qué páginas ven, de dónde llegan, desde qué equipo y cuántas descargan DataCleanboard.")
    listo = A.configurado()
    arriba = st.columns([1.3, 1.3, 1, 1], vertical_alignment="bottom")
    dias = arriba[0].selectbox("Período", list(A.PERIODOS), index=1, format_func=A.PERIODOS.get, key="web_dias")
    ejemplo = arriba[1].toggle("Ver con datos de ejemplo", value=not listo, key="web_ejemplo",
                               help="Números inventados para ver cómo se verá el dashboard. No son visitas reales.")
    if arriba[2].button("Actualizar", icon=":material/refresh:", use_container_width=True):
        _datos_web.clear()
    with st.spinner("Leyendo las visitas y las descargas…"):
        r = _datos_web(dias, ejemplo, A.codigo(), hash(A.clave_api()))
    arriba[3].download_button("Exportar a Excel", A.exportar_excel(r), f"analitica_web_{r['fin']}.xlsx",
                              icon=":material/download:", use_container_width=True,
                              mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if r["ejemplo"]:
        st.warning("**Estás viendo datos de ejemplo**, no visitas reales. " +
                   ("Apaga «Ver con datos de ejemplo» para ver los tuyos." if listo else
                    "Para ver las visitas reales, conecta el contador gratis en la pestaña **⚙️ Configurar** (5 minutos)."),
                   icon=":material/science:")
    elif not listo:
        st.info("Las **descargas** ya son reales (vienen de GitHub). Para ver **visitas, páginas, países y clics**, conecta el "
                "contador en la pestaña **⚙️ Configurar**.", icon=":material/info:")
    for e in r["errores"]:
        st.error(e, icon=":material/error:")
    st.caption(f"Del {r['inicio']:%d-%m-%Y} al {r['fin']:%d-%m-%Y} · comparado con los {dias} días anteriores")

    # Indicadores principales
    c = st.columns(5)
    var = r["variacion"]
    _kpi(c[0], "👥 Visitas", _numero(r["visitas"]), None if var is None else f"{var:+.0f}% vs. antes",
         "Cada persona se cuenta una vez por página en cada visita. No usa cookies.")
    _kpi(c[1], "📅 Promedio por día", _numero(r["promedio_diario"]))
    _kpi(c[2], "🆕 Cuentas", _numero(r["cuentas"]), None,
         "Personas que crearon su cuenta en la web en este período.")
    _kpi(c[3], "⬇️ Descargas", _numero(r["clics_descarga"]), f"{_pct(r['conversion'])} de las visitas",
         "Personas que bajaron el instalador con un botón de la web (Windows o Mac) en este período. El total de GitHub, que "
         "incluye pruebas, está en la pestaña «Descargas».", "off")
    _kpi(c[4], "💬 Contactos", _numero(r["clics_contacto"]), None,
         "Clics en WhatsApp, correo, teléfono, formulario y botones «Contratar».")
    c = st.columns(4)
    pag, pag_pct = A.principal(r["paginas"], "pagina")
    org, org_pct = A.principal(r["origen"], "canal")
    pais, pais_pct = A.principal(r["paises"], "pais")
    _kpi(c[0], "📄 Página más vista", pag, f"{pag_pct:.0f}% de las visitas" if pag_pct else None, delta_color="off")
    _kpi(c[1], "🧭 Llegan sobre todo por", org, f"{org_pct:.0f}%" if org_pct else None, delta_color="off")
    _kpi(c[2], "🌎 País principal", pais, f"{pais_pct:.0f}%" if pais_pct else None, delta_color="off")
    _kpi(c[3], "📱 Desde el teléfono", _pct(r["pct_telefono"], 0), None, "Parte de las visitas hechas desde un teléfono.")

    t = st.tabs(["📈 Resumen", "📄 Páginas", "🌎 Origen y países", "📱 Dispositivos", "⬇️ Descargas", "🎯 Clics y embudo", "⚙️ Configurar"])
    with t[0]:
        _web_resumen(r)
    with t[1]:
        _web_paginas(r)
    with t[2]:
        _web_origen(r)
    with t[3]:
        _web_dispositivos(r)
    with t[4]:
        _web_descargas(r)
    with t[5]:
        _web_embudo(r)
    with t[6]:
        _web_configurar(u)


def _web_resumen(r: dict) -> None:
    with st.container(border=True):
        st.markdown("**Visitas por día**")
        d = r["por_dia"].copy()
        if d.empty or not d["visitas"].sum():
            st.caption("Todavía no hay visitas en este período.")
        else:
            d["fecha"] = pd.to_datetime(d["fecha"])
            d["media"] = d["visitas"].rolling(7, min_periods=1).mean()
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=d["fecha"], y=d["visitas"], mode="lines", line=dict(color=_serie(0), width=2),
                                     fill="tozeroy", fillcolor="rgba(37,125,224,.12)", name="Visitas",
                                     hovertemplate="%{x|%d-%m-%Y}<br>%{y} visitas<extra></extra>"))
            fig.add_trace(go.Scatter(x=d["fecha"], y=d["media"], mode="lines", line=dict(color=GRIS, width=2, dash="dot"),
                                     name="Promedio de 7 días", hovertemplate="Promedio 7 días: %{y:.1f}<extra></extra>"))
            fig.update_layout(hovermode="x unified")
            fig.update_xaxes(tickformat="%d-%m", hoverformat="%d-%m-%Y")
            _grafico(fig, 300, leyenda=True)
    izq, der = st.columns([1.5, 1])
    with izq, st.container(border=True):
        st.markdown("**¿Qué día y a qué hora visitan?**")
        cal = r["calor"]
        if cal.empty:
            st.caption("Todavía no hay datos.")
        else:
            m = cal.pivot_table(index="dia_semana", columns="hora", values="visitas", aggfunc="sum").reindex(index=range(7), columns=range(24)).fillna(0)
            fig = go.Figure(go.Heatmap(z=m.values, x=[f"{h:02d}" for h in range(24)], y=A.DIAS, colorscale="Blues",
                                       showscale=False, xgap=2, ygap=2,
                                       hovertemplate="%{y} a las %{x}:00<br>%{z} visitas<extra></extra>"))
            fig.update_yaxes(autorange="reversed", showgrid=False)
            _grafico(fig, 260)
            st.caption("Más oscuro = más visitas. Sirve para elegir cuándo publicar en redes. Horas según la zona horaria del contador.")
    with der, st.container(border=True):
        st.markdown("**¿Cómo llegan?**")
        _dona(r["origen"], "canal")
    with st.container(border=True):
        st.markdown("**Las 5 páginas más vistas**")
        _barras(r["paginas"], "pagina", "visitas", maximo=5)


def _web_paginas(r: dict) -> None:
    izq, der = st.columns([1.3, 1])
    with izq, st.container(border=True):
        st.markdown("**Visitas por página**")
        _barras(r["paginas"], "pagina", "visitas", maximo=12)
    with der, st.container(border=True):
        st.markdown("**Artículos del blog más leídos**")
        art = r["paginas"][r["paginas"]["pagina"].str.startswith("Artículo: ")].copy()
        art["pagina"] = art["pagina"].str.replace("Artículo: ", "", regex=False)
        _tabla(art, {"pagina": "Artículo", "visitas": "Visitas"}, "visitas")
    st.markdown("**Todas las páginas**")
    _tabla(r["paginas"], {"pagina": "Página", "visitas": "Visitas"}, "visitas")


def _web_origen(r: dict) -> None:
    izq, der = st.columns(2)
    with izq, st.container(border=True):
        st.markdown("**Canales de llegada**")
        _dona(r["origen"], "canal")
    with der, st.container(border=True):
        st.markdown("**Sitios que más visitas envían**")
        _barras(r["origen"], "sitio", "visitas", maximo=8, color=_serie(1))
    with st.container(border=True):
        st.markdown("**¿Desde qué países visitan?**")
        p = r["paises"]
        if p.empty or not p["visitas"].sum():
            st.caption("Todavía no hay datos en este período.")
        else:
            izq, der = st.columns([1.6, 1])
            with izq:
                fig = go.Figure(go.Choropleth(locations=p["pais"], locationmode="country names", z=p["visitas"],
                                              colorscale="Blues", marker_line_color="rgba(148,163,184,.6)", marker_line_width=.5,
                                              showscale=False, hovertemplate="%{location}<br>%{z} visitas<extra></extra>"))
                fig.update_geos(showframe=False, showcoastlines=False, projection_type="natural earth",
                                bgcolor="rgba(0,0,0,0)", landcolor="rgba(148,163,184,.15)", showland=True)
                _grafico(fig, 340)
            with der:
                _tabla(p, {"pais": "País", "visitas": "Visitas"}, "visitas", alto=340)
    izq, der = st.columns(2)
    with izq:
        st.markdown("**Todos los orígenes**")
        _tabla(r["origen"], {"sitio": "Sitio", "canal": "Canal", "visitas": "Visitas"}, "visitas")
    with der:
        st.markdown("**Campañas** (enlaces con `?utm_campaign=…`)")
        _tabla(r["campanas"], {"nombre": "Campaña", "visitas": "Visitas"}, "visitas")
        st.caption("Para saber cuánto trae cada publicación, comparte la web con `?utm_campaign=nombre` al final, por ejemplo "
                   f"`{WEB}?utm_campaign=linkedin-enero`.")


def _web_dispositivos(r: dict) -> None:
    c = st.columns(3)
    with c[0], st.container(border=True):
        st.markdown("**Tipo de equipo**")
        _dona(r["pantallas"], "nombre", alto=240)
    with c[1], st.container(border=True):
        st.markdown("**Sistema operativo**")
        _barras(r["sistemas"], "nombre", "visitas", maximo=6)
    with c[2], st.container(border=True):
        st.markdown("**Navegador**")
        _barras(r["navegadores"], "nombre", "visitas", maximo=6)
    izq, der = st.columns(2)
    with izq, st.container(border=True):
        st.markdown("**Idioma del navegador**")
        _barras(r["idiomas"], "nombre", "visitas", maximo=6)
    with der, st.container(border=True):
        st.markdown("**Qué significa para DataCleanboard**")
        tel = r["pct_telefono"]
        win = r["sistemas"].loc[r["sistemas"]["nombre"].str.contains("Windows", na=False), "visitas"].sum()
        mac = r["sistemas"].loc[r["sistemas"]["nombre"].str.contains("mac|OS X", case=False, na=False), "visitas"].sum()
        tot = r["sistemas"]["visitas"].sum() or 1
        st.markdown(
            f"- **{_pct(tel, 0)}** entra desde el teléfono: ahí la app en línea y el botón «Instalar en tu teléfono» importan.\n"
            f"- **{win / tot * 100:.0f}%** usa Windows y **{mac / tot * 100:.0f}%** Mac: así se reparten las descargas posibles.\n"
            "- Si un navegador o idioma crece, revisa que la web se vea bien en él.")


def _web_descargas(r: dict) -> None:
    d, dd = r["descargas_nuevas"], r["descargas_dia_nuevas"]
    if not r["descargas"].empty:
        desde = f"{pd.Timestamp(r['descargas_inicio']):%d-%m-%Y}" if r["descargas_inicio"] else "el inicio"
        ver = st.radio("Qué contar", ["nuevas", "todas"], horizontal=True, key="web_desc_ver", label_visibility="collapsed",
                       format_func={"nuevas": f"Desde el {desde}", "todas": "Todo el historial (incluye pruebas)"}.get)
        if ver == "todas":
            d, dd = r["descargas"], r["descargas_dia"]
        st.caption("GitHub cuenta cada vez que se baja un archivo, pero no dice quién lo bajó: el historial mezcla clientes con "
                   "las pruebas del equipo y las automáticas. Para ver solo personas que llegaron por la web, mira la tarjeta "
                   "«Descargas» de arriba.")
    if d.empty:
        st.info("Todavía no hay versiones publicadas con instalador en GitHub, o no se pudo leer GitHub.", icon=":material/info:")
    else:
        por_plat = d.groupby("plataforma")["descargas"].sum()
        c = st.columns(len(por_plat) + 1)
        c[0].metric("📦 Total", _numero(d["descargas"].sum()))
        for i, (plat, n) in enumerate(por_plat.sort_values(ascending=False).items(), 1):
            c[i].metric(plat, _numero(n), f"{n / max(por_plat.sum(), 1) * 100:.0f}% del total", delta_color="off")
        izq, der = st.columns([1.4, 1])
        with izq, st.container(border=True):
            st.markdown("**Descargas por versión**")
            versiones = d.groupby("version")["publicada"].first().sort_values().index.tolist()
            fig = go.Figure()
            for plat in por_plat.sort_values(ascending=False).index:
                x = d[d["plataforma"] == plat].groupby("version")["descargas"].sum().reindex(versiones).fillna(0)
                fig.add_trace(go.Bar(x=versiones, y=x.values, name=plat, marker_color=_serie(COLOR_PLATAFORMA.get(plat, 3)),
                                     marker_line=dict(color=COLORES[oscuro()]["tarjeta"], width=2),
                                     hovertemplate=plat + " · %{x}<br>%{y:,} descargas<extra></extra>"))
            fig.update_layout(barmode="stack")
            _grafico(fig, 280, leyenda=len(por_plat) > 1)
        with der, st.container(border=True):
            st.markdown("**Reparto por sistema**")
            _dona(d.rename(columns={"descargas": "visitas"}), "plataforma", alto=260)
    with st.container(border=True):
        st.markdown("**Descargas nuevas por día**")
        if dd.empty:
            st.caption("GitHub solo entrega el total acumulado. El panel guarda una foto cada día que lo abres; desde la segunda "
                       "foto verás aquí cuántas descargas hubo cada día.")
        else:
            g = dd.groupby("fecha", as_index=False)["descargas"].sum()
            fig = go.Figure(go.Bar(x=pd.to_datetime(g["fecha"]), y=g["descargas"], marker_color=_serie(0), marker_cornerradius=4,
                                   hovertemplate="%{x|%d-%m-%Y}<br>%{y} descargas<extra></extra>"))
            fig.update_xaxes(tickformat="%d-%m")
            _grafico(fig, 240)
    izq, der = st.columns(2)
    with izq:
        st.markdown("**Detalle por archivo**")
        _tabla(d, {"version": "Versión", "archivo": "Archivo", "descargas": "Descargas"}, "descargas")
    with der:
        st.markdown("**De la web a la descarga (este período)**")
        ev = r["eventos"]
        clics = ev[ev["clave"].str.startswith("descarga-")] if not ev.empty else ev
        _tabla(clics, {"accion": "Botón", "clics": "Clics"}, "clics")
        st.caption("Clics en los botones de descarga de la web. Las descargas de GitHub incluyen también enlaces compartidos directo.")
    if not r["ejemplo"] and not r["descargas"].empty:
        with st.expander("🔁 Volver a contar desde hoy"):
            st.caption("Úsalo después de hacer pruebas de descarga. No borra nada: el historial completo se sigue viendo arriba.")
            if st.button("Contar desde hoy", key="web_desc_inicio"):
                A.marcar_inicio_descargas(r["descargas"])
                _datos_web.clear()
                aviso("Listo: las descargas se cuentan desde hoy. El historial completo se conserva.")
                st.rerun()
    with st.expander("🐙 Visitas a la página de GitHub del proyecto (últimos 14 días)"):
        if r["ejemplo"]:
            st.caption("Con datos reales, aquí aparecen las visitas y de dónde llegan a github.com/jean-ostema/appdatos.")
        else:
            try:
                g = A.trafico_github()
                c = st.columns(2)
                c[0].metric("Visitas", _numero(g["visitas"]))
                c[1].metric("Personas distintas", _numero(g["personas"]))
                izq, der = st.columns(2)
                izq.dataframe(g["origen"], hide_index=True, use_container_width=True)
                der.dataframe(g["paginas"], hide_index=True, use_container_width=True)
            except ValueError as e:
                st.caption(f"{e} (la clave necesita además el permiso «Administration: Read-only»).")


def _web_embudo(r: dict) -> None:
    izq, der = st.columns([1.3, 1])
    with izq, st.container(border=True):
        st.markdown("**Embudo: de la visita al cliente**")
        e = r["embudo"]
        if not e["personas"].sum():
            st.caption("Todavía no hay datos en este período.")
        else:
            fig = go.Figure(go.Funnel(y=e["paso"], x=e["personas"], textinfo="value+percent initial",
                                      marker=dict(color=[_serie(0)] * len(e)), connector=dict(fillcolor="rgba(100,116,139,.18)", line=dict(width=0)),
                                      hovertemplate="%{y}<br>%{x:,} (%{percentInitial:.1%} de las visitas)<extra></extra>"))
            fig.update_xaxes(showticklabels=False)
            _grafico(fig, 320)
            pasos = e["personas"].tolist()
            peor = min(range(1, len(pasos)), key=lambda i: (pasos[i] / pasos[i - 1]) if pasos[i - 1] else 1)
            st.caption(f"Donde más personas se pierden: entre «{e['paso'][peor - 1]}» y «{e['paso'][peor]}». Ahí conviene mejorar "
                       "el texto o el botón.")
    with der, st.container(border=True):
        st.markdown("**Todos los clics y momentos**")
        _tabla(r["eventos"], {"accion": "Qué hizo", "clics": "Veces"}, alto=340)
    st.caption("«Vio» cuenta a quien bajó hasta esa sección de la portada. Los clics se cuentan solos desde que el contador está conectado.")


def _web_configurar(u: dict) -> None:
    listo = A.configurado()
    if listo:
        st.success(f"El contador está conectado: **{A.codigo()}.goatcounter.com**. Los números se actualizan cada 10 minutos.",
                   icon=":material/check_circle:")
    st.markdown(
        "Las visitas se cuentan con **GoatCounter**, un contador gratuito para sitios pequeños, **sin cookies** y sin guardar "
        "datos personales (no hace falta el aviso de cookies). La política de privacidad de la web ya lo explica.\n\n"
        f"1. Crea tu cuenta en [goatcounter.com/signup]({A.CREAR_CUENTA}). En *Code* escribe un nombre corto, por ejemplo "
        "**datacleanboard** (tu contador quedará en datacleanboard.goatcounter.com).\n"
        "2. Entra a tu contador → **Settings** → **API** → *New API key*. Marca **Read statistics** y pulsa *Create*.\n"
        "3. Pega abajo el código y la clave, y pulsa **Conectar**.\n"
        "4. Ve a **Publicar** y publica `docs/producto.json`: desde ese momento la web empieza a contar.\n\n"
        "Recomendado en GoatCounter → Settings: zona horaria **America/Santiago**, para que las horas coincidan.")
    with st.form("form_analitica"):
        cod = st.text_input("Código del contador", value=A.codigo(), placeholder="datacleanboard")
        tok = st.text_input("Clave de la API" + (" (ya guardada: déjala vacía para mantenerla)" if A.clave_api() else ""),
                            type="password")
        if st.form_submit_button("Conectar", type="primary"):
            try:
                clave = tok.strip() or A.clave_api()
                cod_limpio = re.sub(r"^https?://", "", cod.strip().lower()).split(".goatcounter.com")[0].strip("/ ")
                if cod_limpio and clave:
                    n = A.probar_conexion(cod_limpio, clave)
                    A.guardar_clave_api(clave)
                    A.guardar_codigo(u["usuario"], cod_limpio)
                    _datos_web.clear()
                    aviso(f"Contador conectado ({_numero(n)} visitas en los últimos 7 días). Publica producto.json en «Publicar» "
                          "para que la web empiece a contar.")
                    st.rerun()
                elif cod_limpio:
                    A.guardar_codigo(u["usuario"], cod_limpio)
                    aviso("Código guardado. Falta la clave de la API para ver los números en el panel.", "info")
                    st.rerun()
                else:
                    st.error("Escribe el código del contador.")
            except ValueError as e:
                st.error(str(e))
    if listo:
        st.markdown("**No contar tus propias visitas.** Abre este enlace una vez en cada navegador que uses (computador y "
                    "teléfono) y la web dejará de contarte como visitante. Para volver a contarte, usa el segundo.")
        c = st.columns(2)
        c[0].link_button("No contar mis visitas aquí", WEB.rstrip("/") + "/?contar=no", icon=":material/visibility_off:")
        c[1].link_button("Volver a contarme", WEB.rstrip("/") + "/?contar=si", icon=":material/visibility:")
    if A.codigo() and st.button("Apagar el contador de la web", icon=":material/block:"):
        A.guardar_codigo(u["usuario"], "")
        _datos_web.clear()
        aviso("Contador apagado. Publica producto.json para que la web deje de contar.", "info")
        st.rerun()
    st.caption("Las descargas del instalador no necesitan nada de esto: se leen directo de GitHub Releases.")


def avatar(usuario: str, nombre: str, tam: int = 40) -> str:
    """Foto redonda de la persona; si no subió foto, sus iniciales."""
    b64 = P.foto_base64(usuario)
    if b64:
        return (f'<img class="avatar" src="data:image/jpeg;base64,{b64}" alt="" '
                f'style="width:{tam}px;height:{tam}px">')
    ini = "".join(w[0] for w in (nombre or usuario).split()[:2]).upper()
    return f'<div class="avatar ini" style="width:{tam}px;height:{tam}px;font-size:{tam * .38:.0f}px">{html.escape(ini)}</div>'


def _subir_foto(quien: str, archivo, autor: str) -> None:
    if archivo is None:
        return
    P.guardar_foto(quien, archivo.getvalue())
    P.anotar(autor, "Cambió su foto" if quien == autor else f"Cambió la foto de {quien}")


def _campos_perfil(pf: dict, clave: str, completo: bool = False) -> dict:
    """Campos del perfil. «completo» agrega lo personal (cumpleaños, LinkedIn, web y «Sobre mí»)."""
    c1, c2 = st.columns(2)
    datos = {
        "nombre": c1.text_input("Nombre completo", pf.get("nombre", ""), key=f"{clave}_nombre"),
        "cargo": c2.text_input("Cargo", pf.get("cargo", ""), key=f"{clave}_cargo", placeholder="Ej.: Gerente comercial"),
        "area": c1.text_input("Área o equipo", pf.get("area", ""), key=f"{clave}_area", placeholder="Ej.: Ventas, Soporte, Marketing"),
        "ciudad": c2.text_input("Ciudad y país", pf.get("ciudad", ""), key=f"{clave}_ciudad", placeholder="Ej.: Santiago, Chile"),
        "correo": c1.text_input("Correo", pf.get("correo", ""), key=f"{clave}_correo", placeholder="nombre@empresa.cl"),
        "telefono": c2.text_input("Teléfono o WhatsApp", pf.get("telefono", ""), key=f"{clave}_tel",
                                  placeholder="+56 9 1234 5678"),
    }
    if completo:
        datos["linkedin"] = c1.text_input("LinkedIn", pf.get("linkedin", ""), key=f"{clave}_in",
                                          placeholder="https://linkedin.com/in/tu-nombre")
        datos["sitio"] = c2.text_input("Sitio web o portafolio", pf.get("sitio", ""), key=f"{clave}_web",
                                       placeholder="https://…")
        try:
            cumple = dt.date.fromisoformat(pf.get("cumpleanos") or "")
        except ValueError:
            cumple = None
        fecha = c1.date_input("Cumpleaños (opcional)", cumple, min_value=dt.date(1930, 1, 1), max_value=dt.date.today(),
                              format="DD/MM/YYYY", key=f"{clave}_cumple")
        datos["cumpleanos"] = fecha.isoformat() if fecha else ""
        datos["bio"] = st.text_area("Sobre mí", pf.get("bio", ""), key=f"{clave}_bio", max_chars=P.LARGO["bio"],
                                    placeholder="Ej.: Me encargo de las ventas y de acompañar a los clientes nuevos.",
                                    height=90)
    return datos


def tarjeta_persona(pf: dict) -> None:
    detalle = " · ".join(html.escape(x) for x in (pf.get("cargo"), pf.get("area"), pf.get("ciudad"),
                                                  pf.get("correo"), pf.get("telefono")) if x)
    st.markdown(f'<div class="persona">{avatar(pf["usuario"], pf["nombre"], 56)}<div><b>{html.escape(pf["nombre"])}</b>'
                f'<span class="rol">{html.escape(P.ROLES.get(pf["rol"], "").split(" (")[0])}</span>'
                f'<small>@{html.escape(pf["usuario"])}{" · " + detalle if detalle else ""}</small>'
                f'<small>Último ingreso: {html.escape(pf.get("ultimo_ingreso") or "nunca")}</small></div></div>',
                unsafe_allow_html=True)


def pagina_usuarios(u: dict) -> None:
    st.title("Usuarios del panel")
    st.caption("Personas que pueden entrar a este panel. Administrador: todo. Editor: solo página web, textos y publicar. "
               "Ventas y cobranza: clientes, pagos y dashboard.")
    todos = P.usuarios()
    perfiles = [P.perfil(k) for k in todos]
    cols = st.columns(3)
    for i, pf in enumerate(perfiles):
        with cols[i % 3].container(border=True):
            tarjeta_persona(pf)

    t1, t2 = st.tabs(["➕ Inscribir a una persona", "✏️ Editar a una persona"])
    with t1, st.form("nuevo_usuario", clear_on_submit=True):
        datos = _campos_perfil({}, "nu")
        c1, c2, c3 = st.columns(3)
        usuario = c1.text_input("Usuario (para entrar)", key="nu_usuario", placeholder="ej.: maria.soto")
        clave = c2.text_input("Contraseña inicial", type="password", key="nu_clave",
                              help="Mínimo 8, con letras y números. La persona puede cambiarla en «Mi perfil».")
        rol = c3.selectbox("Rol", list(P.ROLES), format_func=P.ROLES.get, key="nu_rol")
        archivo = st.file_uploader("Foto (opcional)", type=["jpg", "jpeg", "png", "webp"], key="nu_foto")
        if st.form_submit_button("Inscribir", type="primary"):
            try:
                if not datos["nombre"].strip():
                    raise ValueError("Escribe el nombre de la persona.")
                nombre = datos.pop("nombre")
                P.crear_usuario(usuario, clave, nombre, rol, **datos)
                nuevo = usuario.strip().lower()
                P.anotar(u["usuario"], f"Inscribió a {nuevo} ({rol})")
                try:
                    _subir_foto(nuevo, archivo, u["usuario"])
                except ValueError as e:
                    aviso(f"Usuario «{nuevo}» creado, pero la foto no se pudo guardar: {e}", "warning")
                    st.rerun()
                aviso(f"Usuario «{nuevo}» creado. Entrégale la contraseña en persona o por un canal privado.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    with t2:
        otro = st.selectbox("Persona", list(todos), key="us_sel",
                            format_func=lambda k: f"{todos[k]['nombre']} (@{k})")
        pf = P.perfil(otro)
        c1, c2 = st.columns([1, 3])
        with c1:
            st.markdown(avatar(otro, pf["nombre"], 120), unsafe_allow_html=True)
            if pf["foto"] and st.button("Quitar la foto", key=f"us_quitar_{otro}"):
                P.quitar_foto(otro)
                P.anotar(u["usuario"], f"Quitó la foto de {otro}")
                st.rerun()
        with c2, st.form(f"editar_{otro}"):
            datos = _campos_perfil(pf, f"ed_{otro}")
            rol = st.selectbox("Rol", list(P.ROLES), index=list(P.ROLES).index(pf["rol"]),
                               format_func=P.ROLES.get, key=f"us_rol_{otro}")
            archivo = st.file_uploader("Cambiar la foto", type=["jpg", "jpeg", "png", "webp"], key=f"us_foto_{otro}")
            if st.form_submit_button("💾 Guardar cambios", type="primary"):
                try:
                    P.actualizar_perfil(otro, **datos)
                    if rol != pf["rol"]:
                        P.cambiar_rol(otro, rol)
                    _subir_foto(otro, archivo, u["usuario"])
                    P.anotar(u["usuario"], f"Editó los datos de {otro}")
                    aviso("Cambios guardados.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
        with st.expander("Contraseña y acceso"):
            nueva = st.text_input("Contraseña nueva (si la olvidó)", type="password", key="us_clave")
            a, b = st.columns(2)
            if a.button("Poner contraseña nueva", disabled=not nueva):
                try:
                    P.restablecer_clave(otro, nueva)
                    P.anotar(u["usuario"], f"Puso contraseña nueva a {otro}")
                    aviso(f"Contraseña de «{otro}» cambiada.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
            if b.button(f"🗑️ Borrar a «{otro}»"):
                try:
                    P.borrar_usuario(otro, u["usuario"])
                    P.anotar(u["usuario"], f"Borró el usuario {otro}")
                    aviso(f"Usuario «{otro}» borrado.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))


def _enlace(url: str, texto: str) -> str:
    if not url.lower().startswith("https://"):
        return ""
    return f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">{texto}</a>'


def cabecera_perfil(pf: dict) -> None:
    """Portada del perfil: foto grande, nombre, cargo, rol, contacto y «Sobre mí»."""
    rol = html.escape(P.ROLES.get(pf["rol"], "").split(" (")[0])
    sub = " · ".join(html.escape(x) for x in (pf.get("cargo"), pf.get("area")) if x) or "Completa tu cargo y tu área"
    chips = []
    if pf.get("ciudad"):
        chips.append(f'<span>📍 {html.escape(pf["ciudad"])}</span>')
    if pf.get("correo"):
        chips.append(f'<span>✉️ {html.escape(pf["correo"])}</span>')
    if pf.get("telefono"):
        chips.append(f'<span>📞 {html.escape(pf["telefono"])}</span>')
    for k, t in (("linkedin", "in LinkedIn"), ("sitio", "🔗 Sitio web")):
        e = _enlace(pf.get(k, ""), t)
        if e:
            chips.append(f"<span>{e}</span>")
    if pf.get("cumpleanos"):
        try:
            d = dt.date.fromisoformat(pf["cumpleanos"])
            chips.append(f"<span>🎂 {d.day} de {MESES_ES[d.month - 1]}</span>")
        except ValueError:
            pass
    bio = f'<p class="bio">{html.escape(pf["bio"])}</p>' if pf.get("bio") else ""
    st.markdown(f'''<div class="hero"><div class="hero-portada"></div><div class="hero-cuerpo">
<div class="hero-foto">{avatar(pf["usuario"], pf["nombre"], 112)}</div>
<div class="hero-texto"><h2>{html.escape(pf["nombre"])} <span class="rol-chip">{rol}</span></h2>
<div class="hero-sub">{sub}</div><div class="chips">{"".join(chips)}</div>{bio}</div></div></div>''',
                unsafe_allow_html=True)


def pagina_cuenta(u: dict) -> None:
    st.title("Mi perfil")
    pf = P.perfil(u["usuario"])
    cabecera_perfil(pf)
    pct, faltan = P.completitud(pf)
    with st.container(border=True):
        a, b = st.columns([4, 1], vertical_alignment="center")
        a.markdown(f"**Tu perfil está {pct}% completo**" + ("  🎉" if pct == 100 else ""))
        a.progress(pct / 100)
        if faltan:
            a.caption("Te falta: " + ", ".join(faltan) + ". Así tu equipo sabe quién eres y cómo ubicarte.")
        try:
            desde = dt.date.fromisoformat(pf.get("creado") or "")
            desde = f"{desde.day} de {MESES_ES[desde.month - 1]} de {desde.year}"
        except ValueError:
            desde = "—"
        b.caption(f"Miembro desde\n\n**{desde}**")

    t1, t2, t3, t4, t5 = st.tabs(["✏️ Mis datos", "📷 Foto", "⚙️ Preferencias", "🔒 Seguridad", "🕘 Mi actividad"])
    with t1, st.form("mi_perfil"):
        datos = _campos_perfil(pf, "mi", completo=True)
        if st.form_submit_button("💾 Guardar mis datos", type="primary"):
            try:
                P.actualizar_perfil(u["usuario"], **datos)
                u["nombre"] = datos["nombre"].strip()
                P.anotar(u["usuario"], "Actualizó sus datos")
                aviso("Tus datos quedaron guardados.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    with t2:
        c1, c2 = st.columns([1, 2])
        with c1:
            st.markdown(avatar(u["usuario"], pf["nombre"], 160), unsafe_allow_html=True)
            if pf["foto"] and st.button("Quitar mi foto", key="mi_quitar", icon=":material/delete:"):
                P.quitar_foto(u["usuario"])
                P.anotar(u["usuario"], "Quitó su foto")
                aviso("Quitaste tu foto.", "info")
                st.rerun()
        with c2:
            archivo = st.file_uploader("Elige una foto (JPG, PNG o WEBP)", type=["jpg", "jpeg", "png", "webp"],
                                       key="mi_foto", help="Se recorta cuadrada sola y queda solo en este computador (no se publica).")
            if archivo is not None:
                st.image(archivo, caption="Así se ve antes de guardar", width=160)
                if st.button("💾 Usar esta foto", type="primary", key="mi_foto_ok"):
                    try:
                        _subir_foto(u["usuario"], archivo, u["usuario"])
                        aviso("Tu foto quedó guardada.")
                        st.session_state.pop("mi_foto", None)
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            st.caption("Consejo: una foto de frente, con buena luz, se ve mejor en el círculo.")

    with t3, st.form("mis_preferencias"):
        modo = st.radio("Al entrar al panel, usar", list(P.MODOS), format_func=P.MODOS.get, horizontal=True,
                        index=list(P.MODOS).index(pf.get("modo") or "sistema"), key="pref_modo",
                        help="También puedes cambiarlo en cualquier momento con el botón ☀️/🌙 del menú o de arriba.")
        paginas = PAGINAS[u["rol"]]
        inicio = st.selectbox("Página que se abre al entrar", paginas,
                              index=paginas.index(pf["inicio"]) if pf.get("inicio") in paginas else 0, key="pref_inicio")
        idioma = st.selectbox("Idioma preferido (para los textos que escribes en la web)", list(P.IDIOMA_PERFIL),
                              format_func=P.IDIOMA_PERFIL.get, index=list(P.IDIOMA_PERFIL).index(pf.get("idioma") or ""), key="pref_idioma")
        if st.form_submit_button("💾 Guardar preferencias", type="primary"):
            P.actualizar_perfil(u["usuario"], modo=modo, inicio=inicio, idioma=idioma)
            P.anotar(u["usuario"], "Cambió sus preferencias")
            st.session_state.pop("_modo_aplicado", None)          # aplica el modo elegido ahora mismo
            aviso("Preferencias guardadas.")
            st.rerun()

    with t4:
        c1, c2 = st.columns(2)
        c1.metric("Último ingreso", pf.get("ultimo_ingreso") or "—")
        c2.metric("Usuario para entrar", f"@{pf['usuario']}")
        with st.form("mi_clave", clear_on_submit=True):
            st.subheader("Cambiar mi contraseña")
            actual = st.text_input("Contraseña actual", type="password")
            n1 = st.text_input("Contraseña nueva", type="password", help="Mínimo 8, con letras y números.")
            n2 = st.text_input("Repite la nueva", type="password")
            if st.form_submit_button("Cambiar", type="primary"):
                if n1 != n2:
                    st.error("Las contraseñas nuevas no son iguales.")
                else:
                    try:
                        P.cambiar_clave(u["usuario"], actual, n1)
                        P.anotar(u["usuario"], "Cambió su contraseña")
                        aviso("Contraseña cambiada.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))

    with t5:
        mias = [x for x in P.bitacora(500) if x.get("usuario") == u["usuario"]][:30]
        if mias:
            st.dataframe(pd.DataFrame(mias)[["fecha", "accion"]].rename(columns={"fecha": "Fecha", "accion": "Qué hiciste"}),
                         hide_index=True, use_container_width=True)
        else:
            st.caption("Todavía no hay cambios tuyos anotados.")


def _js_tema(destino: str) -> str:
    """JavaScript que cambia el tema con el selector propio de Streamlit (Light, Dark o System)."""
    return f"""
    const menu = document.querySelector('[data-testid="stMainMenuButton"]');
    if (menu) {{
      menu.click();
      let n = 0;
      const t = setInterval(function() {{
        const b = document.querySelector('[data-testid="stMainMenuItem-theme-{destino}"]');
        if (b) {{
          clearInterval(t); b.click();
          setTimeout(function() {{
            if (document.querySelector('[data-testid="stMainMenuPopover"]')) menu.click();
            const r = document.querySelector('.st-key-rerun_tema_{destino.lower()} button');
            if (r) r.click();
          }}, 150);
        }} else if (++n > 40) {{ clearInterval(t); if (document.querySelector('[data-testid="stMainMenuPopover"]')) menu.click(); }}
      }}, 25);
    }}"""


def _guardar_modo(modo: str) -> None:
    u = st.session_state.get("usuario")
    if u and u["usuario"] in P.usuarios():
        P.actualizar_perfil(u["usuario"], modo=modo)        # se recuerda para la próxima vez


def selector_modo(clave: str) -> None:
    """Interruptor «☀️ Día | 🌙 Noche». Usa el tema de Streamlit (igual que la app) y vuelve a dibujar la página
    para que tarjetas y gráficos tomen los colores del modo nuevo. La elección queda guardada en el perfil."""
    noche = oscuro()
    st.html(f"""
<div class="modo-switch" id="modo-{clave}" role="group" aria-label="Modo de color">
  <button type="button" data-d="Light" class="{'' if noche else 'activo'}" title="Fondo claro">☀️ Día</button>
  <button type="button" data-d="Dark" class="{'activo' if noche else ''}" title="Fondo oscuro, descansa la vista">🌙 Noche</button>
</div>
<script>
(function() {{
  const caja = document.getElementById('modo-{clave}');
  if (!caja || caja.dataset.listo) return;
  caja.dataset.listo = '1';
  caja.querySelectorAll('button').forEach(function(btn) {{
    btn.addEventListener('click', function() {{
      if (btn.classList.contains('activo')) return;
      if (btn.dataset.d === 'Dark') {{ {_js_tema("Dark")} }} else {{ {_js_tema("Light")} }}
    }});
  }});
}})();
</script>""", unsafe_allow_javascript=True)


def botones_tema_ocultos() -> None:
    """Botones invisibles que el interruptor pulsa después de cambiar el tema: refrescan y guardan la elección."""
    st.button("dia", key="rerun_tema_light", on_click=_guardar_modo, args=("dia",))
    st.button("noche", key="rerun_tema_dark", on_click=_guardar_modo, args=("noche",))
    st.button("sistema", key="rerun_tema_system")


def aplicar_modo_preferido(pf: dict) -> None:
    """Al entrar, pone el modo que la persona eligió en «Mi perfil» (una sola vez por sesión)."""
    if st.session_state.get("_modo_aplicado"):
        return
    st.session_state["_modo_aplicado"] = True
    modo = pf.get("modo")
    destino = {"dia": "Light", "noche": "Dark"}.get(modo)
    if destino and (destino == "Dark") != oscuro():
        st.html(f"<script>setTimeout(function() {{ {_js_tema(destino)} }}, 300);</script>", unsafe_allow_javascript=True)


def menu_persona(u: dict, pf: dict) -> None:
    """Arriba a la derecha: tu foto y tu nombre; al abrir, tu tarjeta, editar perfil y cerrar sesión."""
    pct, _ = P.completitud(pf)
    with st.popover(pf["nombre"].split()[0] if pf["nombre"] else u["usuario"], icon=":material/account_circle:"):
        tarjeta_persona(pf)
        st.progress(pct / 100, text=f"Perfil {pct}% completo")
        st.button("Editar mi perfil", icon=":material/edit:", on_click=ir_a, args=(PAG_CUENTA,),
                  use_container_width=True, type="primary", key="top_editar")
        st.button("Cerrar sesión", icon=":material/logout:", on_click=cerrar_sesion,
                  use_container_width=True, key="top_salir")


def cerrar_sesion() -> None:
    for k in list(st.session_state):
        del st.session_state[k]


# ─────────────────────────── Armado ───────────────────────────
def main() -> None:
    st.markdown(estilo(), unsafe_allow_html=True)
    try:
        armar()
    finally:
        botones_tema_ocultos()          # al final, invisibles: el interruptor día/noche los pulsa


def armar() -> None:
    if not P.hay_usuarios():
        selector_modo("ingreso")
        pantalla_primer_usuario()
        return
    u = st.session_state.get("usuario")
    if not u or u["usuario"] not in P.usuarios():
        st.session_state.pop("usuario", None)
        pantalla_ingreso()
        return
    u["rol"] = P.usuarios()[u["usuario"]]["rol"]      # si otro admin le cambió el rol, se aplica al instante
    pf = P.perfil(u["usuario"])
    aplicar_modo_preferido(pf)
    paginas = PAGINAS[u["rol"]]
    if st.session_state.get("pagina") not in paginas:
        st.session_state["pagina"] = pf.get("inicio") if pf.get("inicio") in paginas else paginas[0]
    pagina = st.session_state["pagina"]
    with st.sidebar:
        if LOGO.exists():
            st.logo(str(LOGO), size="large")
        st.markdown("#### Panel DataCleanboard")
        for grupo, lista in GRUPOS.items():
            visibles = [x for x in lista if x in paginas]
            if not visibles:
                continue
            st.markdown(f'<div class="nav-grupo">{grupo}</div>', unsafe_allow_html=True)
            for x in visibles:
                st.button(x, key=f"nav_{x}", icon=ICONOS[x], on_click=ir_a, args=(x,), use_container_width=True,
                          type="primary" if x == pagina else "tertiary")
        st.divider()
        cargo = pf.get("cargo") or P.ROLES[u["rol"]].split(" (")[0]
        st.markdown(f'<div class="perfil">{avatar(u["usuario"], pf["nombre"], 42)}<div><b>{html.escape(pf["nombre"])}</b>'
                    f'<span>{html.escape(cargo)}</span></div></div>', unsafe_allow_html=True)
        st.button("Editar mi perfil", key="side_editar", icon=":material/edit:", on_click=ir_a, args=(PAG_CUENTA,),
                  type="tertiary", use_container_width=True)
        selector_modo("menu")
        st.link_button("Ver la página web", WEB, icon=":material/open_in_new:", type="tertiary", use_container_width=True)
        st.button("Cerrar sesión", icon=":material/logout:", type="tertiary", use_container_width=True,
                  on_click=cerrar_sesion, key="side_salir")
    grupo = next((g for g, lista in GRUPOS.items() if pagina in lista), "")
    izq, der1, der2 = st.columns([6, 1.6, 1.3], vertical_alignment="center")
    with izq:
        if pagina != PAG_INICIO:
            st.markdown(f'<div class="migas">{grupo} › <b>{pagina}</b></div>', unsafe_allow_html=True)
    with der1:
        selector_modo("arriba")
    with der2:
        menu_persona(u, pf)
    mostrar_aviso()
    {PAG_INICIO: pagina_inicio, PAG_WEB_DASH: pagina_dashboard_web, PAG_DASH: pagina_dashboard, PAG_CLI: pagina_clientes, PAG_CONT: pagina_contenido, PAG_BLOG: pagina_blog, PAG_NOS: pagina_nosotros, PAG_PORT: pagina_portada, PAG_WEB: pagina_web, PAG_TEXTOS: pagina_textos, PAG_APP: pagina_app,
     PAG_LIC: pagina_licencias, PAG_CONTACTOS: pagina_contactos, PAG_PUB: pagina_publicar, PAG_USU: pagina_usuarios, PAG_CUENTA: pagina_cuenta}[pagina](u)

main()
