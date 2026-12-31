// Ejecuta herramientas/registro_google.gs fuera de Google, con una planilla y un correo de mentira.
// Uso: node tests/registro_google_prueba.js   (lo llama tests/test_panel.py)
const fs = require("fs"), path = require("path"), vm = require("vm"), crypto = require("crypto"), assert = require("assert");

function crear(archivo) {
  const hojas = {}, correos = [], props = {}, reloj = { ahora: Date.parse("2026-12-23T12:00:00Z") };
  class Hoja {
    constructor() { this.f = []; }
    getLastRow() { return this.f.length; }
    getLastColumn() { return this.f.length ? this.f[0].length : 0; }
    setFrozenRows() {}
    appendRow(r) { this.f.push(r.slice()); }
    deleteRow(n) { this.f.splice(n - 1, 1); }
    getDataRange() { return { getValues: () => this.f.map(r => r.slice()) }; }
    getRange(a, b, n = 1, m = 1) {
      return { getValues: () => this.f.slice(a - 1, a - 1 + n).map(r => Array.from({ length: m }, (_, j) => r[b - 1 + j] ?? "")),
               setValues: v => v.forEach((r, i) => r.forEach((x, j) => { this.f[a - 1 + i][b - 1 + j] = x; })),
               setValue: x => { this.f[a - 1][b - 1] = x; } };
    }
  }
  const libro = { getSheetByName: n => hojas[n] || null, insertSheet: n => (hojas[n] = new Hoja()) };
  const Fecha = class extends Date { constructor(...a) { super(...(a.length ? a : [reloj.ahora])); } static now() { return reloj.ahora; } };
  const ctx = {
    console, Date: Fecha, hojas, correos, reloj, sinCuota: false,
    SpreadsheetApp: { getActiveSpreadsheet: () => libro, openById: () => libro },
    PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k], setProperty: (k, v) => { props[k] = v; } }) },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    ContentService: { MimeType: {}, createTextOutput: t => ({ t, setMimeType() { return this; } }) },
    Session: { getEffectiveUser: () => ({ getEmail: () => "negocio@example.com" }), getScriptTimeZone: () => "GMT" },
    MailApp: { sendEmail: (a, b, c) => { if (ctx.sinCuota) throw new Error("cuota"); correos.push(typeof a === "object" ? a : { to: a, subject: b, body: c }); } },
    Utilities: { DigestAlgorithm: { SHA_256: 1 }, getUuid: () => crypto.randomUUID(), base64Encode: b => Buffer.from(b).toString("base64"),
                 newBlob: t => ({ getBytes: () => [...Buffer.from(t)] }), formatDate: d => new Date(d).toISOString().slice(0, 10),
                 computeDigest: (_, x) => [...crypto.createHash("sha256").update(typeof x === "string" ? x : Buffer.from(x)).digest()] }
  };
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(archivo, "utf8"), ctx);
  ctx.post = d => JSON.parse(ctx.doPost({ postData: { contents: JSON.stringify(d) }, parameter: {} }).t);
  return ctx;
}
module.exports = { crear };

