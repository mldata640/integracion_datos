-- ¿Qué contenido funciona? Estrellas, oportunidades y joyas ocultas.
{% set n = var('ventana_dias') %}
with r as (select fecha_ref from {{ ref('int_ga4__fecha_ref') }}),
p as (
    select ruta, max(titulo) titulo,
        sum(case when fecha > r.fecha_ref - {{ n }} then vistas end)                  vistas,
        sum(case when fecha > r.fecha_ref - {{ n }} then usuarios_activos end)        usuarios_dia,
        sum(case when fecha > r.fecha_ref - {{ n }} then duracion_engagement_seg end) seg,
        sum(case when fecha > r.fecha_ref - {{ n }} then rebote_ponderado end)        rebote_pond,
        sum(case when fecha <= r.fecha_ref - {{ n }} and fecha > r.fecha_ref - 2*{{ n }} then vistas end) vistas_previo
    from {{ ref('stg_ga4__paginas') }} p cross join r
    where fecha > r.fecha_ref - 2*{{ n }}
    group by 1
),
c as (
    select *, coalesce(nullif(regexp_extract(ruta, '^/([^/?#]+)', 1), ''), '(home)') as seccion,
        {{ safe_div('seg','vistas') }} seg_por_vista,
        1 - {{ safe_div('rebote_pond','vistas') }} as tasa_no_rebote,
        percent_rank() over (order by vistas) pr_vistas,
        -- calidad: tiempo por vista si hay dato; si no, 1 - rebote
        coalesce({{ safe_div('seg','vistas') }}, 1 - {{ safe_div('rebote_pond','vistas') }}) as calidad
    from p where vistas > 0
),
g as (select *, sum(vistas * calidad) over () / sum(vistas) over () as calidad_sitio from c)
select ruta, titulo, seccion, vistas, usuarios_dia, seg_por_vista, tasa_no_rebote,
    coalesce(vistas_previo,0) vistas_previo,
    {{ pct_change('vistas','vistas_previo') }}   as variacion,
    vistas / sum(vistas) over ()                  as participacion,
    -- se compara contra el promedio ponderado del sitio (los percentiles fallan con muchos empates)
    case when vistas < {{ var('min_vistas_pagina') }}            then 'Bajo volumen'
         when pr_vistas >= .7 and calidad >= calidad_sitio       then 'Estrella'
         when pr_vistas >= .7                                    then 'Oportunidad (mucho tráfico, poco interés)'
         when calidad >= calidad_sitio * 1.1                     then 'Joya oculta (promociónala)'
         else 'Cola' end                          as clasificacion
from g
