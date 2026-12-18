"""Pantallas comerciales: licencia y planes, soporte (correo y WhatsApp) y política de privacidad.

Los datos (versión, precios, días de prueba, correo y WhatsApp) están en docs/producto.json, el mismo archivo que usa
la página web del producto. La política de privacidad está en docs/privacidad.md.
"""
from __future__ import annotations

import html

import streamlit as st

from . import licencia as L

PRIVACIDAD = L.RAIZ / "docs" / "privacidad.md"
TERMINOS = L.RAIZ / "docs" / "terminos.md"


def _txt(ruta) -> str:
    from . import idioma
    if idioma.actual() != "es":                       # privacidad.en.md / privacidad.pt.md, si existen
        otra = ruta.with_name(f"{ruta.stem}.{idioma.actual()}{ruta.suffix}")
        if otra.exists():
            ruta = otra
    try:
        return ruta.read_text(encoding="utf-8")
    except OSError:
        return "_No se encontró el documento._"


def cobro_activo() -> bool:
    return bool(L.producto().get("cobro_activo"))


def estado_actual() -> dict:
    if "_lic_estado" not in st.session_state:
        st.session_state["_lic_estado"] = L.estado()
    return st.session_state["_lic_estado"]


def _refrescar():
    st.session_state.pop("_lic_estado", None)


def contactos_md(texto_whatsapp="Hola, tengo una consulta sobre DataLab") -> str:
    """Correo y WhatsApp como enlaces. Si todavía no están configurados, lo dice."""
    s = L.producto().get("soporte", {})
    partes = []
    if s.get("correo"):
        partes.append(f"✉️ [{s['correo']}](mailto:{s['correo']})")
    from .idioma import t
    wa = L.enlace_whatsapp(s.get("whatsapp", ""), t(texto_whatsapp))          # el mensaje, en el idioma de la app
    if wa:
        partes.append(f"💬 [WhatsApp {s['whatsapp']}]({wa})")
    return " · ".join(partes)


def pie_lateral():
    """Versión, estado de la licencia y soporte, al final de la barra lateral."""
    p, e = L.producto(), estado_actual()
    if L.exigida() or (cobro_activo() and e["tipo"] == "licencia"):
        icono = {"licencia": "✅", "prueba": "⏳", "vencida": "⛔"}[e["tipo"]]
        st.markdown(f'<div class="privado">{icono} {html.escape(e["mensaje"])}</div>', unsafe_allow_html=True)
    s = p.get("soporte", {})
    enlaces = []
    if s.get("correo"):
        enlaces.append(f'<a href="mailto:{html.escape(s["correo"])}" style="color:#93c5fd">Correo</a>')
    from .idioma import t
    wa = L.enlace_whatsapp(s.get("whatsapp", ""), t("Hola, necesito ayuda con DataLab"))
    if wa:
        enlaces.append(f'<a href="{html.escape(wa)}" target="_blank" style="color:#93c5fd">WhatsApp</a>')
    st.markdown(f'<div class="privado">DataLab {html.escape(p.get("version", ""))}'
                + (" · Soporte: " + " · ".join(enlaces) if enlaces else "") + "</div>", unsafe_allow_html=True)


def tarjetas_planes():
    p = L.producto()
    mon = p.get("moneda", "CLP")
    planes = p.get("planes", [])
    if not planes:
        st.info("Los planes todavía no están definidos.")
        return
    cols = st.columns(len(planes))
    for c, pl in zip(cols, planes):
        with c.container(border=True):
            st.markdown(f"### {pl['nombre']}")
            st.markdown(f"**{L.precio(pl.get('precio_mes'), mon)}** al mes por empresa")
            if pl.get("precio_anio"):
                st.caption(f"o {L.precio(pl['precio_anio'], mon)} al año")
            for x in pl.get("incluye", []):
                st.markdown(f"- {x}")
    contacto = contactos_md("Hola, quiero comprar DataLab")
    st.caption(f"Prueba gratis de {p.get('prueba_dias', 14)} días con todas las funciones. Precios por empresa, "
               "no por persona." + (" Para comprar o pedir factura, escríbenos: " + contacto if contacto else ""))


