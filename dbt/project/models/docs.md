{% docs __overview__ %}
# Integración de datos · ML DATA

Este proyecto dbt convierte los datos crudos de **Instagram**, **Google Analytics 4** y **Google Drive** en
tablas listas para analizar desde Metabase.

```
Airbyte (extracción)  →  MotherDuck (crudo)  →  dbt (staging → marts → cruce)  →  Metabase (tableros)
                                   ↑ Prefect orquesta cada flujo y corre `dbt build` ↑
```

## Capas

| Capa | Prefijo | Qué hace | Materialización |
|---|---|---|---|
| Staging | `stg_` | Limpia y renombra el crudo de Airbyte, se queda con la última extracción y pasa todo a hora local. | vista |
| Intermedia | `int_` | Piezas reutilizables: calendario, fecha de referencia, rutas de Drive. | vista |
| Marts | `mart_`, `fct_` | Respuestas a preguntas de negocio, una tabla por pregunta. | tabla (y una incremental) |
| Cruce | `dim_`, `fct_cruce_` | Une Instagram y la web sobre una dimensión de fecha común. | vista |

## Dominios

- **Instagram** (`stg_ig__*`, `mart_ig_*`): perfil, publicaciones, historias, audiencia y horarios del perfil ml.data.
  Instagram solo devuelve el valor actual de cada métrica, así que la historia se construye con las fotos diarias que guarda Airbyte.
- **Web / GA4** (`stg_ga4__*`, `mart_*`): tráfico, contenido, audiencia, comportamiento y retención del sitio.
- **Cruce** (`dim_fecha`, `fct_cruce_*`): qué pasó en Instagram y en la web el mismo día y a la misma hora.
- **Drive** (`stg_drive__*`, `mart_drive_*`): inventario de la carpeta de proyectos, con duplicados, versiones y cambios entre fotos.
- **PokeAPI** (`pokemon`): ejemplo mínimo de punta a punta con una API pública.

## Calidad de datos

Cada modelo declara su **grano** (`unique`, o `dbt_utils.unique_combination_of_columns`). Además se prueba:

- **Genéricos de dbt**: `not_null`, `unique`, `accepted_values`, `relationships`.
- **dbt-expectations**: rangos (`expect_column_values_to_be_between`), participaciones que suman 100 %
  (`expect_column_sum_to_be_between` con `group_by`), tablas de una sola fila (`expect_table_row_count_to_equal`)
  y formatos (`expect_column_values_to_match_regex`).
- **Tests singulares** (`tests/`): cuadran los totales de los marts con el staging, o el staging con el crudo.
- **Frescura** de las fuentes (`dbt source freshness`) y **recencia** de los datos diarios.

Los resultados de cada `dbt build` se guardan en la base (hook `registrar_salud`) para el tablero «Salud de los datos».

## Convenciones

- Fechas y horas en hora de Paraguay (`America/Asuncion`).
- `tasa_*` y `participacion` son proporciones entre 0 y 1. Metabase las muestra como porcentaje.
- `*_tipico` es la **mediana**: así una publicación viral no distorsiona el valor «normal».
- `var_*` es la variación relativa contra el período anterior (0,25 = +25 %).
{% enddocs %}


