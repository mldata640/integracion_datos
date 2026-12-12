-- ¿Cómo va mi web cada día y qué días fueron anormales?
with dia as (
    select fecha,
           sum(sesiones) sesiones, sum(usuarios_nuevos) usuarios_nuevos,
           sum(sesiones_engagement) sesiones_engagement, sum(vistas_pagina) vistas_pagina,
           sum(duracion_engagement_seg) duracion_seg, sum(eventos_clave) eventos_clave
    from {{ ref('fct_trafico_diario') }} group by 1
),
base as (
    select c.fecha, c.dia_semana, c.es_fin_de_semana,
           coalesce(d.sesiones,0) sesiones, coalesce(d.usuarios_nuevos,0) usuarios_nuevos,
           coalesce(d.sesiones_engagement,0) sesiones_engagement, coalesce(d.vistas_pagina,0) vistas_pagina,
           coalesce(d.duracion_seg,0) duracion_seg, d.eventos_clave eventos_clave,
           a.dau as usuarios_activos
    from {{ ref('int_ga4__calendario') }} c
    left join dia d using (fecha)
    left join {{ ref('stg_ga4__usuarios_activos') }} a using (fecha)
),
calc as (
    select *,
        {{ safe_div('sesiones_engagement','sesiones') }}  as tasa_engagement,
        {{ safe_div('eventos_clave','sesiones') }}        as tasa_conversion,
        {{ safe_div('duracion_seg','sesiones') }}         as seg_por_sesion,
        sum(sesiones) over w7                              as sesiones_7d,
        avg(sesiones) over w7                              as sesiones_prom_7d,
        -- baseline estacional ROBUSTO: mediana e IQR del mismo día de la semana (6 semanas previas).
        -- Media/desviación se contaminan con outliers pasados (un pico antiguo "tapa" una caída actual).
        median(sesiones) over wdow                         as base_28d,
        greatest((quantile_cont(sesiones, 0.75) over wdow - quantile_cont(sesiones, 0.25) over wdow) / 1.349,
                 0.08 * median(sesiones) over wdow,
                 sqrt(median(sesiones) over wdow),          -- ruido mínimo de un conteo (Poisson): evita falsos picos con poco tráfico
                 1)                                         as desv_28d,
        count(*) over wdow                                 as n_muestras
    from base
    window w7 as (order by fecha rows between 6 preceding and current row),
           wdow as (partition by dia_semana order by fecha rows between 6 preceding and 1 preceding)
)
select *,
    lag(sesiones_7d, 7) over (order by fecha)                                   as sesiones_7d_previos,
    {{ pct_change('sesiones_7d', 'lag(sesiones_7d, 7) over (order by fecha)') }} as var_7d_vs_previos,
    (sesiones - base_28d) / nullif(desv_28d, 0)                                 as z_score,
    case when n_muestras >= 4 and abs((sesiones - base_28d) / nullif(desv_28d, 0)) >= 3
         then case when sesiones > base_28d then 'pico' else 'caída' end end   as anomalia
from calc
