@echo off
rem Abre el Panel de administracion de DataCleanboard (pagina web, aplicacion y licencias). Solo para el dueno de DataCleanboard.
title DataCleanboard - Panel de administracion
cd /d "%~dp0"
rem El panel usa el puerto 8599 para no chocar con la app (8501) ni con otras copias abiertas.
rem Si el panel ya esta abierto, solo abre el navegador.
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient('127.0.0.1', 8599)).Close(); exit 0 } catch { exit 1 }" >nul 2>nul
if not errorlevel 1 (
  start "" http://localhost:8599
  exit /b 0
)
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Abriendo el panel en el navegador (http://localhost:8599). Para cerrarlo, cierra esta ventana.
"%PY%" -m streamlit run herramientas\panel_admin.py --server.address localhost --server.port 8599 --server.headless false
pause
