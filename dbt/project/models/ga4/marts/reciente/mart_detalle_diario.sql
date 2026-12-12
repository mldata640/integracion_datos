-- Detalle día por día para los tableros «¿Qué pasó ayer?» y «Últimos 7 días».
-- Formato largo: una fila por fecha + dimensión + categoría. Los marts de 30 días ya vienen sumados y no sirven
-- para mirar un día puntual; las vistas de staging no se pueden leer desde Metabase (apuntan a la base cruda).
-- Se guardan los últimos 60 días: alcanza para comparar ayer con la semana pasada y 7 días con los 7 previos.
{{ config(enabled=(target.name == 'ga4' and var('usa_custom_reports'))) }}
with r as (select fecha_ref from {{ ref('int_ga4__fecha_ref') }}),

canal as (
    select fecha, 'canal' as dimension,
        case canal when 'Direct' then 'Directo' when 'Social' then 'Redes sociales'
                   when 'Organic Search' then 'Buscadores (Google, Bing)' when 'Referral' then 'Otros sitios que te enlazan'
                   when 'Paid Social' then 'Anuncios en redes' when 'IA / Asistentes' then 'Asistentes de IA (ChatGPT...)'
                   when '(sin dato)' then 'Sin dato' else 'Otros' end as categoria,
        cast(null as varchar) as detalle,
        sum(sesiones) sesiones, sum(sesiones_engagement) sesiones_engagement, sum(usuarios_nuevos) usuarios_nuevos,
        sum(eventos_clave) eventos_clave, sum(vistas_pagina) vistas, sum(duracion_engagement_seg) seg
    from {{ ref('fct_trafico_diario') }} group by all
),
fuente as (
    select fecha, 'fuente', fuente || ' / ' || medio, null,
        sum(sesiones), sum(sesiones_engagement), sum(usuarios_nuevos), sum(eventos_clave), sum(vistas_pagina),
        sum(duracion_engagement_seg)
    from {{ ref('fct_trafico_diario') }} group by all
),
entrada as (
    select fecha, 'entrada', landing, null,
        sum(sesiones), sum(sesiones_engagement), sum(usuarios_nuevos), sum(eventos_clave), null, sum(duracion_engagement_seg)
    from {{ ref('stg_ga4__landing') }} group by all
),
pais as (
    select fecha, 'pais', pais, null, sum(sesiones), sum(sesiones_engagement), sum(usuarios_nuevos), sum(eventos_clave), null, null
    from {{ ref('stg_ga4__geo') }} group by all
),
ciudad as (
    select fecha, 'ciudad', ciudad, pais, sum(sesiones), sum(sesiones_engagement), sum(usuarios_nuevos), sum(eventos_clave), null, null
    from {{ ref('stg_ga4__geo') }} group by all
),
aparato as (
    select fecha, 'aparato',
        case dispositivo when 'mobile' then 'Celular' when 'desktop' then 'Computadora' when 'tablet' then 'Tablet'
                         else 'Otro' end, null,
        sum(sesiones), sum(sesiones_engagement), null, sum(eventos_clave), null, sum(duracion_engagement_seg)
    from {{ ref('stg_ga4__tecnologia') }} group by all
),
hora as (
    select fecha, 'hora', lpad(cast(hora as varchar), 2, '0') || ':00', null,
        sum(sesiones), null, null, sum(eventos_clave), null, null
    from {{ ref('stg_ga4__horario') }} group by all
),
visitante as (
    select fecha, 'visitante', case tipo_usuario when 'nuevo' then 'Primera vez' when 'recurrente' then 'Ya te conocía'
                                    else 'Sin dato' end, null,
        sum(sesiones), sum(sesiones_engagement), null, sum(eventos_clave), null, sum(duracion_engagement_seg)
    from {{ ref('stg_ga4__nuevos_recurrentes') }} group by all
),
pagina as (
    select fecha, 'pagina', ruta, max(titulo), null, null, null, null, sum(vistas), sum(duracion_engagement_seg)
    from {{ ref('stg_ga4__paginas') }} group by fecha, ruta
),
todo as (
    select * from canal
    union all select * from fuente
    union all select * from entrada
    union all select * from pais
    union all select * from ciudad
    union all select * from aparato
    union all select * from hora
    union all select * from visitante
    union all select * from pagina
)
select t.fecha, t.dimension, coalesce(t.categoria, '(sin dato)') as categoria, t.detalle,
    t.sesiones, t.sesiones_engagement, t.usuarios_nuevos, t.eventos_clave, t.vistas, t.seg
from todo t cross join r
where t.fecha > r.fecha_ref - 60