def pagina_licencia():
    e = estado_actual()
    if e["tipo"] == "licencia":
        d = e["datos"]
        st.success(f"✅ {e['mensaje']}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Empresa", d["empresa"])
        c2.metric("Plan", d["plan"])
        c3.metric("Días que quedan", e["dias"])
        if e["dias"] <= 30:
            st.warning("La licencia vence pronto. Escríbenos para renovarla. " + contactos_md("Hola, quiero renovar DataLab"))
    elif e["tipo"] == "prueba":
        st.info(f"⏳ {e['mensaje']} Tienes todas las funciones. Cuando quieras, activa tu licencia aquí abajo.")
    else:
        st.error(f"⛔ {e['mensaje']}")

    st.markdown("#### Activar una licencia")
    st.caption("Pega la clave que recibiste al comprar (empieza con «DL2-»). Se guarda en este computador y funciona sin internet.")
    clave = st.text_area("Clave de licencia", key="lic_clave", height=110, placeholder="DL2-XXXXX-XXXXX-…")
    a, b = st.columns([1, 3])
    if a.button("🔑 Activar", type="primary", disabled=not clave.strip(), key="btn_activar_lic"):
        try:
            lic = L.activar(clave)
            _refrescar()
            st.session_state["_lic_ok"] = f"Licencia activada para {lic['empresa']} (plan {lic['plan']}) hasta el {lic['vence']}."
            st.rerun()
        except ValueError as err:
            st.error(str(err))
    if st.session_state.get("_lic_ok"):
        st.success(st.session_state.pop("_lic_ok"))
    if e["tipo"] == "licencia" and b.button("Quitar la licencia de este computador", key="btn_quitar_lic"):
        L.quitar()
        _refrescar()
        st.rerun()

    st.markdown("#### Planes")
    tarjetas_planes()
    with st.expander("Términos de uso de la licencia"):
        st.markdown(_txt(TERMINOS))


def pagina_soporte(manual=None):
    """manual: función que dibuja los botones para descargar el manual de usuario (vive en app.py)."""
    p = L.producto()
    s = p.get("soporte", {})
    contacto = contactos_md("Hola, necesito ayuda con DataLab")
    if contacto:
        st.markdown("#### ¿Necesitas ayuda?")
        st.markdown(contacto)
        if s.get("horario"):
            st.caption(f"Horario de atención: {s['horario']}.")
        st.caption("Al escribirnos, cuéntanos qué estabas haciendo y, si puedes, envía una captura de pantalla. "
                   "**No envíes tus archivos de datos** salvo que te lo pidamos y estés de acuerdo.")
    st.markdown("#### Manual y descargas")
    if manual:
        manual()
    c1, c2 = st.columns(2)
    if p.get("web"):
        c1.link_button("🌐 Página de DataLab", p["web"], width="stretch")
    if p.get("descarga"):
        c2.link_button(f"⬇️ Descargar la última versión", p["descarga"], width="stretch")
    st.markdown("#### Política de privacidad")
    st.markdown(_txt(PRIVACIDAD))


def bloquear_si_vencida():
    """En la versión instalada, si la prueba o la licencia terminó, muestra solo la pantalla de licencia."""
    if not L.exigida():
        return
    if estado_actual()["tipo"] != "vencida":
        return
    st.title("🔑 Activa DataLab")
    pagina_licencia()
    st.stop()


def aviso_del_dueno():
    """Aviso que el dueño de DataLab escribe en el Panel de administración (docs/producto.json → avisos.app)."""
    a = L.producto().get("avisos") or {}
    texto = str(a.get("app") or "").strip()
    if texto:
        tipo = a.get("app_tipo") if a.get("app_tipo") in ("info", "success", "warning") else "info"
        getattr(st, tipo)(texto, icon={"info": "📢", "success": "🎉", "warning": "⚠️"}[tipo])
