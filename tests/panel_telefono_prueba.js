// Abre docs/panel/ en un navegador con una planilla de mentira. Uso: node tests/panel_telefono_prueba.js [carpeta_capturas]
// Necesita Playwright instalado; el script de Google se ejecuta de verdad con tests/registro_google_prueba.js.
const fs = require("fs"), path = require("path"), http = require("http"), os = require("os"), assert = require("assert");
const { chromium, devices } = require("playwright");
const { crear } = require("./registro_google_prueba.js");
const RAIZ = path.join(__dirname, ".."), DOCS = path.join(RAIZ, "docs"), fotos = process.argv[2];
const CLAVE = "una frase larga & secreta 2026";
const TIPOS = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".png": "image/png", ".webmanifest": "application/manifest+json" };

(async () => {
  const gs = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "panel-")), "r.gs");
  fs.writeFileSync(gs, fs.readFileSync(path.join(RAIZ, "herramientas", "registro_google.gs"), "utf8").replace("CAMBIA-ESTA-FRASE-POR-UNA-LARGA-Y-SECRETA", CLAVE));
  const g = crear(gs), base = { accion: "crear", pais: "Chile", ciudad: "Talca", rubro: "Comercio", clave: "secreta123", acepta: true, cobro_automatico: true, idioma: "es" };
  g.reloj.ahora = Date.now();
  const alta = d => g.post({ ...base, ...d });
  alta({ empresa: "Ferretería Sur", nombre: "Ana Paz", telefono: "+56 9 1111 2222", correo: "ana@example.com", plan: "pyme", ciclo: "mes" });
  alta({ empresa: "<img src=x onerror=window.MAL=1>", nombre: "<b>Luz</b>", telefono: "911112222", correo: "luz@example.com", plan: "prueba" });
  g.hojaPagos_();
  g.agregar_(g.hojas.Pagos, { comprobante: "C-000001", fecha: new Date().toISOString(), empresa: "Ferretería Sur", monto: 119000, moneda: "CLP", neto: 100000, iva: 19000, medio: "Transferencia" });

  const srv = http.createServer((q, r) => {
    let f = path.join(DOCS, decodeURIComponent(q.url.split("?")[0])); if (f.endsWith(path.sep)) f += "index.html";
    if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { "Content-Type": TIPOS[path.extname(f)] || "application/octet-stream" }); r.end(fs.readFileSync(f));
  }).listen(0);
  await new Promise(ok => srv.once("listening", ok));
  const url = `http://localhost:${srv.address().port}/panel/`, nav = await chromium.launch();
  try {
    for (const tema of ["light", "dark"]) {
      const ctx = await nav.newContext({ ...devices["Pixel 7"], colorScheme: tema, locale: "es-CL" }), p = await ctx.newPage(), errores = [];
      p.on("pageerror", e => errores.push(e.message)); p.on("console", m => { if (m.type() === "error") errores.push(m.text()); });
      const cabeceras = { "access-control-allow-origin": "*" };
      let caida = false;
      await ctx.route("https://script.google.com/**", r => {
        if (caida) return r.abort();
        const parameter = Object.fromEntries(new URL(r.request().url()).searchParams);
        return r.fulfill({ headers: cabeceras, contentType: "application/json", body: g.doGet({ parameter }).t });
      });
      await ctx.route("https://api.github.com/**", r => r.fulfill({ headers: cabeceras, json: [{ assets: [{ name: "a.exe", download_count: 7 }, { name: "b.txt", download_count: 9 }] }] }));
      const foto = n => fotos && p.screenshot({ path: path.join(fotos, `${n}_${tema}.png`) });
      const ancho = async () => assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "se sale de la pantalla");
      await p.clock.install(); await p.goto(url); await ancho(); await foto("entrar");
      // Clave equivocada: no entra ni muestra nada
      await p.fill("#clave", "mala"); await p.click("#boton-entrar");
      await p.waitForFunction(() => document.getElementById("mensaje").textContent === "Esa clave no es correcta.");
      assert(!(await p.isVisible("#panel")));
      const entrar = async () => { await p.fill("#clave", CLAVE); await p.click("#boton-entrar"); await p.waitForSelector("#panel", { state: "visible" }); };
      await entrar();
      await p.waitForFunction(() => /app7/.test(document.getElementById("cifras").textContent));
      assert.equal(await p.locator(".fila").count(), 2); assert.equal(await p.evaluate(() => window.MAL), undefined);
      assert.equal(await p.locator("#lista img, #lista summary b b").count(), 0);
      assert(/119\.000/.test(await p.textContent("#cifras")));
      // «En prueba» depende del correo confirmado y de los días, no del plan elegido
      const con = async (f, cambios) => {
        const [cab, f1] = g.hojas.Cuentas.f, antes = f1.slice(); Object.keys(cambios).forEach(k => { f1[cab.indexOf(k)] = cambios[k]; });
        await p.selectOption("#filtro", f); await p.click("#actualizar"); await p.waitForFunction(() => document.getElementById("actualizar").textContent === "Actualizar");
        const n = await p.locator(".fila").count(); g.hojas.Cuentas.f[1] = antes; return n;
      };
      const dias = n => new Date(Date.now() + n * 864e5);
      assert.equal(await con("prueba", {}), 0);
      assert.equal(await con("prueba", { confirmado: true, estado: "En prueba", fin_prueba: dias(3) }), 1);
      assert.equal(await con("prueba", { confirmado: true, estado: "Sin medio de pago" }), 1);
      assert.equal(await con("terminada", { confirmado: true, estado: "En prueba", fin_prueba: dias(-2) }), 1);
      assert.equal(await con("prueba", { confirmado: true, estado: "Pagado" }), 0);
      await con("", {});
      await p.fill("#buscar", "ferreteria"); assert.equal(await p.locator(".fila").count(), 1);
      await p.click(".fila summary"); await ancho();
      assert((await p.getAttribute(".contactar a >> nth=0", "href")).startsWith("https://wa.me/56911112222?"));
      await foto("cuentas");
      await p.click('[data-vista="pagos"]'); assert.equal(await p.locator(".fila").count(), 1); await ancho(); await foto("pagos");
      // Si la planilla falla al actualizar, siguen a la vista los datos anteriores con un aviso
      caida = true; await p.click("#actualizar"); await p.waitForSelector("#aviso", { state: "visible" }); caida = false;
      assert.equal(await p.locator(".fila").count(), 1);
      // La clave no queda guardada y el Panel se cierra solo, sin dejar datos en la página
      assert.equal(await p.evaluate(() => JSON.stringify([localStorage, sessionStorage]) + document.cookie), "[{},{}]");
      await p.clock.fastForward(11 * 60e3); await p.waitForSelector("#entrar", { state: "visible" });
      assert.equal(await p.locator(".fila").count(), 0); assert.equal(await p.inputValue("#clave"), "");
      await entrar(); await p.click("#salir"); assert(!(await p.isVisible("#panel")));
      assert.deepEqual(errores.filter(e => !/ERR_FAILED/.test(e)), []);
      await ctx.close();
    }
    console.log("ok");
  } finally { await nav.close(); srv.close(); }
})().catch(e => { console.error(e); process.exit(1); });
