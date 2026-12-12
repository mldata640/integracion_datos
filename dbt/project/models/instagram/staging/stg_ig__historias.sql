-- Historias capturadas mientras estaban activas (24 h), con sus métricas más recientes.
with h as (
    {{ ga4_latest(source('instagram', 'stories'), ['id']) }}
),
i as (
    {{ ga4_latest(source('instagram', 'story_insights'), ['id']) }}
)
select
    cast(h.id as varchar)           as historia_id,
    cast(h.business_account_id as varchar) as cuenta_id,
    {{ ig_local('h."timestamp"') }} as publicado_en,
    h.media_type                    as tipo,
    h.permalink                     as enlace,
    i.reach                         as alcance,
    i.views                         as reproducciones,
    i.replies                       as respuestas,
    i.shares                        as compartidos,
    i.follows                       as seguimientos,
    i.profile_visits                as visitas_perfil,
    i.total_interactions            as interacciones
from h
join {{ ref('stg_ig__cuenta') }} c on c.cuenta_id = cast(h.business_account_id as varchar)
left join i on cast(i.id as varchar) = cast(h.id as varchar)
