/**
 * Cuentas de DataLab en una planilla de Google (gratis, en tu propia cuenta de Google).
 *
 * Qué hace:
 *  - Recibe cada cuenta que se crea en la página web (registro.html) y la anota en la hoja «Cuentas».
 *  - Guarda la contraseña protegida (con «sal» y miles de vueltas de SHA-256): nadie, ni tú, puede leerla.
 *  - Permite que la persona «entre» con su correo y contraseña desde otro computador o navegador.
 *  - Te manda un correo por cada cuenta nueva y (opcional) le manda a la persona un correo de bienvenida.
 *  - Le entrega al Panel de DataLab la lista de cuentas, solo si el Panel envía la CLAVE_PANEL de abajo.
 *
 * Cómo se instala (5 minutos, una sola vez):
 *  1. Crea una planilla nueva en https://sheets.google.com (por ejemplo «Cuentas DataLab»).
 *  2. Menú Extensiones → Apps Script. Borra lo que aparece y pega TODO este archivo.
 *  3. Cambia CLAVE_PANEL por una frase larga que solo tú conozcas (la misma se pega en el Panel).
 *  4. Pulsa Implementar → Nueva implementación → tipo «Aplicación web».
 *     Ejecutar como: «Yo».  Quién tiene acceso: «Cualquier persona».  Pulsa Implementar y autoriza.
 *  5. Copia la «URL de la aplicación web» (termina en /exec) y pégala en el Panel → «Datos, precios y contacto»
 *     → «Cuentas de la página web». Guarda y publica.
 * Si cambias este código, vuelve a Implementar → Gestionar implementaciones → editar → «Nueva versión».
 */
const CLAVE_PANEL = "CAMBIA-ESTA-FRASE-POR-UNA-LARGA-Y-SECRETA";
const AVISARME = true;            // te llega un correo por cada cuenta nueva
const BIENVENIDA = true;          // la persona recibe un correo de bienvenida con los enlaces de descarga
const WEB = "https://jean-ostema.github.io/AppDatos/";
const HOJA = "Cuentas";
// Si el script NO se creó desde la planilla (Extensiones → Apps Script), pega aquí el ID de la planilla:
// es la parte de su dirección entre /d/ y /edit.
const ID_PLANILLA = "";
const COLUMNAS = ["id", "fecha", "plan", "ciclo", "empresa", "rut", "rubro", "tamano", "pais", "ciudad", "web",
                  "nombre", "cargo", "correo", "telefono", "origen", "uso", "cobro_automatico", "novedades",
                  "idioma", "estado", "ultimo_ingreso", "clave"];
const VUELTAS = 2000;

function hoja_() {
  const libro = ID_PLANILLA ? SpreadsheetApp.openById(ID_PLANILLA) : SpreadsheetApp.getActiveSpreadsheet();
  let h = libro.getSheetByName(HOJA);
  if (!h) { h = libro.insertSheet(HOJA); }
  if (h.getLastRow() === 0) { h.appendRow(COLUMNAS); h.setFrozenRows(1); }
  return h;
}
function respuesta_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
function texto_(v, max) { return String(v == null ? "" : v).replace(/[\r\n\t]+/g, " ").trim().slice(0, max || 200); }
// Evita que una celda que empieza con = + - @ se ejecute como fórmula en la planilla
function celda_(v, max) { const t = texto_(v, max); return /^[=+\-@]/.test(t) ? "'" + t : t; }
function hash_(clave, sal) {
  let b = Utilities.newBlob(sal + ":" + clave).getBytes();
  for (let i = 0; i < VUELTAS; i++) b = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, b.concat(Utilities.newBlob(sal).getBytes()));
  return Utilities.base64Encode(b);
}
function filas_() {
  const h = hoja_(), datos = h.getDataRange().getValues(), cab = datos.shift();
  return datos.map((f, i) => { const o = { _fila: i + 2 }; cab.forEach((c, j) => { o[c] = f[j]; }); return o; });
}
function publico_(o) { const c = Object.assign({}, o); delete c.clave; delete c._fila; return c; }

