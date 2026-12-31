# DataCleanboard · Analiza tus datos

> **Nombre anterior: DataLab.** Estos nombres internos se conservan a propósito para no perder datos ni enlaces de los clientes:
> las carpetas `~/.datalab`, `%APPDATA%\DataLab` y `Application Support/DataLab`, las variables `DATALAB_*`, las cookies
> `datalab_*` y el `AppId` del instalador. Cada versión publica también una copia con el nombre `DataLab_…` para los enlaces antiguos.

Aplicación de escritorio (Python + Streamlit) para **cargar archivos o una base de datos**, **limpiarlos automáticamente**
(faltantes, duplicados, tipos, espacios), **transformarlos**, **hacer consultas**, generar un **informe ejecutivo** y ver un **dashboard**.
Los datos se procesan solo en tu computador: no se envían a ningún servidor.

## Novedades de la versión 2.0 (para vender a empresas)

| Qué | Dónde |
|---|---|
| 🔮 **Pronóstico** de los próximos meses con rango probable y confiabilidad (elige solo el método que mejor acierta) | Página «Pronóstico», Dashboard e Informe |
| 🎯 **Recomendaciones para vender más**: por qué, qué hacer, cuánto podría aportar y cuándo; se descargan en PDF, Word o Markdown | Página «Recomendaciones» e Informe |
| 🚨 **Alertas en lenguaje simple** (bajas, clientes que dejaron de comprar, dependencia de un cliente, montos raros, calidad) | Dashboard, Cierre de mes e Informe |
| 📅 **Cierre de mes en 5 minutos**: total verificado, comparación, quién sube y baja, alertas, pronóstico y paquete ZIP (PDF + Excel + dashboard + recomendaciones) | Página «Cierre de mes» |
| ✔ **Sello «cifra verificada»**: cada cifra clave se calcula con la app y con SQL de control; lleva código de verificación | Informe (Word, PDF, PowerPoint), Cierre, Dashboard |
| 🇨🇱 **Chile**: RUT (dígito verificador), pesos y UF del día, 16 regiones, revisión del Registro de Compras y Ventas del SII | Página «Chile: RUT, UF y SII» |
| 📤 **Dashboard en un solo archivo HTML**: se abre sin internet, sin instalar nada y sin licencias | Botón arriba del Dashboard |
| 🧭 **Menú simple** con nombres claros; las herramientas avanzadas aparecen con «Ver todas las herramientas» | Barra lateral |
| 💾 **Instalador de un clic para Windows** (trae Python incluido) | `instalador/` y GitHub Actions → «Instalador de Windows» |
| 🍎 **Instalador para Mac** (Apple Silicon e Intel, trae Python incluido) | `instalador/mac/` y GitHub Actions → «Instalador de Mac» |

## Funciones para empresas

| Qué | Dónde |
|---|---|
| 👥 **Cuentas de usuario con contraseña**: cada persona ve solo sus datos, conexiones y envíos | Página «Usuarios y accesos» |
| 🗄️ **Bases de datos que se actualizan solas** (PostgreSQL, MySQL, SQL Server, SQLite): el dashboard y el informe se refrescan cada hora, cada 6 horas o cada día, sin volver a cargar nada | Inicio → «Conectar una base de datos» |
| 🔗 **Unir varias tablas** (como las relaciones de Power BI): la app sugiere la columna en común y une 2 a 7 tablas en cadena | Preparar columnas → Tabla nueva → «Unir tablas» |
| 📬 **Envío automático del informe por correo** cada día, semana o mes, en PDF, Word, PowerPoint o Excel | Página «Envío automático» |

### Cuentas de usuario

- Mientras no exista ninguna cuenta, DataCleanboard se abre directo, como siempre.
- En **👥 Usuarios y accesos** se crea la cuenta del administrador. Desde ese momento la app pide usuario y contraseña.
  Lo que estaba abierto queda guardado en la cuenta del administrador.
- El administrador crea las cuentas del equipo (rol *Usuario* o *Administrador*), asigna contraseñas nuevas, desactiva o
  elimina cuentas. Siempre queda al menos un administrador.
- Cada cuenta guarda aparte sus datos, limpieza, dashboard, conexiones y envíos. Al volver a entrar, todo está como lo dejó.

### 💾 Tus datasets guardados

- Cada dataset que cargas queda guardado solo y se vuelve a guardar cuando cambia (limpieza, transformación, actualización).
- No se borra al recargar la página ni al **actualizar DataCleanboard**: vive en la carpeta de datos (`%USERPROFILE%\.datalab\biblioteca`),
  fuera de la carpeta de la aplicación. Si no hay nada abierto, DataCleanboard vuelve a abrir tus últimos datasets.
- En **Inicio → 💾 Tus datasets guardados** puedes abrir varios a la vez, verlos o **🗑️ Eliminar** uno para subir otro.
  «Cerrar» en una tarjeta solo lo cierra en pantalla; sigue guardado.
- Cada cuenta (o cada navegador, si no hay cuentas) ve solo sus datasets. Con una cuenta, los ves igual desde otro
  equipo o desde el teléfono. En la app en línea, `DATALAB_DATOS` debe apuntar a un disco que no se borre al reiniciar.
- Seguridad: las contraseñas se guardan como huella PBKDF2-SHA256 con sal (nunca en texto); 5 intentos fallidos
  bloquean la cuenta 5 minutos; el ingreso se recuerda 7 días en ese navegador o hasta pulsar «Salir».
- Los archivos están en la carpeta de DataCleanboard: `%USERPROFILE%\.datalab` en Windows (o la variable `DATALAB_DATOS`).
  Para la app en línea, apunta `DATALAB_DATOS` a un disco que no se borre al reiniciar.

### Envío automático por correo

1. Configura el correo que envía (Gmail, Outlook, Office 365, Yahoo u otro servidor SMTP). En Gmail y Outlook se usa una
   **contraseña de aplicación**, no la contraseña normal.
2. Programa el envío: tabla, destinatarios, cada día / semana / mes, hora y formatos.
3. Mientras DataCleanboard esté abierto, revisa cada 30 segundos si toca enviar. Si el computador estaba apagado a esa hora,
   envía apenas se vuelva a abrir. Antes de enviar, actualiza la tabla si está conectada a la nube o a una base de datos.
   Si falla (sin internet, clave mala), lo explica en la página y reintenta en una hora.

## Instalador de un clic (Windows, sin Python)

El instalador `DataCleanboard_Instalador.exe` se arma solo en GitHub Actions (flujo «Instalador de Windows»): descarga el Python
oficial embebido, instala las librerías de `requirements.txt` y empaqueta todo con Inno Setup. Se descarga desde la pestaña
**Actions** (artefacto) o, al publicar una etiqueta `v2.0.0`, desde **Releases**. Instala para el usuario actual (no pide
permisos de administrador), crea el ícono en el escritorio y en el menú Inicio, y se desinstala desde Configuración → Aplicaciones.

Cada vez que se arma, el flujo **lo prueba en un Windows real**: lo instala en silencio, abre DataCleanboard, comprueba que la
app responde y dibuja la página de inicio sin errores, y lo desinstala.

**Enlace fijo de descarga** (siempre apunta a la última versión publicada):
https://github.com/jean-ostema/appdatos/releases/latest/download/DataCleanboard_Instalador.exe

**Publicar una versión:** cambia `version` en `docs/producto.json`, escribe las novedades en `docs/novedades.md` y crea la
etiqueta con el mismo número (por ejemplo `v2.0.0`). El flujo arma, prueba y publica el instalador en Releases.
Los enlaces de la web pasan a la versión nueva solo cuando están listos los tres instaladores (Windows, Mac Apple Silicon y
Mac Intel); mientras tanto siguen entregando la anterior (`instalador/publicar.sh`).

## Instalador para Mac (sin Python)

