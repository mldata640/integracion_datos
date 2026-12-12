# dbt + Postgres + pgAdmin (Docker)

Credenciales temporales en `.env` (chmod 600, ignorado por git). Cambiarlas luego:
editar `.env` y recrear con `docker compose down -v && docker compose up -d`
(OJO: `-v` borra los datos; para cambiar claves sin perder datos usar `ALTER ROLE ... PASSWORD`).

## Servicios
- **Metabase: http://<ip-del-servidor>:3000** (red interna) o http://localhost:3000. Lo publica el servicio `web`
  (nginx, `proxy/metabase.conf`), que además sirve las cabeceras de los tableros en `/brand/`; el contenedor de
  Metabase ya no expone puerto propio. La IP la da el DHCP: si cambia, conviene reservarla en el router.
  Docker publica el puerto por fuera de ufw: queda abierto a toda la red local (el acceso pide usuario de Metabase).

### Solo localhost
- Postgres: 127.0.0.1:5435 · db `warehouse` · esquemas `raw` (Airbyte) y `analytics` (dbt)
- pgAdmin: http://localhost:5050 · usuario `PGADMIN_EMAIL` y clave `PGADMIN_PASSWORD` de `.env`

## dbt
    docker compose run --rm dbt debug
    docker compose run --rm dbt run
    docker compose run --rm dbt test
    docker compose run --rm dbt init     # nuevos proyectos
Proyecto en `project/`, perfil en `profiles/profiles.yml` (usa el rol limitado `dbt_user`).

### Tests
Paquetes en `project/packages.yml` (dbt_utils, metaplane/dbt_expectations): instalar con
`docker compose run --rm dbt deps` (la carpeta `dbt_packages/` no se versiona).

    docker compose run --rm dbt test --target demo        # Drive
    docker compose run --rm dbt test --target ga4
    docker compose run --rm dbt test --target instagram
    docker compose run --rm dbt source freshness --target ga4   # ¿Airbyte cargó hace poco? (GA4, Instagram, Drive)

- Cada mart declara su grano (`dbt_utils.unique_combination_of_columns`); tasas y participaciones
  se acotan con `dbt_expectations`; las etiquetas de los tableros usan `accepted_values`.
- `tests/*_cuadran.sql`: los totales coinciden entre marts (archivos, sesiones, publicaciones).
- Freshness: aviso a las 36 h (26 h en Instagram), error a las 72 h. `dbt_utils.recency` (aviso) revisa
  además que la última *fecha* de datos sea reciente.
- Los modelos de ejemplo (`ejemplo`, `paises*`) solo existen con `--target dev`.

### Salud de los datos y tarjetas nuevas (2026-12-04)
- Al final de cada `dbt build`, `run` o `test` contra MotherDuck, el hook `registrar_salud` (`project/macros/salud.sql`)
  guarda en `web_analytics.analytics_salud` el resultado de cada test, la última carga de cada tabla de Airbyte
  (con los umbrales de `freshness`) y las filas cargadas por día. Lo muestra el tablero «01 - Salud de los datos».
- `metabase/ampliar_tableros.py` crea ese tablero y «06 - Instagram · ¿Lleva gente a tu web?», y agrega secciones a
  los tableros existentes **en el lugar** (copia previa en `metabase/backup/`, idempotente):
  indicador de estado arriba de cada tablero 01; GA4: picos explicados, asistentes de IA, dominios;
  Instagram: publicaciones que traen seguidores, retención de reels; Drive: archivos compartidos, crecimiento por foto,
  cambios por semana. Marts nuevos: `mart_dominios_mensual` (GA4) y `mart_drive_fotos` (Drive).
- Los tableros en vivo tienen ajustes hechos a mano (nombres, textos). **No volver a correr los `build_dashboards*.py`**
  sin revisarlos: recrean las colecciones y esos ajustes se pierden. Para sumar tarjetas, usar `ampliar_tableros.py`.

