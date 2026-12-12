-- ¿De dónde vienen y dónde convierten mejor? (últimos 30 días)
with r as (select fecha_ref from {{ ref('int_ga4__fecha_ref') }}),
g as (
    select pais, sum(sesiones) sesiones, sum(usuarios_nuevos) usuarios_nuevos,
           sum(sesiones_engagement) eng, sum(eventos_clave) conv
    from {{ ref('stg_ga4__geo') }} x cross join r
    where fecha > r.fecha_ref - {{ var('ventana_dias') }}
    group by 1
)
select pais, sesiones, usuarios_nuevos,
    sesiones / sum(sesiones) over ()      as participacion,
    {{ safe_div('eng','sesiones') }}      as tasa_engagement,
    {{ safe_div('conv','sesiones') }}     as tasa_conversion,
    rank() over (order by sesiones desc)  as ranking
from g
