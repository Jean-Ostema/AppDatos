@echo off
rem Crea en el Escritorio un acceso directo "DataCleanboard - Datos confiables" con el logo de DataCleanboard.
set "URL=https://appdatos-mqlf6yngbetacjihb9maow.streamlit.app"
set "ICONO=%~dp0static\marca\DataLab.ico"
set "DESTINO=%USERPROFILE%\Desktop\DataCleanboard - Datos confiables.url"
(
echo [InternetShortcut]
echo URL=%URL%
echo IconFile=%ICONO%
echo IconIndex=0
) > "%DESTINO%"
echo Listo: se creo "DataCleanboard - Datos confiables" en tu Escritorio.
pause
