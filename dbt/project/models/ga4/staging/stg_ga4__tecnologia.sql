-- REAL: sesiones por dispositivo/SO/navegador. engagement derivado de bouncerate; sin duración de engagement.
with src as (
    {{ ga4_latest(source('ga4_std', 'devices'), ['date','devicecategory','operatingsystem','browser']) }}
)
select
    {{ ga4_date('date') }}                          as fecha,
    {{ ga4_dim('devicecategory') }}                 as dispositivo,
    {{ ga4_dim('operatingsystem') }}                as sistema_operativo,
    {{ ga4_dim('browser') }}                        as navegador,
    sum({{ ga4_num('sessions') }})                  as sesiones,
    sum({{ ga4_num('totalusers') }})                as usuarios,
    sum({{ ga4_num('sessions') }} * (1 - {{ ga4_num('bouncerate') }})) as sesiones_engagement,
    cast(null as double)                            as eventos_clave,
    cast(null as double)                            as duracion_engagement_seg
from src
group by 1,2,3,4
