"""Requerimiento del jefe: se sube (Word, PDF o texto) o se escribe, y la app lo convierte en tareas resueltas.

Dos modos de trabajo, los dos automáticos:
- «Automático»: el flujo de siempre (limpieza, preguntas clave, dashboard e informe que arma la app sola).
- «Automático según el requerimiento»: la app lee el pedido y arma sola la limpieza, las preguntas, los indicadores,
  los gráficos, el dashboard y el informe que se piden, y nada más.

Este módulo no usa Streamlit: recibe el texto y la tabla y devuelve la lista de tareas. Las preguntas se responden
con el mismo motor de «Pregúntale a tus datos» (reglas en español o IA, si está configurada), así que las cifras
salen de una consulta SQL que se puede revisar.
"""
from __future__ import annotations

import io
import re

import pandas as pd

from . import nl
from . import preguntas as pq

EXTENSIONES = ["txt", "md", "docx", "pdf"]
MODO_AUTO, MODO_REQ = "auto", "req"
NOMBRE_MODO = {MODO_AUTO: "⚡ Automático", MODO_REQ: "📝 Automático según el requerimiento"}

# ───────────────────────────── Lectura del archivo ─────────────────────────────


def leer_archivo(nombre: str, datos: bytes) -> str:
    """Texto de un requerimiento en Word (.docx), PDF o texto plano. Lanza ValueError si no se puede leer."""
    ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    if ext == "docx":
        from docx import Document
        doc = Document(io.BytesIO(datos))
        partes = [p.text for p in doc.paragraphs]
        for tabla in doc.tables:                 # los pedidos a veces vienen en una tabla («Indicador | Detalle»)
            for fila in tabla.rows:
                celdas = list(dict.fromkeys(c.text.strip() for c in fila.cells if c.text.strip()))
                if celdas:
                    partes.append(" · ".join(celdas))
        texto = "\n".join(partes)
    elif ext == "pdf":
        try:
            from pypdf import PdfReader
        except ImportError as e:  # pragma: no cover
            raise ValueError("Para leer PDF falta instalar «pypdf». Copia el texto y pégalo en el cuadro.") from e
        lector = PdfReader(io.BytesIO(datos))
        texto = "\n".join((pag.extract_text() or "") for pag in lector.pages)
    elif ext in ("txt", "md", ""):
        for cod in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                texto = datos.decode(cod)
                break
            except UnicodeDecodeError:
                continue
    else:
        raise ValueError(f"Formato «.{ext}» no soportado. Usa Word (.docx), PDF o texto (.txt).")
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not texto:
        raise ValueError("El archivo no tiene texto que se pueda leer (¿es un PDF escaneado?). Escribe el pedido en el cuadro.")
    return texto


# ───────────────────────────── Separar el texto en pedidos ─────────────────────────────

_VINETA = re.compile(r"^\s*(?:[-*•·▪●◦►>✓✔]+|\(?\d{1,2}[.)\-:]|\(?[a-zA-Z][.)])\s+")
_CORTESIA = re.compile(
    r"^(?:(?:hola|buen(?:os|as)? (?:dias|tardes|noches)|estimad[oa]s?|equipo|saludos(?: cordiales)?|atentamente|atte\.?|"
    r"gracias|muchas gracias|quedo atent[oa]|cordialmente|un abrazo|espero que (?:esten|estes|este) bien)\b[\s,.!:;]*)+",
    re.I)
_PREFIJOS = re.compile(
    r"^(?:(?:por favor|porfa|favor(?: de)?|necesito(?: que)?(?: me)?|necesitamos|requiero|requerimos|se requiere|se necesita|"
    r"quiero|queremos|me gustaria|nos gustaria|podrias|podrian|puedes|pueden|el informe debe (?:incluir|tener|mostrar)|"
    r"(?:el|la) (?:dashboard|tablero|informe|reporte) debe (?:incluir|tener|mostrar)|incluir|agregar|"
    r"(?:saber|ver|conocer|tener|revisar|analizar|calcular|obtener|mostrar|muestrame|dame|indicar|indica)(?: cual(?:es)? (?:es|son))?)"
    r"[\s,:]+)+")