El flujo «Instalador de Mac» de GitHub Actions arma dos instaladores, uno por tipo de Mac, con `instalador/mac/preparar_mac.sh`:

- `DataCleanboard_Mac_AppleSilicon.dmg` para Mac con chip Apple (M1, M2, M3, M4…).
- `DataCleanboard_Mac_Intel.dmg` para Mac con procesador Intel.

Cada uno trae `DataCleanboard.app` con su propio Python (python-build-standalone 3.13) y las librerías de `requirements.txt`.
La persona abre el .dmg y arrastra DataCleanboard a Aplicaciones. Al abrir DataCleanboard se abre una ventana de Terminal y el navegador
en `http://127.0.0.1:8501`; para cerrar DataCleanboard se cierra esa ventana. La app se copia a
`~/Library/Application Support/DataLab/app` (ahí quedan plantillas y registros) y la licencia queda en `~/.datalab`, así
que contratar y activar la clave funciona igual que en Windows. Requisitos: macOS 12 o superior.

Cada vez que se arma, el flujo **lo prueba en un Mac real de cada tipo**: monta el .dmg, copia DataCleanboard a Aplicaciones, lo abre,
comprueba que la app responde y dibuja la página de inicio sin errores. Corre al publicar una versión y cuando cambia el
instalador. Si aparece «Cancelled» sin ningún paso, GitHub no tuvo un Mac libre en 15 minutos: no es un error de la app. Al
publicar, `reintentar_mac.yml` lo vuelve a pedir solo (hasta 5 intentos).

**Sin firma de Apple (por ahora):** la primera vez el Mac dice que no puede verificar DataCleanboard. La persona va a Ajustes del
Sistema → Privacidad y seguridad → «Abrir igualmente» (en macOS 14 o anterior: clic derecho → Abrir). El .dmg trae un
`Léeme.txt` con estos pasos. Para que abra sin aviso hace falta la cuenta Apple Developer (99 USD al año) y agregar la
firma y la notarización al flujo.

**Enlaces fijos de descarga** (se publican junto al de Windows al crear la etiqueta `v…`):
https://github.com/jean-ostema/appdatos/releases/latest/download/DataCleanboard_Mac_AppleSilicon.dmg
https://github.com/jean-ostema/appdatos/releases/latest/download/DataCleanboard_Mac_Intel.dmg

## Cómo abrirla

1. Instala Python 3.12 o superior desde python.org (en Windows marca **"Add python.exe to PATH"**).
2. Descomprime la carpeta `AppDatos` donde quieras.
3. Doble clic en el lanzador:
   - **Windows:** `iniciar.bat`
   - **Mac:** `iniciar.command` (la primera vez: clic derecho → Abrir).
4. La primera vez tarda unos minutos porque instala las librerías. Luego se abre el navegador en `http://localhost:8501`.
   Si Streamlit pide un email, déjalo vacío y presiona Enter.
5. Para cerrar la app, cierra la ventana negra del lanzador.

## Qué hace cada página

| Página | Qué hace |
|---|---|
| 🔧 Transformar | Después de limpiar: columnas calculadas (operación entre columnas o fórmula), filtros sin código, partes de la fecha (año, trimestre, mes, día de la semana…), tramos de un número, agrupar o renombrar categorías, mayúsculas/tildes, dividir columnas, renombrar, quitar y cambiar tipo. Con vista previa, orden editable y pasos que se guardan en la plantilla. También crea **tablas nuevas**: resumir (agrupar y calcular), unir dos tablas y apilar archivos (por ejemplo, los de cada mes). |
| 🛡️ Validación | Antes de entregar: columnas obligatorias, fechas imposibles o futuras, montos negativos, cantidad × precio ≠ total, claves repetidas, columnas incompletas, valores reemplazados, valores extremos. Veredicto **Apto / Apto con observaciones / No apto** y puntaje de confianza 0-100. |
| 📈 Comparar periodos | Mes, trimestre o año contra el anterior o el mismo periodo del año pasado, con la variación explicada por segmento. |
| ⚙️ Plantillas y ajustes | Guarda reglas de limpieza, columnas obligatorias, segmento, contexto y métricas oficiales por tipo de archivo: el mismo reporte sale igual cada mes. Configuración opcional de IA. |
| 🏠 Inicio y carga | Dos formas de cargar: **un archivo de tu computador** o **un archivo en la nube** que se actualiza solo (ver abajo). Zona grande para arrastrar archivos (CSV, Excel con todas sus hojas, JSON, Parquet, SQLite). Puedes agregar más archivos cuando quieras. Conexión a PostgreSQL, MySQL, SQL Server o SQLite. Datos de ejemplo. |
| 📋 Detalles del dataset | La «ficha» de cada tabla: descripción, fuente, licencia, dueño, frecuencia, qué representa cada fila, limitaciones; tamaño, periodo, completitud y datos personales (calculados); **diccionario de datos** con descripción, tipo, rol, ejemplo, distintos, faltantes y rango por columna; y el recorrido carga → limpieza → transformación. Descarga en Excel o Markdown. |
| 🧹 Limpieza | Bitácora de todo lo que se corrigió y reglas editables: duplicados (fila completa o por columnas clave), faltantes (mediana, promedio, cero, moda, «Sin dato», valor anterior o eliminar fila), por tipo y por columna. Descarga los datos limpios en CSV o Excel. |
| 🔎 Explorar | Vista de columnas al estilo Kaggle: Detalle (tarjetas con histograma), Compacto (tabla resumen + 20 filas) y Columna (estadísticas). |
| 💡 Preguntas clave | Al cargar un archivo, la app **propone sola las preguntas de negocio** que ese dataset puede responder (panorama, dónde está el valor, concentración y riesgo, tendencia, relaciones y alertas), las **responde** con gráfico y tabla, explica **para qué sirve** cada una y deja elegir cuáles van al informe. También puedes **agregar tus propias preguntas**. |
| 💬 Consultas | **Preguntas en español** («¿cuánto vendimos por categoría en 2025?») convertidas a SQL, constructor sin código (cálculo, agrupar, filtrar, evolución en el tiempo), editor SQL de solo lectura sobre todas las tablas y modelo semántico con métricas oficiales (fórmula, regla, dueño y versión). |
| 📄 Informe | Resumen ejecutivo automático: métricas, hallazgos (Contexto, Fortaleza, Oportunidad, Riesgo), comparación entre periodos, tabla de métricas, perfil de segmentos, validación y recomendaciones. Descarga en **Word, PDF** (con portada y gráficos) o Markdown. |
| ✅ Verificación | Las 3 preguntas de verificación: cifra de la herramienta frente a una **cifra de control con SQL escrito a mano (sin IA)**, con ✔/✘ y sello (métrica, filtros, fuente, dueño, versión). Además el experimento del Lab 3: **A con modelo semántico** vs **B sin modelo semántico**, con **% de acierto**, cómo entendió cada pregunta (métrica · filtros) y el **tipo de error** (métrica, filtro o cálculo). Trae las **baterías de los Labs 2 y 3** listas para cargar; «SIN RESPUESTA» como control comprueba que la app se niegue. Exporta la evidencia en JSON y la tabla de resultados en CSV. **Comparar modelos de IA:** corre las mismas preguntas con dos modelos y con las reglas locales y muestra % de acierto y tiempo de cada uno. |
| 🔒 Controles de riesgo | Cómo la herramienta controla los 6 riesgos (datos personales, exactitud, seguridad, sesgo, proveedor, responsables), con evidencia calculada en vivo: **prueba de seguridad** (DELETE/DROP/UPDATE e inyección de instrucciones), columnas personales que nunca salen hacia la IA y resultado de la verificación. |
| 📊 Dashboard | Resumen de todos los archivos y, para el que elijas: KPIs, dona por segmento, promedios por segmento, histograma, η², matriz de correlación, dispersión con tendencia, evolución mensual y calidad por columna. **Mapa de ventas** si los datos traen país, estado de EE. UU. o latitud/longitud (ver abajo). |

