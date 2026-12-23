@echo off
title DataCleanboard - Pruebas automaticas
cd /d "%~dp0"
set "VENVPY=%~dp0.venv\Scripts\python.exe"
if not exist "%VENVPY%" (
  echo Primero abre la app una vez con iniciar.bat para instalar todo.
  pause
  exit /b 1
)
echo Ejecutando las pruebas automaticas. Tarda menos de un minuto...
"%VENVPY%" -m pytest -q "%~dp0tests"
echo.
echo Si la ultima linea dice "passed" sin "failed", todo funciona.
pause
