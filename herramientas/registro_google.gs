/**
 * Cuentas, pagos y comprobantes de DataCleanboard en una planilla de Google (gratis, en tu propia cuenta de Google).
 *
 * Qué hace:
 *  - Recibe cada cuenta que se crea en la página web (registro.html) y la anota en la hoja «Cuentas».
 *  - Guarda la contraseña protegida (con «sal» y miles de vueltas de SHA-256): nadie, ni tú, puede leerla.
 *  - Permite que la persona «entre» con su correo y contraseña desde otro computador o navegador.
 *  - CONFIRMAR EL CORREO: al crear la cuenta le manda a la persona un botón y un código de 6 números. Mientras no
 *    confirme, la web no le muestra las descargas. Después de confirmar recibe (opcional) el correo de bienvenida y
 *    a ti te llega el aviso de cuenta nueva: así solo te avisa de correos que existen.
 *  - Le entrega al Panel de DataCleanboard la lista de cuentas y pagos, solo si el Panel envía la CLAVE_PANEL de abajo.
 *  - CONTACTOS: anota en la hoja «Contactos» cada mensaje del formulario de contacto de la web (nombre, empresa, correo,
 *    teléfono, motivo y mensaje), para verlos y responderlos desde el Panel → «Contactos de la web». El aviso por correo
 *    lo sigue mandando Formspree.
 *  - COMPROBANTES DE PAGO: cuando un pago queda verificado, envía un comprobante (correo + PDF) al cliente y te
 *    manda copia. Funciona de dos formas:
 *      a) Automático con Mercado Pago: pega tu «Access Token» en MP_ACCESS_TOKEN y, en Mercado Pago →
 *         Tus integraciones → Webhooks, pon la URL de esta aplicación web (termina en /exec) con el evento «Pagos».
 *         Cada pago APROBADO se comprueba con la API de Mercado Pago antes de enviar el comprobante.
 *      b) Desde el Panel: al registrar un pago (cualquier medio: transferencia, PayPal, etc.) el Panel pide a este
 *         script que envíe el comprobante.
 *  - SUSCRIPCIÓN: antes de descargar, la persona registra su medio de pago (suscripción con DIAS_PRUEBA días gratis).
 *    Al volver, la web avisa aquí («pago_registrado»); con MP_ACCESS_TOKEN se comprueba en Mercado Pago que la
 *    suscripción esté autorizada. Desde «Mi cuenta» la persona puede pausar, reanudar o eliminar su cuenta: aquí se
 *    pausa o cancela también la suscripción en Mercado Pago.
 *    Ojo: es un comprobante de pago, no una boleta o factura electrónica del SII. Esas se emiten con tu sistema de
 *    facturación (por ejemplo, el del SII o tu proveedor de boletas).
 *
 * Cómo se instala (5 minutos, una sola vez):
 *  1. Crea una planilla nueva en https://sheets.google.com (por ejemplo «Cuentas DataCleanboard»).
 *  2. Menú Extensiones → Apps Script. Borra lo que aparece y pega TODO este archivo.
 *  3. Cambia CLAVE_PANEL por una frase larga que solo tú conozcas (la misma se pega en el Panel).
 *  4. Pulsa Implementar → Nueva implementación → tipo «Aplicación web».
 *     Ejecutar como: «Yo».  Quién tiene acceso: «Cualquier persona».  Pulsa Implementar y autoriza.
 *  5. Copia la «URL de la aplicación web» (termina en /exec) y pégala en el Panel → «Datos, precios y contacto»
 *     → «Cuentas de la página web». Guarda y publica.
 * Si cambias este código: Implementar → Gestionar implementaciones → ✏️ editar → Versión: «Nueva versión» →
 * Implementar. Así la URL /exec sigue siendo la misma.
 */
const CLAVE_PANEL = "CAMBIA-ESTA-FRASE-POR-UNA-LARGA-Y-SECRETA";
const MP_ACCESS_TOKEN = "";       // Mercado Pago → Tus integraciones → Credenciales de producción → Access Token
const AVISARME = true;            // te llega un correo por cada cuenta confirmada y copia de cada comprobante
const BIENVENIDA = true;          // al confirmar su correo, la persona recibe la bienvenida con el enlace de descarga
const NEGOCIO = "DataCleanboard";        // nombre que aparece en el comprobante
const WEB = "https://datacleanboard.com/";
const HOJA = "Cuentas";
const HOJA_PAGOS = "Pagos";
const HOJA_CONTACTOS = "Contactos";
const COLUMNAS_CONTACTOS = ["id", "fecha", "nombre", "empresa", "correo", "telefono", "motivo", "mensaje", "idioma",
                            "estado", "nota"];
const CONTACTOS_POR_DIA = 5;      // máximo de mensajes por correo en un día (frena el spam)
// Si el script NO se creó desde la planilla (Extensiones → Apps Script), pega aquí el ID de la planilla:
// es la parte de su dirección entre /d/ y /edit.
const ID_PLANILLA = "";
const COLUMNAS = ["id", "fecha", "plan", "ciclo", "empresa", "rut", "rubro", "tamano", "pais", "ciudad", "web",
                  "nombre", "cargo", "correo", "telefono", "origen", "uso", "cobro_automatico", "novedades",
                  "idioma", "estado", "ultimo_ingreso", "clave", "tipo", "pais_codigo", "moneda", "pago_registrado",
                  "suscripcion", "fin_prueba", "confirmado", "codigo"];