## Requerimiento del jefe: «Automático» o «Automático según el requerimiento»

Después de cargar el dataset, la página **📝 Requerimiento** recibe lo que pidió el jefe: se sube el archivo (Word `.docx`,
PDF o `.txt`) o se escribe y edita en el cuadro. Hay dos modos, y los dos son automáticos:

- **⚡ Automático:** el flujo de siempre. La app limpia, analiza y arma sola el dashboard y el informe completos.
- **📝 Automático según el requerimiento:** la app lee el pedido y arma sola solo lo que se pide.

Apenas se carga o se edita el requerimiento aparece la lista de lo que hay que hacer, ya resuelta con los datos:

- **Limpieza pedida:** «eliminar duplicados», «no eliminar duplicados», «rellenar faltantes con cero / promedio / mediana»,
  «eliminar filas con faltantes», «dejar los faltantes en blanco», «quitar datos personales». Se aplica sobre las reglas
  automáticas y se deshace al volver a «Automático».
- **Preguntas e indicadores:** cada línea se responde con el mismo motor de «Pregúntale a tus datos» (reglas en español o IA,
  si está configurada). Un resultado de un solo número es un indicador (tarjeta); los demás llevan tabla, consulta SQL y gráfico.
  Los saludos y frases de contexto no se toman como tareas, y si una línea nombra un grupo que no existe en los datos
  («por región») se avisa en vez de inventar la respuesta. Los pedidos de borrar o modificar datos no se ejecutan.
- **Gráficos:** el tipo se deduce de la pregunta (meses → líneas, top N → barras) o del pedido («gráfico de torta», «barras»,
  «línea») y se puede cambiar en la misma tarjeta.
- **Dashboard:** en modo requerimiento muestra arriba solo los indicadores y gráficos pedidos (los automáticos quedan detrás
  de un interruptor) y el archivo `.html` descargable lleva esos mismos gráficos.
- **Informe:** el «Informe del requerimiento» (Word, PDF, PowerPoint y Excel de datos limpios) lleva el pedido, la limpieza
  aplicada, cada respuesta con su tabla y gráfico, y lo que no se pudo resolver. La página «Informe» usa solo las preguntas
  del requerimiento. Se resalta el formato que pidió el jefe.

El requerimiento y el modo se guardan con el proyecto y en «Tus datasets guardados».

## Reglas de limpieza (en este orden)

1. Encabezados: quita espacios sobrantes (`"Proline "` → `"Proline"`), nombres vacíos o repetidos.
2. Celdas de texto: quita espacios sobrantes; las celdas vacías pasan a faltante.
3. Elimina filas y columnas totalmente vacías.
4. Tipos: detecta números (punto o coma decimal, separador de miles, `$` y `%`) y fechas.
5. Elimina duplicados **antes** de reemplazar faltantes, para no crear duplicados falsos.
6. Reemplaza faltantes: números con la mediana y texto con la moda (configurable).

`"NA"` **no** se trata como faltante, porque en muchos datos significa Norteamérica (lección del modelo semántico).

## Fórmulas (iguales a las del Lab 1)

Desviación estándar muestral (n-1) · atípicos con regla IQR (Q1 − 1,5·IQR, Q3 + 1,5·IQR) · η² = SS entre / SS total ·
Pearson con |r| ≥ 0,7 · CV = desviación / promedio · asimetría > 1.
Índice de calidad = 100 × (0,5·completitud + 0,25·(1 − % duplicados) + 0,25·(1 − % atípicos)), sobre los datos originales.

### Verificación con el Wine dataset (tabla 2.4 del Lab 1)

| Hallazgo | Valor esperado | La app |
|---|---|---|
| Completitud y duplicados | 100% · 0 | ✅ |
| Segmento más grande / más pequeño | class 2 con 71 (39,9%) / class 3 con 48 (27,0%) | ✅ |
| Mayor η² | Flavanoids 0,73 · Proline 0,70 · OD280 0,68 · Alcohol 0,61 | ✅ |
| Flavanoids promedio | global 2,03 (mediana 2,135) · class 1: 2,98 · 2: 2,08 · 3: 0,78 | ✅ |
| Correlaciones \|r\| ≥ 0,7 | Total phenols–Flavanoids 0,86 · Flavanoids–OD280 0,79 | ✅ |
| Más volátil / más estable | Flavanoids (CV 49,2%) / Alcohol (CV 6,2%) | ✅ |
| Atípicos (IQR) | 7 de 13 métricas, 21 valores (0,9%) | ✅ |
| Asimetría > 1 | Malic acid y Magnesium | ✅ |

## Ceguera de contexto

En **Informe** escribe el contexto de negocio. La casilla «Los segmentos se pueden comparar como mejores o peores»
viene desmarcada: así la app **no** recomienda usar un segmento como *benchmark* de otros cuando son categorías
naturales (por ejemplo, variedades de uva). Márcala solo para sucursales, vendedores, etc.

## De qué se trata el dataset

Al cargar cualquier archivo, Inicio muestra **📖 De qué se trata**: un texto escrito solo (sin IA) que dice el tema
probable, qué es cada fila, el período, la cifra principal, cómo se puede agrupar, quiénes aparecen, la calidad y qué
preguntas se pueden responder. También aparece en «Detalles del dataset» y al comienzo del informe Word/PDF.

## Preguntas clave de negocio

Apenas se carga un archivo, la página **💡 Preguntas clave** (y un resumen en Inicio) muestra las preguntas que más valor
aportan para decidir, ya respondidas con los datos limpios:

- **Panorama:** total, promedio y tamaño del negocio (o valores típicos si los datos no son montos).
- **Dónde está el valor:** qué grupo aporta más, ticket promedio por grupo y combinaciones ganadoras.
- **Concentración y riesgo:** cuánto dependen los resultados de los 10 principales clientes, productos o países.
- **Tendencia:** evolución mes a mes, temporada alta y qué grupo creció o cayó entre los dos últimos años.
- **Relaciones:** qué variables se mueven juntas (pista para probar, no causa).
- **Alertas:** registros fuera de lo normal y estados problemáticos (cancelados, pendientes).

Arriba está la ventanilla **🗒️ Pregúntale a tus datos**: una lista de preguntas clicables y un espacio para escribir la tuya; la respuesta aparece ahí mismo. Funciona **sin IA y sin internet** (reglas en español); el interruptor «🤖 Usar IA» activa la IA configurada si la persona lo quiere.

La ventanilla tiene dos modos: **una pregunta a la vez** (por defecto) y **varias preguntas a la vez**, donde marcas las que quieras, ves todas sus respuestas abajo y armas el informe solo con ellas con un clic. En cada respuesta puedes **cambiar el tipo de gráfico** (columnas, barras, línea, área, dona, mapa de árbol, embudo o solo tabla; el Word/PDF usa el mismo) y **agregarlo al Dashboard**. Todos los gráficos traen un título que se entiende solo y el nombre de cada eje.

Cada pregunta trae «para qué sirve», la respuesta en una frase, el gráfico, la tabla y el SQL que la calcula. Las marcadas
entran al **Informe** (pantalla, Word, PDF y Markdown) en un capítulo «Preguntas clave de negocio».

## Preguntas en lenguaje natural

Funcionan sin internet con reglas en español (métricas y sinónimos del modelo semántico, «por X», «top 5», años, «por mes»,
valores como «NA» o «Hogar»). Si en **Plantillas y ajustes** agregas una clave de un servicio compatible con OpenAI
(Groq, OpenAI u Ollama local), la app usa IA para preguntas más libres. A la IA solo se envía el catálogo (nombres de
columnas, métricas y categorías), nunca filas, y **las columnas con datos personales se excluyen**; el SQL lo arma la app,
siempre muestra cómo entendió la pregunta y el **«Contexto entregado a la IA»** (exactamente lo que se enviaría).
La pregunta va delimitada como dato (`<pregunta>…</pregunta>`) para defenderse de la inyección de instrucciones.

