// Modo día / noche para toda la página web. Se recuerda en este navegador; la primera vez sigue la preferencia del sistema.
(function () {
  var raiz = document.documentElement, CLAVE = "datalab_tema";
  var ETQ = { es: ["Modo noche", "Modo día"], en: ["Dark mode", "Light mode"], pt: ["Modo noturno", "Modo claro"] };
  function inicial() {
    try { var g = localStorage.getItem(CLAVE); if (g === "noche" || g === "dia") return g; } catch (e) {}
    return window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "noche" : "dia";
  }
  function aplicar(t) {
    raiz.setAttribute("data-tema", t);
    var e = ETQ[(raiz.lang || "es").slice(0, 2)] || ETQ.es, txt = t === "noche" ? e[1] : e[0];
    document.querySelectorAll(".boton-tema").forEach(function (b) {
      b.textContent = t === "noche" ? "☀️" : "🌙"; b.title = txt; b.setAttribute("aria-label", txt);
      b.setAttribute("aria-pressed", t === "noche");
    });
  }
  aplicar(inicial());                                    // antes de pintar: sin parpadeo
  document.addEventListener("DOMContentLoaded", function () {
    aplicar(raiz.getAttribute("data-tema"));
    document.querySelectorAll(".boton-tema").forEach(function (b) {
      b.addEventListener("click", function () {
        var t = raiz.getAttribute("data-tema") === "noche" ? "dia" : "noche";
        try { localStorage.setItem(CLAVE, t); } catch (e) {}
        aplicar(t);
      });
    });
    // Al cambiar de idioma, la etiqueta del botón también cambia
    new MutationObserver(function () { aplicar(raiz.getAttribute("data-tema")); }).observe(raiz, { attributes: true, attributeFilter: ["lang"] });
  });
})();
