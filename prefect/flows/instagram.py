"""Instagram @ml.data: token de Meta → Airbyte → MotherDuck (mldata_instagram) → dbt (web_analytics).

Reemplaza el horario propio de la conexión de Airbyte: corre a las 11:00 y 23:00 UTC y después
actualiza los marts que leen los tableros de Metabase. Ver dbt/INSTAGRAM.md.
"""

import os
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv
from prefect import flow, get_run_logger, task

from airbyte_sync import airbyte_sync
from dbt_run import dbt_build

CONEXION_INSTAGRAM = "a85d166f-abcc-42be-bed5-0d221ac63702"  # Instagram - MLDATA → MotherDuck
GRAPH = "https://graph.facebook.com/v23.0"


@task(name="Revisar token de Meta", retries=2, retry_delay_seconds=60)  # un corte de DNS pasajero no debe perder la corrida
def revisar_token(dias_aviso: int = 15) -> int | None:
    """Avisa si el token de Instagram está por vencer; falla si ya no sirve (el sync fallaría igual)."""
    logger = get_run_logger()
    load_dotenv("/opt/dbt/.env")
    token, app_id, secret = (os.getenv(k) for k in ("INSTAGRAM_ACCESS_TOKEN", "META_APP_ID", "META_APP_SECRET"))
    if not (token and app_id and secret):
        logger.warning("Faltan INSTAGRAM_ACCESS_TOKEN / META_APP_ID / META_APP_SECRET en dbt/.env: no se revisa el token")
        return None
    r = httpx.get(f"{GRAPH}/debug_token",
                  params={"input_token": token, "access_token": f"{app_id}|{secret}"}, timeout=30)
    r.raise_for_status()
    datos = r.json()["data"]
    if not datos.get("is_valid"):
        raise RuntimeError("El token de Instagram no es válido: generar otro (ver dbt/INSTAGRAM.md, paso 1)")
    vence = datos.get("expires_at") or 0
    if not vence:
        logger.info("Token de Instagram sin vencimiento")
        return None
    dias = (datetime.fromtimestamp(vence, timezone.utc) - datetime.now(timezone.utc)).days
    msg = f"Token de Instagram vence en {dias} días ({datetime.fromtimestamp(vence, timezone.utc):%Y-%m-%d})"
    if dias <= dias_aviso:
        logger.warning(msg + ": renovarlo (dbt/INSTAGRAM.md, paso 1 y 2)")
    else:
        logger.info(msg)
    return dias


@flow(name="Instagram ML DATA")
def instagram(run_sync: bool = True, run_dbt: bool = True):
    """Revisa el token, sincroniza Instagram con Airbyte y reconstruye los modelos de Instagram."""
    if run_sync:
        revisar_token()
        airbyte_sync(CONEXION_INSTAGRAM)
    if run_dbt:
        # `instagram` incluye los tests singulares ig_* (dependen de esos modelos)
        dbt_build(target="instagram", select=["instagram"])


if __name__ == "__main__":
    instagram()
