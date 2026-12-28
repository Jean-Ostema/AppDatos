@echo off
rem Lanzador de DataCleanboard instalado (trae su propio Python: no hay que instalar nada).
title DataCleanboard
cd /d "%~dp0app"
set "PY=%~dp0python\python.exe"
rem Versión instalada: activa la licencia y la prueba gratis (solo si están encendidas en docs\producto.json)
set "DATALAB_EDICION=escritorio"
rem Si DataCleanboard ya está abierto, solo abre el navegador
powershell -NoProfile -Command "try { (New-Object Net.Sockets.TcpClient('127.0.0.1', 8501)).Close(); exit 0 } catch { exit 1 }" >nul 2>nul
if not errorlevel 1 (
  start "" http://localhost:8501
  exit /b 0
)
rem Mensajes de esta ventana en el idioma de Windows (la app elige el suyo segun el navegador). Sin tildes: la consola
rem de Windows no siempre las muestra bien.
set "IDIOMA="
for /f %%i in ('powershell -NoProfile -Command "(Get-UICulture).TwoLetterISOLanguageName" 2^>nul') do set "IDIOMA=%%i"
if "%IDIOMA%"=="en" (
  title DataCleanboard - close this window to exit
  echo Opening DataCleanboard in your browser...
  echo To close DataCleanboard, close this window.
) else if "%IDIOMA%"=="pt" (
  title DataCleanboard - feche esta janela para sair
  echo Abrindo o DataCleanboard no seu navegador...
  echo Para fechar o DataCleanboard, feche esta janela.
) else (
  title DataCleanboard - cierra esta ventana para salir
  echo Abriendo DataCleanboard en tu navegador...
  echo Para cerrar DataCleanboard, cierra esta ventana.
)
"%PY%" -m streamlit run app.py --server.headless false --browser.gatherUsageStats false --server.port 8501