{# ---------- columnas comunes ---------- #}

{% docs col_fecha %}Día al que corresponde la fila, en hora de Paraguay.{% enddocs %}

{% docs col_mes %}Primer día del mes (agrupa por mes calendario).{% enddocs %}

{% docs col_semana_inicio %}Lunes de la semana (semanas ISO, de lunes a domingo).{% enddocs %}

{% docs col_fecha_ref %}
«Hoy» para los datos: el último día con información cargada. Las ventanas de «últimos N días» se calculan
desde esta fecha y no desde el reloj, así los tableros no quedan vacíos si una sincronización se atrasa.
{% enddocs %}

{% docs col_dia_semana_num %}Día de la semana como número ISO: 1 = lunes … 7 = domingo.{% enddocs %}

{% docs col_dia_nombre %}Nombre del día de la semana en español.{% enddocs %}

{% docs col_participacion %}Proporción del total del grupo (0 a 1). Dentro de cada grupo suma 1.{% enddocs %}

{# ---------- Instagram ---------- #}

{% docs col_cuenta_id %}Identificador de la cuenta profesional de Instagram (Meta Graph API).{% enddocs %}

{% docs col_publicacion_id %}Identificador de la publicación en Instagram (feed o reel).{% enddocs %}

{% docs col_formato %}Formato de la publicación: Reel, Carrusel, Imagen, Video u Otro.{% enddocs %}

{% docs col_ig_alcance %}Cuentas únicas que vieron el contenido al menos una vez.{% enddocs %}

{% docs col_ig_interacciones %}
Me gusta + comentarios + guardados + compartidos. Es la señal de que el contenido le importó a alguien.
{% enddocs %}

{% docs col_ig_tasa_interaccion %}
Interacciones ÷ alcance. Puede superar 1, porque una misma persona puede dar me gusta, comentar y guardar.
Queda vacía si la publicación no tiene alcance confiable.
{% enddocs %}

{% docs col_ig_tasa_guardado %}Guardados ÷ alcance: contenido que la gente quiere volver a ver.{% enddocs %}

{% docs col_ig_tasa_compartido %}Compartidos ÷ alcance: contenido que la gente recomienda.{% enddocs %}

{% docs col_ig_alcance_tipico %}Mediana del alcance de las publicaciones del grupo.{% enddocs %}

{% docs col_ig_muestra_suficiente %}
Verdadero si el grupo tiene al menos `ig_min_publicaciones` publicaciones (variable del proyecto).
Con menos, el dato es anecdótico y los tableros lo muestran atenuado.
{% enddocs %}

{% docs col_seguidores %}Seguidores totales del perfil en ese momento.{% enddocs %}

{% docs col_nuevos_seguidores %}Cuentas que empezaron a seguir el perfil ese día (sin restar las que dejaron de seguirlo).{% enddocs %}

{% docs col_reel_seg_promedio %}Segundos promedio que se miró el reel por reproducción (solo reels).{% enddocs %}

{# ---------- Web / GA4 ---------- #}

{% docs col_sesiones %}Visitas al sitio (sesiones de GA4).{% enddocs %}

{% docs col_usuarios %}
Personas distintas según GA4. **No es aditivo** entre filas: una misma persona puede llegar por varios canales
o en varios días. Para personas únicas por período usar `mart_actividad_usuarios`.
{% enddocs %}

{% docs col_usuarios_nuevos %}Personas que visitaron el sitio por primera vez.{% enddocs %}

{% docs col_sesiones_engagement %}
Visitas «que se quedaron» según GA4: duraron más de 10 segundos, vieron 2 o más páginas o generaron un evento clave.
{% enddocs %}

{% docs col_eventos_clave %}
Conversiones: eventos marcados como clave en GA4 (por ejemplo, `form_submit`, el envío de un formulario).
{% enddocs %}

{% docs col_tasa_engagement %}Sesiones con engagement ÷ sesiones (0 a 1). Lo opuesto a la tasa de rebote.{% enddocs %}

{% docs col_tasa_conversion %}Eventos clave ÷ sesiones.{% enddocs %}

{% docs col_seg_por_sesion %}Segundos de atención promedio por visita (duración de engagement ÷ sesiones).{% enddocs %}

{% docs col_duracion_engagement_seg %}Segundos totales que la página estuvo en primer plano en el navegador.{% enddocs %}

{% docs col_canal %}
Canal agrupado: Direct, Organic Search, Social, Paid Social, Referral, IA / Asistentes, etc.
Se deriva de fuente y medio con la macro `ga4_canal`, así los nombres no cambian según el reporte de origen.
{% enddocs %}

{% docs col_fuente %}Origen de la visita según GA4 (google, instagram.com, (direct)…).{% enddocs %}

{% docs col_medio %}Medio de la visita según GA4 (organic, referral, cpc, (none)…).{% enddocs %}

{% docs col_ruta %}Ruta de la página sin parámetros ni barra final (`/servicios`, `/` para la portada).{% enddocs %}

{% docs col_seccion %}Primer tramo de la ruta (`/blog/x` → `blog`); la portada es `(home)`.{% enddocs %}

{# ---------- Drive ---------- #}

{% docs col_elemento_id %}Identificador del archivo o carpeta en Google Drive.{% enddocs %}

{% docs col_extraido_en %}Momento de la foto: cuándo se leyó el listado de Drive (cada sincronización es una foto completa).{% enddocs %}

{% docs col_proyecto %}Carpeta de primer nivel dentro de la carpeta raíz; los archivos sueltos en la raíz van a `(archivos sueltos)`.{% enddocs %}

{% docs col_ruta_drive %}Ruta completa desde la carpeta raíz, con los nombres separados por « / ».{% enddocs %}

{% docs col_mb %}Tamaño en megabytes (1 MB = 1 048 576 bytes).{% enddocs %}
