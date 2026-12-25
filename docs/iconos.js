// Íconos de la página web: un solo juego de líneas (Lucide, licencia ISC, https://lucide.dev/license) en vez de emojis,
// que se ven distintos en cada equipo. Los textos y los datos que se editan en el panel pueden seguir usando emojis:
// aquí se cambian por su ícono al mostrarlos. Un emoji que no está en la lista se muestra tal cual.
(function () {
  "use strict";
  var TRAZOS = {
"bajar": "<path d='M12 15V3' /><path d='M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4' /><path d='m7 10 5 5 5-5' />",
"play": "<path d='M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z' />",
"candado": "<rect width='18' height='11' x='3' y='11' rx='2' ry='2' /><path d='M7 11V7a5 5 0 0 1 10 0v4' />",
"registro": "<path d='M15 12h-5' /><path d='M15 8h-5' /><path d='M19 17V5a2 2 0 0 0-2-2H4' /><path d='M8 21h12a2 2 0 0 0 2-2v-1a1 1 0 0 0-1-1H11a1 1 0 0 0-1 1v1a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v2a1 1 0 0 0 1 1h3' />",
"telefono": "<rect x='6' y='2' width='12' height='20' rx='2' ry='2' /><path d='M12 18h.01' />",
"correo": "<path d='m22 7-8.991 5.727a2 2 0 0 1-2.009 0L2 7' /><rect x='2' y='4' width='20' height='16' rx='2' />",
"pausa": "<rect x='14' y='3' width='5' height='18' rx='1' /><rect x='5' y='3' width='5' height='18' rx='1' />",
"borrar": "<path d='M10 11v6' /><path d='M14 11v6' /><path d='M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6' /><path d='M3 6h18' /><path d='M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2' />",
"menu": "<path d='M4 5h16' /><path d='M4 12h16' /><path d='M4 19h16' />",
"sol": "<circle cx='12' cy='12' r='4' /><path d='M12 2v2' /><path d='M12 20v2' /><path d='m4.93 4.93 1.41 1.41' /><path d='m17.66 17.66 1.41 1.41' /><path d='M2 12h2' /><path d='M20 12h2' /><path d='m6.34 17.66-1.41 1.41' /><path d='m19.07 4.93-1.41 1.41' />",
"luna": "<path d='M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401' />",
"limpiar": "<path d='m16 22-1-4' /><path d='M19 14a1 1 0 0 0 1-1v-1a2 2 0 0 0-2-2h-3a1 1 0 0 1-1-1V4a2 2 0 0 0-4 0v5a1 1 0 0 1-1 1H6a2 2 0 0 0-2 2v1a1 1 0 0 0 1 1' /><path d='M19 14H5l-1.973 6.767A1 1 0 0 0 4 22h16a1 1 0 0 0 .973-1.233z' /><path d='m8 22 1-4' />",
"grafico": "<path d='M3 3v16a2 2 0 0 0 2 2h16' /><path d='M18 17V9' /><path d='M13 17V5' /><path d='M8 17v-3' />",
"pregunta": "<path d='M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719' /><path d='M9 9.5a3 2.5 0 0 1 6 0c0 2-2 2-3 3.5' /><path d='M12 17h.01' />",
"pronostico": "<path d='M16 7h6v6' /><path d='m22 7-8.5 8.5-5-5L2 17' />",
"informe": "<path d='M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z' /><path d='M14 2v5a1 1 0 0 0 1 1h5' /><path d='M10 9H8' /><path d='M16 13H8' /><path d='M16 17H8' />",
"base": "<ellipse cx='12' cy='5' rx='9' ry='3' /><path d='M3 5v14a9 3 0 0 0 18 0V5' /><path d='M3 12a9 3 0 0 0 18 0' />",
"pedido": "<rect width='8' height='4' x='8' y='2' rx='1' ry='1' /><path d='M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2' /><path d='M12 11h4' /><path d='M12 16h4' /><path d='M8 11h.01' /><path d='M8 16h.01' />",
"cargar": "<path d='M14 2v5a1 1 0 0 0 1 1h5' /><path d='M4 11V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.706.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-1' /><path d='M4 15h8' /><path d='m9 18 3-3-3-3' />",
"ajustar": "<path d='M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.106-3.105c.32-.322.863-.22.983.218a6 6 0 0 1-8.259 7.057l-7.91 7.91a1 1 0 0 1-2.999-3l7.91-7.91a6 6 0 0 1 7.057-8.259c.438.12.54.662.219.984z' />",
"alerta": "<path d='M10.268 21a2 2 0 0 0 3.464 0' /><path d='M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326' />",
"buscar": "<path d='m21 21-4.34-4.34' /><circle cx='11' cy='11' r='8' />",
"idea": "<path d='M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5' /><path d='M9 18h6' /><path d='M10 22h4' />",
"acuerdo": "<path d='m11 17 2 2a1 1 0 1 0 3-3' /><path d='m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4' /><path d='m21 3 1 11h-2' /><path d='M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3' /><path d='M3 4h8' />",
"volver": "<path d='M9 14 4 9l5-5' /><path d='M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5 5.5 5.5 0 0 1-5.5 5.5H11' />",
"ok": "<circle cx='12' cy='12' r='10' /><path d='m16 9-5.5 5.5L8 12' />",
"mundo": "<circle cx='12' cy='12' r='10' /><path d='M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20' /><path d='M2 12h20' />",
"equipo": "<path d='M18 5a2 2 0 0 1 2 2v8.526a2 2 0 0 0 .212.897l1.068 2.127a1 1 0 0 1-.9 1.45H3.62a1 1 0 0 1-.9-1.45l1.068-2.127A2 2 0 0 0 4 15.526V7a2 2 0 0 1 2-2z' /><path d='M20.054 15.987H3.946' />",
"cohete": "<path d='M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5' /><path d='M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09' /><path d='M9 12a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.4 22.4 0 0 1-4 2z' /><path d='M9 12H4s.55-3.03 2-4c1.62-1.08 5 .05 5 .05' />",
"curso": "<path d='M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z' /><path d='M22 10v6' /><path d='M6 12.5V16a6 3 0 0 0 12 0v-3.5' />",
"brujula": "<circle cx='12' cy='12' r='10' /><path d='m16.24 7.76-1.804 5.411a2 2 0 0 1-1.265 1.265L7.76 16.24l1.804-5.411a2 2 0 0 1 1.265-1.265z' />",
"marca": "<path d='M12 22a1 1 0 0 1 0-20 10 9 0 0 1 10 9 5 5 0 0 1-5 5h-2.25a1.75 1.75 0 0 0-1.4 2.8l.3.4a1.75 1.75 0 0 1-1.4 2.8z' /><circle cx='13.5' cy='6.5' r='.5' fill='currentColor' /><circle cx='17.5' cy='10.5' r='.5' fill='currentColor' /><circle cx='6.5' cy='12.5' r='.5' fill='currentColor' /><circle cx='8.5' cy='7.5' r='.5' fill='currentColor' />",
"ayuda": "<circle cx='12' cy='12' r='10' /><path d='m4.93 4.93 4.24 4.24' /><path d='m14.83 9.17 4.24-4.24' /><path d='m14.83 14.83 4.24 4.24' /><path d='m9.17 14.83-4.24 4.24' /><circle cx='12' cy='12' r='4' />",
"tarjeta": "<rect width='20' height='14' x='2' y='5' rx='2' /><line x1='2' x2='22' y1='10' y2='10' /><path d='M6 14h2' />",
"bandera": "<path d='M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528' />",
"ley": "<path d='M12 3v18' /><path d='m19 8 3 8a5 5 0 0 1-6 0zV7' /><path d='M3 7h1a17 17 0 0 0 8-2 17 17 0 0 0 8 2h1' /><path d='m5 8 3 8a5 5 0 0 1-6 0zV7' /><path d='M7 21h10' />",
"piezas": "<path d='M15.39 4.39a1 1 0 0 0 1.68-.474 2.5 2.5 0 1 1 3.014 3.015 1 1 0 0 0-.474 1.68l1.683 1.682a2.414 2.414 0 0 1 0 3.414L19.61 15.39a1 1 0 0 1-1.68-.474 2.5 2.5 0 1 0-3.014 3.015 1 1 0 0 1 .474 1.68l-1.683 1.682a2.414 2.414 0 0 1-3.414 0L8.61 19.61a1 1 0 0 0-1.68.474 2.5 2.5 0 1 1-3.014-3.015 1 1 0 0 0 .474-1.68l-1.683-1.682a2.414 2.414 0 0 1 0-3.414L4.39 8.61a1 1 0 0 1 1.68.474 2.5 2.5 0 1 0 3.014-3.015 1 1 0 0 1-.474-1.68l1.683-1.682a2.414 2.414 0 0 1 3.414 0z' />",
"repetir": "<path d='m2 9 3-3 3 3' /><path d='M13 18H7a2 2 0 0 1-2-2V6' /><path d='m22 15-3 3-3-3' /><path d='M11 6h6a2 2 0 0 1 2 2v10' />",
"meta": "<circle cx='12' cy='12' r='10' /><circle cx='12' cy='12' r='6' /><circle cx='12' cy='12' r='2' />",
"ia": "<path d='M12 8V4H8' /><rect width='16' height='12' x='4' y='8' rx='2' /><path d='M2 14h2' /><path d='M20 14h2' /><path d='M15 13v2' /><path d='M9 13v2' />",
"noticia": "<path d='M15 18h-5' /><path d='M18 14h-8' /><path d='M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-4 0v-9a2 2 0 0 1 2-2h2' /><rect width='8' height='4' x='10' y='6' rx='1' />",
"libro": "<path d='M12 5v16' /><path d='M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z' />",
"tienda": "<path d='M15 21v-5a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v5' /><path d='M17.774 10.31a1.12 1.12 0 0 0-1.549 0 2.5 2.5 0 0 1-3.451 0 1.12 1.12 0 0 0-1.548 0 2.5 2.5 0 0 1-3.452 0 1.12 1.12 0 0 0-1.549 0 2.5 2.5 0 0 1-3.77-3.248l2.889-4.184A2 2 0 0 1 7 2h10a2 2 0 0 1 1.653.873l2.895 4.192a2.5 2.5 0 0 1-3.774 3.244' /><path d='M4 10.95V19a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8.05' />",
"der": "<path d='M5 12h14' /><path d='m12 5 7 7-7 7' />",
"izq": "<path d='m12 19-7-7 7-7' /><path d='M19 12H5' />",
"carpeta": "<path d='m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2' />",
"brillo": "<path d='M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z' /><path d='M20 2v4' /><path d='M22 4h-4' /><circle cx='4' cy='20' r='2' />"
};
  var EMOJI = {"⬇": "bajar", "▶": "play", "🔒": "candado", "🧾": "registro", "📲": "bajar", "📱": "telefono", "📩": "correo", "⏸": "pausa", "🗑": "borrar", "☰": "menu", "☀": "sol", "🌙": "luna", "🧹": "limpiar", "📊": "grafico", "💬": "pregunta", "🔮": "pronostico", "📈": "pronostico", "📄": "informe", "🗄": "base", "📝": "pedido", "📥": "cargar", "🔧": "ajustar", "🔔": "alerta", "🔍": "buscar", "💡": "idea", "🤝": "acuerdo", "↩": "volver", "✅": "ok", "🌎": "mundo", "💻": "equipo", "🚀": "cohete", "🎓": "curso", "🧭": "brujula", "🎨": "marca", "🛟": "ayuda", "💳": "tarjeta", "🇨🇱": "bandera", "⚖": "ley", "🧩": "piezas", "🔁": "repetir", "🎯": "meta", "🤖": "ia", "📰": "noticia", "📘": "libro", "🏪": "tienda", "←": "izq", "→": "der", "📂": "carpeta", "✨": "brillo", "🍎": "telefono", "👋": "acuerdo"};
  var INICIO = new RegExp("^\\s*(" + Object.keys(EMOJI).join("|") + ")\\uFE0F?\\s*"), FINAL = /\s*→\s*$/;
  // Dónde se cambian: botones, títulos y etiquetas. El texto de los artículos queda como lo escribió su autor.
  var DONDE = ".btn, .boton-tema, .menu-boton, .ico, .ok, .tapa, .leer, .migas a, [data-t]";

  function svg(nombre) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true"); s.setAttribute("class", "icono");
    s.innerHTML = TRAZOS[nombre];
    return s;
  }
  function cambiar(e) {
    if (e.children.length || e.closest(".texto")) return;
    var txt = e.textContent, a = INICIO.exec(txt), z = !a && FINAL.test(txt) && /\S/.test(txt.replace(FINAL, ""));
    if (a) e.replaceChildren(svg(EMOJI[a[1]]), document.createTextNode(txt.slice(a[0].length)));
    else if (z) e.replaceChildren(document.createTextNode(txt.replace(FINAL, "")), svg("der"));
    else return;
    e.classList.add("con-icono");
  }
  function revisar(n) {
    if (n.nodeType !== 1) return;
    if (n.matches(DONDE)) cambiar(n);
    n.querySelectorAll(DONDE).forEach(cambiar);
  }
  document.addEventListener("DOMContentLoaded", function () {
    revisar(document.body);
    new MutationObserver(function (ms) { ms.forEach(function (m) { revisar(m.target); }); })
      .observe(document.body, { childList: true, subtree: true });
  });
})();
