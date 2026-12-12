-- REAL: sesiones por país/ciudad. sesiones_engagement = sesiones x (1 - bouncerate) (definición de GA4).
with src as (
    {{ ga4_latest(source('ga4_std', 'locations'), ['date','country','region','city']) }}
)
select
    {{ ga4_date('date') }}                          as fecha,
    {{ ga4_dim('country') }}                        as pais,
    {{ ga4_dim('city') }}                           as ciudad,
    sum({{ ga4_num('sessions') }})                  as sesiones,
    sum({{ ga4_num('totalusers') }})                as usuarios,
    sum({{ ga4_num('newusers') }})                  as usuarios_nuevos,
    sum({{ ga4_num('sessions') }} * (1 - {{ ga4_num('bouncerate') }})) as sesiones_engagement,
    cast(null as double)                            as eventos_clave
from src
group by 1,2,3
