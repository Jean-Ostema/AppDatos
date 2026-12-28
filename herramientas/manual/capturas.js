// Toma las 24 imágenes del manual con la app abierta en español, inglés o portugués y los datos de ejemplo.
//   node herramientas/manual/capturas.js en CARPETA http://localhost:8501     (y otra vez con pt y con es)
// Deja CARPETA/cap_en/N.png, con N = número de la imagen dentro del Word en español (imageN.jpg).
const {chromium}=require('playwright'),fs=require('fs');const L=process.argv[2],DEST=process.argv[3],URL_=process.argv[4]||'http://localhost:8501',loc={es:'es-CL',en:'en-US',pt:'pt-BR'}[L];const out=`${DEST}/cap_${L}`;fs.mkdirSync(out,{recursive:true});
const D=L=='es'?{}:JSON.parse(fs.readFileSync(`${__dirname}/../../modulos/traducciones/${L}.json`));
(async()=>{const b=await chromium.launch();const c=await b.newContext({viewport:{width:1440,height:900},locale:loc,deviceScaleFactor:1.5});const g=await c.newPage();
const idle=async(ms=900)=>{await g.waitForTimeout(500);await g.waitForFunction(()=>!document.querySelector('[data-testid=stStatusWidget]')&&!document.querySelector('[data-stale=true]'),null,{timeout:90000}).catch(()=>console.log('no idle'));await g.waitForTimeout(ms)};
const side=()=>g.locator('[data-testid=stSidebar]');
const ir=async es=>{const n=(D[es]||es).trim().replace(/\s+/g,' ');await side().locator('[role=radiogroup] label').filter({hasText:n}).first().click();await idle(1500);await g.evaluate(()=>{const m=document.querySelector('[data-testid=stMain]');m.scrollTop=0});await g.waitForTimeout(300)};
const foto=async(n,full)=>{await g.mouse.move(5,5);const sb=await side().boundingBox();const x=full?0:sb.x+sb.width;await g.screenshot({path:`${out}/${n}.png`,clip:{x,y:0,width:1440-x,height:900}});console.log(L,n)};
const baja=async(txt,dy=70)=>{const ok=await g.evaluate(([t,dy])=>{const m=document.querySelector('[data-testid=stMain]');const e=[...m.querySelectorAll('h1,h2,h3,h4,h5,summary,p,b,strong')].find(e=>e.innerText&&e.innerText.includes(t)&&e.offsetParent);if(!e)return false;m.scrollTop+=e.getBoundingClientRect().top-dy;return true},[txt,dy]);if(!ok)console.log('NO',txt);await idle(1200)};
await g.goto(URL_+'/?lang='+L);await g.waitForSelector('[data-testid=stSidebar] [role=radiogroup]',{timeout:60000});await idle(2000);
await foto('1',true);await foto('2');
await g.locator('[class*=st-key-ej_sales] button').click();await idle(4000);
// menú simple
await g.setViewportSize({width:1440,height:1000});await idle();{const s=await side().boundingBox();await g.screenshot({path:`${out}/16.png`,clip:{x:0,y:0,width:s.width,height:1000}})}
await g.setViewportSize({width:1440,height:900});
await side().locator('[class*=st-key-menu_completo] label').click();await idle(1500);
for(const [n,p] of [['3','📋  Ficha de los datos'],['4','🧹  Limpieza'],['5','🔧  Preparar columnas'],['6','🛡️  Revisión de calidad'],['7','🔎  Explorar columnas'],['8','💬  Pregúntale a tus datos'],['9','📈  Comparar periodos'],['10','📊  Dashboard'],['12','✅  Comprobar cifras'],['13','🔒  Seguridad'],['14','📄  Informe'],['15','⚙️  Plantillas y ajustes'],['18','💡  Preguntas clave'],['19','🔮  Pronóstico'],['20','🎯  Recomendaciones'],['21','📅  Cierre de mes']]){
 await ir(p);
 if(n=='8'){const i=g.locator('[class*=st-key-preg_] input').first();await i.fill({es:'¿Cuánto vendimos por línea de producto en 2004?',en:'How much did we sell by product line in 2004?',pt:'Quanto vendemos por linha de produto em 2004?'}[L]);await i.press('Enter');await idle(3000);await g.evaluate(()=>document.querySelector('[data-testid=stMain]').scrollTop=0)}
 await foto(n);
 if(n=='10'){await baja({es:'Gráficos automáticos',en:'Automatic charts',pt:'Gráficos automáticos'}[L]);await foto('17');await baja({es:'Mapa',en:'Map',pt:'Mapa'}[L]);await idle(3000);await foto('11')}
 if(n=='14'){await idle(1500);await baja({es:'Pronóstico',en:'Forecast',pt:'Previsão'}[L]);await foto('23')}
 }
await ir('📝  Requerimiento');await g.locator('[class*=st-key-req_ej_] button').click();await idle(3000);await g.evaluate(()=>document.querySelector('[data-testid=stMain]').scrollTop=0);await foto('24');
await ir('🏠  Inicio');await g.locator('[class*=st-key-ej_RCV] button').click();await idle(4000);await ir('🇨🇱  Chile: RUT, UF y SII');await foto('22');
await b.close()})().catch(e=>{console.log('ERR',e.message.slice(0,600));process.exit(1)})