_LIMPIEZA = re.compile(r"duplicad|faltante|vaci[oa]s?\b|nulos?\b|en blanco|sin dato|limpi|personales|privacidad|anonim")
_DASH = re.compile(r"\b(dashboard|tablero|panel)\b")
_INFORME = re.compile(r"\b(informe|reporte|presentacion|diapositivas|power ?point|ppt|word|pdf|excel)\b")
_PIDE_DATO = re.compile(
    r"\b(cuant[oa]s?|cantidad|numero de|registros|conteo|total(?:es)?|suma|promedio|media|mediana|maximo|minimo|top|ranking|"
    r"mayor(?:es)?|menor(?:es)?|mejor(?:es)?|peor(?:es)?|por|cada|segun|evolucion|tendencia|mes(?:es)?|mensual|anual|trimestr\w*|"
    r"cual(?:es)?|que|quien(?:es)?|lista\w*|comparar|comparacion|participacion|distribucion)\b")


def partir(texto: str) -> list[str]:
    """Un pedido por línea o por oración. Quita viñetas, números y saludos."""
    salida = []
    for linea in (texto or "").split("\n"):
        linea = _VINETA.sub("", linea).strip()
        if not linea:
            continue
        for parte in re.split(r"(?<=[?!.;])\s+(?=[¿¡A-ZÁÉÍÓÚÑ0-9])|;\s*|\s+(?:y además|además|y también)\s+", linea):
            parte = parte.strip(" -–—:,")
            if len(parte) >= 4:
                salida.append(parte)
    return list(dict.fromkeys(salida))


def _pregunta_limpia(item: str) -> str:
    """El pedido sin cortesías ni «necesito saber…», que es lo que entiende el motor de preguntas."""
    t = nl.norm(item)
    t = _CORTESIA.sub("", t).strip()
    t = _PREFIJOS.sub("", t).strip(" ¿?¡!.:,")
    return t


# ───────────────────────────── Limpieza pedida ─────────────────────────────


def pedido_limpieza(texto: str) -> tuple[dict, list[str]]:
    """Cambios a las reglas de limpieza que pide el texto: ({campo de Opciones: valor}, [frases que lo explican])."""
    cambios, notas = {}, []
    for item in partir(texto):
        t = nl.norm(item)
        if not _LIMPIEZA.search(t):
            continue
        if "duplicad" in t:
            no = re.search(r"\b(no|sin) (elimin|quit|borr|sac)\w*", t) or re.search(r"\b(mantener|conservar|dejar)\b.*duplicad", t)
            cambios["quitar_duplicados"] = not no
            notas.append("Mantener los duplicados" if no else "Eliminar las filas duplicadas")
        if re.search(r"faltante|vaci[oa]s?\b|nulos?\b|en blanco|sin dato", t):
            if re.search(r"\b(no|sin) (reemplaz|rellen|complet|imput)\w*|\bdej\w*\b.*\b(en blanco|vaci)", t):
                cambios["imputar"] = False
                notas.append("Dejar los faltantes vacíos")
            elif re.search(r"(elimin|quit|borr|sac)\w*.*(fila|registro)|(fila|registro)\w*.*(elimin|quit|borr|sac)\w*", t):
                cambios.update(imputar=True, regla_num="Eliminar fila", regla_texto="Eliminar fila")
                notas.append("Eliminar las filas con datos faltantes")
            else:
                cambios["imputar"] = True
                if re.search(r"\b(cero|ceros|0)\b", t):
                    cambios["regla_num"] = "Cero"
                    notas.append("Reemplazar los números faltantes por 0")
                elif "mediana" in t:
                    cambios["regla_num"] = "Mediana"
                    notas.append("Reemplazar los números faltantes por la mediana")
                elif re.search(r"\b(promedio|media)\b", t):
                    cambios["regla_num"] = "Promedio"
                    notas.append("Reemplazar los números faltantes por el promedio")
                if "sin dato" in t:
                    cambios["regla_texto"] = "Texto 'Sin dato'"
                    notas.append("Marcar los textos faltantes como «Sin dato»")
                elif re.search(r"\b(moda|mas frecuente)\b", t):
                    cambios["regla_texto"] = "Moda (valor más frecuente)"
                    notas.append("Reemplazar los textos faltantes por el valor más frecuente")
                if not any(k in cambios for k in ("regla_num", "regla_texto")):
                    notas.append("Reemplazar los datos faltantes")
        if re.search(r"personales|privacidad|anonim", t) and not re.search(r"\bno (quit|elimin|borr)\w*", t):
            cambios["quitar_personales"] = True
            notas.append("Quitar las columnas con datos personales")
        if re.search(r"\blimpi", t) and not notas:
            notas.append("Limpiar los datos (limpieza automática completa)")
    return cambios, list(dict.fromkeys(notas))


