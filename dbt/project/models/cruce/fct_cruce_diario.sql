-- Un día por fila con lo que pasó en Instagram (ig_*) y en la web (web_*), sobre la dimensión común dim_fecha.
-- Las visitas «desde Instagram» son las fuentes ig, l.instagram.com e instagram.com de GA4.
with ig as (
    select fecha, sum(alcance) as alcance, sum(nuevos_seguidores) as nuevos_seguidores,
           sum(publicaciones) as publicaciones, max(seguidores) as seguidores
    from {{ source('ig_marts', 'mart_ig_perfil_diario') }} group by 1
),
hist as (
    select fecha, count(*) as historias, sum(alcance) as historias_alcance
    from {{ source('ig_marts', 'mart_ig_historias') }} group by 1
),
web as (
    select fecha, sesiones, usuarios_activos, eventos_clave, sesiones_engagement
    from {{ source('ga4_marts', 'mart_kpis_diarios') }}
),
web_ig as (
    select fecha, sum(sesiones) as sesiones, sum(sesiones_engagement) as sesiones_engagement,
           sum(eventos_clave) as eventos_clave
    from {{ source('ga4_marts', 'fct_trafico_diario') }}
    where {{ ig_fuente_es_instagram('fuente') }}
    group by 1
)
select
    f.fecha, f.dia_nombre, f.dia_etiqueta, f.dias_atras,
    ig.alcance                          as ig_alcance,
    ig.nuevos_seguidores                as ig_nuevos_seguidores,
    ig.seguidores                       as ig_seguidores,
    coalesce(ig.publicaciones, 0)       as ig_publicaciones,
    coalesce(hist.historias, 0)         as ig_historias,
    hist.historias_alcance              as ig_historias_alcance,
    web.sesiones                        as web_visitas,
    web.usuarios_activos                as web_personas,
    web.eventos_clave                   as web_formularios,
    web.sesiones_engagement             as web_visitas_que_se_quedaron,
    case when web.fecha is not null then coalesce(web_ig.sesiones, 0) end            as web_visitas_desde_ig,
    case when web.fecha is not null then coalesce(web_ig.sesiones_engagement, 0) end as web_visitas_desde_ig_se_quedaron,
    case when web.fecha is not null then coalesce(web_ig.eventos_clave, 0) end       as web_formularios_desde_ig,
    coalesce(web_ig.sesiones, 0) / nullif(web.sesiones, 0)                           as parte_web_desde_ig,
    1000.0 * coalesce(web_ig.sesiones, 0) / nullif(ig.alcance, 0)                    as visitas_ig_cada_mil_alcanzados
from {{ ref('dim_fecha') }} f
left join ig using (fecha)
left join hist using (fecha)
left join web using (fecha)
left join web_ig using (fecha)