const DIAS_PRUEBA = 14;
const IVA = 19;                   // % de IVA de Chile (0 = no separar IVA). Se aplica solo a pagos en pesos chilenos (CLP).
                                  // El monto cobrado se toma como total con IVA: el comprobante muestra neto + IVA = total.
const COLUMNAS_PAGOS = ["comprobante", "fecha", "origen", "id_pago", "cuenta", "empresa", "correo", "plan", "monto",
                        "moneda", "medio", "detalle", "enviado_a", "neto", "iva"];
const VUELTAS = 2000;
// Código para confirmar el correo
const CODIGO_HORAS = 24;          // cuánto dura cada código
const CODIGO_INTENTOS = 5;        // después de 5 errores hay que pedir otro
const CODIGO_ENVIOS = 5;          // máximo de códigos por correo en un día
const CODIGO_ESPERA = 60;         // segundos entre un envío y el siguiente

function libro_() { return ID_PLANILLA ? SpreadsheetApp.openById(ID_PLANILLA) : SpreadsheetApp.getActiveSpreadsheet(); }
// La hoja con sus columnas; si faltan columnas nuevas (versión anterior del script), se agregan al final.
function hojaCon_(nombre, columnas) {
  const libro = libro_();
  let h = libro.getSheetByName(nombre);
  if (!h) h = libro.insertSheet(nombre);
  if (h.getLastRow() === 0) { h.appendRow(columnas); h.setFrozenRows(1); return h; }
  const cab = h.getRange(1, 1, 1, h.getLastColumn()).getValues()[0];
  const faltan = columnas.filter(c => cab.indexOf(c) < 0);
  if (faltan.length) h.getRange(1, cab.length + 1, 1, faltan.length).setValues([faltan]);
  return h;
}
function hoja_() { return hojaCon_(HOJA, COLUMNAS); }
function hojaPagos_() { return hojaCon_(HOJA_PAGOS, COLUMNAS_PAGOS); }
function hojaContactos_() { return hojaCon_(HOJA_CONTACTOS, COLUMNAS_CONTACTOS); }
function fila_(o) { const c = Object.assign({}, o); delete c._fila; return c; }

// Mensaje del formulario de contacto de la web
function contacto_(d) {
  const correo = texto_(d.correo, 120).toLowerCase(), mensaje = String(d.mensaje == null ? "" : d.mensaje).trim();
  if (!esCorreo_(correo)) return { ok: false, error: "correo" };
  if (!mensaje || !texto_(d.nombre)) return { ok: false, error: "faltan" };
  const h = hojaContactos_(), hoy = Utilities.formatDate(new Date(), Session.getScriptTimeZone(), "yyyy-MM-dd");
  const deHoy = leer_(h).filter(f => String(f.correo).toLowerCase() === correo && f.fecha &&
                                     Utilities.formatDate(new Date(f.fecha), Session.getScriptTimeZone(), "yyyy-MM-dd") === hoy);
  if (deHoy.length >= CONTACTOS_POR_DIA) return { ok: false, error: "limite" };
  const m = mensaje.replace(/\r/g, "").replace(/[\t ]+/g, " ").slice(0, 3000);    // conserva los saltos de línea
  const limpio = /^[=+\-@]/.test(m) ? "'" + m : m;
  if (deHoy.some(f => String(f.mensaje) === limpio)) return { ok: true, repetido: true };   // doble clic en «Enviar»
  const id = "C-" + Utilities.getUuid().slice(0, 8).toUpperCase();
  agregar_(h, { id: id, fecha: new Date(), nombre: celda_(d.nombre, 80), empresa: celda_(d.empresa, 120), correo: celda_(correo, 120),
                telefono: celda_(d.telefono, 30), motivo: celda_(d.motivo, 80), mensaje: limpio, idioma: celda_(d.idioma, 5),
                estado: "Nuevo", nota: "" });
  return { ok: true, id: id };
}
// Agrega una fila respetando el orden de las columnas que ya tiene la hoja
function agregar_(h, obj) {
  const cab = h.getRange(1, 1, 1, h.getLastColumn()).getValues()[0];
  h.appendRow(cab.map(c => (obj[c] === undefined ? "" : obj[c])));
}
function respuesta_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
function texto_(v, max) { return String(v == null ? "" : v).replace(/[\r\n\t]+/g, " ").trim().slice(0, max || 200); }
// Evita que una celda que empieza con = + - @ se ejecute como fórmula en la planilla
function celda_(v, max) { const t = texto_(v, max); return /^[=+\-@]/.test(t) ? "'" + t : t; }
function html_(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function hash_(clave, sal) {
  let b = Utilities.newBlob(sal + ":" + clave).getBytes();
  for (let i = 0; i < VUELTAS; i++) b = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, b.concat(Utilities.newBlob(sal).getBytes()));
  return Utilities.base64Encode(b);
}
function leer_(h) {
  const datos = h.getDataRange().getValues(), cab = datos.shift();
  return datos.map((f, i) => { const o = { _fila: i + 2 }; cab.forEach((c, j) => { o[c] = f[j]; }); return o; });
}
function filas_() { return leer_(hoja_()); }
function publico_(o) { const c = Object.assign({}, o); delete c.clave; delete c.codigo; delete c._fila; return c; }
const esCorreo_ = c => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(c || ""));
const clavePanelOk_ = c => !!CLAVE_PANEL && CLAVE_PANEL.indexOf("CAMBIA-ESTA") !== 0 && c === CLAVE_PANEL;

