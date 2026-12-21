// Cuenta obligatoria antes de descargar o probar DataLab.
// Quien pulsa «Pruébalo gratis», «Contratar …» o «Descargar» primero crea su cuenta en registro.html con los datos de su
// empresa o negocio. Recién después ve los enlaces de descarga. Así DataLab tiene el contacto de cada persona para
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
  function registrado() { return !!(memoria || leer()); }

  window.DLCuenta = { leer: function () { return memoria || leer(); }, guardar: guardar, salir: salir,
                      registrado: registrado, enlace: enlace, proteger: proteger };
})();