def formatos_pedidos(texto: str) -> list[str]:
    """Formatos del informe que se piden en el texto: Word, PDF, PowerPoint, Excel."""
    t = nl.norm(texto or "")
    out = []
    for etq, patron in (("Word", r"\b(word|docx)\b"), ("PDF", r"\bpdf\b"), ("PowerPoint", r"\b(power ?point|pptx?|diapositivas|presentacion)\b"),
                        ("Excel", r"\b(excel|xlsx|planilla)\b")):
        if re.search(patron, t):
            out.append(etq)
    return out


def _tipo_grafico(t: str) -> str | None:
    for patron, tipo in ((r"\b(torta|pie|dona|circular|pastel)\b", "🍩 Dona"), (r"\b(linea|lineas)\b", "📈 Líneas"),
                         (r"\bbarras?\b", "📶 Barras horizontales"), (r"\bcolumnas?\b", "📊 Columnas"),
                         (r"\barea\b", "🏔️ Área"), (r"\bpareto\b", "📐 Pareto"), (r"\b(embudo|funnel)\b", "🔻 Embudo"),
                         (r"\btabla\b", "📋 Tabla / matriz")):
        if re.search(patron, t):
            return tipo
    return None


# ───────────────────────────── Pedidos de datos → respuestas ─────────────────────────────


def _pide_datos(pet: dict, t: str) -> bool:
    """¿El pedido es una pregunta sobre los datos? (y no un saludo o una frase de contexto)."""
    if pet.get("columna") or pet.get("dimensiones") or pet.get("por_tiempo") or pet.get("metrica_oficial") \
            or pet.get("filtros") or pet.get("listar") or pet.get("terminos") or pet.get("anio"):
        return True
    return bool(re.search(r"\b(cuant[oa]s|cantidad|numero de|registros|conteo)\b", t))


def _no_entendido(t: str, pet: dict) -> str | None:
    """Palabra que la persona usó para agrupar («por región») y que no corresponde a ninguna columna."""
    if pet.get("dimensiones") or pet.get("por_tiempo"):
        return None
    m = re.search(r"\b(?:por|cada|segun)\s+(?:el |la |los |las |cada )?([a-z0-9_]+(?: de [a-z0-9_]+)?)", t)
    return m.group(1) if m else None


def visual_de(pet: dict, titulo: str, df: pd.DataFrame, tipo_pedido: str | None = None) -> dict | None:
    """Campos de un gráfico del Dashboard (visuales.nuevo) que muestra exactamente la misma cifra que la respuesta.
    None cuando la pregunta usa filtros que el gráfico no puede repetir (año, umbrales, términos o métricas oficiales)."""
    if pet.get("anio") or pet.get("umbrales") or pet.get("terminos") or pet.get("metrica_oficial") or pet.get("listar"):
        return None
    calculo = pet.get("calculo") or "Conteo de filas"
    valor = pet.get("columna") if pet.get("columna") in df.columns else None
    if calculo != "Conteo de filas" and not valor:
        return None
    filtros = [{"columna": c, "valores": list(v)} for c, v in (pet.get("filtros") or {}).items()]
    base = dict(titulo=titulo[:1].upper() + titulo[1:], valor=valor, calculo=calculo, filtros=filtros, origen="requerimiento")
    pt = pet.get("por_tiempo")
    dims = pet.get("dimensiones") or []
    if pt:
        tipo = tipo_pedido if tipo_pedido in ("📊 Columnas", "🏔️ Área", "📋 Tabla / matriz") else "📈 Líneas"
        return dict(base, tipo=tipo, eje=pt["columna"], periodo={"mes": "Mes", "trimestre": "Trimestre", "año": "Año"}[pt["nivel"]],
                    leyenda=dims[0] if dims else None)
    if dims:
        tipo = tipo_pedido or ("📶 Barras horizontales" if pet.get("limite") else "📊 Columnas")
        if tipo == "📈 Líneas":
            tipo = "📊 Columnas"
        return dict(base, tipo=tipo, eje=dims[0], leyenda=dims[1] if len(dims) > 1 else None, top=pet.get("limite") or 12,
                    ancho="Mitad")
    return dict(base, tipo="🔢 Tarjeta (KPI)")


