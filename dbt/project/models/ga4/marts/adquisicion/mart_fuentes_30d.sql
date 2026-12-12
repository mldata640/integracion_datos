-- ¿Qué fuentes crecen, cuáles caen, cuáles son nuevas? Últimos N días vs N previos.
{% set n = var('ventana_dias') %}
with r as (select fecha_ref from {{ ref('int_ga4__fecha_ref') }}),
p as (
    select f.fuente, f.medio,
        sum(case when f.fecha >  r.fecha_ref - {{ n }} then sesiones end)                                       as sesiones_actual,
        sum(case when f.fecha <= r.fecha_ref - {{ n }} and f.fecha > r.fecha_ref - 2*{{ n }} then sesiones end) as sesiones_previo,
        sum(case when f.fecha >  r.fecha_ref - {{ n }} then eventos_clave end)                                  as conv_actual,
        sum(case when f.fecha >  r.fecha_ref - {{ n }} then sesiones_engagement end)                            as eng_actual
    from {{ ref('fct_trafico_diario') }} f cross join r
    where f.fecha > r.fecha_ref - 2*{{ n }}
    group by 1,2
)
select fuente, medio,
    coalesce(sesiones_actual,0) sesiones_actual, coalesce(sesiones_previo,0) sesiones_previo,
    {{ pct_change('coalesce(sesiones_actual,0)','sesiones_previo') }} as variacion,
    {{ safe_div('conv_actual','sesiones_actual') }}                   as tasa_conversion,
    {{ safe_div('eng_actual','sesiones_actual') }}                    as tasa_engagement,
    case when coalesce(sesiones_previo,0)=0 then 'nueva'
         when coalesce(sesiones_actual,0)=0 then 'perdida'
         when {{ pct_change('sesiones_actual','sesiones_previo') }} >=  0.10 then 'creciendo'
         when {{ pct_change('sesiones_actual','sesiones_previo') }} <= -0.10 then 'cayendo'
         else 'estable' end                                           as tendencia
from p
