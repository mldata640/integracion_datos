# Google Analytics 4 → Airbyte → MotherDuck → dbt → Metabase

```
GA4 ──Airbyte──▶ MotherDuck.ga4 (raw) ──dbt──▶ analytics_ga4_stg (views) ──▶ analytics_ga4_marts (tablas) ──▶ Metabase
```
## Dónde vive cada cosa (MotherDuck)
| Base | Contenido | Quién escribe |
|---|---|---|
| `mldata_ga4` | crudo de GA4 (`ga4.*`) | Airbyte |
| `web_analytics` | `analytics_ga4_stg` (vistas) y `analytics_ga4_marts` (tablas) | dbt `--target ga4` |
| `pokeapi` | solo PokeAPI | Airbyte + dbt `--target motherduck` |

**Metabase se conecta a `md:web_analytics`.** Los modelos GA4 solo corren con `--target ga4`, los de PokeAPI con `--target motherduck`.

## Estado actual
- **Los modelos leen DATOS REALES** de `mldata_ga4.ga4` (streams estándar de Airbyte, fuente `ga4_std`), 2025-01-29 → hoy.
- Activos (6 stg + 3 int/fct + 13 marts, 36 tests). Cuadran con el origen: 6.874 sesiones y 9.954 vistas.
- **Reportes personalizados activos desde el 04/12/2026** (`usa_custom_reports: true`): Airbyte sincroniza
  `../airbyte/ga4_custom_reports.json` en `mldata_ga4.ga4.r_*` (var `ga4_database`). Cuadran con los streams estándar
  (6.903 sesiones). Activan `mart_landing_efectividad`, `mart_horario_heatmap` y `mart_nuevos_vs_recurrentes`;
  además `stg_ga4__trafico` lee `r_trafico_diario` (campaña y eventos clave) y `stg_ga4__usuarios_activos` lee
  `r_usuarios_activos` (WAU y MAU). Con `false` todo vuelve a los streams estándar.
- **Eventos clave en 0**: `form_submit` cuenta como conversión solo desde que se marca como evento clave en GA4
  (no es retroactivo). Hasta entonces las tasas de conversión quedan en 0 y los diagnósticos usan engagement.
- Al cambiar de fuente el tráfico, reconstruir con `--full-refresh` (`fct_trafico_diario` es incremental).
- Derivado, no medido: `canal` (macro `ga4_canal`), `sesiones_engagement` (= sesiones × (1 − bouncerate)).
- No disponible en los streams estándar: eventos clave por fuente (conversión = NULL; se usa engagement), título de página, WAU/MAU.
- Conversiones: eventos listados en la var `eventos_conversion` (hoy `form_submit`).
- `ga4_demo` (datos sintéticos, `scripts/gen_demo_ga4.py`) ya no alimenta ningún modelo; sirve para probar los custom reports.

## Mapa de preguntas por sección (cada una = 1 tarjeta en Metabase)

### 1. Ejecutivo — ¿cómo voy?
| Pregunta | Modelo | Visual |
|---|---|---|
| ¿Crecen mis sesiones vs los 7 días anteriores? | `mart_kpis_diarios.var_7d_vs_previos` | Número + tendencia |
| ¿Qué días fueron anormales (pico/caída) y cuánto? | `mart_kpis_diarios` (`anomalia`, `z_score`) | Línea + puntos |
| ¿Cómo evolucionan semana a semana sesiones y conversiones? | `mart_ejecutivo_semanal` | Barras + línea |

### 2. Adquisición — ¿de dónde viene lo bueno?
| Pregunta | Modelo | Visual |
|---|---|---|
| ¿Qué canal aporta más volumen, y cuál más conversiones? | `mart_canales_mensual` | Barras apiladas |
| ¿Qué fuentes crecen, caen o son nuevas? | `mart_fuentes_30d` (`tendencia`) | Tabla con color |
| ¿Dónde escalo, optimizo o invierto más? | `mart_calidad_trafico` (`accion_sugerida`) | Dispersión volumen×conversión |

### 3. Contenido — ¿qué se lee y qué fuga?
| Pregunta | Modelo | Visual |
|---|---|---|
| ¿Cuáles son mis páginas estrella / joyas ocultas / oportunidades? | `mart_paginas_30d` (`clasificacion`) | Tabla |
| ¿Qué secciones ganan o pierden atención? | `mart_secciones_mensual` | Áreas |
| ¿Qué páginas de entrada pierden visitantes? | `mart_landing_efectividad` (`diagnostico`) | Tabla ordenada por rebote |

### 4. Audiencia — ¿quiénes son?
| Pregunta | Modelo | Visual |
|---|---|---|
| ¿De qué países/ciudades vienen y dónde convierten mejor? | `mart_paises_30d`, `mart_ciudades_30d` | Mapa / tabla |
| ¿Rinde igual en móvil que en escritorio? | `mart_tecnologia_mensual` (`brecha_conv_vs_mes`) | Barras agrupadas |

