"""Lanzar una conexión de Airbyte (abctl) y esperar a que termine.

Usa el token de aplicación (AIRBYTE_CLIENT_ID / AIRBYTE_CLIENT_SECRET, de `abctl local credentials`):
esta versión de Airbyte no acepta usuario/contraseña en la API. El token dura 15 min y se renueva cada 10.
"""

import os
import time

import httpx
from prefect import get_run_logger, task

AIRBYTE_URL = os.getenv("AIRBYTE_URL", "http://host.docker.internal:8000")


class AirbyteTokenAuth(httpx.Auth):
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.token = None
        self.obtained = 0.0

    def auth_flow(self, request):
        if self.token is None or time.time() - self.obtained > 600:
            r = httpx.post(
                f"{self.base_url}/applications/token",
                json={
                    "client_id": os.environ["AIRBYTE_CLIENT_ID"],
                    "client_secret": os.environ["AIRBYTE_CLIENT_SECRET"],
                },
                timeout=30,
            )
            r.raise_for_status()
            self.token = r.json()["access_token"]
            self.obtained = time.time()
        request.headers["Authorization"] = f"Bearer {self.token}"
        yield request


@task(name="Sync Airbyte", retries=2, retry_delay_seconds=60)
def airbyte_sync(connection_id: str, poll_seconds: int = 10, timeout_minutes: int = 60) -> dict:
    """Lanza el sync (o se engancha al que ya está en curso) y espera el resultado."""
    logger = get_run_logger()
    base = f"{AIRBYTE_URL}/api/v1"
    with httpx.Client(timeout=30, auth=AirbyteTokenAuth(base)) as client:
        r = client.post(f"{base}/connections/sync", json={"connectionId": connection_id})
        if r.status_code == 409:
            logger.warning("Ya hay un sync en curso: se espera ese mismo job")
            jobs = client.post(
                f"{base}/jobs/list",
                json={"configTypes": ["sync"], "configId": connection_id, "pagination": {"pageSize": 1}},
            )
            jobs.raise_for_status()
            job_id = jobs.json()["jobs"][0]["job"]["id"]
        else:
            r.raise_for_status()
            job_id = r.json()["job"]["id"]
        logger.info(f"Airbyte job {job_id} (conexión {connection_id})")

        limite = time.time() + timeout_minutes * 60
        while True:
            s = client.post(f"{base}/jobs/get", json={"id": job_id})
            s.raise_for_status()
            datos = s.json()
            status = datos["job"]["status"]
            if status == "succeeded":
                intentos = datos.get("attempts") or [{}]
                filas = ((intentos[-1].get("attempt") or {}).get("totalStats") or {}).get("recordsCommitted")
                logger.info(f"Job {job_id} terminado: {filas} filas")
                return {"job_id": job_id, "records": filas}
            if status in ("failed", "cancelled"):
                raise RuntimeError(f"Airbyte job {job_id} terminó en {status}: revisar http://localhost:8000")
            if time.time() > limite:
                raise TimeoutError(f"Airbyte job {job_id} sigue en {status} tras {timeout_minutes} min")
            time.sleep(poll_seconds)
