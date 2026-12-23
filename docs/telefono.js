// DataCleanboard en el teléfono: muestra la sección «Usa DataCleanboard en tu teléfono» cuando hay app en línea (producto.json →
// app_en_linea), ofrece instalarla como app (Android: botón; iPhone: Compartir → Agregar a inicio) y, a quien entra
// desde un celular (por ejemplo desde un artículo compartido en LinkedIn), le cambia «Descargar para Windows» por
// «Instalar en tu teléfono». Usa T, t, P y dibujar() de index.html.
Object.assign(T.en, {
  tel_titulo:"Use DataCleanboard on your phone", tel_sub:"See your data, your dashboard and your report on your phone, wherever you are. It installs from this page, without going through the app store, and takes up almost no space.",
  tel1:"Android (Chrome)", tel1d:"Tap “Install DataCleanboard” below. If it doesn't show up, open Chrome's ⋮ menu and choose “Install app” or “Add to Home screen”.",
  tel2:"iPhone and iPad (Safari)", tel2d:"Open DataCleanboard on your phone, tap Share ⬆ and then “Add to Home Screen”. The icon sits next to your other apps.",
  tel3:"Open it from the icon", tel3d:"It opens full screen, like any app: load your file, it cleans itself and you see your dashboard. Always up to date.",
  tel_instalar:"📲 Install DataCleanboard", tel_abrir:"📱 Open DataCleanboard on the phone", tel_compartir:"📩 Send the link to my phone",
  tel_nota:"On the phone DataCleanboard works online: your files are processed on DataCleanboard's server instead of on your device, and data rows are never sent to an AI. If you prefer nothing to leave your computer, use the Windows or Mac version, which works offline.",
  btn_tel:"📱 Install on your phone", tel_msj:"DataCleanboard on my phone:", tel_copiado:"✓ Link copied" });
Object.assign(T.pt, {
  tel_titulo:"Use o DataCleanboard no celular", tel_sub:"Veja seus dados, seu dashboard e seu relatório no celular, onde estiver. Instala a partir desta página, sem passar pela loja de apps, e quase não ocupa espaço.",
  tel1:"Android (Chrome)", tel1d:"Toque em “Instalar DataCleanboard” aqui embaixo. Se não aparecer, abra o menu ⋮ do Chrome e escolha “Instalar app” ou “Adicionar à tela inicial”.",
  tel2:"iPhone e iPad (Safari)", tel2d:"Abra o DataCleanboard no celular, toque em Compartilhar ⬆ e depois em “Adicionar à Tela de Início”. O ícone fica junto aos seus outros apps.",
  tel3:"Abra pelo ícone", tel3d:"Abre em tela cheia, como qualquer app: carregue seu arquivo, ele se limpa sozinho e você vê seu dashboard. Sempre atualizado.",
  tel_instalar:"📲 Instalar DataCleanboard", tel_abrir:"📱 Abrir o DataCleanboard no celular", tel_compartir:"📩 Enviar o link para o meu celular",
  tel_nota:"No celular o DataCleanboard funciona on-line: seus arquivos são processados no servidor do DataCleanboard e não no seu aparelho, e nunca se enviam linhas de dados a uma IA. Se prefere que nada saia do seu computador, use a versão para Windows ou Mac, que funciona sem internet.",
  btn_tel:"📱 Instalar no celular", tel_msj:"DataCleanboard no meu celular:", tel_copiado:"✓ Link copiado" });
Object.assign(T.es, { btn_tel:"📱 Instalar en tu teléfono", tel_msj:"DataCleanboard en mi teléfono:", tel_copiado:"✓ Enlace copiado" });

const TEL = {
  // Celular o tablet: pantalla táctil y angosta, o un navegador que se presenta como móvil
  movil: /android|iphone|ipad|ipod|mobile/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1)
         || (matchMedia("(pointer:coarse)").matches && Math.min(screen.width, screen.height) < 820),
  aviso: null,
  instalada: matchMedia("(display-mode: standalone)").matches || navigator.standalone === true
};
function telefonoActivo() { return !!(P && enlaceSeguro(P.app_en_linea)); }

function dibujarTelefono() {
  const activo = telefonoActivo();
  document.getElementById("telefono").hidden = !activo;
  document.getElementById("tel-instalar").hidden = !(activo && TEL.aviso);
  if (!activo) {
    if (location.hash === "#telefono") document.getElementById("descargar").scrollIntoView();   // enlaces viejos o de artículos
    return;
  }
  if (location.hash === "#telefono" && !dibujarTelefono.listo) { dibujarTelefono.listo = true; document.getElementById("telefono").scrollIntoView(); }
  if (!TEL.movil) return;
  // Desde el celular, el botón principal lleva a instalar en el teléfono (el .exe o el .dmg no sirven ahí)
  document.querySelectorAll(".hero .enlace-descarga, .llamado .enlace-descarga").forEach(a => { a.textContent = t("btn_tel"); a.href = "#telefono"; });
  document.querySelectorAll('.hero a[href="#mac"]').forEach(a => { a.hidden = true; });
}

window.addEventListener("beforeinstallprompt", ev => { ev.preventDefault(); TEL.aviso = ev; dibujarTelefono(); });
window.addEventListener("appinstalled", () => { TEL.aviso = null; dibujarTelefono(); });
document.getElementById("tel-instalar").addEventListener("click", async () => {
  if (!TEL.aviso) return;
  TEL.aviso.prompt();
  try { const r = await TEL.aviso.userChoice; if (r && r.outcome === "accepted") location.href = "app/"; } catch (e) {}
  TEL.aviso = null; dibujarTelefono();
});
document.getElementById("tel-compartir").addEventListener("click", async ev => {
  const b = ev.currentTarget, url = new URL("app/", location.href).toString(), texto = t("tel_msj");
  if (navigator.share) { try { await navigator.share({ title: "DataCleanboard", text: texto, url }); return; } catch (e) { if (e && e.name === "AbortError") return; } }
  // En el computador: WhatsApp Web con el enlace listo para mandárselo a uno mismo, y además lo deja copiado
  try { await navigator.clipboard.writeText(url); b.textContent = t("tel_copiado"); } catch (e) {}
  window.open("https://wa.me/?text=" + encodeURIComponent(texto + " " + url), "_blank", "noopener");
});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
if (P) dibujar();
