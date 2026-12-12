-- ¿Qué canales traen volumen Y calidad? Evolución mensual.
with m as (
    select cast(date_trunc('month', fecha) as date) mes, canal,
           sum(sesiones) sesiones, sum(usuarios_nuevos) usuarios_nuevos,
           sum(sesiones_engagement) sesiones_engagement, sum(eventos_clave) eventos_clave,
           sum(duracion_engagement_seg) duracion_seg
    from {{ ref('fct_trafico_diario') }} group by 1,2
)
select *,
    sesiones / sum(sesiones) over (partition by mes)          as participacion,
    {{ safe_div('sesiones_engagement','sesiones') }}          as tasa_engagement,
    {{ safe_div('eventos_clave','sesiones') }}                as tasa_conversion,
    {{ safe_div('duracion_seg','sesiones') }}                 as seg_por_sesion,
    {{ pct_change('sesiones','lag(sesiones) over (partition by canal order by mes)') }} as var_sesiones_mom,
    rank() over (partition by mes order by eventos_clave desc) as ranking_conversiones
from m
