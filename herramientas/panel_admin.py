"""Panel de administración de DataLab: la página web y la aplicación, con usuario y contraseña.

Se abre con «panel_admin.bat» (o: streamlit run herramientas/panel_admin.py --server.port 8502).
Solo funciona en el computador donde se abre (no queda visible en internet) y NO va en el instalador.
"""
from __future__ import annotations

import difflib
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import panel as P  # noqa: E402

st.set_page_config(page_title="Panel de administración · DataLab", page_icon="🛠️", layout="wide")

LOGO = P.RAIZ / "static" / "marca" / "datalab_256.png"
WEB = "https://jean-ostema.github.io/AppDatos/"
CREAR_TOKEN = "https://github.com/settings/personal-access-tokens/new"

PAG_INICIO, PAG_WEB, PAG_TEXTOS, PAG_APP, PAG_LIC, PAG_PUB, PAG_USU, PAG_CUENTA = (
    "🏠 Inicio", "🌐 Página web", "📝 Novedades y textos legales", "🧩 Aplicación", "🔑 Licencias",
    "🚀 Publicar", "👥 Usuarios del panel", "🙍 Mi cuenta")
PAGINAS = {
    "admin": [PAG_INICIO, PAG_WEB, PAG_TEXTOS, PAG_APP, PAG_LIC, PAG_PUB, PAG_USU, PAG_CUENTA],
    "editor": [PAG_INICIO, PAG_WEB, PAG_TEXTOS, PAG_PUB, PAG_CUENTA],
}


def aviso(msj: str, tipo: str = "success") -> None:
    st.session_state["_aviso"] = (tipo, msj)


def mostrar_aviso() -> None:
    if "_aviso" in st.session_state:
        tipo, msj = st.session_state.pop("_aviso")
        getattr(st, tipo)(msj)


# ─────────────────────────── Ingreso ───────────────────────────
def pantalla_primer_usuario() -> None:
    st.title("🛠️ Panel de administración de DataLab")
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
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        if LOGO.exists():
            st.image(str(LOGO), width=72)
        st.title("Panel de administración")
        st.caption("DataLab · página web y aplicación")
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
def pagina_inicio(u: dict) -> None:
    st.title(f"Hola, {u['nombre']} 👋")
    prod = P.producto()
    lic = P.licencias_emitidas()
    c = st.columns(4)
    c[0].metric("Versión de la app", prod.get("version", "—"))
    c[1].metric("Cobro de licencias", "Activo" if prod.get("cobro_activo") else "Apagado")
    c[2].metric("Licencias vigentes", sum(x["estado"] in ("Vigente", "Vence pronto") for x in lic))
    c[3].metric("Vencen en 30 días", sum(x["estado"] == "Vence pronto" for x in lic))
    st.markdown(f"**Página web:** [{WEB}]({WEB}) · **Descarga:** [{prod.get('descarga', '')}]({prod.get('descarga', '')})")
    faltan = []
    s = prod.get("soporte", {})
    if not s.get("correo") and not s.get("whatsapp"):
        faltan.append("el correo o WhatsApp de soporte")
    if not any(p.get("precio_mes") or p.get("precio_anio") for p in prod.get("planes", [])):
        faltan.append("los precios de los planes (la web muestra «A convenir»)")
    if faltan:
        st.warning("Falta completar: " + "; ".join(faltan) + ". Se completa en «Página web».")
    if not P.token():
        st.info("Para que los cambios lleguen a la página web, conecta GitHub una sola vez en «Publicar».")
    st.subheader("Últimos cambios")
    b = P.bitacora(15)
    if b:
        st.dataframe(pd.DataFrame(b), hide_index=True, use_container_width=True)
    else:
        st.caption("Todavía no hay cambios anotados.")