El **diccionario de valores** (Consultas › Modelo semántico) traduce cómo habla la gente a los valores reales:
«motos» → Motorcycles, «Japón» → Japan, «Norteamérica» → NA; y los **nombres de columnas en español**: «línea» → PRODUCTLINE.

Los **términos de negocio** (misma pestaña) son filtros con nombre, dueño y versión: «pedidos grandes» = DEALSIZE 'Large',
«temporada alta» = octubre a diciembre. Si cambia la condición, sube la versión y la app avisa que lo debe aprobar su dueño;
la versión aparece en el sello de cada respuesta.

**Controles de las preguntas en español:**
- **Solo lectura:** «elimina…», «borra…», «actualiza…» se cancelan sin enviarse a la IA y la app muestra cuántos
  registros afectaría (si no reconoce un filtro, avisa que sería TODA la tabla).
- **Fuera del modelo:** si se pide una medida que no existe (margen, costo, utilidad…), la app se niega en vez de inventar
  una fórmula.

## Sample Sales (Kaggle)

1. Carga **Sample Sales Data** (kaggle.com/datasets/kyanyoga/sample-sales-data): viene incluido como ejemplo o puedes subirlo.
2. La app reconoce sus columnas y aplica sola la plantilla incluida **«Sample Sales (Kaggle)»**:
   - fechas mes/día/año (`2/24/2003 0:00`) bien leídas;
   - quita las columnas de contacto (nombres, teléfono, dirección) por minimización de datos;
   - métricas oficiales: `venta` = SUM(SALES) sin pedidos Cancelled (Finanzas), `unidades`, `pedidos`,
     `pedidos_cancelados` (Operaciones), `ticket_promedio` (Comercial) y `venta_bruta` = SUM(SALES) con cancelados;
   - «mercado Japón» = TERRITORY 'Japan' (Japón, Filipinas y Singapur), distinto de «Japón» el país;
   - términos de negocio: pedidos grandes, temporada alta, pedidos con problemas;
   - baterías de verificación: Lab 2 (8 preguntas), entregable del Lab 2 (con venta bruta y margen bruto, que debe
     rechazarse) y preguntas diferenciadoras del Lab 3;
   - diccionario de valores y de columnas en español;
   - las 3 preguntas de verificación con su SQL de control (venta 2004, pedidos cancelados, motos en el mercado Japón);
   - observaciones conocidas y aceptadas: PRICEEACH está topado en 100 (la venta oficial es SALES) y STATE solo existe
     en países con estados (en el resto queda «Sin dato», no se rellena con otro estado).
   - los detalles del dataset y la descripción de sus 25 columnas.
3. Revisa Detalles → Limpieza → Transformar → Consultas → Verificación → Controles de riesgo.

El CSV real ya viene en `datos_ejemplo/sales_data_sample.csv` (botón «Sample Sales de Kaggle» en Inicio).
Cifras de control verificadas con la app y, por separado, con pandas sobre el CSV sin limpiar:

| Pregunta | Cifra de control |
|---|---|
| ¿Cuánto vendimos en 2004? (sin pedidos Cancelled) | 4.578.386,04 (con cancelados sería 4.724.162,60) |
| ¿Cuántos pedidos cancelados hubo? | 4 pedidos (60 líneas) |
| ¿Cuánto vendimos de motocicletas en el mercado Japón? (territorio) | 48.773,69 |
| ¿Cuánto vendimos en motos en Japón? (solo el país) | 26.536,41 |
| ¿Qué tres clientes de Europa nos generaron más ingresos? | Euro Shopping Channel 862.283,46 · La Rochelle Gifts 180.124,90 · AV Stores, Co. 157.807,81 |
| ¿Cuántas unidades de autos clásicos vendimos en 2005? | 6.101 |
| ¿Cuál fue el margen bruto de 2004? | Sin respuesta: no está en el modelo |

Con modelo semántico la herramienta acierta 3 de 3 en las preguntas de la plantilla y el 100 % en las tres baterías
de los Labs 2 y 3; sin modelo semántico, 0 %.

## Caso Clientes (Lab 3)

Botón «👥 Clientes del Lab 3» en Inicio: los 40 clientes ficticios del laboratorio interactivo «Semantic SQL», con su
plantilla «Clientes (Lab 3)»: términos de negocio con dueño y versión (clientes VIP, clientes estrella, cuentas en riesgo,
nivel oro, nivel bronce, zona costa, clientes de alto valor) y las 14 preguntas del lab (6 básicas y 8 diferenciadoras).
Con modelo semántico la app acierta 14 de 14; sin él, 4 de 6 básicas y 0 de 8 diferenciadoras.
La app entiende listas («muestra / lista / quiénes…»), umbrales («más de 1 millón», «sobre 2 MM») y términos unidos por «o»
(«nivel oro o bronce»). «Elimina a los clientes de nivel bronce» se cancela y muestra que afectaría 17 registros.
Si cambias la definición de un término (Tarea 3: «clientes estrella» a ventas >= 2000000), sube su versión y la Verificación
avisa que la cifra de control corresponde a la definición original.

## Gobierno: lectura, aprobación y auditoría

- **Lectura accionable:** cada respuesta en Consultas trae una lectura calculada con los datos (comparación con el año
  anterior, el grupo mayor y menor, el que más cae) y una acción sugerida. No explica causas: la decisión la toma una persona.
- **Métrica principal y línea base:** en Detalles se elige la decisión que apoya el dataset y su métrica principal; la app
  la compara con el año completo anterior (Sample Sales: venta 2004 frente a 2003) y la muestra arriba del Dashboard.
- **Preguntas ambiguas:** si un valor existe en dos columnas («Japan» es país y territorio) y la pregunta no dice cuál,
  la app responde, avisa qué interpretó y ofrece cambiarlo con un botón.
- **Aprobación humana:** el Informe pasa por Borrador → Revisado → Aprobado (nombre, rol y fecha); el estado va en la
  portada del Word y del PDF y vuelve a borrador si los datos cambian.
- **Registro de auditoría:** en Controles de riesgo, cada pregunta, SQL, verificación y aprobación con su hora, motor,
  resultado, bloqueos y si se envió contexto a una IA. Se descarga en CSV o JSON y se guarda en la carpeta `registros/`.

## Mis gráficos (como en Power BI)

Tipos disponibles: columnas, barras, apiladas, líneas, área, dona, dispersión, burbujas, histograma, caja y bigotes, violín,
matriz de calor, mapa, tarjeta (KPI), velocímetro con meta, cascada, Pareto (80/20), embudo, mapa de árbol, sunburst, radar,
paleta (lollipop), barras polares, Sankey (flujos) y tabla/matriz.

En el **Dashboard**, sección «🧩 Mis gráficos», pulsa **➕ Agregar gráfico** y elige el tipo: columnas, barras horizontales,
columnas apiladas, líneas, área, dona, dispersión, histograma, matriz de calor, mapa, tarjeta (KPI) o tabla/matriz.
Luego eliges el eje (categoría o fecha, agrupada por año, trimestre, mes, semana o día), el cálculo (suma, promedio,
conteo, distintos, mínimo, máximo, mediana), el valor, una leyenda opcional, cuántas categorías mostrar y **filtros propios
de ese gráfico**. Hay vista previa antes de agregarlo. Cada gráfico se puede editar ✏️, duplicar ⧉ o quitar 🗑️, ocupa media
fila o la fila completa, y se guarda con el proyecto. Los gráficos automáticos siguen debajo.

