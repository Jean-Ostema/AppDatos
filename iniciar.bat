@echo off
setlocal
title DataLab - Analiza tus datos
cd /d "%~dp0"

rem --- 1. Buscar Python (python o el lanzador py) ---
set "PYBASE="
python --version >nul 2>nul && set "PYBASE=python"
if not defined PYBASE (
  py -3 --version >nul 2>nul && set "PYBASE=py -3"
)
if not defined PYBASE (
  echo No se encontro Python. Instalalo desde https://www.python.org/downloads/
  echo y marca la casilla "Add python.exe to PATH". Luego vuelve a abrir este archivo.
  pause
  exit /b 1
)

set "VENVPY=%~dp0.venv\Scripts\python.exe"

rem --- 2. Si el entorno esta incompleto o roto, se borra y se crea de nuevo ---
if exist "%~dp0.venv" if not exist "%VENVPY%" (
  echo El entorno .venv esta incompleto. Se va a crear de nuevo...
  rmdir /s /q "%~dp0.venv"
)
if not exist "%VENVPY%" (
  echo Primera vez: creando el entorno. Puede tardar unos minutos...
  %PYBASE% -m venv "%~dp0.venv"
  if errorlevel 1 (
    echo No se pudo crear el entorno virtual. Copia este mensaje y envialo.
    pause
    exit /b 1
  )
)

rem --- 3. Instalar las librerias si falta alguna ---
"%VENVPY%" -c "import streamlit, pandas, plotly, duckdb, openpyxl, sqlalchemy, docx, fpdf, matplotlib, pptx" >nul 2>nul
if errorlevel 1 (
  echo Instalando o actualizando librerias. Esto solo pasa la primera vez o tras una actualizacion...
  "%VENVPY%" -m pip install --upgrade pip
  "%VENVPY%" -m pip install -r "%~dp0requirements.txt"
  if errorlevel 1 (
    echo La instalacion fallo. Revisa tu conexion a internet, copia este mensaje y envialo.
    pause
    exit /b 1
  )
)

rem --- 4. Abrir la app ---
echo.
echo Abriendo DataLab en el navegador. Para cerrar la app, cierra esta ventana.
"%VENVPY%" -m streamlit run "%~dp0app.py"
pause
