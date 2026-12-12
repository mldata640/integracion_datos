# Prefect (orquestador)

Prefect **3.9.6** en Docker (`docker compose`, proyecto `prefect_stack`). UI: http://localhost:4200 (solo esta máquina).

| Servicio | Qué es |
|---|---|
| `server` | API + UI. Telemetría apagada. |
| `postgres` | base propia de Prefect (volumen `prefect_pg`). |
| `worker` | ejecuta los flujos del pool `local-pool`. Imagen `prefect-worker:3.9.6` (`Dockerfile.worker`: Prefect + dbt 1.9 + prefect-dbt). Corre como uid 1000. |

El worker monta `./flows` (`/opt/prefect/flows`), `../maven` (`/opt/maven`) y `../dbt` (`/opt/dbt`), y llega a Airbyte en
`host.docker.internal:8000` con el token de aplicación (`AIRBYTE_CLIENT_ID/SECRET` en `.env`, de `abctl local credentials`).

## Despliegues

| Despliegue | Horario | Qué hace | Doc |
|---|---|---|---|
| `Instagram ML DATA/instagram-12h` | 11:00 y 23:00 UTC | token Meta → Airbyte → `dbt build --target instagram` | `../dbt/INSTAGRAM.md` |
| `Drive metadatos ML DATA/drive-diario` | 11:00 UTC | Airbyte (foto, sin reintento) → `dbt build --target demo` | `../dbt/DEMO.md` |
| `GA4 ML DATA/ga4-diario` | 03:00 UTC | Airbyte → `dbt build --target ga4` | `../dbt/GA4.md` |
| `Ecommerce ELT Pipeline/ecommerce-daily` | 06:00 Buenos Aires | Airbyte MySQL → dbt run + test (maven) | `../maven/README.md` |
| `dbt Only Pipeline/dbt-only` | manual | solo dbt (maven) | `../maven/README.md` |

Las conexiones de Airbyte de estos flujos están en **manual**: las lanza Prefect. Si se recrea una conexión con
`../airbyte/setup_*.py`, vuelve con horario propio: pasarla a manual en Airbyte.
Todo corre solo si esta máquina está encendida.

## Comandos (desde esta carpeta)

    docker compose up -d                                                         # levantar
    docker compose exec -w /opt/prefect/flows worker prefect --no-prompt deploy --all   # registrar flows/prefect.yaml
    docker compose exec -w /opt/maven worker prefect --no-prompt deploy --all           # registrar maven/prefect.yaml
    docker compose exec worker prefect deployment run '<flujo>/<despliegue>' [-p run_sync=false]
    docker compose build worker && docker compose up -d worker                   # tras cambiar Dockerfile.worker

Actualizar Prefect: cambiar `PREFECT_VERSION` en `.env` (y la etiqueta de `image:` del worker), `build` y `up -d`.
