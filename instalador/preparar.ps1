# Prepara la carpeta "dist\DataCleanboard" con Python incluido y todas las librerías, lista para el instalador.
# Se ejecuta en Windows (GitHub Actions o un PC con PowerShell). No necesita Python instalado.
param([string]$PyMenor = "3.13")
$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$raiz = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $raiz "dist\DataCleanboard"
if (Test-Path $dist) { Remove-Item -Recurse -Force $dist }
New-Item -ItemType Directory -Force -Path $dist | Out-Null

# 1. Python "embebido" (oficial de python.org): la última versión 3.13.x que tenga paquete embebido
$indice = (Invoke-WebRequest -UseBasicParsing "https://www.python.org/ftp/python/").Content
$versiones = [regex]::Matches($indice, "href=`"($([regex]::Escape($PyMenor))\.\d+)/`"") | ForEach-Object { $_.Groups[1].Value } |
  Sort-Object { [version]$_ } -Descending -Unique
$zip = Join-Path $env:TEMP "python-embed.zip"
$usada = $null
foreach ($v in $versiones) {
  try {
    Invoke-WebRequest -UseBasicParsing "https://www.python.org/ftp/python/$v/python-$v-embed-amd64.zip" -OutFile $zip
    $usada = $v; break
  } catch { Write-Host "Sin paquete embebido para $v" }
}
if (-not $usada) { throw "No se encontró Python $PyMenor embebido" }
Write-Host "Python $usada"
$py = Join-Path $dist "python"
Expand-Archive $zip -DestinationPath $py
# habilita "import site" para que encuentre las librerías instaladas
Get-ChildItem $py -Filter "python*._pth" | ForEach-Object {
  (Get-Content $_.FullName) -replace "^#\s*import site", "import site" | Set-Content $_.FullName
  Add-Content $_.FullName "..\app"
}

# 2. pip y librerías (versiones fijas de requirements.txt, sin pytest)
Invoke-WebRequest -UseBasicParsing "https://bootstrap.pypa.io/get-pip.py" -OutFile (Join-Path $env:TEMP "get-pip.py")
& "$py\python.exe" (Join-Path $env:TEMP "get-pip.py") --no-warn-script-location
if ($LASTEXITCODE -ne 0) { throw "pip" }
$req = Join-Path $env:TEMP "req.txt"
Get-Content (Join-Path $raiz "requirements.txt") | Where-Object { $_ -notmatch "^pytest" } | Set-Content $req
& "$py\python.exe" -m pip install --no-warn-script-location --only-binary=:all: -r $req
if ($LASTEXITCODE -ne 0) { throw "librerías" }
& "$py\python.exe" -m pip uninstall -y pip | Out-Null

# 3. La aplicación
$app = Join-Path $dist "app"
New-Item -ItemType Directory -Force -Path $app | Out-Null
foreach ($x in @("app.py", "modulos", "static", "datos_ejemplo", "plantillas_base", ".streamlit", "README.md", "requirements.txt")) {
  Copy-Item -Recurse (Join-Path $raiz $x) $app
}
# Datos del producto, política de privacidad y términos (no se copia la página web ni el video)
$docs = Join-Path $app "docs"
New-Item -ItemType Directory -Force -Path $docs | Out-Null
foreach ($x in @("producto.json", "privacidad.md", "privacidad.en.md", "privacidad.pt.md", "terminos.md", "terminos.en.md", "terminos.pt.md")) { Copy-Item (Join-Path $raiz "docs\$x") $docs }
Copy-Item (Join-Path $PSScriptRoot "DataCleanboard.bat") $dist
Copy-Item (Join-Path $PSScriptRoot "DataCleanboard.vbs") $dist
Copy-Item (Join-Path $raiz "static\marca\DataLab.ico") (Join-Path $dist "DataCleanboard.ico")

# 4. Prueba rápida: las librerías cargan con el Python incluido
& "$py\python.exe" -c "import sys; sys.path.insert(0, r'$app'); import streamlit, pandas, plotly, duckdb, docx, fpdf, pptx, matplotlib, pypdf, psycopg2, pymysql, pymssql, cryptography.hazmat.primitives.hashes; from modulos import pronostico, chile, cierre, licencia, requerimiento; print('OK', licencia.producto()['version'], sys.version)"
if ($LASTEXITCODE -ne 0) { throw "prueba" }
Get-ChildItem -Recurse $py -Include "__pycache__" -Directory | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Listo: $dist"
