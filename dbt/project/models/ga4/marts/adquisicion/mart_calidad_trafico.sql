-- Cuadrante volumen x conversión: ¿dónde escalo, optimizo o invierto? (últimos 90 días)
{% set minimo = var('min_sesiones') %}
with r as (select fecha_ref from {{ ref('int_ga4__fecha_ref') }}),
a as (
    select canal, fuente, medio,
        sum(sesiones) sesiones, sum(sesiones_engagement) eng, sum(eventos_clave) conv
    from {{ ref('fct_trafico_diario') }} f cross join r
    where f.fecha > r.fecha_ref - 90
    group by 1,2,3 having sum(sesiones) >= {{ minimo }}
),
t as (
    select *, {{ safe_div('conv','sesiones') }} tasa_conversion, {{ safe_div('eng','sesiones') }} tasa_engagement,
        -- métrica de calidad: conversión si existe en los datos; si no, tasa de engagement
        case when sum(conv) over () > 0 then 'conversión' else 'engagement' end as metrica_calidad,
        case when sum(conv) over () > 0 then {{ safe_div('conv','sesiones') }} else {{ safe_div('eng','sesiones') }} end as calidad,
        median(sesiones) over () med_vol
    from a
),
t2 as (select *, median(calidad) over () med_calidad from t)
select canal, fuente, medio, sesiones, tasa_engagement, tasa_conversion, conv as conversiones,
    metrica_calidad,
    case when sesiones >= med_vol and calidad >= med_calidad then '1. Escalar (mucho y bueno)'
         when sesiones >= med_vol                            then '2. Optimizar (mucho, calidad baja)'
         when calidad >= med_calidad                         then '3. Invertir más (poco pero de calidad)'
         else '4. Vigilar / recortar' end as accion_sugerida
from t2
