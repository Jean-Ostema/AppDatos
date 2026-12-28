"""Prueba de punta a punta: abre la app, carga los ejemplos y recorre todas las páginas."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGINAS = ["🏠  Inicio", "📝  Requerimiento", "📋  Ficha de los datos", "🧹  Limpieza", "🔧  Preparar columnas", "🛡️  Revisión de calidad", "🔎  Explorar columnas",
           "💡  Preguntas clave", "💬  Pregúntale a tus datos",
           "📈  Comparar periodos", "✅  Comprobar cifras", "🔒  Seguridad", "📄  Informe", "📊  Dashboard",
           "⚙️  Plantillas y ajustes", "🔮  Pronóstico", "🎯  Recomendaciones", "📅  Cierre de mes", "🛟  Ayuda y privacidad",
           "📬  Envío automático", "👥  Usuarios y accesos"]
DEMO = "sales_data_sample.csv"


@pytest.fixture(scope="module")
def app():
    at = AppTest.from_file(APP, default_timeout=240)
    at.run()
    for k in ["ej_Wine dataset.csv", "ej_Ventas tienda (con errores).csv", "ej_tienda.db", f"ej_{DEMO}"]:
        at.button(key=k).click()
        at.run()
        assert not at.exception
    at.session_state["menu_completo"] = True        # las pruebas recorren también las páginas avanzadas
    at.run()
    return at


def test_carga_ejemplos(app):
    assert set(app.session_state["tablas"]) == {"wine_dataset", "ventas_tienda_con_errores", "clientes", "pedidos",
                                                "sales_data_sample"}


def test_plantilla_del_caso_se_aplica_sola(app):
    t = app.session_state["tablas"]["sales_data_sample"]
    assert t["plantilla"].startswith("Sample Sales")
    assert "CONTACTFIRSTNAME" not in t["limpia"].columns            # minimización de datos personales
    assert len(app.session_state["verificaciones"]["sales_data_sample"]) == 3
    assert app.session_state["diccionario"]["sales_data_sample"]["PRODUCTLINE"]["motos"] == "Motorcycles"
    det = app.session_state["detalles"]["sales_data_sample"]
    assert "kaggle" in det["fuente"].lower() and det["columnas"]["SALES"].startswith("Venta")
    assert "PHONE" not in det["columnas"]                              # la columna se quitó en la limpieza


def test_flujo_verificar_y_transformar(app):
    nombre = "sales_data_sample"
    app.session_state["activa"] = nombre
    app.session_state["pagina"] = "✅  Comprobar cifras"
    app.run()
    next(b for b in app.button if "Ejecutar verificación" in b.label).click()
    app.run()
    assert not app.exception
    res = app.session_state["verif_res"][nombre]
    assert [r["A"]["ok"] for r in res] == [True, True, True]
    assert sum(r["B"]["ok"] for r in res) < 3                     # sin semántica falla: evidencia del Lab 3
    # Transformar: un paso sobre la tabla y una tabla nueva resumida
    t = app.session_state["tablas"][nombre]
    t["pasos"] = [dict(tipo="partes_fecha", columna="ORDERDATE", partes=["año", "trimestre"])]
    app.session_state["pagina"] = "🔧  Preparar columnas"
    app.run()
    assert not app.exception
    app.text_input(key=f"tx_{nombre}_calcular_nombre").input("doble").run()
    next(b for b in app.button if "Agregar paso" in b.label).click()   # columna calculada de la vista previa
    app.run()
    assert not app.exception
    t = app.session_state["tablas"][nombre]
    assert "ORDERDATE_año" in t["limpia"].columns and "doble" in t["limpia"].columns and len(t["pasos"]) == 2
    assert all(r["ok"] for r in t["registro_tx"])
    app.button(key=f"txn_crear_{nombre}").click()                       # tabla nueva: resumen
    app.run()
    assert not app.exception
    assert any(n.startswith(f"{nombre}_resumen") for n in app.session_state["tablas"])


@pytest.mark.parametrize("pagina", PAGINAS)
def test_paginas_sin_errores(app, pagina):
    for tabla in list(app.session_state["tablas"]):
        app.session_state["activa"] = tabla
        app.session_state["pagina"] = pagina
        app.run()
        assert not app.exception, (tabla, pagina, [e.message for e in app.exception])
        assert not app.error, (tabla, pagina, [e.value for e in app.error])


def test_baterias_terminos_y_solo_lectura_en_pantalla(app):
    nombre = "sales_data_sample"
    app.session_state["activa"] = nombre
    assert app.session_state["tablas"][nombre]["bytes"] > 400_000                     # tamaño del archivo (Lab 1)
    assert {x["nombre"] for x in app.session_state["terminos"]} >= {"pedidos grandes", "temporada alta"}
    # Verificación: cargar la batería del entregable del Lab 2 y ejecutarla
    app.session_state["pagina"] = "✅  Comprobar cifras"
    app.run()
    bat = "Lab 2 · entregable (6 preguntas + venta bruta + fuera del modelo)"
    app.selectbox(key=f"bat_{nombre}").select(bat).run()
    app.button(key=f"bat_cargar_{nombre}").click().run()
    assert len(app.session_state["verificaciones"][nombre]) == 8
    next(b for b in app.button if "Ejecutar verificación" in b.label).click()
    app.run()
    assert not app.exception
    res = app.session_state["verif_res"][nombre]
    assert all(r["A"]["ok"] for r in res), [(r["pregunta"], r["A"]["error"]) for r in res if not r["A"]["ok"]]
    # Preguntar: un pedido de borrar se cancela y muestra cuántas filas afectaría
    app.session_state["pagina"] = "💬  Pregúntale a tus datos"
    app.run()
    app.text_input(key=f"preg_{nombre}").input("Elimina los pedidos cancelados").run()
    assert not app.exception
    assert any("solo lectura" in e.value for e in app.error)
    assert len(app.session_state["tablas"][nombre]["limpia"]) == 2823                 # no se borró nada
    app.text_input(key=f"preg_{nombre}").input("¿Cuál fue el margen bruto de 2004?").run()
    assert any("no está definido" in w.value for w in app.warning)


def test_lectura_ambiguedad_auditoria_y_aprobacion(app):
    nombre = "sales_data_sample"
    app.session_state["activa"] = nombre
    app.session_state["pagina"] = "💬  Pregúntale a tus datos"
    app.run()
    # Respuesta con lectura accionable
    app.text_input(key=f"preg_{nombre}").input("venta por territorio en 2004").run()
    assert not app.exception
    assert any("Lectura" in str(m.value) and "2003" in str(m.value) for m in app.markdown)
    # Pregunta ambigua: la app pregunta y se puede cambiar a «mercado»
    app.text_input(key=f"preg_{nombre}").input("¿Cuánto vendimos en motos en Japón?").run()
    assert any("puede ser dos cosas" in str(m.value) for m in app.markdown)
    app.button(key=f"amb_{nombre}_Japan_TERRITORY").click().run()
    assert not app.exception
    assert any("48.773,69" in str(m.value) for m in app.markdown)
    aud = app.session_state["auditoria"]
    assert len(aud) >= 3 and aud[-1]["sql"].count("TERRITORY") >= 1
    # Aprobación del informe
    app.session_state["pagina"] = "📄  Informe"
    app.run()
    assert not app.exception
    assert any("BORRADOR" in str(m.value) for m in app.markdown)
    # Controles de riesgo muestra el registro; Detalles y Dashboard muestran la métrica principal frente a la línea base
    for pagina in ("🔒  Seguridad", "📋  Ficha de los datos", "📊  Dashboard"):
        app.session_state["pagina"] = pagina
        app.run()
        assert not app.exception, pagina
    assert any("Línea base" in str(m.value) or "línea base" in str(m.value) for m in app.markdown)


def test_ejemplo_clientes_lab3(app):
    app.session_state["pagina"] = "🏠  Inicio"
    app.run()
    next(b for b in app.button if "Clientes (términos" in b.label).click()
    app.run()
    assert not app.exception
    t = app.session_state["tablas"]["clientes_lab3"]
    assert t["plantilla"] == "Clientes (Lab 3)" and "nombre" in t["limpia"].columns
    app.session_state["activa"] = "clientes_lab3"
    app.session_state["pagina"] = "💬  Pregúntale a tus datos"
    app.run()
    app.text_input(key="preg_clientes_lab3").input("Lista las cuentas en riesgo").run()
    assert not app.exception and not app.error


def test_guardar_y_abrir_proyecto(app):
    """El proyecto guardado se abre igual: mismos datos limpios y transformados, métricas, términos y auditoría."""
    from modulos import proyecto, transformacion
    from modulos.limpieza import limpiar
    ss = app.session_state
    sesion = {k: ss[k] for k in (*proyecto.CLAVES_SESION, "aclaraciones") if k in ss}
    datos = proyecto.guardar(ss["tablas"], sesion, ss["activa"], "prueba")
    p = proyecto.abrir(datos)
    assert set(p["tablas"]) == set(ss["tablas"])
    for n, t in p["tablas"].items():
        base, _, _ = limpiar(t["original"], t["opciones"])
        limpia, _ = transformacion.aplicar(base, t["pasos"])
        orig = ss["tablas"][n]["limpia"]
        assert list(limpia.columns) == list(orig.columns) and len(limpia) == len(orig), n
        assert limpia.reset_index(drop=True).astype(str).equals(orig.reset_index(drop=True).astype(str)), n
    assert p["sesion"]["metricas"] == ss["metricas"] and p["sesion"]["terminos"] == ss["terminos"]
    assert len(p["sesion"]["auditoria"]) == len(ss["auditoria"])
    with pytest.raises(ValueError):
        proyecto.abrir(b"no es un zip")


def test_mapa_y_comparar_modelos_en_pantalla():
    """Dashboard con el ejemplo de coordenadas (mapa de puntos) y el comparador de modelos sin clave (botón desactivado)."""
    at = AppTest.from_file(APP, default_timeout=240)
    at.run()
    at.button(key="ej_sucursales_chile.csv").click()
    at.run()
    assert not at.exception
    at.session_state["pagina"] = "📊  Dashboard"
    at.run()
    assert not at.exception
    assert any("mapa" in m.value.lower() for m in at.markdown), "falta la sección del mapa"
    at.session_state["menu_completo"] = True
    at.run()
    at.session_state["pagina"] = "✅  Comprobar cifras"
    at.run()
    assert not at.exception
    btn = next(b for b in at.button if "Comparar con las preguntas" in b.label)
    assert btn.disabled                                  # sin clave de IA no se puede comparar


def test_mis_graficos_en_dashboard_y_proyecto(app):
    """Los gráficos agregados aparecen en el Dashboard, se pueden quitar y viajan en el archivo del proyecto."""
    from modulos import proyecto, visuales
    ss = app.session_state
    ss["activa"] = "sales_data_sample"
    ss["visuales"] = {"sales_data_sample": [
        visuales.nuevo("🧱 Columnas apiladas", eje="PRODUCTLINE", valor="SALES", leyenda="DEALSIZE"),
        visuales.nuevo("🔢 Tarjeta (KPI)", valor="SALES", titulo="Venta total")]}
    ss["pagina"] = "📊  Dashboard"
    app.run()
    assert not app.exception
    assert any("Venta total" in m.value for m in app.markdown)
    borrar = next(b for b in app.button if b.key and b.key.startswith("del_"))
    borrar.click()
    app.run()
    assert len(app.session_state["visuales"]["sales_data_sample"]) == 1
    sesion = {k: app.session_state[k] for k in proyecto.CLAVES_SESION if k in app.session_state}
    p = proyecto.abrir(proyecto.guardar(app.session_state["tablas"], sesion, "sales_data_sample"))
    assert p["sesion"]["visuales"]["sales_data_sample"][0]["tipo"] == "🔢 Tarjeta (KPI)"


def test_preguntas_clave_en_pantalla_y_en_el_informe(app):
    """Al cargar, la app propone preguntas clave; se pueden desmarcar, agregar propias y llegan al informe."""
    ss = app.session_state
    ss["activa"] = "ventas_tienda_con_errores"
    ss["pagina"] = "🏠  Inicio"
    app.run()
    assert any("Preguntas clave para" in m.value for m in app.markdown)
    assert any("De qué se trata" in m.value for m in app.markdown)
    ss["pagina"] = "💡  Preguntas clave"
    app.run()
    assert not app.exception
    cajas = [c for c in app.checkbox if c.key and c.key.startswith("pq_inc_ventas_tienda_con_errores_")]
    assert len(cajas) >= 6 and all(c.value for c in cajas)
    cajas[0].uncheck()
    app.run()
    assert len(ss["preguntas_sel"]["ventas_tienda_con_errores"]) == len(cajas) - 1
    rapida = next(b for b in app.button if b.key and b.key.startswith("pq_rapida_ventas_tienda_con_errores_"))
    rapida.click()
    app.run()
    assert app.text_input(key="pq_txt_ventas_tienda_con_errores").value == rapida.label.lstrip("• ")
    app.text_input(key="pq_txt_ventas_tienda_con_errores").input("Total de Venta por ciudad")
    app.run()
    assert not app.exception and any("Respuesta:" in m.value for m in app.markdown)
    app.button(key="pq_add_ventas_tienda_con_errores").click()
    app.run()
    assert not app.exception
    assert ss["preguntas_propias"]["ventas_tienda_con_errores"][0]["pregunta"] == "Total de Venta por ciudad"
    ss["pagina"] = "📄  Informe"
    app.run()
    assert not app.exception
    assert any("Preguntas clave de negocio (" in m.value for m in app.markdown)
    assert any("Total de Venta por ciudad" in m.value for m in app.markdown)


def test_preguntas_varias_a_la_vez_arman_el_informe(app):
    """Modo «varias a la vez»: se marcan preguntas, las respuestas salen abajo y el informe queda solo con ellas."""
    ss = app.session_state
    n = "sales_data_sample"
    ss["activa"] = n
    ss["pagina"] = "💡  Preguntas clave"
    app.run()
    app.radio(key=f"pq_modo_{n}").set_value("☑️ Varias preguntas a la vez (para armar el informe)")
    app.run()
    assert not app.exception
    clave = [c for c in app.checkbox if c.key and c.key.startswith(f"pq_multi_{n}_")]
    rapida = [c for c in app.checkbox if c.key and c.key.startswith(f"pq_multi_r_{n}_")]
    assert len(clave) >= 6 and rapida
    clave[0].check()
    clave[2].check()
    rapida[0].check()
    app.run()
    assert not app.exception
    assert any("Respuestas (3)" in m.value for m in app.markdown)
    app.button(key=f"pq_multi_inf_{n}").click()
    app.run()
    assert not app.exception
    assert ss["pagina"] == "📄  Informe"
    assert len(ss["preguntas_sel"][n]) == 3
    assert any("Preguntas clave de negocio (3)" in m.value for m in app.markdown)


def test_cambiar_grafico_y_llevarlo_al_dashboard(app):
    ss = app.session_state
    n = "ventas_tienda_con_errores"
    ss["activa"] = n
    ss["pagina"] = "💡  Preguntas clave"
    app.run()
    sel = next(s for s in app.selectbox if s.key and s.key.startswith(f"pq_tipo_{n}_aporte_"))
    sel.set_value("🧩 Mapa de árbol")
    app.run()
    assert not app.exception
    pid = sel.key.split(f"pq_tipo_{n}_", 1)[1]
    assert ss["pq_graficos"][n][pid] == "🧩 Mapa de árbol"
    antes = len(ss["visuales"].get(n, []))
    app.button(key=f"pq_dash_{n}_{pid}").click()
    app.run()
    assert not app.exception and len(ss["visuales"][n]) == antes + 1
    ss["pagina"] = "📊  Dashboard"
    app.run()
    assert not app.exception


def test_manual_de_usuario_descargable(app):
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent / "static" / "manual"
    assert (raiz / "Manual_de_usuario_DataCleanboard.pdf").stat().st_size > 10_000
    app.session_state["pagina"] = "🏠  Inicio"
    app.run()
    assert not app.exception
    assert any("Primera vez en DataCleanboard" in m.value for m in app.markdown)


@pytest.mark.parametrize("idioma_, sufijo", [("es", ""), ("en", "_en"), ("pt", "_pt")])
def test_manual_en_el_idioma_de_la_app(idioma_, sufijo):
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent / "static" / "manual"
    at = AppTest.from_file(APP, default_timeout=240)          # aparte: la app compartida sigue en español
    at.query_params["lang"] = idioma_
    at.run()
    assert not at.exception
    for ext in ("pdf", "docx"):
        nombre = f"Manual_de_usuario_DataCleanboard{sufijo}.{ext}"
        assert (raiz / nombre).stat().st_size > 1_000_000
        assert any(b.key == f"man_pie_{nombre}" for b in at.get("download_button"))


def test_cambiar_tipo_de_grafico_en_el_dashboard(app):
    """Cada gráfico del Dashboard trae su lista de tipos y cambia ahí mismo, sin perder campos."""
    from modulos import visuales
    ss = app.session_state
    ss["activa"] = "sales_data_sample"
    v = visuales.nuevo("📊 Columnas", eje="PRODUCTLINE", valor="SALES", titulo="Venta por línea")
    ss["visuales"] = {"sales_data_sample": [v]}
    ss["pagina"] = "📊  Dashboard"
    app.run()
    sel = app.selectbox(key=f"tipo_rap_{v['id']}")
    assert "🍩 Dona" in sel.options and "🔢 Tarjeta (KPI)" in sel.options and "🔵 Dispersión" not in sel.options
    sel.set_value("🍩 Dona")
    app.run()
    assert not app.exception
    w = ss["visuales"]["sales_data_sample"][0]
    assert w["tipo"] == "🍩 Dona" and w["eje"] == "PRODUCTLINE" and w["valor"] == "SALES"


def test_titulo_del_grafico_no_queda_bajo_los_botones():
    """El título baja a su propia franja (debajo de zoom/PNG) y los títulos largos se parten en líneas."""
    import plotly.graph_objects as go
    from modulos import graficos as gr
    largo = "¿Qué categoría aporta más Venta y cuánto pesa cada una en el total del periodo?"
    t = gr._partir_titulo(largo)
    assert "<br>" in t and all(len(x) <= 52 for x in t.split("<br>"))
    assert gr._partir_titulo("Corto<br><sup>nota</sup>") == "Corto<br><sup>nota</sup>"
    fig = gr._base(go.Figure(go.Bar(x=["a"], y=[1])), 320, largo)
    assert fig.layout.margin.t >= 66


def test_cambiar_tipo_de_los_graficos_automaticos(app):
    """Cada gráfico automático del Dashboard trae su lista de tipos y funciona con todos."""
    ss = app.session_state
    ss["activa"] = "sales_data_sample"
    ss["pagina"] = "📊  Dashboard"
    app.run()
    assert not app.exception
    listas = {s.key.split("_auto_", 1)[1]: s for s in app.selectbox if s.key and "_auto_" in s.key}
    assert {"dist_seg", "prom_seg", "hist", "eta", "corr", "disp"} <= set(listas)
    for clave, sel in listas.items():
        for op in sel.options[1:]:
            app.selectbox(key=sel.key).set_value(op)
            app.run()
            assert not app.exception, (clave, op)
        app.selectbox(key=sel.key).set_value(sel.options[0])
        app.run()
    # sin segmentar: los gráficos de distribución y de evolución por mes también se pueden cambiar
    app.selectbox(key="dash_sales_data_sample_seg").set_value("(ninguno)")
    app.run()
    for clave in ("dist_met", "mes"):
        sel = app.selectbox(key=f"dash_sales_data_sample_auto_{clave}")
        sel.set_value(sel.options[-1])
        app.run()
        assert not app.exception


def test_marca_de_la_empresa_visible_en_menu_e_informe(app):
    """El logo y el color se pueden poner desde el menú lateral (cualquier página) y arriba del Informe, aun sin datos."""
    import io

    from PIL import Image
    app.session_state["pagina"] = "📊  Dashboard"
    app.run()
    assert not app.exception
    app.text_input(key="marca_area").input("Finanzas")
    app.color_picker(key="marca_color").pick("#C8102E")
    app.run()
    assert app.session_state["marca"]["area"] == "Finanzas" and app.session_state["marca"]["color"].upper() == "#C8102E"
    app.session_state["pagina"] = "📄  Informe"
    app.run()
    assert not app.exception
    assert any("Marca de tu empresa" in e.label for e in app.expander)
    assert app.text_input(key="marca_area").value == "Finanzas"
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), "red").save(buf, format="PNG")
    assert app.session_state["marca"].get("logo") is None and buf.getvalue()


def test_segmentar_dashboard_por_pais(app):
    """El país aparece en «Segmentar por» aunque tenga muchos valores, y los gráficos por país funcionan."""
    ss = app.session_state
    ss["activa"] = "sales_data_sample"
    ss["pagina"] = "📊  Dashboard"
    app.run()
    sel = app.selectbox(key="dash_sales_data_sample_seg")
    assert "🌍 COUNTRY (país)" in sel.options
    sel.set_value("COUNTRY")
    app.run()
    assert not app.exception
    assert "USA" in app.selectbox(key="dash_sales_data_sample_filtro").options
    titulos = " ".join(m.value for m in app.markdown) + str([c.proto for c in app.get("plotly_chart")])
    assert "por COUNTRY" in titulos
    for clave in ("dist_seg", "prom_seg"):
        s = app.selectbox(key=f"dash_sales_data_sample_auto_{clave}")
        s.set_value(s.options[-1])
        app.run()
        assert not app.exception, clave
        s.set_value(s.options[0])
        app.run()
    app.selectbox(key="dash_sales_data_sample_filtro").set_value("France")
    app.run()
    assert not app.exception


def test_paginas_nuevas_de_negocio(app):
    """Pronóstico, recomendaciones y cierre de mes con el ejemplo de ventas; el menú simple esconde lo avanzado."""
    ss = app.session_state
    ss["activa"] = "sales_data_sample"
    ss["pagina"] = "📅  Cierre de mes"
    ss["menu_completo"] = False
    app.run()
    assert not app.exception and not app.error
    assert any("Descargar todo" in b.label for b in app.get("download_button"))
    opciones = app.sidebar.radio[0].options
    assert "🔧  Preparar columnas" not in opciones and "🎯  Recomendaciones" in opciones
    ss["menu_completo"] = True
    app.run()
    assert not app.exception and "🔧  Preparar columnas" in app.sidebar.radio[0].options
    ss["pagina"] = "📄  Informe"
    app.run()
    next(b for b in app.button if "Preparar archivos" in b.label).click()
    app.run()
    assert not app.exception
    docs = ss["docs"]["sales_data_sample"]
    assert docs["pdf"].startswith(b"%PDF") and docs["word"][:2] == b"PK"


def test_pagina_chile_solo_con_datos_chilenos():
    """«Chile» no aparece en el menú con datos que no son chilenos; aparece al cargar el registro del SII."""
    at = AppTest.from_file(APP, default_timeout=240)
    at.run()
    at.button(key=f"ej_{DEMO}").click()
    at.run()
    assert "🇨🇱  Chile: RUT, UF y SII" not in at.sidebar.radio[0].options
    at.button(key="ej_RCV ventas SII (ejemplo).csv").click()
    at.run()
    assert "🇨🇱  Chile: RUT, UF y SII" in at.sidebar.radio[0].options
    at.session_state["pagina"] = "🇨🇱  Chile: RUT, UF y SII"
    at.run()
    assert not at.exception and not at.error
    assert at.selectbox(key="sel_chile").options == ["rcv_ventas_sii_ejemplo"]
    assert len(at.tabs) == 3                       # SII, RUT y Pesos/UF (sin regiones en ese archivo)