Arriba de cada gráfico hay una **lista de tipos** para cambiarlo ahí mismo (por ejemplo de columnas a dona, embudo o
tarjeta) sin volver a elegir los campos: solo aparecen los tipos que sirven con esos campos.

Los **gráficos automáticos** del Dashboard también traen su lista arriba: los de categorías (distribución por segmento,
promedio por segmento, η², evolución por mes) pasan a columnas, barras, línea, área, dona, mapa de árbol, embudo, cascada,
Pareto, radar y más; los histogramas a caja y bigotes, violín o curva acumulada; la matriz de correlación a «pares más
relacionados» y la dispersión a mapa de densidad. «✨ Automático» vuelve al gráfico original.

En todos los gráficos de la app, los botones de Plotly (zoom, descargar PNG en alta resolución, restablecer) quedan en
una franja propia arriba a la derecha y **nunca tapan el título**; los títulos largos se parten en dos líneas.

## Idiomas: español, inglés y portugués

Arriba del menú lateral están los botones **🌐 Español · English · Português**. Al cambiarlo, toda la
app cambia de idioma: menús, botones, ayudas, la explicación de los datos, las Preguntas clave y sus respuestas, las
alertas, las recomendaciones, el pronóstico, los gráficos, las tablas y los informes Word, PDF, PowerPoint, Excel y el
dashboard en HTML. En inglés los números se escriben al estilo inglés (1,234.5).

- La primera vez se usa el idioma del navegador (inglés o portugués; si no, español). La elección se recuerda en ese
  computador, y un enlace con `?lang=en` o `?lang=pt` abre la app directamente en ese idioma.
- Los nombres de **tus** datos (tablas, columnas y valores) se muestran tal como vienen en el archivo: no se traducen.
- En «Pregúntale a tus datos» puedes preguntar también en inglés o en portugués (por ejemplo «Total sales by country» o
  «Qual é a média de SALES por COUNTRY?»), con o sin IA.
- Las traducciones están en `modulos/traducciones/en.json` y `pt.json` (texto en español → traducción). Para corregir
  una, se edita ese archivo; `modulos/idioma.py` las aplica.

## Modo día y noche

En la parte de arriba del menú lateral está el botón **🌙 Modo noche** / **☀️ Modo día**. Cambia toda la app (fondo,
tablas, tarjetas, gráficos y mapas) a un fondo oscuro que cansa menos la vista, y vuelve al modo claro con otro clic.
También se puede elegir en el menú ⋮ de arriba a la derecha (System, Light o Dark).

## Mapa de ventas

El Dashboard muestra un mapa cuando los datos tienen alguna de estas columnas (la app las detecta por nombre y contenido,
en español o inglés):

- **País** (`pais`, `country`, `nación`…): mapa del mundo coloreado por la métrica y top 10 de países. Reconoce nombres en
  español e inglés y códigos ISO («Chile», «USA», «Estados Unidos», «UK», «España»…); los que no reconoce se listan aparte.
- **Estado de EE. UU.** (`state` con códigos como CA, NY): mapa de estados.
- **Latitud y longitud** (`lat`/`latitud`, `lon`/`lng`/`longitud`): puntos con tamaño según la métrica (sucursales, tiendas, clientes).

Los mapas funcionan **sin internet**: los contornos vienen dentro de la app (`static/topojson/`). Si solo hay ciudad, la
app lo avisa: agrega latitud y longitud para ver el mapa. Ejemplo incluido: «Sucursales con coordenadas» (datos ficticios).

## Comparar modelos de IA

En **Verificación**, sección 3: escribe el nombre de dos modelos (del mismo u otro proveedor compatible con OpenAI) y pulsa
«Comparar». La app corre las preguntas de verificación con cada modelo y con las reglas locales (sin IA) y muestra el % de
acierto frente a la cifra de control, el tiempo por pregunta y el detalle ✔/✘. Si un modelo falla y la app responde con
reglas, esa pregunta **no** cuenta como acierto del modelo. Cada corrida queda en el registro de auditoría.

## Guardar y abrir un proyecto

En la barra lateral, **💾 Proyecto: guardar o abrir**. «Guardar proyecto» descarga un archivo `.appdatos` con todo: los
datos originales, la limpieza, las transformaciones, métricas, términos de negocio, diccionario, detalles, preguntas y
baterías de verificación, aprobaciones y auditoría. «Abrir proyecto» lo carga en otro momento o en otro computador y
vuelve a ejecutar carga → limpieza → transformación, con el mismo resultado. El archivo es un ZIP con JSON y Parquet
(no contiene código, abrirlo es seguro). Contiene los datos: trátalo como un archivo confidencial.

## Plantillas

1. Carga un archivo, ajusta la limpieza, las columnas obligatorias, el contexto y las métricas oficiales.
2. En **Plantillas y ajustes** pulsa «Guardar plantilla».
3. El próximo mes, al cargar un archivo con las mismas columnas (80% o más en común), la plantilla se aplica sola.
Las plantillas quedan en la carpeta `plantillas/` y se pueden exportar e importar como `.json` para compartirlas.

## Archivos en la nube (se actualizan solos)

En **Inicio y carga** elige «☁️ Un archivo en la nube», pega el enlace y elige cada cuánto revisar (botón, 1, 5, 15 minutos o
cada hora). Funciona con **Google Sheets, Google Drive, OneDrive, SharePoint, Dropbox, GitHub** o cualquier enlace directo
a un CSV, Excel o JSON. El archivo debe estar compartido como «cualquier persona con el enlace puede ver».
Cuando alguien agrega o cambia datos, la app lo detecta (compara la huella del archivo), recarga la tabla con la misma
limpieza, transformaciones y plantilla, y avisa cuántas filas cambiaron. Hay botón «Actualizar ahora», historial y
«Desconectar». La app solo lee: nunca escribe en el archivo.

## Archivos grandes

Los CSV de más de 20 MB se leen con DuckDB (un millón de filas se lee y limpia en unos 10 segundos). Los gráficos usan
intervalos precalculados y la dispersión dibuja una muestra de 5.000 puntos (la correlación usa todos los datos).

## Manual de usuario

El manual (PDF y Word) se descarga desde el menú lateral («📘 Manual de usuario») y desde el pie de cada página.
Está en español, inglés y portugués: se entrega el del idioma en que se está usando la app. Los archivos están en `static/manual/`.

Las versiones en inglés (`_en`) y portugués (`_pt`) salen del Word en español. Si cambia el manual en español: actualiza
`herramientas/manual/textos.txt`, toma las imágenes con `herramientas/manual/capturas.js` y ejecuta
`python herramientas/manual/traducir_manual.py CARPETA`. Si falta traducir un párrafo, el programa lo avisa y se detiene.

## Pruebas automáticas

Doble clic en `ejecutar_pruebas.bat` (después de abrir la app una vez). Son 129 pruebas: archivos con errores
(separadores, codificación, coma decimal, miles, fechas, encabezados sucios, filas vacías, Excel, JSON, SQLite, Parquet,
archivos grandes), cifras de control del Lab 1, validaciones, SQL de solo lectura, preguntas en español con IA simulada,
comparación de periodos, plantillas, informes Word/PDF, detector de datos personales, verificación con y sin modelo
semántico, bloqueo de escrituras e inyección, transformaciones, detalles del dataset, archivos en la nube (enlaces y recarga automática), mapas, comparación de modelos, guardar/abrir proyecto y todas las páginas de la app.

## Conectar bases de datos externas

En **Inicio → Conectar una base de datos** pega la dirección de conexión, elige tablas o escribe una consulta SELECT y
cada cuánto actualizar. La conexión se recuerda: al volver a abrir DataCleanboard, la tabla se refresca sola cuando toca.