// ─────────────────────────── Comprobante de pago ───────────────────────────
function numeroComprobante_() {
  const p = PropertiesService.getScriptProperties();
  const n = Number(p.getProperty("ultimo_comprobante") || 0) + 1;
  p.setProperty("ultimo_comprobante", String(n));
  return "C-" + ("00000" + n).slice(-6);
}
// Neto e IVA de un monto que ya incluye el IVA (solo pesos chilenos)
function desgloseIva_(monto, moneda) {
  const total = Math.round(Number(monto) || 0);
  if (!IVA || !total || String(moneda || "CLP").toUpperCase() !== "CLP") return null;
  const neto = Math.round(total / (1 + IVA / 100));
  return { neto: neto, iva: total - neto };
}
function monto_(v, moneda) {
  const n = Number(v) || 0;
  if (moneda === "CLP") return "$" + Math.round(n).toLocaleString("es-CL") + " CLP";
  return (moneda === "USD" ? "US$" : (moneda || "") + " ") + n.toFixed(2);
}
// p: {empresa, nombre, correo, copia, rut, plan, monto, moneda, medio, detalle, id_pago, origen, fecha, cuenta}
function enviarComprobante_(p) {
  const para = [p.correo].concat(p.copia || []).filter(esCorreo_).filter((c, i, a) => a.indexOf(c) === i);
  if (!para.length) throw new Error("sin_correo");
  const numero = numeroComprobante_();
  const fecha = p.fecha ? new Date(p.fecha) : new Date();
  const fechaTxt = Utilities.formatDate(fecha, Session.getScriptTimeZone(), "dd-MM-yyyy HH:mm");
  const filas = [["Comprobante", numero], ["Fecha", fechaTxt], ["Cliente", p.empresa || p.nombre], ["Contacto", p.nombre],
                 ["Identificación tributaria", p.rut], ["Plan", p.plan], ["Medio de pago", p.medio],
                 ["N° de operación", p.id_pago], ["Detalle", p.detalle]].filter(f => String(f[1] || "").trim());
  const des = desgloseIva_(p.monto, p.moneda);
  const cuerpo =
    '<div style="font-family:Arial,sans-serif;max-width:560px;margin:auto;color:#0f172a">' +
    '<h2 style="color:#1d4ed8;margin:0 0 4px">' + html_(NEGOCIO) + '</h2>' +
    '<p style="margin:0 0 18px;color:#475569">Comprobante de pago</p>' +
    '<table style="width:100%;border-collapse:collapse;font-size:14px">' +
    filas.map(f => '<tr><td style="padding:7px 0;color:#475569;border-bottom:1px solid #e3e8f1">' + html_(f[0]) +
                   '</td><td style="padding:7px 0;text-align:right;border-bottom:1px solid #e3e8f1"><b>' + html_(f[1]) + '</b></td></tr>').join("") +
    (des ? '<tr><td style="padding:7px 0;color:#475569;border-bottom:1px solid #e3e8f1">Monto neto</td><td style="padding:7px 0;text-align:right;border-bottom:1px solid #e3e8f1">' +
           html_(monto_(des.neto, "CLP")) + '</td></tr><tr><td style="padding:7px 0;color:#475569;border-bottom:1px solid #e3e8f1">IVA (' + IVA +
           ' %)</td><td style="padding:7px 0;text-align:right;border-bottom:1px solid #e3e8f1">' + html_(monto_(des.iva, "CLP")) + '</td></tr>' : "") +
    '<tr><td style="padding:12px 0;font-size:16px">Total pagado' + (des ? ' (IVA incluido)' : '') + '</td><td style="padding:12px 0;text-align:right;font-size:18px"><b>' +
    html_(monto_(p.monto, p.moneda)) + '</b></td></tr></table>' +
    '<p style="color:#475569;font-size:12px;margin-top:18px">Gracias por confiar en ' + html_(NEGOCIO) + '. Guarda este comprobante. ' +
    'Este documento acredita el pago recibido; no reemplaza la boleta o factura electrónica, que se emite por separado.</p></div>';
  const pdf = Utilities.newBlob(cuerpo, "text/html", numero + ".html").getAs("application/pdf").setName("Comprobante_" + numero + ".pdf");
  const opciones = { to: para.join(","), subject: "Comprobante de pago " + numero + " · " + NEGOCIO, htmlBody: cuerpo, attachments: [pdf] };
  if (AVISARME) opciones.bcc = Session.getEffectiveUser().getEmail();
  MailApp.sendEmail(opciones);
  agregar_(hojaPagos_(), { comprobante: numero, fecha: fecha, origen: celda_(p.origen, 30), id_pago: celda_(p.id_pago, 60),
                           cuenta: celda_(p.cuenta, 30), empresa: celda_(p.empresa || p.nombre, 120), correo: celda_(p.correo, 120),
                           plan: celda_(p.plan, 60), monto: Number(p.monto) || 0, moneda: celda_(p.moneda, 5),
                           medio: celda_(p.medio, 40), detalle: celda_(p.detalle, 200), enviado_a: para.join(", "),
                           neto: des ? des.neto : "", iva: des ? des.iva : "" });
  return numero;
}

