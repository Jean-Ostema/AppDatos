// Estadísticas de la página web de DataCleanboard (se ven en el Panel → «Analítica de la web»).
// Usa GoatCounter: sin cookies, sin guardar la dirección IP ni datos personales. Solo se activa si en producto.json
// está «analitica.goatcounter» (el código del contador, se configura desde el panel).
// Cuenta: cada página vista, cada clic importante (descargar, contratar, WhatsApp, correo, redes sociales, app en
// línea, formulario de contacto), quién quiere probar y crea su cuenta, y si la persona llegó a ver los planes, la descarga o el contacto.
(function () {
  "use strict";
  // El dueño de la página puede dejar de contarse en su navegador (Panel → Dashboard de la web → Configurar):
  // ?contar=no lo apaga y ?contar=si lo vuelve a prender. «skipgc» es la marca que también respeta GoatCounter.
  var pide = new URLSearchParams(location.search).get("contar"), fuera = false;
  try {
    if (pide === "no") localStorage.setItem("skipgc", "t");
    if (pide === "si") localStorage.removeItem("skipgc");
    fuera = localStorage.getItem("skipgc") === "t";
  } catch (e) { /* modo privado */ }
  if (pide === "no" || pide === "si") {
    var nota = document.createElement("div");
    nota.setAttribute("role", "status");
    nota.style.cssText = "position:fixed;left:16px;right:16px;bottom:16px;z-index:9999;max-width:520px;margin:auto;padding:14px 18px;border-radius:12px;background:#0f172a;color:#fff;font:15px/1.45 system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.35)";
    nota.textContent = fuera ? "Listo: tus visitas desde este navegador ya no se cuentan en el Dashboard."
                             : "Tus visitas desde este navegador se cuentan en el Dashboard.";
    document.body.appendChild(nota);
  }
  if (fuera || navigator.webdriver) return;                  // ni el dueño ni las pruebas automáticas son clientes
  if (navigator.doNotTrack === "1" || window.doNotTrack === "1") return;          // respeta «No rastrear»
  if (/^(localhost|127\.|0\.0\.0\.0|\[::1\])/.test(location.hostname) || location.protocol === "file:") return;
  var yo = document.currentScript, base = yo ? yo.src : location.href, pendientes = [], vistos = {};

  function contar(datos) {
    if (window.goatcounter && window.goatcounter.count) window.goatcounter.count(datos);
    else pendientes.push(datos);
  }
  function evento(nombre, titulo) {
    if (!nombre) return;
    contar({ path: nombre, title: titulo || nombre, event: true });
  }
  window.datalabEvento = evento;                     // para usarlo desde otras páginas si hace falta

  // Ruta de la página: sin parámetros, salvo el artículo del blog (?a=...)
  function ruta() {
    var a = new URLSearchParams(location.search).get("a");
    return location.pathname + (a ? "?a=" + encodeURIComponent(a) : "");
  }
  function slug(t) {
    return String(t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40);
  }

  // Qué fue el clic, según adónde lleva el enlace
  function clasificar(a) {
    var h = String(a.getAttribute("href") || ""), abs = a.href || "", l = abs.toLowerCase();
    if (/releases\/(latest\/)?download\/|\.exe($|\?)|\.dmg($|\?)/.test(l)) {
      if (/applesilicon/.test(l)) return "descarga-mac-apple";
      if (/intel/.test(l)) return "descarga-mac-intel";
      if (/\.exe/.test(l)) return "descarga-windows";
      return "descarga-otro";
    }
    if (a.closest && a.closest("#planes") && !/^#/.test(h) && !a.classList.contains("borde")) {
      var tarjeta = a.parentElement, h3 = tarjeta && tarjeta.querySelector("h3");
      return "contratar" + (h3 ? "-" + (tarjeta.dataset.plan || slug(h3.textContent)) : "");
    }
    // «Pruébalo gratis» o «Descargar» de quien aún no tiene cuenta: lleva a registro.html
    if (/registro\.html\?(.*&)?plan=prueba(&|$)/.test(l)) return "quiere-probar";
    if (/wa\.me|whatsapp/.test(l)) return "contacto-whatsapp";
    if (/^mailto:/.test(l)) return "contacto-correo";
    if (/^tel:/.test(l)) return "contacto-telefono";
    var redes = { "facebook.": "facebook", "instagram.": "instagram", "youtube.": "youtube", "youtu.be": "youtube",
                  "tiktok.": "tiktok", "linkedin.": "linkedin", "twitter.": "x", "//x.com": "x" };
    for (var k in redes) if (l.indexOf(k) >= 0) return "red-" + redes[k];
    if (/\/app\/?($|\?|#)/.test(l) && location.pathname.indexOf("/app/") < 0) return "app-en-linea";
    return "";
  }
  document.addEventListener("click", function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest("a[href]") : null;
    if (a) evento(clasificar(a), (a.textContent || "").trim().slice(0, 80));
  }, true);
  document.addEventListener("submit", function (ev) {
    if (ev.target && ev.target.id === "form-contacto") evento("contacto-formulario", "Formulario de contacto");
  }, true);
  window.addEventListener("appinstalled", function () { evento("instalo-telefono", "Instaló DataCleanboard en el teléfono"); });

  // ¿Llegó a ver los planes, la descarga o el contacto? (una vez por visita a la página)
  function observar() {
    if (!("IntersectionObserver" in window)) return;
    var secciones = { planes: "vio-planes", descargar: "vio-descargar", mac: "vio-descargar", telefono: "vio-descargar", contacto: "vio-contacto" };
    var obs = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        var n = secciones[e.target.id];
        if (e.isIntersecting && n && !vistos[n]) { vistos[n] = 1; evento(n, n); obs.unobserve(e.target); }
      });
    }, { threshold: 0.35 });
    Object.keys(secciones).forEach(function (id) { var s = document.getElementById(id); if (s) obs.observe(s); });
  }

  function cargar(cod) {
    if (!/^[a-z0-9][a-z0-9-]{1,48}$/.test(cod)) return;
    window.goatcounter = { no_onload: true };
    var s = document.createElement("script");
    s.async = true;
    s.src = "https://gc.zgo.at/count.js";
    s.setAttribute("data-goatcounter", "https://" + cod + ".goatcounter.com/count");
    s.onload = function () {
      contar({ path: ruta(), title: document.title });
      var p = pendientes; pendientes = [];
      p.forEach(contar);
    };
    document.head.appendChild(s);
    observar();
  }

  fetch(new URL("producto.json", base).href, { cache: "no-store" })
    .then(function (r) { return r.json(); })
    .then(function (p) { var c = String(((p || {}).analitica || {}).goatcounter || "").trim().toLowerCase(); if (c) cargar(c); })
    .catch(function () {});
})();