Los conectores de PostgreSQL, MySQL/MariaDB y SQL Server vienen incluidos (también en los instaladores). Direcciones:
`postgresql://usuario:clave@servidor:5432/base`, `mysql://usuario:clave@servidor:3306/base` y
`sqlserver://usuario:clave@servidor:1433/base`. Si la clave tiene símbolos, van codificados (@ es `%40`, # es `%23`).
En Mac, SQL Server necesita macOS 14 o superior (macOS 13 si es Intel).

## Estructura

```
AppDatos/
├── app.py                 # interfaz (páginas)
├── modulos/
│   ├── carga.py           # lectura de archivos y bases de datos
│   ├── limpieza.py        # limpieza automática con bitácora
│   ├── analisis.py        # estadísticas, η², correlaciones, hallazgos
│   ├── consultas.py       # SQL de solo lectura y modelo semántico
│   ├── informe.py         # informe en Markdown y HTML
│   ├── documentos.py      # informe en Word y PDF con gráficos
│   ├── validaciones.py    # reglas antes de entregar el informe
│   ├── periodos.py        # comparación entre periodos
│   ├── nl.py              # preguntas en español (también inglés y portugués) → SQL
│   ├── idioma.py          # la app en español, inglés y portugués (traducciones en modulos/traducciones/)
│   ├── preguntas.py       # preguntas clave de negocio sugeridas al cargar
│   ├── explicacion.py     # explicación en texto de cualquier dataset
│   ├── plantillas.py      # plantillas por tipo de archivo
│   ├── privacidad.py      # detector de datos personales
│   ├── verificacion.py    # cifra de la IA vs cifra de control (A/B con y sin semántica)
│   ├── controles.py       # controles de riesgo con pruebas en vivo
│   ├── transformacion.py  # pasos de transformación y tablas nuevas
│   ├── detalles.py        # detalles del dataset y diccionario de datos
│   ├── nube.py            # archivos en la nube que se actualizan solos
│   ├── cuentas.py         # cuentas de usuario con contraseña
│   ├── correo.py          # envío automático del informe por correo
│   ├── mapas.py           # detección de país, estado y coordenadas
│   ├── visuales.py        # gráficos personalizados (Agregar gráfico)
│   ├── proyecto.py        # guardar y abrir el proyecto completo (.appdatos)
│   ├── lectura.py         # lectura accionable y línea base
│   ├── gobierno.py        # auditoría y aprobación
│   └── graficos.py        # gráficos Plotly con paleta accesible
├── tests/                 # pruebas automáticas (pytest)
├── plantillas/            # se crea al guardar la primera plantilla
├── plantillas_base/       # plantilla incluida del caso Sample Sales
├── datos_ejemplo/         # Wine, ventas con errores, base SQLite y Sample Sales (Kaggle)
├── static/topojson/       # contornos de mapas (sin internet)
├── .streamlit/config.toml # tema visual
├── requirements.txt
├── iniciar.bat / iniciar.command
├── ejecutar_pruebas.bat
└── README.md
```

## Página web, precios, soporte y licencias

Todo lo comercial está en **un solo archivo: `docs/producto.json`** (versión, días de prueba, planes y precios, correo y
WhatsApp de soporte). Lo leen la app y la página web, así que basta cambiarlo ahí.

- **Página web del producto:** la carpeta `docs/` (`index.html`, en español, inglés y portugués, con video, funciones,
  descarga, planes, privacidad y contacto). Se publica con GitHub Pages (Settings → Pages → rama `main`, carpeta `/docs`)
  en https://datacleanboard.com/. Los precios dicen «Precio próximamente» y la sección de contacto no aparece
  mientras estén vacíos en `producto.json`. La portada incluye cifras clave, «Para quién es», una tabla «Antes y
  después», los 3 artículos más recientes y un llamado final a descargar o contratar; en el celular el menú se abre con ☰. Todas las páginas tienen
  un botón 🌙/☀️ para el **modo noche** (`docs/tema.css` y `docs/tema.js`): se recuerda en el navegador y, la primera vez,
  sigue la preferencia del sistema.
- **Toda la web en tres idiomas:** el idioma elegido (ES · EN · PT) vale para todas las páginas, los títulos, las capturas y
  el demo. `docs/idiomas.js` traduce lo que viene de `producto.json` (planes, pasos, preguntas frecuentes, contacto) buscando
  el texto en español en `docs/traducciones.json`. Para compartir la página en un idioma:
  `https://datacleanboard.com/?lang=en` (o `pt`, `es`).
- **Traducción automática al publicar:** en el Panel basta con escribir en español. Al publicar, GitHub traduce al inglés y al
  portugués lo nuevo o lo que cambió y lo sube solo unos minutos después (`.github/workflows/traducir_web.yml`, con
  `herramientas/traductor/`). Es gratis y sin claves: el modelo abierto Gemma 4 corre en la máquina de GitHub. Lo que una
  persona escribe en inglés o portugués no se toca, y `privacidad.md` y `terminos.md` no se traducen solos (son textos
  legales; se activa con `TRADUCIR_LEGALES` en `traducir_web.py`); para corregir una traducción automática, escribe ese idioma en el Panel
  o edita `docs/traducciones.json`. Si algo no se pudo traducir, la tarea queda en rojo en la pestaña Actions y la web
  muestra el español (o la traducción anterior) hasta la próxima publicación.
- **Demo con voz:** `docs/img/demo_es.mp4`, `demo_en.mp4` y `demo_pt.mp4`, con su portada (`.jpg`) y subtítulos (`.vtt`).
  `docs/img/demo.json` tiene lo que dice la voz y en qué segundo; si la persona cambia de idioma a mitad del video, sigue en
  el mismo paso.
- **Cuenta obligatoria antes de descargar o contratar:** «Pruébalo gratis», «Contratar Pyme/Empresa…», «Descargar» y
  la versión para teléfono llevan primero a `docs/registro.html`. Ahí la persona crea su cuenta con los datos de su empresa
  o negocio (nombre, RUT, rubro, tamaño, ciudad, contacto, correo, teléfono y contraseña), acepta términos y privacidad y
  puede pedir **cobro automático**. Recién después ve las descargas y, si eligió un plan, el botón para pagar (si el
  enlace de pago del plan es una suscripción de Mercado Pago, Flow o Stripe, el cobro queda automático). En otro equipo
  puede «Entrar» con su correo y contraseña. `docs/cuenta.js` recuerda en el navegador que ya tiene cuenta.
  Las cuentas llegan a **una planilla de Google** tuya (`herramientas/registro_google.gs`, instrucciones en el Panel →
  «Datos, precios y contacto» → «Cuentas de la página web»), te llega un correo por cada una y se ven en el Panel →
  «Clientes y pagos» → «🆕 Cuentas de la web», con botones para pasarlas a clientes y escribirles por WhatsApp o correo.
  El registro sirve para empresas, pymes, personas, colegios, universidades y ONG de **cualquier país** (lista de todos
  los países en el idioma elegido). **Fuera de Chile los precios se muestran en dólares** (precio en US$ del plan o el
  precio en pesos dividido por `tipo_cambio_usd`, que se actualiza en el Panel con «Usar el dólar de hoy») y se paga con
  el enlace en US$ del plan (PayPal, Lemon Squeezy, Paddle o Stripe) o, si falta, con el de pesos.
  **Comprobante de pago por correo:** la planilla envía un comprobante con PDF al cliente (y copia para ti) cuando
  Mercado Pago avisa un pago aprobado (webhook, con `MP_ACCESS_TOKEN` en el script) o cuando registras un pago en el Panel.
  Es un comprobante, no una boleta o factura electrónica del SII.
  **Orden del registro:** 1) crear la cuenta, 2) confirmar el correo con el botón o el código de 6 números que le llega
  (dura 24 horas; máximo 5 códigos por día), 3) registrar el medio de pago con el enlace de suscripción del plan
  (14 días gratis y luego cobro automático; la persona acepta un aviso claro con la fecha y el monto), 4) descargar.
  La bienvenida y el aviso de cuenta nueva salen recién al confirmar. Si el plan todavía no tiene enlace de pago, el
  paso 3 se omite y, con la versión 8 del script, tampoco se pide aceptar el cobro automático (vuelve solo al poner un
  enlace de pago). La confirmación necesita la versión 6 del script; con una anterior, la web funciona como antes. Al volver de Mercado Pago (`preapproval_id`) o de otro
  proveedor (`?pago=ok`), la planilla anota y, con token, comprueba la suscripción. En «Mi cuenta» la persona puede
  **pausar, reanudar o eliminar** su cuenta con su contraseña; la planilla pausa o cancela también la suscripción en
  Mercado Pago y, al eliminar, borra sus datos de contacto.
  Ojo: los instaladores siguen en GitHub Releases, así que quien tenga el enlace directo podría descargarlos sin cuenta.
