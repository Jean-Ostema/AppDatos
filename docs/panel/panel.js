// Panel de DataCleanboard para el teléfono (solo lectura). Pide la CLAVE_PANEL y lee las cuentas y los pagos de la
// planilla de Google con la misma acción «listar» que usa el Panel del computador (herramientas/registro_google.gs).
// Aquí no hay datos ni claves: la comprobación la hace el script de Google. La clave y los datos quedan solo en la
// memoria de esta pestaña y se borran al salir, al recargar o tras unos minutos sin uso. Para no escribirla cada vez,
// la guarda el administrador de contraseñas del teléfono (huella o cara), no esta página.
(function () {
  "use strict";
  const SIN_USO = 10 * 60e3, FUERA = 5 * 60e3, CLAVE_CORTA = 16;
  const $ = id => document.getElementById(id);
  // Nadie puede mostrar el Panel dentro de otra página para engañar y pedir la clave
  if (window.top !== window.self) { document.body.textContent = ""; return; }

  let clave = "", datos = null, vista = "cuentas", descargas = null, reloj = 0, oculto = 0, sesion = 0;

  const si = v => v === true || String(v).toUpperCase() === "TRUE";
  const txt = v => String(v == null ? "" : v).replace(/^'(?=[=+\-@])/, "").trim();
  const fecha = v => { const d = v ? new Date(v) : null; return d && !isNaN(d) ? d : null; };
  const dia = v => { const d = fecha(v); return d ? d.toLocaleDateString("es-CL", { day: "2-digit", month: "2-digit", year: "numeric" }) : ""; };
  const llano = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  function monto(n, moneda) {
    n = Number(n) || 0;
    return (moneda || "CLP") === "CLP" ? "$" + Math.round(n).toLocaleString("es-CL")
                                       : (moneda === "USD" ? "US$" : moneda + " ") + n.toLocaleString("es-CL", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  // Todo se escribe como texto (nunca como HTML): los datos los escribieron personas en el registro
  function el(tipo, clase, texto) {
    const e = document.createElement(tipo);
    if (clase) e.className = clase;
    if (texto != null) e.textContent = texto;
    return e;
  }

  // ───────────── Leer la planilla ─────────────
  async function pedir(url, ms) {
    const corte = new AbortController(), t = setTimeout(() => corte.abort(), ms);
    try { return await (await fetch(url, { signal: corte.signal, credentials: "omit", cache: "no-store" })).json(); }
    finally { clearTimeout(t); }
  }
  async function traer(c) {
    let destino;
    try { destino = txt(((await pedir("../producto.json", 20000)).registro || {}).destino); }
    catch (e) { throw new Error("No hay conexión. Revisa tu internet y vuelve a probar."); }
    if (!/^https:\/\/script\.google\.com\/macros\/s\/[\w-]+\/exec$/.test(destino)) throw new Error("La planilla de cuentas no está conectada en la página web.");
    let r;
    try { r = await pedir(destino + "?" + new URLSearchParams({ accion: "listar", clave: c }), 60000); }
    catch (e) { throw new Error("La planilla de Google no respondió. Espera un momento y vuelve a probar."); }
    if (r && r.ok && Array.isArray(r.cuentas)) {
      const nuevas = (a, b) => (fecha(b.fecha) || 0) - (fecha(a.fecha) || 0);
      return { cuentas: r.cuentas.sort(nuevas), pagos: (r.pagos || []).sort(nuevas) };
    }
    const mal = new Error(r && r.error === "clave_panel" ? "Esa clave no es correcta." : "La planilla respondió un error. Vuelve a probar en un momento.");
    mal.clave = !!r && r.error === "clave_panel";
    throw mal;
  }
  async function traerDescargas() {
    try {
      const r = await pedir("https://api.github.com/repos/jean-ostema/appdatos/releases?per_page=100", 20000);
      descargas = r.reduce((s, v) => s + (v.assets || []).filter(a => /\.(exe|dmg)$/i.test(a.name)).reduce((x, a) => x + a.download_count, 0), 0);
      if (datos) cifras();
    } catch (e) { /* es solo un dato extra: queda «—» */ }
  }

  // ───────────── Entrar y salir ─────────────
  $("entrar").addEventListener("submit", async ev => {
    ev.preventDefault();
    const c = $("clave").value.trim(), b = $("boton-entrar"), esta = ++sesion;
    if (!c) return;
    b.disabled = true; b.textContent = "Entrando…"; $("mensaje").textContent = "";
    try {
      const d = await traer(c);
      if (esta !== sesion) return;
      clave = c; datos = d;
      $("entrar").hidden = true; $("panel").hidden = false; $("acciones").hidden = false;
      if (c.length < CLAVE_CORTA) avisar("Tu clave es corta. Como protege datos de clientes, cámbiala por una frase de 16 letras o más.");
      dibujar(); usar(); traerDescargas(); scrollTo(0, 0);
    } catch (e) { if (esta === sesion) $("mensaje").textContent = e.message; }
    finally { b.disabled = false; b.textContent = "Entrar"; }
  });
  $("ver").addEventListener("click", ev => {
    const ver = $("clave").type === "password";
    $("clave").type = ver ? "text" : "password";
    ev.currentTarget.textContent = ver ? "Ocultar clave" : "Mostrar clave";
    ev.currentTarget.setAttribute("aria-pressed", ver);
  });
  function salir(motivo) {
    sesion++; clave = ""; datos = null; clearTimeout(reloj);
    ["lista", "cifras"].forEach(i => $(i).replaceChildren());
    $("clave").value = ""; $("clave").type = "password"; $("ver").textContent = "Mostrar clave"; $("ver").setAttribute("aria-pressed", "false");
    $("buscar").value = ""; $("filtro").value = ""; $("pie").textContent = ""; $("aviso").hidden = true;
    $("panel").hidden = true; $("acciones").hidden = true; $("entrar").hidden = false;
    $("mensaje").textContent = typeof motivo === "string" ? motivo : "";
  }
  const CERRADO = "Cerré el Panel porque estuvo un rato sin uso. Entra otra vez.";
  function usar() { if (datos) { clearTimeout(reloj); reloj = setTimeout(() => salir(CERRADO), SIN_USO); } }
  ["pointerdown", "keydown", "scroll"].forEach(t => addEventListener(t, usar, { passive: true }));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) oculto = Date.now();
    else if (datos && Date.now() - oculto > FUERA) salir(CERRADO);
  });
  addEventListener("pagehide", () => salir());
  $("salir").addEventListener("click", salir);
  function avisar(t) { $("aviso").textContent = t; $("aviso").hidden = !t; }
  $("actualizar").addEventListener("click", async ev => {
    const b = ev.currentTarget, esta = sesion;
    b.disabled = true; b.textContent = "Leyendo…"; avisar("");
    try { const d = await traer(clave); if (esta === sesion) { datos = d; dibujar(); traerDescargas(); } }
    catch (e) { if (esta === sesion) { if (e.clave) salir(e.message); else avisar(e.message); } }
    finally { b.disabled = false; b.textContent = "Actualizar"; }
  });

  // ───────────── Mostrar ─────────────
  const estado = c => txt(c.estado) || "Sin estado";
  // Misma regla que situacion_cuenta() en herramientas/panel.py: el plan no dice si alguien está probando o quiere pagar
  function enPrueba(c, terminada) {
    if (!si(c.confirmado) || /^(Pagado|Activa|Pausada|Eliminada)/.test(estado(c))) return false;
    const f = fecha(c.fin_prueba) || (fecha(c.fecha) && new Date(fecha(c.fecha).getTime() + 14 * 864e5));
    return (!!f && f.setHours(23, 59, 59, 999) < Date.now()) === terminada;
  }
  const FILTROS = {
    "": ["Todas las cuentas", () => true],
    confirmar: ["Correo sin confirmar", c => !si(c.confirmado) && !/^Eliminada/.test(estado(c))],
    prueba: ["En prueba", c => enPrueba(c, false)],
    terminada: ["Prueba terminada", c => enPrueba(c, true)],
    pagadas: ["Pagadas o activas", c => /^(Pagado|Activa)/.test(estado(c))],
    bajas: ["Pausadas o eliminadas", c => /^(Pausada|Eliminada)/.test(estado(c))]
  };
  Object.keys(FILTROS).forEach(k => { const o = el("option", "", FILTROS[k][0]); o.value = k; $("filtro").append(o); });

  function cifras() {
    const hoy = new Date(), mes = {};
    datos.pagos.forEach(p => {
      const d = fecha(p.fecha);
      if (d && d.getMonth() === hoy.getMonth() && d.getFullYear() === hoy.getFullYear()) { const m = txt(p.moneda) || "CLP"; mes[m] = (mes[m] || 0) + (Number(p.monto) || 0); }
    });
    const cobrado = Object.keys(mes).map(m => monto(mes[m], m)).join(" + ") || "$0";
    $("cifras").replaceChildren(...[
      ["Cuentas", datos.cuentas.length],
      ["Nuevas en 7 días", datos.cuentas.filter(c => fecha(c.fecha) && hoy - fecha(c.fecha) < 7 * 864e5).length],
      ["Sin confirmar correo", datos.cuentas.filter(FILTROS.confirmar[1]).length],
      ["Descargas de la app", descargas == null ? "—" : descargas.toLocaleString("es-CL")],
      ["Pagos de este mes", cobrado]
    ].map(([t, v]) => { const d = el("div"); d.append(el("span", "", t), el("b", "", v)); return d; }));
  }
  function detalle(pares) {
    const dl = el("dl");
    pares.forEach(([t, v]) => { if (txt(v)) dl.append(el("dt", "", t), el("dd", "", txt(v))); });
    return dl;
  }
  function fila(titulo, sub, der, est, clase, caja) {
    const d = el("details", "fila"), s = el("summary");
    s.append(el("b", "", titulo), el("small", "der", der), el("small", "", sub));
    if (est) s.append(el("span", "estado " + clase, est));
    d.append(s, caja);
    return d;
  }
  function boton(texto, href) { const a = el("a", "boton", texto); a.href = href; a.rel = "noopener noreferrer"; if (/^https/.test(href)) a.target = "_blank"; return a; }
  function filaCuenta(c) {
    const caja = el("div", "detalle"), nombre = txt(c.nombre), empresa = txt(c.empresa), correo = txt(c.correo);
    caja.append(detalle([["Correo", correo], ["Teléfono", c.telefono], ["Plan", [txt(c.plan), txt(c.ciclo)].filter(Boolean).join(" · ")],
      ["Correo confirmado", si(c.confirmado) ? "Sí" : "No"], ["Medio de pago", si(c.pago_registrado) ? "Registrado" : "No registrado"],
      ["Fin de la prueba", dia(c.fin_prueba)], ["Cargo", c.cargo], ["RUT", c.rut], ["Rubro", c.rubro], ["Personas", c.tamano],
      ["Lugar", [txt(c.ciudad), txt(c.pais)].filter(Boolean).join(", ")], ["Para qué la usa", c.uso], ["Cómo llegó", c.origen],
      ["Último ingreso", dia(c.ultimo_ingreso)], ["Número de cuenta", c.id]]));
    const acc = el("div", "contactar"), tel = txt(c.telefono).replace(/[^\d+]/g, "");
    let wa = tel.replace(/\D/g, "").replace(/^00/, "");
    if (wa.length === 9 && wa[0] === "9") wa = "56" + wa;                 // celular chileno escrito sin el código del país
    const hola = "Hola " + nombre.split(" ")[0] + ", te escribimos de DataCleanboard. Vimos que creaste tu cuenta para " + empresa + ". ¿Pudiste instalarlo?";
    if (wa.length >= 10) acc.append(boton("WhatsApp", "https://wa.me/" + wa + "?text=" + encodeURIComponent(hola)));
    if (tel.length >= 8) acc.append(boton("Llamar", "tel:" + tel));
    if (/^[^\s@?&]+@[^\s@?&]+$/.test(correo)) acc.append(boton("Correo", "mailto:" + correo + "?subject=" + encodeURIComponent("Tu cuenta de DataCleanboard") + "&body=" + encodeURIComponent(hola)));
    if (acc.childElementCount) caja.append(acc);
    const e = estado(c), clase = /^(Pagado|Activa)$/.test(e) ? "ok" : /sin confirmar|Sin medio|falta/.test(e) ? "ojo" : "";
    return fila(empresa || nombre || txt(c.id) || "Sin nombre", nombre, dia(c.fecha), e, clase, caja);
  }
  function filaPago(p) {
    const caja = el("div", "detalle"), m = txt(p.moneda) || "CLP";
    caja.append(detalle([["Fecha", dia(p.fecha)], ["Comprobante", p.comprobante], ["Correo", p.correo], ["Plan", p.plan], ["Medio", p.medio], ["Origen", p.origen],
      ["Neto", p.neto === "" || p.neto == null ? "" : monto(p.neto, m)], ["IVA", p.iva === "" || p.iva == null ? "" : monto(p.iva, m)],
      ["Detalle", p.detalle], ["Enviado a", p.enviado_a], ["N° de operación", p.id_pago]]));
    return fila(txt(p.empresa) || txt(p.correo) || "Sin nombre", dia(p.fecha), monto(p.monto, m), "", "", caja);
  }
  function lista() {
    if (!datos) return;
    const q = llano($("buscar").value.trim()), cuentas = vista === "cuentas";
    const todas = cuentas ? datos.cuentas.filter(FILTROS[$("filtro").value][1]) : datos.pagos;
    const ver = todas.filter(f => !q || llano(["empresa", "nombre", "correo", "telefono", "comprobante", "id"].map(k => txt(f[k])).join(" ")).includes(q));
    const hay = (cuentas ? datos.cuentas : datos.pagos).length;
    $("lista").replaceChildren(...(ver.length ? ver.map(cuentas ? filaCuenta : filaPago)
      : [el("p", "vacio", hay ? "Nada coincide con tu búsqueda." : cuentas ? "Todavía nadie ha creado una cuenta." : "Todavía no hay pagos con comprobante.")]));
  }
  function dibujar() {
    cifras(); lista();
    $("pie").textContent = "Leído de tu planilla a las " + new Date().toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit", hour12: false }) +
      ". Aquí solo se mira: los clientes y pagos que anotas a mano, los precios y la página web se siguen manejando en el Panel de tu computador.";
  }
  document.querySelectorAll("[data-vista]").forEach(b => b.addEventListener("click", () => {
    vista = b.dataset.vista;
    document.querySelectorAll("[data-vista]").forEach(x => x.setAttribute("aria-pressed", x === b));
    $("filtro").hidden = vista !== "cuentas";
    lista();
  }));
  $("buscar").addEventListener("input", lista);
  $("filtro").addEventListener("change", lista);
})();
