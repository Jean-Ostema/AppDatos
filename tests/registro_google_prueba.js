// Ejecuta herramientas/registro_google.gs fuera de Google, con una planilla y un correo de mentira.
// Uso: node tests/registro_google_prueba.js   (lo llama tests/test_panel.py)
const fs = require("fs"), path = require("path"), vm = require("vm"), crypto = require("crypto"), assert = require("assert");

function crear(archivo, token) {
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
  // Mercado Pago de mentira: mp.suscripciones = { id: { status, correo } }; mp.caido simula que no responde
  ctx.mp = { suscripciones: {}, caido: false };
  ctx.UrlFetchApp = { fetch: u => {
    const r = (c, o) => ({ getResponseCode: () => c, getContentText: () => JSON.stringify(o) }), x = new URL(u), S = ctx.mp.suscripciones;
    if (ctx.mp.caido) return r(500, {});
    if (x.pathname === "/preapproval/search") return r(200, { results: Object.keys(S).filter(id => S[id].correo === x.searchParams.get("payer_email") &&
      S[id].status === x.searchParams.get("status")).map(id => ({ id, status: S[id].status })) });
    const id = x.pathname.split("/").pop(); return S[id] ? r(200, { id, status: S[id].status }) : r(404, {});
  } };
  vm.createContext(ctx);
  let codigo = fs.readFileSync(archivo, "utf8");
  if (token) codigo = codigo.replace(/^const MP_ACCESS_TOKEN = "[^"]*"/m, 'const MP_ACCESS_TOKEN = "prueba"');
  vm.runInContext(codigo, ctx);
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
  // Sin token no se puede comprobar: avisa una sola vez y no deja pasar hasta que el dueño escribe TRUE en la planilla
  const pedirPago = { accion: "pago_registrado", correo: datos.correo, id }, avisos = g.correos.length;
  assert.equal(post(pedirPago).error, "por_comprobar"); assert.equal(post(pedirPago).error, "por_comprobar");
  assert.equal(g.correos.length, avisos + 1); assert.equal(fila(0).estado, "Pago por comprobar");
  const hc = g.hojas.Cuentas; hc.f[1][hc.f[0].indexOf("pago_registrado")] = true; assert(post(pedirPago).ok);

  // Sin cuota de correo: la cuenta queda creada y se puede pedir el código después
  g.sinCuota = true; r = post({ ...datos, correo: "luz@example.com" }); assert(r.ok && r.aviso_codigo === "correo_no_enviado");
  g.sinCuota = false; assert(post({ accion: "reenviar", id: r.id }).ok);

  // Planilla de la versión anterior: se agregan las columnas y la cuenta antigua confirma al entrar, sin poder pisarla
  const h = g.hojas.Cuentas; h.f = h.f.map(f => f.slice(0, -2)); h.f[1][h.f[0].indexOf("estado")] = "En prueba";
  r = post({ accion: "entrar", correo: datos.correo, clave: "otraclave9" }); assert(r.ok && r.confirmar);
  assert(h.f[0].slice(-2).join() === "confirmado,codigo"); assert.equal(post(datos).error, "existe");
  assert(post({ accion: "confirmar", id, codigo: codigoDe(g.correos.at(-1)) }).ok); assert.equal(fila(0).estado, "En prueba");

  // Con token: solo deja pasar una suscripción con medio de pago válido y que no use otra cuenta
  const m = crear(archivo, true), S = m.mp.suscripciones;
  const alta = correo => { const c = m.post({ ...datos, correo }); assert(m.post({ accion: "confirmar", id: c.id, codigo: codigoDe(m.correos.at(-1)) }).ok); return c.id; };
  const uno = alta("uno@example.com"), dos = alta("dos@example.com");
  const pagar = (n, idc, suscripcion) => m.post({ accion: "pago_registrado", correo: n + "@example.com", id: idc, suscripcion });
  assert.equal(pagar("uno", uno, "").error, "no_encontrada");              // pulsó «Ya registré» sin registrar nada
  assert.equal(pagar("uno", uno, "inventada").error, "no_autorizada");
  S.s1 = { status: "pending", correo: "uno@example.com" };
  assert.equal(pagar("uno", uno, "s1").error, "no_autorizada"); assert.equal(pagar("uno", uno, "").error, "no_encontrada");
  m.mp.caido = true; assert.equal(pagar("uno", uno, "s1").error, "mercado_pago"); assert.equal(pagar("uno", uno, "").error, "mercado_pago"); m.mp.caido = false;
  S.s1.status = "authorized"; assert(pagar("uno", uno, "").ok);             // la encontró por el correo
  assert.equal(pagar("dos", dos, "s1").error, "no_autorizada");            // ya es de otra cuenta
  S.s2 = { status: "authorized", correo: "otro@example.com" }; assert(pagar("dos", dos, "s2").ok);
  const [cab2, f1, f2] = m.hojas.Cuentas.f, v2 = (f, k) => f[cab2.indexOf(k)];
  assert(v2(f1, "suscripcion") === "s1" && v2(f2, "suscripcion") === "s2" && v2(f1, "pago_registrado") === true && v2(f1, "estado") === "En prueba");
  console.log("ok");
}