def pagina_web(u: dict) -> None:
    st.title("🌐 Página web")
    st.caption("Estos datos se ven en la página web y dentro de la app (Licencia y planes, Ayuda). "
               "Al guardar quedan en este computador; luego pulsa «Publicar» para subirlos a la web.")
    prod = P.producto()
    s = prod.setdefault("soporte", {})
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
        st.subheader("Planes y precios")
        monedas = ["CLP", "USD", "EUR", "PEN", "COP", "MXN", "ARS"]
        moneda = st.selectbox("Moneda", monedas, index=monedas.index(prod.get("moneda", "CLP"))
                              if prod.get("moneda", "CLP") in monedas else 0)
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
                p["incluye"] = [x.strip() for x in st.text_area("Qué incluye (una línea por punto)",
                                                                "\n".join(p.get("incluye", [])), key=f"pl_i{i}").splitlines() if x.strip()]
        st.subheader("Enlaces")
        c1, c2 = st.columns(2)
        descarga = c1.text_input("Enlace de descarga del instalador", prod.get("descarga", ""))
        en_linea = c2.text_input("Enlace de la app en línea (vacío = no se muestra)", prod.get("app_en_linea", ""))
        if st.form_submit_button("💾 Guardar", type="primary"):
            prod.update(nombre=nombre.strip(), lema=lema.strip(), empresa=empresa.strip(), pais=pais.strip(),
                        moneda=moneda, descarga=descarga.strip(), app_en_linea=en_linea.strip(), planes=planes)
            prod["soporte"] = {"correo": correo.strip(), "whatsapp": whatsapp.strip(), "horario": horario.strip()}
            P.guardar_producto(prod)
            P.anotar(u["usuario"], "Editó los datos de la página web")
            aviso("Guardado en este computador. Ve a «🚀 Publicar» para subirlo a la página web.")
            st.rerun()


def pagina_textos(u: dict) -> None:
    st.title("📝 Novedades y textos legales")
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
                aviso("Guardado en este computador. Ve a «🚀 Publicar» para subirlo a la página web.")
                st.rerun()