// Mercado Pago avisa cada pago (webhook). Se consulta el pago en su API y, si está aprobado, se envía el comprobante.
function pagoMercadoPago_(id) {
  if (!MP_ACCESS_TOKEN || !id) return { ok: false, error: "sin_token" };
  if (leer_(hojaPagos_()).some(f => String(f.id_pago) === String(id) && f.origen === "Mercado Pago")) return { ok: true, repetido: true };
  const r = UrlFetchApp.fetch("https://api.mercadopago.com/v1/payments/" + encodeURIComponent(id),
                              { headers: { Authorization: "Bearer " + MP_ACCESS_TOKEN }, muteHttpExceptions: true });
  if (r.getResponseCode() !== 200) return { ok: false, error: "mp_" + r.getResponseCode() };
  const pago = JSON.parse(r.getContentText());
  if (pago.status !== "approved") return { ok: true, estado: pago.status };
  const correoMp = String((pago.payer && pago.payer.email) || "").toLowerCase();
  const ref = String(pago.external_reference || "");
  const cuenta = filas_().find(f => (ref && String(f.id) === ref) || (correoMp && String(f.correo).toLowerCase() === correoMp)) || {};
  const numero = enviarComprobante_({
    origen: "Mercado Pago", id_pago: String(pago.id), cuenta: cuenta.id || "", empresa: cuenta.empresa || "",
    nombre: cuenta.nombre || [pago.payer && pago.payer.first_name, pago.payer && pago.payer.last_name].filter(Boolean).join(" "),
    rut: cuenta.rut || "", correo: cuenta.correo || correoMp, copia: [correoMp], plan: pago.description || cuenta.plan || "",
    monto: pago.transaction_amount, moneda: pago.currency_id, medio: "Mercado Pago (" + (pago.payment_type_id || "") + ")",
    fecha: pago.date_approved || pago.date_created });
  if (cuenta._fila) {
    const h = hoja_(), cab = h.getRange(1, 1, 1, h.getLastColumn()).getValues()[0];
    h.getRange(cuenta._fila, cab.indexOf("estado") + 1).setValue("Pagado");
  }
  return { ok: true, comprobante: numero };
}

// ─────────────────────────── Suscripción y «Mi cuenta» ───────────────────────────
function mpPreapproval_(id, metodo, cuerpo) {
  if (!MP_ACCESS_TOKEN || !id) return null;
  const r = UrlFetchApp.fetch("https://api.mercadopago.com/preapproval/" + encodeURIComponent(id), {
    method: metodo || "get", contentType: "application/json", muteHttpExceptions: true,
    headers: { Authorization: "Bearer " + MP_ACCESS_TOKEN }, payload: cuerpo ? JSON.stringify(cuerpo) : undefined });
  return r.getResponseCode() < 300 ? JSON.parse(r.getContentText()) : { error: r.getResponseCode() };
}
function cambiar_(fila, cambios) {
  const h = hoja_(), cab = h.getRange(1, 1, 1, h.getLastColumn()).getValues()[0];
  Object.keys(cambios).forEach(k => { const j = cab.indexOf(k); if (j >= 0) h.getRange(fila, j + 1).setValue(cambios[k]); });
}
function fechaTxt_(v) { return v ? Utilities.formatDate(new Date(v), Session.getScriptTimeZone(), "yyyy-MM-dd") : ""; }
function cuentaPublica_(f) {
  return { id: f.id, empresa: f.empresa, nombre: f.nombre, correo: f.correo, telefono: f.telefono, plan: f.plan, ciclo: f.ciclo,
           pais_codigo: f.pais_codigo || "", moneda: f.moneda || "", estado: f.estado || "", fecha: fechaTxt_(f.fecha),
           confirmado: confirmado_(f),
           pago_registrado: f.pago_registrado === true || f.pago_registrado === "TRUE",
           cobro_automatico: f.cobro_automatico === true || f.cobro_automatico === "TRUE" };
}
// Correo que siempre te llega (aunque AVISARME sea false): hay que actuar para no cobrar de más
function avisoUrgente_(que, f) {
  try { MailApp.sendEmail(Session.getEffectiveUser().getEmail(), "URGENTE DataCleanboard: " + que,
                          "Cuenta " + f.id + " · " + (f.empresa || "") + " · plan " + (f.plan || "") +
                          " · suscripción " + (f.suscripcion || "(sin número)") +
                          "\nEntra a mercadopago.cl → Suscripciones y revísala hoy."); } catch (err) { /* cuota */ }
}
function claveOk_(f, clave) {
  if (!f || !f.clave) return false;
  const [sal, h] = String(f.clave).split("$");
  return hash_(String(clave || ""), sal) === h;
}