### 5. Comportamiento — ¿qué hacen y cuándo?
| Pregunta | Modelo | Visual |
|---|---|---|
| ¿Qué acciones (eventos) suben o bajan? | `mart_eventos_semanal` | Líneas |
| ¿Mejor día y hora para publicar o lanzar campañas? | `mart_horario_heatmap` | Mapa de calor día×hora |

### 6. Retención — ¿vuelven?
| Pregunta | Modelo | Visual |
|---|---|---|
| ¿Qué tan "pegajoso" es el sitio (DAU/MAU)? | `mart_actividad_usuarios` | Línea |
| ¿Nuevos vs recurrentes: quién convierte más? | `mart_nuevos_vs_recurrentes` | Barras 100% |

## Pasos manuales (requieren tu cuenta)
1. **Airbyte** (http://localhost:8000) → Source *Google Analytics 4 (GA4)*: Property ID, autenticar,
   pegar el contenido de `../airbyte/ga4_custom_reports.json` en *Custom Reports*.
   Destino *MotherDuck*: base = `MOTHERDUCK_DB`, **esquema = `ga4`**. Modo *Incremental | Append*.
2. **Reconstruir**: `docker compose run --rm dbt build --target ga4 --select ga4 --full-refresh`
   (`--full-refresh` borra lo demo que haya en `fct_trafico_diario`).
   Si falla por una columna, mira los nombres reales con `describe ga4.r_trafico_diario` — los renombres
   viven solo en `models/ga4/staging/`.
3. **Metabase** (http://localhost:3000): crear admin → *Agregar base de datos* → tipo **DuckDB** →
   *Database file* = `md:web_analytics` (el token ya llega por variable de entorno). Schemas: `analytics_ga4_marts`.

## Ejecutar
`docker compose run --rm dbt build --target ga4 --select ga4`

### Orquestación (Prefect, http://localhost:4200)
Despliegue `GA4 ML DATA/ga4-diario` (código en `../prefect/flows/ga4.py`), **03:00 UTC** (00:00 en Buenos Aires),
si la máquina está encendida: lanza la conexión «GA4 - MLDATA → MotherDuck», espera que termine y corre
`dbt build --target ga4 --select ga4` (modelos + tests, incluido `ga4_sesiones_cuadran`).
Desde el 2026-12-05 la conexión de Airbyte está en **manual** (antes: cada 24 h). A pedido, desde `../prefect`:

    docker compose exec worker prefect deployment run 'GA4 ML DATA/ga4-diario'
    docker compose exec worker prefect deployment run 'GA4 ML DATA/ga4-diario' -p run_sync=false   # solo dbt

Los 6 modelos de reportes personalizados se habilitan con `target.name == 'ga4' and var('usa_custom_reports')`:
con solo la variable quedaban activos en otros targets y rompían `--target instagram` y `--target demo`.

## Experimentos para entender el modelo
- Cambia `ventana_dias` o `min_sesiones` en `dbt_project.yml` y mira cómo cambian las clasificaciones.
- Borra una fila de `ga4_demo.r_trafico_diario` y comprueba qué test falla.
- Inserta una fila duplicada con otro `_airbyte_extracted_at`: el staging debe quedarse con la última.
- Convierte `mart_kpis_diarios` en un *unit test* de dbt 1.9 con datos fijos.

## Tableros de Metabase (colección «Mi web — Google Analytics»)
Generados por código: `metabase/build_dashboards.py` (29 tarjetas SQL + textos explicativos, 5 tableros).
Regenerar (archiva la colección anterior y la recrea; **la clave no se guarda en ningún archivo**):

    METABASE_API_KEY=mb_xxx python3 metabase/build_dashboards.py

Regla de diseño: **Metabase solo lee marts** (tablas ya calculadas en `web_analytics`). Las vistas `stg_*` leen de
otra base (`mldata_ga4`) y Metabase no las puede consultar. Por eso existen `mart_fecha_ref` y `mart_eventos_diario`.
Para cambiar un texto o una consulta, edita el script y vuelve a ejecutarlo (los cambios hechos a mano en Metabase se pierden).

### Cabeceras de marca (2026-12-03)
    python3 metabase/cabeceras_web.py     # edita los tableros en el lugar; copia previa en metabase/backup/
Imágenes: `metabase/brand/make_banners.py` (ga01–ga05), servidas por `docker compose up -d brand`.
**Ojo:** antes de este cambio los tableros en vivo ya diferían de `build_dashboards.py` (textos y distribución);
regenerar con ese script reemplaza lo que está en vivo.
