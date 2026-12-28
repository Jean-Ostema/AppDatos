#!/bin/bash
cd "$(dirname "$0")"
if [ -d .venv ] && [ ! -x .venv/bin/python ]; then
  echo "El entorno .venv está incompleto. Se va a crear de nuevo..."
  rm -rf .venv
fi
if [ ! -x .venv/bin/python ]; then
  echo "Primera vez: creando el entorno. Puede tardar unos minutos..."
  python3 -m venv .venv || { echo "No se pudo crear el entorno. ¿Está instalado Python 3?"; read -r; exit 1; }
fi
if ! .venv/bin/python -c "import streamlit, pandas, plotly, duckdb, openpyxl, sqlalchemy, docx, fpdf, matplotlib, pptx, pypdf, psycopg2, pymysql, cryptography" 2>/dev/null; then
  echo "Instalando o actualizando librerías..."
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt || { echo "La instalación falló."; read -r; exit 1; }
fi
echo "Abriendo DataCleanboard en el navegador. Para cerrar la app, cierra esta ventana."
.venv/bin/python -m streamlit run app.py