// ─────────────────────────── Confirmar el correo ───────────────────────────
const TEXTOS_CODIGO = {
  es: { asunto: "Confirma tu correo", hola: "Hola", pide: "Para terminar de crear tu cuenta y poder descargar, confirma que este correo es tuyo.",
        boton: "Confirmar mi correo", codigo: "O escribe este código en la página:", vence: "El código dura {h} horas.",
        ignora: "Si no creaste esta cuenta, ignora este correo.", equipo: "El equipo de " },
  en: { asunto: "Confirm your email", hola: "Hi", pide: "To finish creating your account and unlock the download, confirm that this email is yours.",
        boton: "Confirm my email", codigo: "Or type this code on the page:", vence: "The code is valid for {h} hours.",
        ignora: "If you didn't create this account, ignore this email.", equipo: "The team at " },
  pt: { asunto: "Confirme seu e-mail", hola: "Olá", pide: "Para terminar de criar sua conta e poder baixar, confirme que este e-mail é seu.",
        boton: "Confirmar meu e-mail", codigo: "Ou digite este código na página:", vence: "O código vale por {h} horas.",
        ignora: "Se você não criou esta conta, ignore este e-mail.", equipo: "Equipe " }
};
function confirmado_(f) { return !!f && (f.confirmado === true || String(f.confirmado).toUpperCase() === "TRUE"); }
function leerCodigo_(f) { try { return JSON.parse(f.codigo || "{}") || {}; } catch (err) { return {}; } }
function huella_(codigo, sal) {
  return Utilities.base64Encode(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, sal + ":" + codigo));
}
// Manda un código nuevo a la cuenta (el anterior deja de servir). Devuelve "" si salió o el motivo si no.
function enviarCodigo_(f) {
  const previo = leerCodigo_(f), ahora = Date.now(), hoy = Utilities.formatDate(new Date(), "GMT", "yyyy-MM-dd");
  const envios = previo.dia === hoy ? Number(previo.envios) || 0 : 0;
  if (previo.ultimo && ahora - previo.ultimo < CODIGO_ESPERA * 1000) return "espera";
  if (envios >= CODIGO_ENVIOS) return "limite";
  const codigo = ("000000" + (parseInt(Utilities.getUuid().slice(0, 8), 16) % 1000000)).slice(-6);
  const sal = Utilities.getUuid(), x = TEXTOS_CODIGO[f.idioma] || TEXTOS_CODIGO.es;
  // Va después de «#»: esa parte de la dirección no se envía a ningún servidor ni queda en las estadísticas
  const enlace = WEB + "registro.html#confirmar=" + encodeURIComponent(f.id) + "." + codigo;
  const nombre = String(f.nombre || "").split(" ")[0], vence = x.vence.replace("{h}", CODIGO_HORAS);
  try {
    MailApp.sendEmail({
      to: String(f.correo), name: NEGOCIO, subject: x.asunto + " · " + NEGOCIO,
      body: x.hola + " " + nombre + ",\n\n" + x.pide + "\n\n" + x.boton + ": " + enlace + "\n\n" + x.codigo + " " + codigo +
            "\n" + vence + "\n\n" + x.ignora + "\n\n" + x.equipo + NEGOCIO,
      htmlBody: '<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#0f172a;font-size:15px;line-height:1.5">' +
        '<h2 style="color:#1d4ed8;margin:0 0 14px">' + html_(NEGOCIO) + '</h2>' +
        '<p>' + html_(x.hola + " " + nombre) + ',</p><p>' + html_(x.pide) + '</p>' +
        '<p style="margin:24px 0"><a href="' + html_(enlace) + '" style="background:#2563eb;color:#ffffff;text-decoration:none;' +
        'font-weight:bold;padding:13px 24px;border-radius:9px;display:inline-block">' + html_(x.boton) + '</a></p>' +
        '<p style="margin-bottom:6px">' + html_(x.codigo) + '</p>' +
        '<p style="font-size:28px;font-weight:bold;letter-spacing:6px;margin:0 0 6px">' + codigo + '</p>' +
        '<p style="color:#475569;font-size:13px">' + html_(vence) + '<br>' + html_(x.ignora) + '</p></div>' });
  } catch (err) { return "correo_no_enviado"; }        // sin cuota o dirección rechazada: puede pedirlo otra vez
  cambiar_(f._fila, { codigo: JSON.stringify({ h: huella_(codigo, sal), sal: sal, vence: ahora + CODIGO_HORAS * 36e5, intentos: 0,
                                               ultimo: ahora, dia: hoy, envios: envios + 1 }) });
  return "";
}
// Correos que salen recién cuando la persona confirmó
function avisarConfirmada_(f) {
  if (AVISARME) {
    try {
      MailApp.sendEmail(Session.getEffectiveUser().getEmail(), "Nueva cuenta " + NEGOCIO + ": " + f.empresa + " (" + f.plan + ")",
        ["tipo", "empresa", "plan", "ciclo", "moneda", "nombre", "cargo", "correo", "telefono", "rubro", "tamano", "ciudad", "pais", "uso", "cobro_automatico"]
          .map(k => k + ": " + f[k]).join("\n"));
    } catch (err) { /* sin cuota de correo: la cuenta igual queda en la planilla */ }
  }
  if (BIENVENIDA) {
    try {
      MailApp.sendEmail(String(f.correo), "Bienvenido a DataCleanboard, " + String(f.nombre).split(" ")[0],
        "Hola " + f.nombre + ",\n\nTu correo quedó confirmado y tu cuenta de DataCleanboard para " + f.empresa + " está lista (" + f.id + ").\n\n" +
        "Descarga DataCleanboard aquí: " + WEB + "registro.html\n(entra con este correo y tu contraseña).\n\n" +
        "Si necesitas ayuda para instalarlo o cargar tus datos, responde este correo.\n\nEl equipo de DataCleanboard", { name: NEGOCIO });
    } catch (err) { /* sin cuota de correo */ }
  }
}
// acciones: confirmar (con el código), reenviar (otro código) y estado (¿ya confirmó en otro equipo?)
function confirmacion_(d) {
  const id = String(d.id || ""), f = id ? filas_().find(x => String(x.id) === id) : null;
  if (!f || !esCorreo_(f.correo)) return { ok: false, error: "cuenta" };
  if (d.accion === "estado") return { ok: true, confirmado: confirmado_(f) };
  if (confirmado_(f)) return { ok: true, confirmado: true };
  if (d.accion === "reenviar") {
    const mal = enviarCodigo_(f);
    return mal ? { ok: false, error: mal } : { ok: true };
  }
  const c = leerCodigo_(f), codigo = String(d.codigo || "").replace(/\D/g, "");
  if (!c.h || Date.now() > c.vence) return { ok: false, error: "codigo_vencido" };
  if (c.intentos >= CODIGO_INTENTOS) return { ok: false, error: "codigo_intentos" };
  if (huella_(codigo, c.sal) !== c.h) {
    c.intentos++;
    cambiar_(f._fila, { codigo: JSON.stringify(c) });
    return { ok: false, error: c.intentos >= CODIGO_INTENTOS ? "codigo_intentos" : "codigo" };
  }
  const cambios = { confirmado: true, codigo: "" };
  if (f.estado === "Correo sin confirmar") {
    const cobro = f.cobro_automatico === true || f.cobro_automatico === "TRUE";
    cambios.estado = cobro ? "Sin medio de pago" : "En prueba";      // sin cobro automático la prueba empieza sin tarjeta
    if (!cobro) cambios.fin_prueba = new Date(new Date(f.fecha || new Date()).getTime() + DIAS_PRUEBA * 864e5);
  }
  cambiar_(f._fila, cambios);
  Object.assign(f, cambios);
  avisarConfirmada_(f);
  return { ok: true, confirmado: true, cuenta: cuentaPublica_(f) };
}

