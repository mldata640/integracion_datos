"""Google Analytics 4 (sitio de ML DATA): Airbyte → MotherDuck (mldata_ga4) → dbt (web_analytics, target ga4).

Reemplaza el horario propio de la conexión de Airbyte («cada 24 h») y el `dbt build` manual. Ver dbt/GA4.md.
"""

from prefect import flow

from airbyte_sync import airbyte_sync
from dbt_run import dbt_build

CONEXION_GA4 = "75c4f925-a12c-46d5-83f7-d85559b29397"  # GA4 - MLDATA → MotherDuck - GA4 MLDATA


@flow(name="GA4 ML DATA")
def ga4(run_sync: bool = True, run_dbt: bool = True):
    """Sincroniza GA4 con Airbyte y reconstruye los modelos de GA4 que leen los tableros de Metabase."""
    if run_sync:
        # 17 streams incremental + dedup: reintentar el sync no duplica datos
        airbyte_sync(CONEXION_GA4)
    if run_dbt:
        # `ga4` incluye el test singular ga4_sesiones_cuadran (depende de esos modelos)
        # `cruce` (vistas Instagram + web): se recrean al instante; corre sus tests con datos nuevos
        dbt_build(target="ga4", select=["ga4", "cruce"])


if __name__ == "__main__":
    ga4()