if (require.main === module) {
  const archivo = process.argv[2] || path.join(__dirname, "..", "herramientas", "registro_google.gs");
  const g = crear(archivo), post = g.post, minuto = 60e3;
  const datos = { accion: "crear", empresa: "Sur", nombre: "Ana Paz", telefono: "+56911112222", pais: "Chile", ciudad: "Talca", rubro: "Otro",
                  correo: "ana@example.com", clave: "secreta123", acepta: true, cobro_automatico: true, plan: "pyme", idioma: "es" };
  const codigoDe = c => c.body.match(/ (\d{6})\n/)[1];
  const fila = i => { const [cab, ...f] = g.hojas.Cuentas.f; return Object.fromEntries(cab.map((c, j) => [c, f[i][j]])); };

  // Crear: solo sale el código, sin enlace de descarga ni aviso al negocio, y la respuesta no lo revela
  let r = post(datos); const id = r.id;
  assert(r.ok && r.confirmar && !r.aviso_codigo);
  assert.equal(g.correos.length, 1); assert.equal(g.correos[0].to, "ana@example.com");
  let codigo = codigoDe(g.correos[0]);
  assert(g.correos[0].htmlBody.includes("#confirmar=" + id + "." + codigo));
  assert(!JSON.stringify(r).includes(codigo) && !String(fila(0).codigo).includes('"' + codigo));
  assert.equal(fila(0).estado, "Correo sin confirmar");
  assert.deepEqual(post({ accion: "estado", id }), { ok: true, confirmado: false });
  assert.equal(post({ accion: "pago_registrado", correo: datos.correo, id }).error, "sin_confirmar");

  // Espera de un minuto entre códigos; volver a crear una cuenta sin confirmar no la duplica
  assert.equal(post({ accion: "reenviar", id }).error, "espera");
  r = post({ ...datos, clave: "otraclave9" }); assert(r.ok && r.id === id && r.aviso_codigo === "espera"); assert.equal(g.hojas.Cuentas.f.length, 2);

  // Cinco errores bloquean el código, incluso el correcto; uno nuevo vuelve a servir
  const malo = codigo === "111111" ? "222222" : "111111";
  for (let i = 0; i < 4; i++) assert.equal(post({ accion: "confirmar", id, codigo: malo }).error, "codigo");
  assert.equal(post({ accion: "confirmar", id, codigo: malo }).error, "codigo_intentos");
  assert.equal(post({ accion: "confirmar", id, codigo }).error, "codigo_intentos");
  g.reloj.ahora += 2 * minuto; assert(post({ accion: "reenviar", id }).ok);
  codigo = codigoDe(g.correos.at(-1));

  // Entrar sin confirmar lleva a confirmar; el código vence a las 24 horas y al entrar sale otro
  r = post({ accion: "entrar", correo: datos.correo, clave: "otraclave9" });
  assert(r.ok && r.confirmar && r.cuenta.confirmado === false); assert.equal(g.correos.length, 2);
  g.reloj.ahora += 25 * 60 * minuto; assert.equal(post({ accion: "confirmar", id, codigo }).error, "codigo_vencido");
  assert(post({ accion: "entrar", correo: datos.correo, clave: "otraclave9" }).confirmar); assert.equal(g.correos.length, 3);

  // Máximo cinco códigos por día
  for (let i = 0; i < 4; i++) { g.reloj.ahora += 2 * minuto; assert(post({ accion: "reenviar", id }).ok); }
  g.reloj.ahora += 2 * minuto; assert.equal(post({ accion: "reenviar", id }).error, "limite");

  // Confirmar: recién ahora salen el aviso y la bienvenida con el enlace
  const antes = g.correos.length; codigo = codigoDe(g.correos.at(-1));
  r = post({ accion: "confirmar", id, codigo });
  assert(r.ok && r.cuenta.confirmado && r.cuenta.correo === datos.correo && !("clave" in r.cuenta) && !("codigo" in r.cuenta));
  assert.equal(g.correos.length, antes + 2);
  assert(g.correos.at(-2).to === "negocio@example.com" && g.correos.at(-1).body.includes("registro.html"));
  assert.equal(fila(0).estado, "Sin medio de pago"); assert.equal(fila(0).codigo, "");
  assert.deepEqual(post({ accion: "confirmar", id, codigo: "000000" }), { ok: true, confirmado: true });   // sin datos de la cuenta
  assert.equal(g.correos.length, antes + 2);
  assert.equal(post(datos).error, "existe");
  assert.equal(post({ accion: "entrar", correo: datos.correo, clave: "otraclave9" }).confirmar, false);
  assert(post({ accion: "pago_registrado", correo: datos.correo, id }).ok);

  // Sin cuota de correo: la cuenta queda creada y se puede pedir el código después
  g.sinCuota = true; r = post({ ...datos, correo: "luz@example.com" }); assert(r.ok && r.aviso_codigo === "correo_no_enviado");
  g.sinCuota = false; assert(post({ accion: "reenviar", id: r.id }).ok);

  // Planilla de la versión anterior: se agregan las columnas y la cuenta antigua confirma al entrar, sin poder pisarla
  const h = g.hojas.Cuentas; h.f = h.f.map(f => f.slice(0, -2)); h.f[1][h.f[0].indexOf("estado")] = "En prueba";
  r = post({ accion: "entrar", correo: datos.correo, clave: "otraclave9" }); assert(r.ok && r.confirmar);
  assert(h.f[0].slice(-2).join() === "confirmado,codigo"); assert.equal(post(datos).error, "existe");
  assert(post({ accion: "confirmar", id, codigo: codigoDe(g.correos.at(-1)) }).ok); assert.equal(fila(0).estado, "En prueba");

  // Sin cobro automático (la web no lo pide mientras no hay enlaces de pago): la prueba empieza sin medio de pago
  assert.equal(JSON.parse(g.doGet({ parameter: {} }).t).cobro_opcional, true);
  r = post({ ...datos, correo: "sol@example.com", cobro_automatico: false }); assert(r.ok && r.confirmar);
  assert(post({ accion: "confirmar", id: r.id, codigo: codigoDe(g.correos.at(-1)) }).ok);
  const sol = fila(g.hojas.Cuentas.f.length - 2);
  assert(sol.estado === "En prueba" && sol.cobro_automatico === false && sol.fin_prueba - sol.fecha === 14 * 864e5);

  // Contactos del formulario de la web: se guardan sin correo extra, con límite por día, y solo el Panel los lee o cambia
  const os = require("os"), copia = path.join(os.tmpdir(), "registro_google_clave.gs");
  fs.writeFileSync(copia, fs.readFileSync(archivo, "utf8").replace(/const CLAVE_PANEL = "[^"]*"/, 'const CLAVE_PANEL = "frase-secreta-del-panel"'));
  const k = crear(copia), msj = { accion: "contacto", nombre: "Ana", empresa: "=Sur", correo: "Ana@Example.com", telefono: "911112222",
                                  motivo: "Quiero comprar", mensaje: "Hola\nquiero una demo", idioma: "es" };
  assert.equal(k.post({ ...msj, correo: "no-es-correo" }).error, "correo");
  assert.equal(k.post({ ...msj, mensaje: "  " }).error, "faltan");
  r = k.post(msj); assert(r.ok && /^C-/.test(r.id)); assert.equal(k.correos.length, 0);
  assert(k.post(msj).repetido);                                                     // doble clic: no se duplica
  for (let i = 0; i < 4; i++) assert(k.post({ ...msj, mensaje: "otro " + i }).ok);
  assert.equal(k.post({ ...msj, mensaje: "sexto" }).error, "limite");
  const cab = k.hojas.Contactos.f[0], c1 = Object.fromEntries(cab.map((c, j) => [c, k.hojas.Contactos.f[1][j]]));
  assert(c1.correo === "ana@example.com" && c1.empresa === "'=Sur" && c1.mensaje === "Hola\nquiero una demo" && c1.estado === "Nuevo");
  assert.equal(JSON.parse(k.doGet({ parameter: { accion: "listar", clave: "otra" } }).t).error, "clave_panel");
  let lista = JSON.parse(k.doGet({ parameter: { accion: "listar", clave: "frase-secreta-del-panel" } }).t);
  assert.equal(lista.contactos.length, 5); assert(!("_fila" in lista.contactos[0]));
  assert.equal(k.post({ accion: "contacto_estado", clave: "otra", id: r.id, estado: "Respondido" }).error, "clave_panel");
  assert(k.post({ accion: "contacto_estado", clave: "frase-secreta-del-panel", id: r.id, estado: "Respondido", nota: "le escribí" }).ok);
  lista = JSON.parse(k.doGet({ parameter: { accion: "listar", clave: "frase-secreta-del-panel" } }).t);
  assert(lista.contactos[0].estado === "Respondido" && lista.contactos[0].nota === "le escribí");
  assert.equal(k.post({ accion: "borrar", clave: "frase-secreta-del-panel", hoja: "contactos", ids: [r.id] }).borradas, 1);
  assert.equal(k.hojas.Contactos.f.length, 5);
  assert.equal(JSON.parse(k.doGet({ parameter: {} }).t).contactos, true);
  console.log("ok");
}
