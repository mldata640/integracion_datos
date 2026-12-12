-- REAL: eventos por día. `es_conversion` según la var `eventos_conversion` (dbt_project.yml).
with src as (
    {{ ga4_latest(source('ga4_std', 'events_report'), ['date','eventname']) }}
)
select
    {{ ga4_date('date') }}      as fecha,
    {{ ga4_dim('eventname') }}  as evento,
    {{ ga4_num('eventcount') }} as conteo,
    {{ ga4_num('totalusers') }} as usuarios,
    {{ ga4_dim('eventname') }} in ({% for e in var('eventos_conversion') %}'{{ e }}'{{ ", " if not loop.last }}{% endfor %}) as es_conversion
from src