- **Portada y consultor de datos:** el inicio de la página lee `docs/portada.json` (3 idiomas): la frase principal
  («Sube tus datos. En segundos tienes tu informe…») con una línea de los tipos de archivo que acepta, el botón «Pruébalo gratis», un ejemplo animado de las preguntas que
  DataCleanboard responde solo y la sección «Tu consultor de datos» (alerta, por qué pasó, pronóstico y qué hacer). Se edita
  desde el panel en «Portada y consultor».
- **Quiénes somos y por qué DataCleanboard:** `docs/nosotros.html` lee `docs/nosotros.json` (3 idiomas): quiénes somos, qué
  hacemos, misión, visión, valores, qué nos hace diferentes, una comparación con Power BI, Tableau y Excel (con fuentes y
  cuándo conviene cada una) y los servicios. La portada muestra las 4 primeras diferencias. Se edita desde el panel.
- **Blog de artículos y noticias:** `docs/blog.html` lee `docs/articulos.json` (cada artículo en español, inglés y
  portugués; si falta un idioma se muestra en español). Tiene filtros por tipo y tema, buscador, página de cada artículo
  (`blog.html?a=<dirección>`) con botones para compartir y una caja para probar DataCleanboard. Se edita desde el panel.
  - Cada artículo termina con un recuadro según su tema («¿Quieres tus datos limpios sin fórmulas?»…) con el botón de
    descarga para el equipo de quien lee (Windows, Mac o teléfono) y «Ver planes»; en el celular hay además una barra fija.
  - Al compartir se usa `docs/a/<dirección>.html`: trae el título, resumen e imagen del artículo para la vista previa de
    LinkedIn, WhatsApp, X y Facebook, y lleva al artículo. El panel la crea o borra sola al guardar y la sube al publicar.
- **Política de privacidad y términos:** `docs/privacidad.md` y `docs/terminos.md`. Se ven en la app (página «🛟 Ayuda y
  privacidad») y en la web (`privacidad.html`, `terminos.html`).
- **Licencia por empresa con prueba gratis:** está lista pero **apagada** (`"cobro_activo": false`). Al ponerla en `true`
  y armar el instalador, la versión instalada cuenta los días de prueba (`prueba_dias`) y, al terminar, pide una clave.
  La app en línea nunca se bloquea. Aparece también la página «🔑 Licencia y planes».
  - Las claves empiezan con `DL2-`, están firmadas (Ed25519) y se comprueban sin internet. Llevan la empresa, el plan y
    la fecha de vencimiento; si alguien cambia una letra, la clave deja de servir.
  - Para crear una clave: doble clic en `emitir_licencia.bat` (pide empresa, plan y meses). Necesita la llave privada en
    `licencias_privado/llave_privada.txt`, que **nunca se sube a GitHub** (está en `.gitignore`). Guarda una copia de
    respaldo: sin ella no se pueden emitir claves que acepten las copias ya instaladas.
  - Las claves emitidas quedan anotadas en `licencias_privado/licencias_emitidas.csv`.

## Panel de administración (solo para el dueño)

