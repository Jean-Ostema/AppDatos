// Idioma de la página web (español, inglés y portugués). Cada página traduce sus textos con su propia tabla «T»; este
// archivo traduce lo demás: lo que se escribe en producto.json (planes, pasos, preguntas frecuentes, contacto), los
// títulos y etiquetas para lectores de pantalla y las imágenes que tienen versión por idioma. Los textos están en
// traducciones.json, por su texto en español; si uno falta, se muestra en español. Ese archivo se actualiza solo cuando el
// Panel publica (.github/workflows/traducir_web.yml).
// Un enlace con ?lang=en (o es, pt) abre la página en ese idioma: sirve para compartirla con personas de otro país.
(function () {
  "use strict";
  var raiz = document.documentElement, LLAVE = "datalab_idioma", TX = {}, VALIDOS = ["es", "en", "pt"];
  // Imágenes con texto de la aplicación: en español van sin sufijo; en los otros idiomas, con _en o _pt
  var IMAGENES = { "img/dashboard_por_pais.jpg": "img/dashboard_por_pais", "img/preguntale_a_tus_datos.jpg": "img/preguntale_a_tus_datos",
                   "img/preguntas_clave.jpg": "img/preguntas_clave", "img/modo_noche_dashboard.jpg": "img/modo_noche_dashboard",
                   "img/requerimiento.jpg": "img/informe",
                   "img/portada_dashboard.jpg": "img/portada_dashboard", "img/portada_dashboard_noche.jpg": "img/portada_dashboard_noche" };
  try {
    var pedido = new URLSearchParams(location.search).get("lang");
    if (VALIDOS.indexOf(pedido) >= 0) localStorage.setItem(LLAVE, pedido);
  } catch (e) { /* modo privado: se usa el idioma del navegador */ }

  function actual() { var l = (raiz.lang || "es").slice(0, 2); return VALIDOS.indexOf(l) >= 0 ? l : "es"; }
  function tr(txt) { var d = TX[actual()] || {}; return Object.prototype.hasOwnProperty.call(d, txt) ? d[txt] : txt; }
  function imagen(src) { var l = actual(); return l !== "es" && IMAGENES[src] ? IMAGENES[src] + "_" + l + ".jpg" : src; }

  // Portada, «Quiénes somos» y artículos traen sus textos por idioma. Donde falta el inglés o el portugués, o quedó viejo
  // porque cambió el español, traducciones.json trae el texto y aquí se pone en su lugar.
  function unir(es, x, d, enLista) {
    if (typeof es === "string") return Object.prototype.hasOwnProperty.call(d, es) ? d[es] : x || (enLista ? es : x);
    if (Array.isArray(es)) return es.map(function (e, i) { return unir(e, Array.isArray(x) ? x[i] : undefined, d, true); });
    if (es && typeof es === "object") {
      var r = Object.assign({}, x);
      Object.keys(es).forEach(function (k) { var v = k === "icono" ? es[k] : unir(es[k], (x || {})[k], d, enLista); if (v !== undefined) r[k] = v; });
      return r;
    }
    return x === undefined ? es : x;
  }
  function completar(o) {
    if (Array.isArray(o)) o.forEach(completar);
    else if (o && typeof o === "object") {
      if (o.es) ["en", "pt"].forEach(function (l) { o[l] = unir(o.es, o[l], TX[l] || {}, false); });
      else Object.keys(o).forEach(function (k) { completar(o[k]); });
    }
    return o;
  }
  function leer(archivo) {                           // archivo .json con textos por idioma, ya completado
    return fetch(archivo, { cache: "no-store" }).then(function (r) { return r.json(); })
      .then(function (j) { return listo.then(function () { return completar(j); }); });
  }

  var titulo = null, puesto = null;
  function aplicar() {
    if (titulo === null) titulo = puesto = document.title;
    if (document.title === puesto) document.title = puesto = tr(titulo);   // un artículo del blog pone su propio título
    ["aria-label", "placeholder", "content"].forEach(function (at) {
      document.querySelectorAll(at === "content" ? 'meta[name="description"]' : "[" + at + "]").forEach(function (e) {
        if (e.classList.contains("boton-tema") || e.dataset.ta || e.dataset.tp || (e.id === "buscar" && at === "placeholder")) return;   // ya los traduce su página
        var k = "es" + at.replace(/\W/g, "");
        if (!e.dataset[k]) e.dataset[k] = e.getAttribute(at);
        e.setAttribute(at, tr(e.dataset[k]));
      });
    });
    document.querySelectorAll("img[data-idioma-img]").forEach(function (e) {
      var s = imagen(e.dataset.idiomaImg); if (e.getAttribute("src") !== s) e.setAttribute("src", s);
    });
  }
  new MutationObserver(aplicar).observe(raiz, { attributes: true, attributeFilter: ["lang"] });
  document.addEventListener("DOMContentLoaded", aplicar);

  var yo = document.currentScript;
  var listo = fetch(yo.src.replace(/idiomas\.js(\?.*)?$/, "traducciones.json"), { cache: "no-store" })
    .then(function (r) { return r.json(); }).then(function (j) { TX = j; aplicar(); }).catch(function () { /* queda en español */ });
  window.DLIdioma = { tr: tr, imagen: imagen, leer: leer, listo: listo };
})();
