# Instagram (@ml.data) → Airbyte → MotherDuck → dbt → Metabase

```
Instagram ──Airbyte──▶ mldata_instagram.instagram (crudo) ──dbt──▶ web_analytics.analytics_instagram_stg (vistas)
                                                               └─▶ web_analytics.analytics_instagram_marts (tablas) ──▶ Metabase
```

## Estado (2026-12-03)
- **Datos reales cargados**: @ml.data (página «Mldata»). Primera sync con datos: 428 filas; dbt en verde.
- Cuadre: 90 publicaciones crudo = mart; alcance (535) y seguidores nuevos (20) de los últimos días = crudo.
- El perfil informa 101 publicaciones y la API entregó 90.
- Token con `business_management` (la página está en el portafolio empresarial); vence 2027-02-01.
- El token también ve @generacionprovida y @nnandejara: se copian al crudo; dbt filtra solo ml.data.
- Tableros creados en Metabase (colección «ML DATA — Instagram»).
- **Orquestado con Prefect (2026-12-05)**: ver «Orquestación» abajo.
- 8 publicaciones de 2023 traen menos alcance que «me gusta»: se marcan `metricas_incompletas` y no entran en tasas.

## 1. Token de Meta (manual, una vez)
1. @ml.data debe ser cuenta **profesional** (empresa o creador) y estar **vinculada a una página de Facebook** que administres.
2. https://developers.facebook.com → *Mis apps* → crear app (tipo empresa).
3. https://developers.facebook.com/tools/explorer → elegir la app → *token de usuario* con permisos
   `instagram_basic`, `instagram_manage_insights`, `pages_show_list`, `pages_read_engagement`
   y `business_management` (necesario: la página está en el portafolio empresarial). Autorizar solo la página de ml.data.
4. En `dbt/.env`: `INSTAGRAM_ACCESS_TOKEN`, `META_APP_ID`, `META_APP_SECRET` (App → Configuración → Básica).

## 2. Airbyte
    cd ../airbyte && python3 setup_instagram.py --larga --sync
`--larga` canjea el token (dura ~1 h) por uno de ~60 días. Al vencer: generar otro y repetir.
Alternativa sin vencimiento: token de *usuario del sistema* en Meta Business (entonces sin `--larga`).

| Stream | Modo | Para qué |
|---|---|---|
| users, media, media_insights, user_lifetime_insights | Full refresh · Append | una foto por sync: historia de seguidores y de cada post |
| stories, story_insights | Full refresh · Append | las historias desaparecen a las 24 h |
| user_insights | Incremental · Dedup | alcance y seguidores nuevos por día |

Desde el 2026-12-05 la conexión está en **manual**: la lanza Prefect (ver «Orquestación»).

## 3. dbt
    docker compose run --rm dbt build --target instagram --select instagram test_type:singular
Lo ejecuta Prefect después de cada sync; este comando queda para correrlo a mano.
Variables en `dbt_project.yml`: `ig_usuario` (ml.data), `ig_zona_horaria`, `ig_min_publicaciones`.

Marts: `mart_ig_kpis_30d`, `mart_ig_perfil_diario`, `mart_ig_publicaciones`, `mart_ig_formatos`, `mart_ig_mensual`,
`mart_ig_horario`, `mart_ig_hashtags`, `mart_ig_evolucion`, `mart_ig_audiencia`, `mart_ig_seguidores_online`,
`mart_ig_historias`, `mart_ig_perfil`, `mart_ig_fecha_ref`.

## Orquestación (Prefect, http://localhost:4200)
Despliegue `Instagram ML DATA/instagram-12h` (código en `../prefect/flows/instagram.py`), **11:00 y 23:00 UTC**
(08:00 y 20:00 en Buenos Aires), solo si esta máquina está encendida:
1. Revisa el token de Meta: avisa en el log si vence en ≤ 15 días y falla si ya no es válido.
2. Lanza la conexión de Airbyte «Instagram - MLDATA → MotherDuck» y espera que termine.
3. `dbt build --target instagram --select instagram` (modelos + tests, incluidos `ig_*`).

Si algo falla, la ejecución queda en rojo en Prefect y los tableros siguen con los datos anteriores.
Ejecutar a mano (desde `../prefect`):

    docker compose exec worker prefect deployment run 'Instagram ML DATA/instagram-12h'
    docker compose exec worker prefect deployment run 'Instagram ML DATA/instagram-12h' -p run_sync=false   # solo dbt

## 4. Metabase
    python3 metabase/build_dashboards_instagram.py      # toma METABASE_API_KEY de .env
Crea la colección «ML DATA — Instagram» con 5 tableros y 27 tarjetas (no toca la de Google Analytics).
Cada ejecución archiva la colección anterior: cambian las direcciones y se pierden los cambios hechos a mano.

Línea gráfica: Manual de identidad ML DATA v1.2. Azul señal = dato; amarillo = lo que lleva a la decisión;
voseo y «ML DATA» en dos palabras. Metabase sin licencia paga no permite cambiar tipografía ni fondo de la
interfaz: por eso la marca va en las cabeceras (imagen) y en los colores de los gráficos.

- Cabeceras: `python3 metabase/brand/make_banners.py` genera `metabase/brand/img/*.png`.
- Las sirve el servicio `brand` (`docker compose up -d brand`, http://localhost:8082, solo localhost).
  Si Metabase se abre desde otra máquina, hay que publicar esa carpeta y usar `BRAND_URL`.

## Límites de Instagram
- `user_insights` solo llega 30 días atrás; el total de seguidores no tiene historia previa a la primera sync.
- Publicaciones anteriores a convertir la cuenta en profesional pueden venir sin métricas.
- `follower_count`, seguidores en línea y demografía requieren al menos 100 seguidores.
- Las métricas pueden demorar hasta 48 h.

## Probar sin token (todo local, no toca MotherDuck)
    docker compose run --rm --entrypoint python dbt scripts/gen_demo_instagram.py
    docker compose run --rm dbt build --target ig_local --select instagram test_type:singular --vars '{ig_schema: instagram_demo}'
    docker compose run --rm -v "$PWD/metabase:/metabase:ro" --entrypoint python dbt scripts/check_dashboards_ig.py
