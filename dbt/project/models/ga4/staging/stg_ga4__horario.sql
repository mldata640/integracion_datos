{{ config(enabled=(target.name == 'ga4' and var('usa_custom_reports'))) }}
with src as (
    {{ ga4_latest(source('ga4', 'r_horario'), ['date','hour']) }}
)
select
    {{ ga4_date('date') }}                  as fecha,
    cast(try_cast("hour" as integer) as integer) as hora,
    {{ ga4_num('sessions') }}               as sesiones,
    {{ ga4_num('totalUsers') }}             as usuarios,
    {{ ga4_num('keyEvents') }}              as eventos_clave
from src
