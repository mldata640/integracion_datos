{{ config(enabled=(target.name == 'ga4' and var('usa_custom_reports'))) }}
with src as (
    {{ ga4_latest(source('ga4', 'r_landing'), ['date','landingPage','sessionDefaultChannelGroup']) }}
)
select
    {{ ga4_date('date') }}                  as fecha,
    {{ ga4_dim('landingPage') }}            as landing,
    {{ ga4_dim('sessionDefaultChannelGroup') }} as canal,
    {{ ga4_num('sessions') }}               as sesiones,
    {{ ga4_num('engagedSessions') }}        as sesiones_engagement,
    {{ ga4_num('newUsers') }}               as usuarios_nuevos,
    {{ ga4_num('keyEvents') }}              as eventos_clave,
    {{ ga4_num('userEngagementDuration') }} as duracion_engagement_seg
from src
