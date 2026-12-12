#!/bin/bash
# Metadatos de Drive -> (Airbyte) -> MotherDuck -> dbt. Los tableros leen las tablas nuevas.
#   ./actualizar_drive.sh               sincroniza en Airbyte y corre dbt
#   ./actualizar_drive.sh --solo-dbt    solo dbt
# La ejecución diaria la hace Prefect (despliegue «Drive metadatos ML DATA/drive-diario», ver DEMO.md).
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" != "--solo-dbt" ]; then
  (cd ../airbyte && python3 setup_drive_metadatos.py --sync --esperar)
fi
docker compose run --rm -T dbt build --target demo --select drive drive_cada_foto_tiene_carpeta drive_foto_completa drive_totales_cuadran drive_fotos_cuadran
