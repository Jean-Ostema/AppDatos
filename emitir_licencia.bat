@echo off
rem Crea una clave de licencia para una empresa que compró DataCleanboard (solo en el computador del dueño de DataCleanboard).
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" herramientas\licencias.py emitir
echo.
pause
