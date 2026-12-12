"""Drive (metadatos de Clientes_Proyectos): Airbyte → MotherDuck (mldata_demo) → dbt (target demo).

Reemplaza el horario propio de la conexión de Airbyte y el `actualizar_drive.sh --solo-dbt` manual.
Ver dbt/DEMO.md.
"""

from prefect import flow

from airbyte_sync import airbyte_sync
from dbt_run import dbt_build

CONEXION_DRIVE = "838482fa-113a-4904-a159-f872e477c7ad"  # Drive Metadatos - MLDATA → MotherDuck - Drive Metadatos


@flow(name="Drive metadatos ML DATA")
def drive(run_sync: bool = True, run_dbt: bool = True):
    """Toma una foto de los metadatos de Drive y reconstruye los modelos de Drive."""
    if run_sync:
        # sin reintentos: cada sync agrega una foto (append); repetirlo podría dejar una foto parcial o doble
        airbyte_sync.with_options(retries=0)(CONEXION_DRIVE)
    if run_dbt:
        # `drive` incluye los tests singulares drive_* (dependen de esos modelos)
        dbt_build(target="demo", select=["drive"])


if __name__ == "__main__":
    drive()