function doPost(e) {
  const candado = LockService.getScriptLock();
  try {
    candado.waitLock(10000);
    const d = JSON.parse((e && e.postData && e.postData.contents) || "{}");
    if (d._gotcha) return respuesta_({ ok: true });
    const correo = texto_(d.correo, 120).toLowerCase();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(correo)) return respuesta_({ ok: false, error: "correo" });
    const existentes = filas_(), ya = existentes.find(f => String(f.correo).toLowerCase() === correo);

    if (d.accion === "entrar") {
      if (!ya || !ya.clave) return respuesta_({ ok: false, error: "clave" });
      const [sal, h] = String(ya.clave).split("$");
      if (hash_(String(d.clave || ""), sal) !== h) return respuesta_({ ok: false, error: "clave" });
      hoja_().getRange(ya._fila, COLUMNAS.indexOf("ultimo_ingreso") + 1).setValue(new Date());
      return respuesta_({ ok: true, cuenta: { id: ya.id, empresa: ya.empresa, nombre: ya.nombre, correo: ya.correo,
                                               telefono: ya.telefono, plan: ya.plan, ciclo: ya.ciclo,
                                               cobro_automatico: ya.cobro_automatico === true || ya.cobro_automatico === "TRUE" } });
    }

    // accion = "crear"
    if (ya) return respuesta_({ ok: false, error: "existe" });
    const obligatorios = ["empresa", "nombre", "telefono", "pais", "ciudad", "rubro", "tamano"];
    if (obligatorios.some(k => !texto_(d[k]))) return respuesta_({ ok: false, error: "faltan" });
    if (d.acepta !== true) return respuesta_({ ok: false, error: "acepta" });
    const clave = String(d.clave || "");
    if (clave && clave.length < 8) return respuesta_({ ok: false, error: "clave_corta" });
    const sal = Utilities.getUuid().replace(/-/g, "");
    const id = "DL-" + Utilities.getUuid().slice(0, 8).toUpperCase();
    const fila = {
      id, fecha: new Date(), plan: celda_(d.plan || "prueba", 30), ciclo: celda_(d.ciclo, 20), empresa: celda_(d.empresa, 120),
      rut: celda_(d.rut, 30), rubro: celda_(d.rubro, 60), tamano: celda_(d.tamano, 30), pais: celda_(d.pais, 60),
      ciudad: celda_(d.ciudad, 60), web: celda_(d.web, 120), nombre: celda_(d.nombre, 80), cargo: celda_(d.cargo, 60),
      correo: celda_(correo, 120), telefono: celda_(d.telefono, 30), origen: celda_(d.origen, 60), uso: celda_(d.uso, 200),
      cobro_automatico: d.cobro_automatico === true, novedades: d.novedades === true, idioma: celda_(d.idioma, 5),
      estado: d.plan && d.plan !== "prueba" ? "Quiere contratar" : "En prueba", ultimo_ingreso: "",
      clave: clave ? sal + "$" + hash_(clave, sal) : ""
    };
    hoja_().appendRow(COLUMNAS.map(c => fila[c]));
    if (AVISARME) {
      try {
        MailApp.sendEmail(Session.getEffectiveUser().getEmail(), "Nueva cuenta DataLab: " + fila.empresa + " (" + fila.plan + ")",
          ["empresa", "plan", "ciclo", "nombre", "cargo", "correo", "telefono", "rubro", "tamano", "ciudad", "pais", "uso", "cobro_automatico"]
            .map(k => k + ": " + fila[k]).join("\n"));
      } catch (err) { /* sin cuota de correo: la cuenta igual queda en la planilla */ }
    }
    if (BIENVENIDA) {
      try {
        MailApp.sendEmail(correo, "Bienvenido a DataLab, " + fila.nombre.split(" ")[0],
          "Hola " + fila.nombre + ",\n\nTu cuenta de DataLab para " + fila.empresa + " está lista (" + id + ").\n\n" +
          "Descarga DataLab aquí: " + WEB + "registro.html\n(entra con este correo y tu contraseña).\n\n" +
          "Si necesitas ayuda para instalarlo o cargar tus datos, responde este correo.\n\nEl equipo de DataLab");
      } catch (err) { /* sin cuota de correo */ }
    }
    return respuesta_({ ok: true, id });
  } catch (err) {
    return respuesta_({ ok: false, error: "servidor" });
  } finally {
    try { candado.releaseLock(); } catch (e2) { /* nada */ }
  }
}

// El Panel de DataLab pide la lista de cuentas: ...?accion=listar&clave=CLAVE_PANEL
function doGet(e) {
  const p = (e && e.parameter) || {};
  if (p.accion !== "listar") return respuesta_({ ok: true, servicio: "Cuentas DataLab" });
  if (!CLAVE_PANEL || CLAVE_PANEL.indexOf("CAMBIA-ESTA") === 0 || p.clave !== CLAVE_PANEL) return respuesta_({ ok: false, error: "clave_panel" });
  return respuesta_({ ok: true, cuentas: filas_().map(publico_) });
}
