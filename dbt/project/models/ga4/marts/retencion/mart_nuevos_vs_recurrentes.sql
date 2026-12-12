{{ config(enabled=(target.name == 'ga4' and var('usa_custom_reports'))) }}
-- ¿Atraigo gente nueva o fidelizo a la existente? ¿Quién convierte más?
with m as (
    select cast(date_trunc('month', fecha) as date) mes, tipo_usuario,
        sum(sesiones) sesiones, sum(sesiones_engagement) eng, sum(eventos_clave) conv, sum(duracion_engagement_seg) seg
    from {{ ref('stg_ga4__nuevos_recurrentes') }} group by 1,2
)
select mes, tipo_usuario, sesiones,
    sesiones / sum(sesiones) over (partition by mes) participacion,
    {{ safe_div('eng','sesiones') }}  tasa_engagement,
    {{ safe_div('conv','sesiones') }} tasa_conversion,
    {{ safe_div('seg','sesiones') }}  seg_por_sesion
from m
