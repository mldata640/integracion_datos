-- Adquisición diaria por fuente/medio/campaña, deduplicada (última extracción gana).
-- Con usa_custom_reports lee r_trafico_diario: trae campaña y eventos clave (conversiones).
-- Si no, los streams estándar (sin campaña ni eventos clave). El canal se deriva siempre con la macro
-- ga4_canal, para que los nombres no cambien entre una fuente y otra.
{% if var('usa_custom_reports') %}
with j as (
    select "date" as d, sessionsource as src, sessionmedium as med, sessioncampaignname as camp,
           sessions, totalusers, newusers, engagedsessions, screenpageviews as vistas,
           userengagementduration, keyevents, eventcount
    from ({{ ga4_latest(source('ga4', 'r_trafico_diario'),
        ['date','sessionsource','sessionmedium','sessioncampaignname','sessiondefaultchannelgroup']) }})
),
-- el grano de GA4 incluye el canal agrupado; acá se suma por fuente/medio/campaña
g as (
    select d, src, med, camp, sum(try_cast(sessions as double)) as sessions, sum(try_cast(totalusers as double)) as totalusers,
           sum(try_cast(newusers as double)) as newusers, sum(try_cast(engagedsessions as double)) as engagedsessions,
           sum(try_cast(vistas as double)) as vistas, sum(try_cast(userengagementduration as double)) as userengagementduration,
           sum(try_cast(keyevents as double)) as keyevents, sum(try_cast(eventcount as double)) as eventcount
    from j group by 1, 2, 3, 4
)
select
    {{ ga4_date('d') }}                                              as fecha,
    {{ ga4_canal(ga4_dim('src'), ga4_dim('med')) }}                  as canal,
    {{ ga4_dim('src') }}                                             as fuente,
    {{ ga4_dim('med') }}                                             as medio,
    {{ ga4_dim('camp', '(not set)') }}                               as campana,
    {{ ga4_num('sessions') }}                                        as sesiones,
    {{ ga4_num('totalusers') }}                                      as usuarios,
    {{ ga4_num('newusers') }}                                        as usuarios_nuevos,
    {{ ga4_num('engagedsessions') }}                                 as sesiones_engagement,
    {{ ga4_num('vistas') }}                                          as vistas_pagina,
    {{ ga4_num('userengagementduration') }}                          as duracion_engagement_seg,
    {{ ga4_num('keyevents') }}                                       as eventos_clave,
    {{ ga4_num('eventcount') }}                                      as eventos
from g
{% else %}
with t as (
    select "date" as d, sessionsource as src, sessionmedium as med,
           sessions, totalusers, engagedsessions, userengagementduration, eventcount
    from ({{ ga4_latest(source('ga4_std', 'traffic_acquisition_session_source_medium_report'),
        ['date','sessionsource','sessionmedium']) }})
),
n as (
    select "date" as d, sessionsource as src, sessionmedium as med,
           newusers, screenpageviews as vistas
    from ({{ ga4_latest(source('ga4_std', 'traffic_sources'), ['date','sessionsource','sessionmedium']) }})
),
j as (
    select t.*, n.newusers, n.vistas
    from t left join n using (d, src, med)
)
select
    {{ ga4_date('d') }}                                              as fecha,
    {{ ga4_canal(ga4_dim('src'), ga4_dim('med')) }}                  as canal,
    {{ ga4_dim('src') }}                                             as fuente,
    {{ ga4_dim('med') }}                                             as medio,
    '(not set)'                                                      as campana,
    {{ ga4_num('sessions') }}                                        as sesiones,
    {{ ga4_num('totalusers') }}                                      as usuarios,
    {{ ga4_num('newusers') }}                                        as usuarios_nuevos,
    {{ ga4_num('engagedsessions') }}                                 as sesiones_engagement,
    {{ ga4_num('vistas') }}                                          as vistas_pagina,
    {{ ga4_num('userengagementduration') }}                          as duracion_engagement_seg,
    cast(null as double)                                             as eventos_clave,   -- no disponible en el stream estándar
    {{ ga4_num('eventcount') }}                                      as eventos
from j
{% endif %}
