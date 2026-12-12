{{ config(enabled=(target.name == 'ga4' and var('usa_custom_reports'))) }}
with src as (
    {{ ga4_latest(source('ga4', 'r_nuevos_recurrentes'), ['date','newVsReturning']) }}
)
select
    {{ ga4_date('date') }}                  as fecha,
    case lower(cast("newVsReturning" as varchar))
        when 'new' then 'nuevo' when 'returning' then 'recurrente' else 'sin dato' end as tipo_usuario,
    {{ ga4_num('sessions') }}               as sesiones,
    {{ ga4_num('totalUsers') }}             as usuarios,
    {{ ga4_num('engagedSessions') }}        as sesiones_engagement,
    {{ ga4_num('keyEvents') }}              as eventos_clave,
    {{ ga4_num('userEngagementDuration') }} as duracion_engagement_seg
from src
