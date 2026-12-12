with r as (select fecha_ref from {{ ref('int_ga4__fecha_ref') }})
select pais, ciudad, sum(sesiones) sesiones, sum(eventos_clave) conversiones,
    {{ safe_div('sum(eventos_clave)','sum(sesiones)') }} tasa_conversion
from {{ ref('stg_ga4__geo') }} x cross join r
where fecha > r.fecha_ref - {{ var('ventana_dias') }}
group by 1,2
