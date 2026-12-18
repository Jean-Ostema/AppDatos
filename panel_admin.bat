@echo off
rem Abre el Panel de administracion de DataLab (pagina web, aplicacion y licencias). Solo para el dueno de DataLab.
title DataLab - Panel de administracion
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Abriendo el panel en el navegador (http://localhost:8502). Para cerrarlo, cierra esta ventana.
"%PY%" -m streamlit run herramientas\panel_admin.py --server.address localhost --server.port 8502 --server.headless false
pause
