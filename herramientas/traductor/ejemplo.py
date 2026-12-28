"""Cambia textos de docs/ como lo haría el Panel, para probar el traductor (solo en pruebas: no se publica)."""
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"


def cambiar(docs: Path = DOCS) -> None:
    def editar(archivo, cambio):
        d = json.loads((docs / archivo).read_text(encoding="utf-8"))
        cambio(d)
        (docs / archivo).write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def producto(p):
        p["avisos"]["web"] = "Oferta de fin de año: 20% de descuento en todos los planes hasta el 31 de enero."
        p["planes"][0]["incluye"].append("Capacitación por videollamada para tu equipo (2 horas)")
        p["preguntas_frecuentes"].insert(0, {
            "pregunta": "¿Puedo pagar con transferencia?",
            "respuesta": "Sí. Escríbenos por WhatsApp y te enviamos los datos. Tu clave llega el mismo día hábil."})

    def portada(p):                                   # cambia solo el español: el inglés y el portugués quedan viejos
        p["es"]["bajada"] = "DataCleanboard limpia tu archivo, lo analiza y te dice qué hacer para vender más. Tus datos no salen de tu computador."

    def articulos(d):                                 # artículo nuevo, escrito solo en español
        d["articulos"].insert(0, {
            "id": "prueba-traductor", "tipo": "articulo", "fecha": "2026-12-28", "categoria": "limpieza", "icono": "🧹",
            "imagen": "", "autor": "Equipo DataCleanboard", "publicado": True, "destacado": False,
            "es": {"titulo": "Cinco errores que arruinan una planilla de ventas",
                   "resumen": "Los errores más comunes y cómo corregirlos en minutos.",
                   "cuerpo": "Una planilla desordenada te hace **perder ventas**.\n\n## Los errores\n\n1. Filas repetidas.\n"
                             "2. Fechas escritas de 3 formas distintas.\n\nPruébalo gratis en [la página](./#descargar)."}})

    editar("producto.json", producto)
    editar("portada.json", portada)
    editar("articulos.json", articulos)


if __name__ == "__main__":
    cambiar()
