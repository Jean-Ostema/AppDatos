#!/bin/bash
# Arma dist/DataCleanboard.app (con Python incluido y todas las librerías) y el instalador dist/DataCleanboard_Mac_<tipo>.dmg.
# Se ejecuta en un Mac (GitHub Actions, flujo «Instalador de Mac»). Arma la versión del procesador donde corre:
# Apple Silicon (arm64) o Intel (x86_64). No necesita Python instalado.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(cd "$AQUI/../.." && pwd)"
PY_MENOR="${PY_MENOR:-3.13}"
case "$(uname -m)" in
  arm64)  TRIPLE=aarch64-apple-darwin; TIPO=AppleSilicon ;;
  x86_64) TRIPLE=x86_64-apple-darwin;  TIPO=Intel ;;
  *) echo "Procesador no soportado: $(uname -m)"; exit 1 ;;
esac
VERSION="$(plutil -extract version raw "$RAIZ/docs/producto.json")"
DIST="$RAIZ/dist"
APPB="$DIST/DataCleanboard.app"
RES="$APPB/Contents/Resources"
TMP="$(mktemp -d)"
rm -rf "$APPB" "$DIST/DataCleanboard_Mac_$TIPO.dmg"
mkdir -p "$APPB/Contents/MacOS" "$RES"
echo "DataCleanboard $VERSION para Mac $TIPO"

# 1. Python independiente (python-build-standalone): la última versión 3.13.x publicada, con su suma de control
PBS=https://github.com/astral-sh/python-build-standalone/releases
TAG="$(curl -fsSL -o /dev/null -w '%{url_effective}' "$PBS/latest" | sed 's|.*/tag/||')"
curl -fsSL "$PBS/download/$TAG/SHA256SUMS" -o "$TMP/SHA256SUMS"
LINEA="$(grep -E " cpython-${PY_MENOR}\.[0-9]+\+[0-9]+-${TRIPLE}-install_only\.tar\.gz\$" "$TMP/SHA256SUMS" | head -1 || true)"
[ -n "$LINEA" ] || { echo "No se encontró Python $PY_MENOR para $TRIPLE en la versión $TAG"; exit 1; }
SUMA="${LINEA%% *}"; ARCHIVO="${LINEA##* }"
URL="$PBS/download/$TAG/$ARCHIVO"
echo "Python: $URL"
curl -fsSL "$URL" -o "$TMP/python.tar.gz"
echo "$SUMA  $TMP/python.tar.gz" | shasum -a 256 -c -
tar -xzf "$TMP/python.tar.gz" -C "$RES"                      # crea Resources/python
PY="$RES/python/bin/python3"
rm -f "$RES"/python/lib/python3*/EXTERNALLY-MANAGED

# 2. Librerías (versiones fijas de requirements.txt, sin pytest)
grep -v '^pytest' "$RAIZ/requirements.txt" > "$TMP/req.txt"
"$PY" -m pip install --no-warn-script-location --disable-pip-version-check --only-binary=:all: -r "$TMP/req.txt"
"$PY" -m pip uninstall -y pip >/dev/null

# 3. La aplicación
APP="$RES/app"
mkdir -p "$APP/docs"
for x in app.py modulos static datos_ejemplo plantillas_base .streamlit README.md requirements.txt; do
  cp -R "$RAIZ/$x" "$APP/"
done
cp "$RAIZ"/docs/producto.json "$RAIZ"/docs/privacidad*.md "$RAIZ"/docs/terminos*.md "$APP/docs/"
echo "$VERSION $(git -C "$RAIZ" rev-parse --short HEAD 2>/dev/null || echo local) $(date +%Y%m%d%H%M%S)" > "$APP/.version"

# 4. Lanzador, datos de la app e ícono
cp "$AQUI/DataCleanboard" "$APPB/Contents/MacOS/DataCleanboard"
chmod +x "$APPB/Contents/MacOS/DataCleanboard"
sed "s/__VERSION__/$VERSION/g" "$AQUI/Info.plist" > "$APPB/Contents/Info.plist"
plutil -lint "$APPB/Contents/Info.plist"
ICONOS="$TMP/DataCleanboard.iconset"; mkdir -p "$ICONOS"
LOGO="$RAIZ/static/marca/datalab_256.png"
for n in 16 32 128 256; do
  sips -z $n $n "$LOGO" --out "$ICONOS/icon_${n}x${n}.png" >/dev/null
  d=$((n * 2)); [ $d -le 256 ] && sips -z $d $d "$LOGO" --out "$ICONOS/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns "$ICONOS" -o "$RES/DataCleanboard.icns"

# 5. Prueba rápida: las librerías cargan con el Python incluido
(cd "$APP" && PYTHONDONTWRITEBYTECODE=1 "$PY" -c "import sys; sys.path.insert(0, '.'); import streamlit, pandas, plotly, duckdb, docx, fpdf, pptx, matplotlib, pyarrow, pypdf, psycopg2, pymysql, pymssql, cryptography.hazmat.primitives.hashes; from modulos import pronostico, chile, cierre, licencia, requerimiento; print('OK', licencia.producto()['version'], sys.version)")
find "$APPB" -name __pycache__ -type d -prune -exec rm -rf {} +

# 6. Firma local (sin cuenta de Apple): los Mac con chip Apple exigen que todo programa tenga al menos esta firma
codesign --force --deep --sign - "$APPB"
codesign --verify --verbose=1 "$APPB" || echo "Aviso: la verificación de la firma local mostró diferencias"

# 7. Instalador .dmg: DataCleanboard.app + acceso a Aplicaciones + instrucciones
CAJA="$TMP/dmg"; mkdir -p "$CAJA"
cp -R "$APPB" "$CAJA/"
ln -s /Applications "$CAJA/Applications"
cp "$AQUI/Léeme.txt" "$AQUI/Read me.txt" "$AQUI/Leia-me.txt" "$CAJA/"
for i in 1 2 3 4 5; do   # hdiutil a veces falla con «Resource busy» en GitHub Actions: se reintenta
  hdiutil create -volname "DataCleanboard" -srcfolder "$CAJA" -ov -format UDZO "$DIST/DataCleanboard_Mac_$TIPO.dmg" && break
  [ $i -eq 5 ] && exit 1; sleep 5
done
rm -rf "$TMP"
ls -lh "$DIST/DataCleanboard_Mac_$TIPO.dmg"
echo "Listo: $DIST/DataCleanboard_Mac_$TIPO.dmg"
