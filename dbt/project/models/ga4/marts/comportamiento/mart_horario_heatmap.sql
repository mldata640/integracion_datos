{{ config(enabled=(target.name == 'ga4' and var('usa_custom_reports'))) }}
-- Mapa de calor día x hora: ¿cuándo publicar, lanzar campañas o dar soporte?
select c.dia_semana_num, c.dia_semana, h.hora,
    count(distinct h.fecha)                               as dias_observados,
    sum(h.sesiones)                                       as sesiones,
    sum(h.sesiones) / count(distinct h.fecha)             as sesiones_prom,
    {{ safe_div('sum(h.eventos_clave)','sum(h.sesiones)') }} as tasa_conversion,
    rank() over (order by sum(h.sesiones) / count(distinct h.fecha) desc) as ranking_franja
from {{ ref('stg_ga4__horario') }} h
join {{ ref('int_ga4__calendario') }} c using (fecha)
group by 1,2,3