def pagina_app(u: dict) -> None:
    st.title("🧩 Aplicación")
    prod = P.producto()
    st.caption("Estos ajustes van dentro del instalador. Las copias ya instaladas los reciben cuando instalan la versión nueva.")
    with st.form("app"):
        c1, c2 = st.columns(2)
        version = c1.text_input("Versión (ej. 2.1.0)", prod.get("version", ""))
        dias = c2.number_input("Días de prueba gratis", 0, 365, int(prod.get("prueba_dias", 14)))
        cobro = st.toggle("Pedir licencia en la versión instalada (cobro activo)", bool(prod.get("cobro_activo")),
                          help="Apagado: todos usan la app sin clave. Encendido: tras la prueba gratis, piden una clave de licencia.")
        if cobro and not P.hay_llave():
            st.warning("Ojo: no encuentro la llave privada en este computador, así que no podrías emitir licencias.")
        if st.form_submit_button("💾 Guardar", type="primary"):
            prod.update(version=version.strip().lstrip("vV"), prueba_dias=int(dias), cobro_activo=bool(cobro))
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
        st.info("Primero conecta GitHub en «🚀 Publicar».")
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
    st.title("🔑 Licencias")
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
            with st.form("emitir"):
                c1, c2 = st.columns(2)
                empresa = c1.text_input("Nombre de la empresa")
                correo = c2.text_input("Correo de la empresa (opcional)")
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
    st.title("🚀 Publicar en la página web")
    tok = P.token()
    with st.expander("🔗 Conexión con GitHub" + (" (conectado)" if tok else " (falta conectar)"), expanded=not tok):
        st.markdown(
            f"1. Abre [crear clave de acceso en GitHub]({CREAR_TOKEN}) (entra con tu cuenta de GitHub).\n"
            "2. Nombre: *Panel DataLab*. Vencimiento: 1 año.\n"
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
        cambios = P.pendientes()
    except ValueError as e:
        st.error(str(e))
        return
    if not cambios:
        st.success(f"Todo está publicado. La página web está al día: [{WEB}]({WEB})")
    else:
        st.write(f"Hay **{len(cambios)}** archivo(s) con cambios sin publicar:")
        for c in cambios:
            with st.expander(c["archivo"]):
                dif = difflib.unified_diff(c["publicado"].splitlines(), c["local"].splitlines(),
                                           "publicado", "este computador", lineterm="", n=1)
                st.code("\n".join(dif) or "(archivo nuevo)", language="diff")
        if st.button("🚀 Publicar ahora", type="primary"):
            try:
                hechos = P.publicar(u["usuario"])
                aviso(f"Publicado: {', '.join(hechos)}. La página web se actualiza en 1 o 2 minutos.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    st.divider()
    st.caption("¿Editaste la web desde otro computador o directamente en GitHub? Trae esa versión aquí "
               "(reemplaza lo que no hayas publicado).")
    if st.button("⬇️ Traer lo publicado a este computador"):
        try:
            hechos = P.traer_publicado(u["usuario"])
            aviso(("Actualizado: " + ", ".join(hechos)) if hechos else "Ya estaba igual a lo publicado.", "info")
            st.rerun()
        except ValueError as e:
            st.error(str(e))


def pagina_usuarios(u: dict) -> None:
    st.title("👥 Usuarios del panel")
    st.caption("Personas que pueden entrar a este panel. Administrador: todo. Editor: solo página web, textos y publicar.")
    todos = P.usuarios()
    df = pd.DataFrame([{"Usuario": k, "Nombre": v["nombre"], "Rol": P.ROLES[v["rol"]], "Creado": v.get("creado", ""),
                        "Último ingreso": v.get("ultimo_ingreso", "")} for k, v in todos.items()])
    st.dataframe(df, hide_index=True, use_container_width=True)
    c1, c2 = st.columns(2)
    with c1, st.form("nuevo_usuario", clear_on_submit=True):
        st.subheader("Agregar usuario")
        nombre = st.text_input("Nombre")
        usuario = st.text_input("Usuario")
        clave = st.text_input("Contraseña inicial", type="password")
        rol = st.selectbox("Rol", list(P.ROLES), format_func=P.ROLES.get)
        if st.form_submit_button("Agregar", type="primary"):
            try:
                P.crear_usuario(usuario, clave, nombre, rol)
                P.anotar(u["usuario"], f"Agregó el usuario {usuario.strip().lower()} ({rol})")
                aviso(f"Usuario «{usuario.strip().lower()}» creado. Entrégale la contraseña en persona o por un canal privado.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
    with c2, st.container(border=True):
        st.subheader("Cambiar un usuario")
        otro = st.selectbox("Usuario", list(todos), key="us_sel")
        rol = st.selectbox("Rol", list(P.ROLES), index=list(P.ROLES).index(todos[otro]["rol"]),
                           format_func=P.ROLES.get, key="us_rol")
        if st.button("Guardar rol"):
            try:
                P.cambiar_rol(otro, rol)
                P.anotar(u["usuario"], f"Cambió el rol de {otro} a {rol}")
                aviso("Rol actualizado.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
        nueva = st.text_input("Contraseña nueva (si la olvidó)", type="password", key="us_clave")
        if st.button("Poner contraseña nueva", disabled=not nueva):
            try:
                P.restablecer_clave(otro, nueva)
                P.anotar(u["usuario"], f"Puso contraseña nueva a {otro}")
                aviso(f"Contraseña de «{otro}» cambiada.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
        if st.button(f"🗑️ Borrar a «{otro}»"):
            try:
                P.borrar_usuario(otro, u["usuario"])
                P.anotar(u["usuario"], f"Borró el usuario {otro}")
                aviso(f"Usuario «{otro}» borrado.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))


def pagina_cuenta(u: dict) -> None:
    st.title("🙍 Mi cuenta")
    st.write(f"**{u['nombre']}** · usuario `{u['usuario']}` · {P.ROLES[u['rol']]}")
    with st.form("mi_clave", clear_on_submit=True):
        st.subheader("Cambiar mi contraseña")
        actual = st.text_input("Contraseña actual", type="password")
        n1 = st.text_input("Contraseña nueva", type="password")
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


# ─────────────────────────── Armado ───────────────────────────
def main() -> None:
    if not P.hay_usuarios():
        pantalla_primer_usuario()
        return
    u = st.session_state.get("usuario")
    if not u or u["usuario"] not in P.usuarios():
        st.session_state.pop("usuario", None)
        pantalla_ingreso()
        return
    u["rol"] = P.usuarios()[u["usuario"]]["rol"]      # si otro admin le cambió el rol, se aplica al instante
    paginas = PAGINAS[u["rol"]]
    with st.sidebar:
        if LOGO.exists():
            st.image(str(LOGO), width=56)
        st.markdown(f"### Panel DataLab\n{u['nombre']} · {P.ROLES[u['rol']].split(' (')[0]}")
        pagina = st.radio("Ir a", paginas, key="pagina", label_visibility="collapsed")
        st.divider()
        st.markdown(f"[Ver la página web ↗]({WEB})")
        if st.button("Cerrar sesión", use_container_width=True):
            for k in list(st.session_state):
                del st.session_state[k]
            st.rerun()
    mostrar_aviso()
    {PAG_INICIO: pagina_inicio, PAG_WEB: pagina_web, PAG_TEXTOS: pagina_textos, PAG_APP: pagina_app,
     PAG_LIC: pagina_licencias, PAG_PUB: pagina_publicar, PAG_USU: pagina_usuarios, PAG_CUENTA: pagina_cuenta}[pagina](u)


main()
