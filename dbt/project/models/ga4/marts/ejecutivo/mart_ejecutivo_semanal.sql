-- Resumen semanal para el tablero principal (semana en curso incompleta se marca).
with s as (
    select semana_inicio,
           sum(sesiones) sesiones, sum(usuarios_nuevos) usuarios_nuevos,
           sum(sesiones_engagement) sesiones_engagement, sum(eventos_clave) eventos_clave,
           sum(vistas_pagina) vistas_pagina, sum(duracion_seg) duracion_seg,
           count(*) dias_con_datos
    from {{ ref('mart_kpis_diarios') }}
    join {{ ref('int_ga4__calendario') }} using (fecha)
    group by 1
)
select *,
    dias_con_datos < 7                                         as semana_incompleta,
    {{ safe_div('sesiones_engagement','sesiones') }}           as tasa_engagement,
    {{ safe_div('eventos_clave','sesiones') }}                 as tasa_conversion,
    {{ pct_change('sesiones','lag(sesiones) over (order by semana_inicio)') }}       as var_sesiones_wow,
    {{ pct_change('eventos_clave','lag(eventos_clave) over (order by semana_inicio)') }} as var_conversiones_wow
from s