def resolver(texto: str, df: pd.DataFrame, tabla: str, metricas_oficiales: list[dict] | None = None,
             diccionario: dict | None = None, terminos: list[dict] | None = None, usar_ia: bool = True) -> dict:
    """Convierte el requerimiento en tareas resueltas con los datos.

    Devuelve dict(tareas=[…], limpieza=(cambios, notas), formatos=[…], dashboard=bool, informe=bool, contexto=[frases]).
    Cada tarea: {n, texto, tipo («indicador», «pregunta», «sin_resolver»), pregunta, respuesta, tabla, sql, visual, aviso, motor}.
    """
    metricas_oficiales = metricas_oficiales or []
    cambios, notas_limpieza = pedido_limpieza(texto)
    tareas, contexto = [], []
    pide_dash = pide_inf = False
    for item in partir(texto):
        t = nl.norm(item)
        q = _pregunta_limpia(item)
        if _DASH.search(t):
            pide_dash = True
        if _INFORME.search(t):
            pide_inf = True
        if _LIMPIEZA.search(t) and not re.search(r"\b(cuant[oa]s|cantidad|numero de|total)\b", t):
            continue                                      # va en «Limpieza pedida»
        if q and nl.es_escritura(q):
            tareas.append(dict(texto=item, tipo="sin_resolver", pregunta=q,
                               aviso="⛔ La app es de solo lectura: no borra ni modifica datos. Este pedido no se ejecutó."))
            continue
        if not q or not _PIDE_DATO.search(q):
            if not (_DASH.search(t) or _INFORME.search(t)):
                contexto.append(item)
            continue
        r = nl.responder(q, df, tabla, metricas_oficiales, usar_ia, diccionario, terminos)
        pet = r.get("peticion") or {}
        if r.get("bloqueo") == "escritura":
            tareas.append(dict(texto=item, tipo="sin_resolver", pregunta=q, aviso=r["aviso"]))
            continue
        if r.get("bloqueo") or not r.get("sql"):
            tareas.append(dict(texto=item, tipo="sin_resolver", pregunta=q,
                               aviso=r.get("aviso") or "No encontré en los datos lo que pide esta línea."))
            continue
        if not _pide_datos(pet, t):
            if not (_DASH.search(t) or _INFORME.search(t)):
                contexto.append(item)
            continue
        p = pq.propia(item, r["sql"])
        res = pq.responder(p, df, tabla)
        if res["error"]:
            tareas.append(dict(texto=item, tipo="sin_resolver", pregunta=q, aviso=f"No se pudo calcular: {res['error']}"))
            continue
        avisos = [r["aviso"]] if r.get("aviso") else []
        falta = _no_entendido(q, pet)
        if falta:
            avisos.append(f"No encontré una columna para «{falta}»: se respondió sin separar por ese grupo. "
                          "Escribe el nombre de la columna tal como aparece en los datos.")
        un_valor = res["tabla"].shape == (1, 1)
        tareas.append(dict(texto=item, tipo="indicador" if un_valor else "pregunta", pregunta=q, id=p["id"],
                           respuesta=res["respuesta"], tabla=res["tabla"], sql=r["sql"], motor=r.get("motor"),
                           grafico_datos=None if un_valor else pq.datos_grafico(p, res["tabla"]),
                           visual=None if falta else visual_de(pet, item.rstrip("?.").lstrip("¿"), df, _tipo_grafico(t)),
                           aviso=" ".join(avisos) or None, parcial=bool(falta)))
    for i, x in enumerate(tareas, 1):
        x["n"] = i
    return dict(tareas=tareas, limpieza=(cambios, notas_limpieza), formatos=formatos_pedidos(texto),
                dashboard=pide_dash, informe=pide_inf, contexto=contexto)


def ejemplo(df: pd.DataFrame) -> str:
    """Un requerimiento de ejemplo armado con las columnas de la tabla, para ver el modo funcionando."""
    rapidas = pq.lista_rapida(df, 6)
    lineas = ["Hola, para la reunión del lunes necesito un informe con lo siguiente:", "",
              "- Eliminar los duplicados y reemplazar los datos faltantes."]
    lineas += [f"- {q[:1].upper() + q[1:]}" for q in rapidas[:5]]
    lineas += ["- Armar un dashboard con estos indicadores y enviarme el informe en PDF.", "", "Gracias."]
    return "\n".join(lineas)