function doPost(e) {
  const candado = LockService.getScriptLock();
  try {
    candado.waitLock(20000);
    const q = (e && e.parameter) || {};
    let d = {};
    try { d = JSON.parse((e && e.postData && e.postData.contents) || "{}"); } catch (err) { d = {}; }

    // Aviso (webhook) de Mercado Pago: ?type=payment&data.id=123 o {type:"payment", data:{id}} / {topic, resource}
    const tipoMp = String(q.type || q.topic || d.type || d.topic || "");
    if (/payment/.test(tipoMp) && !d.accion) {
      const id = q["data.id"] || q.id || (d.data && d.data.id) || String(d.resource || "").split("/").pop();
      return respuesta_(pagoMercadoPago_(id));
    }

    if (d._gotcha) return respuesta_({ ok: true });

    if (d.accion === "contacto") return respuesta_(contacto_(d));

    // El Panel cambia el estado o la nota de un contacto (Nuevo, Respondido, Es cliente, Descartado)
    if (d.accion === "contacto_estado") {
      if (!clavePanelOk_(d.clave)) return respuesta_({ ok: false, error: "clave_panel" });
      const h = hojaContactos_(), f = leer_(h).find(x => String(x.id) === String(d.id || ""));
      if (!f) return respuesta_({ ok: false, error: "contacto" });
      const cab = h.getRange(1, 1, 1, h.getLastColumn()).getValues()[0];
      if (d.estado != null) h.getRange(f._fila, cab.indexOf("estado") + 1).setValue(celda_(d.estado, 30));
      if (d.nota != null) h.getRange(f._fila, cab.indexOf("nota") + 1).setValue(celda_(d.nota, 500));
      return respuesta_({ ok: true });
    }

    // El Panel pide enviar un comprobante de un pago que registraste a mano (transferencia, PayPal, etc.)
    if (d.accion === "comprobante") {
      if (!clavePanelOk_(d.clave)) return respuesta_({ ok: false, error: "clave_panel" });
      if (!esCorreo_(d.correo)) return respuesta_({ ok: false, error: "correo" });
      const datos = Object.assign({}, d, { origen: "Panel" });
      delete datos.clave;
      return respuesta_({ ok: true, comprobante: enviarComprobante_(datos) });
    }

    // El Panel borra filas de la planilla (cuentas o pagos de prueba). Se borra la fila completa: no se puede deshacer.
    if (d.accion === "borrar") {
      if (!clavePanelOk_(d.clave)) return respuesta_({ ok: false, error: "clave_panel" });
      const esPago = d.hoja === "pagos", esContacto = d.hoja === "contactos";
      const h = esPago ? hojaPagos_() : esContacto ? hojaContactos_() : hoja_(), campo = esPago ? "comprobante" : "id";
      const ids = [].concat(d.ids || []).map(String).filter(Boolean);
      if (!ids.length) return respuesta_({ ok: false, error: "sin_ids" });
      const filas = (esPago || esContacto ? leer_(h) : filas_()).filter(f => ids.indexOf(String(f[campo])) >= 0).map(f => f._fila);
      filas.sort((a, b) => b - a).forEach(n => h.deleteRow(n));   // de abajo hacia arriba para no correr los números
      return respuesta_({ ok: true, borradas: filas.length });
    }

    if (["confirmar", "reenviar", "estado"].indexOf(d.accion) >= 0) return respuesta_(confirmacion_(d));

    const correo = texto_(d.correo, 120).toLowerCase();
    if (!esCorreo_(correo)) return respuesta_({ ok: false, error: "correo" });
    const ya = filas_().find(f => String(f.correo).toLowerCase() === correo);

    if (d.accion === "entrar") {
      if (!claveOk_(ya, d.clave)) return respuesta_({ ok: false, error: "clave" });
      cambiar_(ya._fila, { ultimo_ingreso: new Date() });
      // Si todavía no confirmó su correo, entra al paso de confirmar; se le manda un código si no tiene uno vigente
      const falta = !confirmado_(ya);
      const aviso = falta && !(leerCodigo_(ya).vence > Date.now()) ? enviarCodigo_(ya) : "";
      return respuesta_({ ok: true, cuenta: cuentaPublica_(ya), confirmar: falta, aviso_codigo: aviso });
    }

    // La persona volvió de la página de pago: se anota (y se comprueba en Mercado Pago si hay token)
    if (d.accion === "pago_registrado") {
      if (!ya || String(ya.id) !== String(d.id || "")) return respuesta_({ ok: false, error: "cuenta" });
      if (!confirmado_(ya)) return respuesta_({ ok: false, error: "sin_confirmar" });
      const sus = texto_(d.suscripcion, 80);
      if (sus && MP_ACCESS_TOKEN) {
        const pre = mpPreapproval_(sus);
        if (!pre || pre.error || ["authorized", "pending"].indexOf(pre.status) < 0) return respuesta_({ ok: false, error: "no_autorizada" });
      }
      cambiar_(ya._fila, { pago_registrado: true, suscripcion: celda_(sus, 80), estado: "En prueba",
                           fin_prueba: new Date(new Date(ya.fecha || new Date()).getTime() + DIAS_PRUEBA * 864e5) });
      if (AVISARME) {
        try { MailApp.sendEmail(Session.getEffectiveUser().getEmail(), "DataCleanboard: " + ya.empresa + " registró su medio de pago",
                                "Cuenta " + ya.id + " · plan " + ya.plan + " · suscripción " + (sus || "(sin número)")); } catch (err) { /* cuota */ }
      }
      return respuesta_({ ok: true });
    }

    // «Mi cuenta»: pausar, reanudar o eliminar (con la contraseña de la persona)
    if (["pausar", "reanudar", "eliminar"].indexOf(d.accion) >= 0) {
      if (!claveOk_(ya, d.clave)) return respuesta_({ ok: false, error: "clave" });
      const estadoMp = { pausar: "paused", reanudar: "authorized", eliminar: "cancelled" }[d.accion];
      // Primero se cambia la suscripción en Mercado Pago y se COMPRUEBA: si no se puede, la cuenta no se marca
      // como pausada o eliminada (para que nadie quede «Eliminada» y se le siga cobrando).
      let pendienteMp = false;
      if (ya.suscripcion) {
        if (!MP_ACCESS_TOKEN) pendienteMp = true;    // sin token no se puede detener desde aquí: te llega un aviso urgente
        else {
          const r = mpPreapproval_(String(ya.suscripcion), "put", { status: estadoMp });
          const leida = r && !r.error ? mpPreapproval_(String(ya.suscripcion)) : null;
          if (!leida || leida.error || leida.status !== estadoMp) {
            avisoUrgente_("no se pudo " + d.accion + " la suscripción en Mercado Pago", ya);
            return respuesta_({ ok: false, error: "mercado_pago" });
          }
        }
      }
      let estado = { pausar: "Pausada", reanudar: ya.pago_registrado === true || ya.pago_registrado === "TRUE" ? "Activa" : "En prueba",
                       eliminar: "Eliminada" }[d.accion];
      if (pendienteMp) {
        estado += " (falta " + { pausar: "pausar", reanudar: "reanudar", eliminar: "cancelar" }[d.accion] + " en Mercado Pago)";
        avisoUrgente_("debes " + { pausar: "pausar", reanudar: "reanudar", eliminar: "CANCELAR" }[d.accion] +
                      " a mano la suscripción en Mercado Pago (falta MP_ACCESS_TOKEN en el script)", ya);
      }
      const cambios = { estado: estado };
      if (d.accion === "eliminar") {               // se borran los datos de contacto (Ley 21.719): queda solo el registro
        ["nombre", "cargo", "correo", "telefono", "rut", "web", "ciudad", "uso", "clave", "codigo"].forEach(k => { cambios[k] = ""; });
        cambios.cobro_automatico = false;
      }
      cambiar_(ya._fila, cambios);
      if (AVISARME) {
        try { MailApp.sendEmail(Session.getEffectiveUser().getEmail(), "DataCleanboard: " + ya.empresa + " · cuenta " + estado.toLowerCase(),
                                "Cuenta " + ya.id + " · plan " + ya.plan + " · " + estado + (ya.suscripcion ? " · suscripción " + ya.suscripcion : "")); } catch (err) { /* cuota */ }
      }
      return respuesta_({ ok: true, estado: estado });
    }

    // accion = "crear"
    // Una cuenta que nunca confirmó su correo se puede volver a crear (por ejemplo, si la persona cerró la página)
    const sinConfirmar = !!ya && ya.estado === "Correo sin confirmar" && !confirmado_(ya);
    if (ya && !sinConfirmar) return respuesta_({ ok: false, error: "existe" });
    const obligatorios = ["empresa", "nombre", "telefono", "pais", "ciudad", "rubro"];
    if (obligatorios.some(k => !texto_(d[k]))) return respuesta_({ ok: false, error: "faltan" });
    if (d.acepta !== true) return respuesta_({ ok: false, error: "acepta" });
    // La aceptación del cobro automático la pide la web solo cuando hay enlaces de pago; aquí se anota lo que la persona marcó
    const clave = String(d.clave || "");
    if (clave && clave.length < 8) return respuesta_({ ok: false, error: "clave_corta" });
    const sal = Utilities.getUuid().replace(/-/g, "");
    const id = sinConfirmar ? String(ya.id) : "DL-" + Utilities.getUuid().slice(0, 8).toUpperCase();
    const fila = {
      id, fecha: new Date(), plan: celda_(d.plan || "prueba", 30), ciclo: celda_(d.ciclo, 20), empresa: celda_(d.empresa, 120),
      rut: celda_(d.rut, 30), rubro: celda_(d.rubro, 60), tamano: celda_(d.tamano, 30), pais: celda_(d.pais, 60),
      ciudad: celda_(d.ciudad, 60), web: celda_(d.web, 120), nombre: celda_(d.nombre, 80), cargo: celda_(d.cargo, 60),
      correo: celda_(correo, 120), telefono: celda_(d.telefono, 30), origen: celda_(d.origen, 60), uso: celda_(d.uso, 200),
      cobro_automatico: d.cobro_automatico === true, novedades: d.novedades === true, idioma: celda_(d.idioma, 5),
      estado: "Correo sin confirmar", ultimo_ingreso: "", pago_registrado: false, suscripcion: "",
      clave: clave ? sal + "$" + hash_(clave, sal) : "", tipo: celda_(d.tipo, 60), pais_codigo: celda_(d.pais_codigo, 2),
      moneda: celda_(d.moneda, 5), confirmado: false, codigo: sinConfirmar ? ya.codigo : ""
    };
    if (sinConfirmar) cambiar_(ya._fila, fila); else agregar_(hoja_(), fila);   // conserva el límite de envíos por día
    // Las descargas y la bienvenida vienen después de confirmar: ver confirmacion_()
    return respuesta_({ ok: true, id, confirmar: true, aviso_codigo: enviarCodigo_(filas_().find(f => f.id === id)) });
  } catch (err) {
    return respuesta_({ ok: false, error: err && err.message === "sin_correo" ? "correo" : "servidor" });
  } finally {
    try { candado.releaseLock(); } catch (e2) { /* nada */ }
  }
}

// El Panel de DataCleanboard pide la lista de cuentas, pagos y contactos: ...?accion=listar&clave=CLAVE_PANEL
function doGet(e) {
  const p = (e && e.parameter) || {};
  if (p.accion !== "listar") return respuesta_({ ok: true, servicio: "Cuentas DataCleanboard", version: 9, contactos: true, cobro_opcional: true });
  if (!clavePanelOk_(p.clave)) return respuesta_({ ok: false, error: "clave_panel" });
  return respuesta_({ ok: true, cuentas: filas_().map(publico_),
                      pagos: leer_(hojaPagos_()).map(fila_), contactos: leer_(hojaContactos_()).map(fila_) });
}
