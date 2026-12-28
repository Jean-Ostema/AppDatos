// DataCleanboard como app del teléfono: guarda la "cáscara" (pantalla de inicio, íconos y estilos) para que el ícono abra
// rápido y muestre un aviso claro si no hay internet. Primero intenta la red, así cada cambio de la web se ve al tiro.
const CACHE = "datalab-movil-v3";
const BASE = ["./", "./index.html", "./app/", "./app/index.html", "./manifest.webmanifest", "./tema.css", "./tema.js", "./iconos.js", "./idiomas.js", "./traducciones.json", "./fuentes/archivo.woff2",
  "./producto.json", "./favicon.ico", "./img/logo.png", "./img/icono-192.png", "./img/icono-512.png", "./img/apple-touch-icon.png"];

self.addEventListener("install", ev => {
  ev.waitUntil(caches.open(CACHE).then(c => Promise.all(BASE.map(u => c.add(u).catch(() => null)))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", ev => {
  ev.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("datalab-movil-") && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", ev => {
  const req = ev.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;   // la app en línea no pasa por aquí
  ev.respondWith(fetch(req).then(r => {
    if (r && r.status === 200 && r.type === "basic" && req.destination !== "video") { const copia = r.clone(); caches.open(CACHE).then(c => c.put(req, copia)); }
    return r;
  }).catch(() => caches.match(req, { ignoreSearch: true }).then(r => r || (req.mode === "navigate" ? caches.match("./app/index.html") : undefined))
    .then(r => r || new Response("", { status: 504 }))));
});