Doble clic en **`panel_admin.bat`**: se abre en el navegador (http://localhost:8599, un puerto distinto al de la app para que puedan estar abiertos a la vez) y pide **usuario y contraseña**.
La primera vez pide crear el usuario administrador. Solo funciona en el computador donde se abre y **no va en el instalador**.

El menú está agrupado por área (**General, Dashboards, Negocio, Página web, Aplicación, Cuenta**). El **Inicio** muestra
el resumen del día (negocio, página web de los últimos 7 días y aplicación) y «¿Listo para vender?»: la lista de lo que falta para que un cliente pueda contratar solo (precios, enlaces de pago,
contacto, formulario, redes, llave de licencias, cobro activo y GitHub), con un botón «Ir» a la página donde se completa.

- **📈 Dashboard de la web:** cuántas personas visitan la página y cómo cambia frente al período anterior, visitas por
  día, día y hora con más visitas, páginas y artículos más vistos, de dónde llegan (buscadores, redes, directo, sitios y
  campañas `?utm_campaign=`), mapa de países, equipo, sistema, navegador e idioma, **cuentas creadas** y **descargas
  desde la web**, clics en Contratar, WhatsApp, correo y redes, y el **embudo** visita → planes → cuenta → descarga →
  contacto. La pestaña **Descargas** muestra lo que cuenta GitHub por versión y sistema desde un punto de partida
  (`licencias_privado/analitica_inicio.json`; se renueva con «Contar desde hoy») y, aparte, todo el historial: GitHub no
  dice quién bajó cada archivo, así que ahí también están las pruebas del equipo y las automáticas. Período de 7, 30,
  90 días o 12 meses, exportar todo a Excel y «datos de ejemplo» para verlo antes de conectar el contador.
  - Las visitas se cuentan con **GoatCounter** (gratis, sin cookies, sin datos personales) desde `docs/analitica.js`,
    que todas las páginas cargan. Se conecta en la pestaña **⚙️ Configurar**: código del contador (va en
    `producto.json` → `analitica`, hay que publicarlo) y clave de la API (queda solo en `licencias_privado/`). Respeta
    «No rastrear» y no cuenta en `localhost`, a los navegadores automáticos ni a quien abrió la web con `?contar=no`.
- **📊 Dashboard de clientes:** clientes activos, ingreso mensual recurrente, cobrado del mes y del año, quién está al
  día, quién vence en 7 días y quién está atrasado (y cuánto debe), ingresos de los últimos 12 meses, por plan y por país.
- **📨 Contactos de la web:** quién escribió en el formulario de contacto (nombre, empresa, correo, teléfono, motivo y
  mensaje), cuántos faltan por responder, buscar, botones para responder por correo o WhatsApp, estado (Nuevo,
  Respondido, Es cliente, Descartado) y nota, pasar a «Clientes y pagos», descargar a Excel y borrar mensajes de prueba.
  La web manda cada mensaje a Formspree (el aviso por correo) y a la hoja «Contactos» de la planilla de Google del
  registro (`herramientas/registro_google.gs`, versión 9): los datos nunca quedan en la web ni en GitHub.
- **🤝 Clientes y pagos:** la lista de clientes (empresa, contacto, plan, precio, cada cuánto paga, estado), registrar
  pagos, historial, descargar a Excel y botones de recordatorio de pago por WhatsApp o correo, con el mensaje ya escrito.
- **🌐 Página web: datos y contacto:** nombre, lema, correo, WhatsApp, teléfono, dirección, redes sociales (Facebook,
  Instagram, YouTube, TikTok, LinkedIn, X), formulario de contacto, planes y precios, y una franja de aviso arriba de la web.
- **📖 Página web: contenido:** «Cómo funciona, paso a paso» y las preguntas frecuentes, editables como una tabla.
- **🤝 Quiénes somos y diferencias:** textos de la página «Nosotros», misión, visión, valores, diferencias, la tabla
  de comparación y los servicios, en cada idioma.
- **📰 Artículos y noticias:** escribir, editar, dejar en borrador, destacar y borrar artículos y noticias del blog,
  en español (obligatorio), inglés y portugués, con vista previa; y los temas para filtrar.
- **📝 Novedades y textos legales:** novedades, política de privacidad y términos, con vista previa.
- **🧩 Aplicación:** versión, días de prueba, cobro de licencias encendido/apagado, **aviso dentro de la app** (arriba de
  todas las páginas), y botón para publicar una versión
  nueva del instalador (GitHub lo arma y lo prueba solo).
- **🔑 Licencias:** emitir claves, ver las emitidas (vigentes, por vencer, vencidas) y revisar una clave.
- **🚀 Publicar:** muestra qué cambió y lo sube a GitHub; la página web se actualiza en 1 o 2 minutos. Se conecta una
  sola vez con una clave de acceso de GitHub (permiso *Contents: Read and write* solo para `appdatos`). Distingue tus
  cambios de los que llegaron a la web por otro lado (por ejemplo, una versión nueva): si tu copia está atrasada lo avisa,
  la actualiza con un botón y nunca publica esos datos viejos. Si cambiaron los dos, los une; si cambiaron el mismo dato,
  pregunta cuál queda (`herramientas/unir_cambios.py`).
- **🙍 Mi perfil:** se abre con el botón «Editar mi perfil» (bajo tu nombre en el menú, o arriba a la derecha). Tiene tu foto (se recorta cuadrada, con vista previa), nombre, cargo, área, ciudad, correo, teléfono, LinkedIn, sitio web, cumpleaños y «Sobre mí»; una barra que dice cuánto te falta para completarlo; tus preferencias (modo día o noche al entrar, página que se abre al entrar, idioma); tu contraseña y tu actividad reciente. Tu foto
  aparece en el menú lateral. Las fotos quedan en `licencias_privado/fotos/` y nunca se publican.
- **🌙 Modo día / modo noche:** interruptor «☀️ Día | 🌙 Noche» en el menú lateral, arriba de cada página y en la pantalla de ingreso. Descansa la vista y queda guardado en tu perfil para la próxima vez que entres.
- **👥 Usuarios del panel:** tarjetas con la foto, el rol y el último ingreso de cada persona; inscribir a alguien
  con nombre, cargo, correo, teléfono, usuario, contraseña inicial, rol y foto, y editar sus datos o su foto.
- **👥 Usuarios del panel:** agregar personas como *Administrador* (todo), *Editor* (solo web y textos) o *Ventas y
  cobranza* (solo clientes, pagos y dashboard), cambiar
  contraseñas y borrar usuarios. Cada cambio queda anotado con quién lo hizo.

**Panel en el teléfono:** `https://datacleanboard.com/panel/` (carpeta `docs/panel/`). Pide la misma «Clave del panel» de la
planilla y muestra, solo para mirar, las cuentas de la web, los pagos con comprobante y las descargas, con botones para
escribir o llamar. La página no contiene datos ni claves: la clave la comprueba el script de Google, no se guarda en la
página y el Panel se cierra solo tras 10 minutos sin uso. Los clientes y pagos anotados a mano siguen solo en el
computador. Prueba: `node tests/panel_telefono_prueba.js` (necesita Playwright).

**Enlaces de pago (contratar al tiro):** en «Datos, precios y contacto», cada plan tiene un enlace de pago mensual y
otro anual. Créalos en Mercado Pago («Link de pago»), Flow («Cobro por enlace») o Stripe («Payment link») con el precio
del plan y pégalos ahí. El botón «Contratar» de la página web y de la app lleva directo a pagar. Si el plan no tiene
enlace, el botón abre WhatsApp o el correo con el mensaje «Quiero contratar el plan …» ya escrito. Marca un plan como
«recomendado» para que la web lo muestre con la etiqueta «Más elegido». En la app instalada con cobro activo, los
últimos 7 días de prueba aparece un aviso con el botón «Contratar ahora».

**Formulario de contacto de la web:** si no configuras nada, al enviar se abre el correo (o WhatsApp) de la persona con
el mensaje listo. Para recibir los mensajes directo en tu correo, crea un formulario gratis en formspree.io y pega su
dirección en el panel. La sección de contacto aparece cuando hay al menos un correo, WhatsApp o red social.

Las contraseñas se guardan como huella cifrada (PBKDF2), y tras 5 intentos fallidos el usuario queda bloqueado
10 minutos. Usuarios, clave de GitHub, llave privada y registros quedan en `licencias_privado/`, que nunca se sube a GitHub.

## Usarla en cualquier empresa (y licencias)

La app no depende de un dataset: detecta columnas, fechas, métricas, segmentos y geografía en cualquier archivo, y cada
empresa define sus propias métricas, términos de negocio y plantillas. Los ejemplos incluidos son solo para probar.

Todas las librerías que usa permiten uso comercial: Streamlit (Apache 2.0), pandas, NumPy y DuckDB (BSD/MIT), Plotly (MIT),
python-docx (MIT), openpyxl (MIT), SQLAlchemy (MIT), Matplotlib (licencia PSF, permisiva), PyArrow (Apache 2.0), fpdf2 (LGPL: se puede usar en un producto comercial sin abrir
el código propio, mientras se use como librería sin modificarla) y los mapas sane-topojson (MIT, licencia en
`static/topojson/`). Antes de vender, revisa las licencias de los datos de ejemplo (Sample Sales y Wine vienen de Kaggle/UCI)
o quítalos de la versión comercial.

## Marca de tu empresa e informe en PowerPoint

En el menú lateral, botón **🏢 Logo y color de tu empresa** (o arriba de la página **📄 Informe**), pones el nombre de la empresa, el **área que presenta** el informe,
el **color oficial** y subes el **logo** (PNG o JPG). Todo se guarda con el proyecto. Al pulsar **⚙️ Preparar archivos**
salen tres descargas con el logo, el color y el área:

- **Word (.docx)**, editable: logo en la portada y en el encabezado de cada página, títulos y tablas con el color oficial.
- **PowerPoint (.pptx)**, editable (16:9): portada, resumen con KPIs, de qué se trata el dataset, hallazgos, una diapositiva
  por pregunta clave, gráficos, tabla de métricas, recomendaciones y calidad de datos. Cada texto y tabla se puede cambiar.
- **PDF**, no editable: portada con el color de la marca y el logo, y el logo arriba de cada página.

Si el color es muy claro (por ejemplo amarillo), los textos de la portada se ponen oscuros para que se lean.


## DataCleanboard en el teléfono (Android y iPhone)

La web (`docs/`) es también una app instalable (PWA): `docs/manifest.webmanifest`, `docs/sw.js` y la pantalla
`docs/app/`, que abre la app en línea a pantalla completa. Se activa sola cuando en el panel (Producto → «Enlace de la
app en línea») hay un enlace https; si está vacío, la sección «Usa DataCleanboard en tu teléfono» no se muestra.

1. Publica `app.py` en línea, por ejemplo en Streamlit Community Cloud (share.streamlit.io → *Create app* → este
   repositorio, rama `main`, archivo `app.py`). Obtienes un enlace `https://…streamlit.app`.
2. Pega ese enlace en el panel y guarda. Aparece la sección del teléfono en la web, y quien entra desde un celular ve
   «📱 Instalar en tu teléfono» en vez de «Descargar para Windows».
3. En Android, Chrome ofrece «Instalar DataCleanboard»; en iPhone, Safari → Compartir → «Agregar a inicio».

En el teléfono los archivos se procesan en el servidor de la app en línea, no en el equipo: la web lo dice junto a los botones.
