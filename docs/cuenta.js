// Cuenta obligatoria antes de descargar o probar DataCleanboard.
// Quien pulsa «Pruébalo gratis», «Contratar …» o «Descargar» primero crea su cuenta en registro.html con los datos de su
// empresa o negocio, confirma su correo con el código que le llega y registra su medio de pago (14 días gratis, luego cobro automático). Recién después ve las descargas. Así DataCleanboard tiene el contacto de cada persona para
// hacer seguimiento (los registros llegan a la planilla de Google conectada en el Panel → «Datos, precios y contacto»).
// En este navegador queda guardado que la persona ya tiene cuenta, para no pedirle los datos otra vez.
(function () {
  "use strict";
  var LLAVE = "datalab_cuenta";

  function leer() {
    try { var c = JSON.parse(localStorage.getItem(LLAVE) || "null"); return c && c.correo ? c : null; } catch (e) { return null; }
  }
  function guardar(c) {
    try { localStorage.setItem(LLAVE, JSON.stringify(c)); } catch (e) { /* modo privado: solo vale en esta visita */ }
    memoria = c;
  }
  function salir() {
    try { localStorage.removeItem(LLAVE); } catch (e) { /* nada que borrar */ }
    memoria = null;
  }
  var memoria = null;

  // Dónde está registro.html, también desde páginas en subcarpetas (docs/a/…, docs/app/…)
  function base() {
    var yo = document.querySelector('script[src$="cuenta.js"]');
    return yo ? yo.src.replace(/cuenta\.js(\?.*)?$/, "") : "./";
  }
  // Enlace a la página de registro. plan: "prueba", "pyme", "empresa"…; ciclo: "mes" o "anio"; ir: adónde volver.
  function enlace(plan, ciclo, ir) {
    var q = new URLSearchParams();
    q.set("plan", plan || "prueba");
    if (ciclo) q.set("ciclo", ciclo);
    if (ir) q.set("ir", ir);
    return base() + "registro.html?" + q.toString();
  }
  // El enlace real si la persona ya tiene cuenta; si no, la página de registro.
  function proteger(a, real, plan, ciclo) {
    if (!a) return;
    if (registrado()) { a.href = real; a.removeAttribute("data-registro"); }
    else { a.href = enlace(plan, ciclo); a.setAttribute("data-registro", plan || "prueba"); a.removeAttribute("target"); }
  }
  // Con cuenta, con su correo confirmado y, si el plan lo exige, con su medio de pago registrado (si no, la descarga sigue en registro.html)
  function registrado() {
    var c = memoria || leer();
    return !!c && c.estado !== "Eliminada" && !(c.requiere_confirmar && !c.confirmado) &&
           !(c.requiere_pago && !c.pago_registrado);
  }

  window.DLCuenta = { leer: function () { return memoria || leer(); }, guardar: guardar, salir: salir,
                      registrado: registrado, enlace: enlace, proteger: proteger };
})();

// Moneda de los precios. En el país de DataCleanboard (Chile) se cobra en pesos (CLP); en cualquier otro país, en dólares (USD).
// El precio en dólares sale del plan («precio_mes_usd» / «precio_anio_usd») o, si está vacío, del precio en pesos
// dividido por el tipo de cambio de producto.json. Cada moneda tiene su propio enlace de pago (Mercado Pago en pesos;
// PayPal, Lemon Squeezy, Paddle o Stripe en dólares). Si falta el enlace en dólares se usa el de pesos: el banco de la
// persona convierte el cobro a su moneda.
(function () {
  "use strict";
  var LLAVE = "datalab_moneda";
  function regionNavegador() {
    var ls = [navigator.language || ""].concat(navigator.languages || []);
    for (var i = 0; i < ls.length; i++) { var r = (ls[i].split("-")[1] || "").toUpperCase(); if (/^[A-Z]{2}$/.test(r)) return r; }
    return "";
  }
  function local(P) { return (P && P.moneda) || "CLP"; }
  function paisLocal(P) { return String((P && P.pais_codigo) || "CL").toUpperCase(); }
  // Moneda para un país (código ISO). Sin país: la elegida antes en este navegador o la del idioma del navegador.
  function elegir(P, pais) {
    if (pais) return String(pais).toUpperCase() === paisLocal(P) ? local(P) : "USD";
    try { var g = localStorage.getItem(LLAVE); if (g === "USD" || g === local(P)) return g; } catch (e) { /* sin almacenamiento */ }
    var r = regionNavegador();
    return !r || r === paisLocal(P) ? local(P) : "USD";
  }
  function recordar(m) { try { localStorage.setItem(LLAVE, m); } catch (e) { /* sin almacenamiento */ } }
  // IVA (solo clientes del país local, en su moneda). P.iva = { tasa: 19, modo: "incluido" | "suma" }
  //  · incluido: el precio guardado ya trae el IVA (lo que exige mostrar la ley chilena al consumidor)
  //  · suma: el precio guardado es neto y a la persona se le cobra precio + IVA
  function iva(P, mon) {
    var c = (P && P.iva) || {}, tasa = Number(c.tasa) || 0;
    if (!tasa || (mon && mon !== local(P))) return null;
    return { tasa: tasa, modo: c.modo === "suma" ? "suma" : "incluido" };
  }
  function conIva(P, v, mon) {
    var i = iva(P, mon);
    return v && i && i.modo === "suma" ? Math.round(v * (1 + i.tasa / 100)) : v;
  }
  // Neto e IVA de un total que ya incluye el impuesto
  function desglose(P, total, mon) {
    var i = iva(P, mon); if (!i || !total) return null;
    var neto = Math.round(total / (1 + i.tasa / 100));
    return { neto: neto, iva: total - neto, total: total, tasa: i.tasa };
  }
  function precio(P, pl, ciclo, mon) {
    var anio = ciclo === "anio", base = anio ? pl.precio_anio : pl.precio_mes;
    if (mon !== "USD" || mon === local(P)) return conIva(P, base || 0, mon || local(P));
    var usd = anio ? pl.precio_anio_usd : pl.precio_mes_usd;
    if (usd) return usd;
    var tc = Number(P && P.tipo_cambio_usd) || 0, loc = iva(P, local(P));
    // fuera del país no se cobra el IVA local: si el precio lo traía incluido, se convierte el neto
    if (base && loc && loc.modo === "incluido") base = base / (1 + loc.tasa / 100);
    return base && tc ? Math.round(base / tc) : 0;
  }
  function pago(P, pl, ciclo, mon) {
    var anio = ciclo === "anio", f = function (a, b) { return String(pl[a] || pl[b] || "").trim(); };
    var usd = mon === "USD" && mon !== local(P) ? (anio ? f("pago_anio_usd", "pago_mes_usd") : f("pago_mes_usd", "pago_anio_usd")) : "";
    return usd || (anio ? f("pago_anio", "pago_mes") : f("pago_mes", "pago_anio"));
  }
  function formato(v, mon) {
    if (!v) return "";
    if (mon === "CLP") return "$" + Math.round(v).toLocaleString("es-CL") + " CLP";
    if (mon === "USD") return "US$" + (Math.round(v * 100) / 100).toLocaleString("en-US") ;
    return mon + " " + Number(v).toLocaleString();
  }
  window.DLMoneda = { elegir: elegir, recordar: recordar, precio: precio, pago: pago, formato: formato, local: local,
                     iva: iva, desglose: desglose };
})();
