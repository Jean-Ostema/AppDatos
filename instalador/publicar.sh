#!/bin/bash
# Sube instaladores a la versión (etiqueta) que se está publicando. Lo usan los flujos de Windows y de Mac: publicar.sh archivo...
# La versión nace como «prerelease», así los enlaces fijos (releases/latest) siguen entregando la anterior, y pasa a ser la
# última solo cuando ya están los instaladores de Windows, Mac Apple Silicon y Mac Intel.
set -euo pipefail
V="${GITHUB_REF_NAME:?falta la etiqueta}"
subido=false
for i in 1 2 3 4 5 6; do   # los flujos corren a la vez: si otro crea la versión primero, se reintenta
  gh release view "$V" >/dev/null 2>&1 ||
    gh release create "$V" --prerelease --title "DataCleanboard $V" --notes-file docs/novedades.md || true
  if gh release upload "$V" "$@" --clobber; then subido=true; break; fi
  sleep $((i * ${ESPERA:-10}))
done
$subido || { echo "No se pudo subir a la versión $V"; exit 1; }

listos="$(gh release view "$V" --json assets --jq '.assets[] | select(.state == "uploaded") | .name')"
for f in DataCleanboard_Instalador.exe DataCleanboard_Mac_AppleSilicon.dmg DataCleanboard_Mac_Intel.dmg; do
  grep -qx "$f" <<<"$listos" || { echo "Todavía falta $f: la web sigue entregando la versión anterior"; exit 0; }
done
if [ "$(gh release view "$V" --json isPrerelease --jq .isPrerelease)" = true ]; then
  gh release edit "$V" --prerelease=false --latest
  echo "$V ya es la última versión"
fi