### Ayer, últimos 7 días y navegación (2026-12-07)
- `metabase/tableros_recientes.py` crea «6. ¿Qué pasó ayer en mi web?», «7. ¿Cómo fue mi semana en la web?»,
  «07 - Instagram · ¿Qué pasó ayer?» y «08 - Instagram · Últimos 7 días» (en el lugar, idempotente).
  «Ayer» = el último día completo cargado (ayer en hora de Paraguay o el último día con datos); 7 días = los que terminan
  ese día, contra los 7 anteriores. Mart nuevo: `mart_detalle_diario` (GA4, formato largo por fecha y dimensión).
- También pone arriba de cada tablero de la web, Instagram y Salud una **barra de navegación** (texto que empieza con
  «**Tableros de ») con enlaces relativos `/dashboard/N`. Si agregás o renombrás un tablero, actualizá las barras con
  `python3 metabase/tableros_recientes.py --solo-nav` (etiquetas cortas en `CORTOS`).
- `--rehacer` (en `tableros_recientes.py` y `tablero_cruce.py`) vuelve a armar esos tableros en el lugar: misma dirección,
  respaldo en `metabase/backup/` y las tarjetas viejas al archivo de Metabase. Solo para tableros generados por script.
- Cabeceras: todos los tableros usan `/brand/xxxx.png` (antes `http://localhost:8082/...`, que desde otro equipo no carga).

### Instagram + web sobre una fecha común (2026-12-08)
- Capa dbt `cruce` (`project/models/cruce/`, esquema `analytics_cruce`, **vistas**, `--target ga4` o `instagram`):
  `dim_fecha` (dimensión común de fecha, hora de Paraguay), `fct_cruce_diario` (un día por fila: `ig_*` y `web_*`,
  incluidas las visitas a la web desde Instagram), `fct_cruce_horario` (piezas de Instagram y visitas web por hora) y
  `fct_cruce_eventos` (línea de tiempo con columna `plataforma` = Instagram / Web). Leen los marts de los dos lados como
  sources; al ser vistas siempre muestran lo último. Prefect corre sus tests en el flujo GA4 (`select ga4 cruce`).
- `metabase/tablero_cruce.py` crea «01 - Instagram + web · El día o el período que elijas» (filtro «Período», termómetro de KPI con semáforo y embudos) (colección «ML DATA — Instagram + web»)
  con el filtro común **Día** (vacío = ayer) y todo comparado con el mismo día de la semana anterior.
  Colores: índigo = Instagram, azul = web, amarillo = paso de Instagram a la web; etiquetas `/brand/tag-*.svg`.

## Airbyte -> Postgres (destino)
Host `dbt_stack-postgres-1` (red docker `kind`; alternativa: IP 172.25.0.3), puerto 5432,
db `warehouse`, esquema `raw`, usuario `warehouse_admin` (clave `POSTGRES_PASSWORD`).

## MotherDuck (base `pokeapi`)
1. Token en `.env` (`MOTHERDUCK_TOKEN`) y `MOTHERDUCK_DB=pokeapi` (app.motherduck.com -> Settings -> Access Tokens).
2. Probar:    `docker compose run --rm dbt debug --target motherduck`
3. Ejecutar:  `docker compose run --rm dbt run  --target motherduck --select pokeapi`
4. Tests:     `docker compose run --rm dbt test --target motherduck --select pokeapi`
- Fuente: `pokeapi.main.pokemon` y `pokemon_detail` (Airbyte), declaradas en `models/sources_pokeapi.yml`.
- Salida: vistas `stg_pokemon`, `stg_pokemon_detail` y `pokemon` en el schema `analytics` de `pokeapi`.
- Los modelos de `models/pokeapi/` solo funcionan con `--target motherduck`.
- Imagen propia (`Dockerfile`): dbt-core 1.9 + dbt-postgres + dbt-duckdb, con `duckdb==1.5.6`
  (la extensión de MotherDuck aún no soporta DuckDB 2.x; no subir esa versión).

## Google Analytics (base separada)
Los modelos de GA4 escriben en la base **`web_analytics`** (target `ga4`, var `MOTHERDUCK_DB_GA4`), no en `pokeapi`:
    docker compose run --rm dbt build --target ga4 --select ga4
Detalle en `GA4.md`.
