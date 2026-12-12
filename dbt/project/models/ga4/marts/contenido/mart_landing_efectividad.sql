{{ config(enabled=(target.name == 'ga4' and var('usa_custom_reports'))) }}
-- Puertas de entrada: ¿cuáles "fugan" visitantes? (últimos 30 días)
{% set minimo = var('min_sesiones') %}
with r as (select fecha_ref from {{ ref('int_ga4__fecha_ref') }}),
l as (
    select landing, sum(sesiones) sesiones, sum(sesiones_engagement) eng,
           sum(eventos_clave) conv, sum(usuarios_nuevos) nuevos,
           arg_max(canal, sesiones) canal_principal
    from {{ ref('stg_ga4__landing') }} x cross join r
    where fecha > r.fecha_ref - {{ var('ventana_dias') }}
    group by 1 having sum(sesiones) >= {{ minimo }}
),
t as (select *, {{ safe_div('eng','sesiones') }} tasa_engagement, {{ safe_div('conv','sesiones') }} tasa_conversion from l)
select landing, canal_principal, sesiones, nuevos as usuarios_nuevos, tasa_engagement, tasa_conversion,
    1 - tasa_engagement as tasa_rebote,
    -- La conversión solo se usa si hubo conversiones en la ventana y esta página tiene alguna;
    -- sin eventos clave, «0 >= 1,2 × 0» marcaría todo como bueno.
    case when tasa_engagement < 0.8 * median(tasa_engagement) over () then 'FUGA: revisar'
         when sum(conv) over () > 0 and tasa_conversion > 0
              and tasa_conversion >= 1.2 * median(tasa_conversion) over () then 'Convierte bien: dirigir más tráfico'
         when tasa_engagement >= 1.2 * median(tasa_engagement) over () then 'Retiene bien: dirigir más tráfico'
         else 'Normal' end as diagnostico
from t
