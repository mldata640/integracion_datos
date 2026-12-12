#!/usr/bin/env python3
"""Crea (o actualiza) en Airbyte el flujo Drive (solo metadatos) -> MotherDuck. Idempotente.

    python3 setup_drive_metadatos.py                      # publica el conector; fuente y conexión si hay credenciales
    python3 setup_drive_metadatos.py --sync --esperar     # además sincroniza y espera el resultado

Lee de ../dbt/.env: MOTHERDUCK_TOKEN, GDRIVE_CLIENT_ID, GDRIVE_CLIENT_SECRET, GDRIVE_REFRESH_TOKEN
(las tres últimas las deja drive_oauth.py). Ningún secreto se imprime.
"""
import sys, time

import drive_metadatos_manifest as m
import setup_instagram as s

N_CONECTOR = "Drive Metadatos - MLDATA"
N_FUENTE = "Drive Metadatos - MLDATA"
N_DESTINO = "MotherDuck - Drive Metadatos"
N_CONEXION = f"{N_FUENTE} → {N_DESTINO}"
BASE, ESQUEMA = "mldata_demo", "raw_gdrive_meta"
CRON = "0 0 11 * * ?"     # 11:00 UTC = 08:00 en Paraguay


def main():
    env = s.leer_env()
    ab = s.token_airbyte()
    api = lambda ruta, body=None, method=None: s.http(s.AIRBYTE + ruta, body, method, ab)
    ws = api("/workspaces")["data"][0]["workspaceId"]
    buscar = lambda tipo, nombre: next((x for x in api(f"/{tipo}?limit=100")["data"] if x["name"] == nombre), None)

    ruta = f"/workspaces/{ws}/definitions/declarative_sources"
    conector = next((d for d in api(ruta)["data"] if d["name"] == N_CONECTOR), None)
    if not conector:
        conector = api(ruta, {"name": N_CONECTOR, "manifest": m.manifiesto()})
        print("conector publicado en Airbyte")
    elif conector["manifest"] != m.manifiesto():
        api(f"{ruta}/{conector['id']}", {"manifest": m.manifiesto()}, "PUT")
        print("conector actualizado")
    else:
        print("conector sin cambios")

    destino = buscar("destinations", N_DESTINO)
    if not destino:
        destino = api("/destinations", {"name": N_DESTINO, "workspaceId": ws, "definitionId": s.DEF_DESTINO,
            "configuration": {"motherduck_api_key": env["MOTHERDUCK_TOKEN"], "destination_path": f"md:{BASE}", "schema": ESQUEMA}})
        print("destino creado")

    claves = {"client_id": "GDRIVE_CLIENT_ID", "client_secret": "GDRIVE_CLIENT_SECRET", "refresh_token": "GDRIVE_REFRESH_TOKEN"}
    faltan = [v for v in claves.values() if not env.get(v)]
    if faltan:
        sys.exit("\nFalta en dbt/.env: " + ", ".join(faltan) + "\nCorré primero: python3 drive_oauth.py <client_secret.json>")
    config = {k: env[v] for k, v in claves.items()}

    fuente = buscar("sources", N_FUENTE)
    if fuente:
        api(f"/sources/{fuente['sourceId']}", {"configuration": config}, "PATCH")
    else:
        fuente = api("/sources", {"name": N_FUENTE, "workspaceId": ws, "definitionId": conector["id"], "configuration": config})
        print("fuente creada")

    conexion = buscar("connections", N_CONEXION)
    if not conexion:
        conexion = api("/connections", {
            "name": N_CONEXION, "sourceId": fuente["sourceId"], "destinationId": destino["destinationId"],
            # append: cada sincronización queda como una foto, para poder comparar
            "configurations": {"streams": [{"name": m.STREAM, "syncMode": "full_refresh_append"}]},
            "namespaceDefinition": "destination", "status": "active",
            "schedule": {"scheduleType": "cron", "cronExpression": CRON}})
        print("conexión creada (sincroniza todos los días a las 11:00 UTC)")

    if "--sync" in sys.argv:
        job = api("/jobs", {"connectionId": conexion["connectionId"], "jobType": "sync"})
        print(f"sincronización lanzada (job {job['jobId']}): http://localhost:8000")
        if "--esperar" in sys.argv:
            for _ in range(120):
                time.sleep(10)
                ab = s.token_airbyte()      # el token de la API dura pocos minutos
                j = s.http(f"{s.AIRBYTE}/jobs/{job['jobId']}", token=ab)
                if j["status"] in ("succeeded", "failed", "cancelled", "incomplete"):
                    break
            if j["status"] != "succeeded":
                sys.exit(f"la sincronización terminó como «{j['status']}»: revisá los logs en Airbyte")
            print(f"sincronización correcta: {j.get('rowsSynced')} elementos")


if __name__ == "__main__":
    main()
