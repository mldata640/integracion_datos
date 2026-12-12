-- REAL: vistas por ruta (sin query string). Sin título, usuarios ni duración en este stream;
-- se usa bouncerate (rebote ponderado por vistas) como señal de calidad.
with src as (
    {{ ga4_latest(source('ga4_std', 'pages'), ['date','hostname','pagepathplusquerystring']) }}
)
select
    {{ ga4_date('date') }}                                                          as fecha,
    {{ ga4_dim('hostname') }}                                                       as host,
    -- normaliza: sin query/fragmento, sin '//' repetidos y sin '/' final (salvo la raíz)
    coalesce(nullif(rtrim(regexp_replace(regexp_replace({{ ga4_dim('pagepathplusquerystring') }}, '[?#].*$', ''), '/+', '/', 'g'), '/'), ''), '/') as ruta,
    '(sin dato)'                                                                    as titulo,
    sum({{ ga4_num('screenpageviews') }})                                           as vistas,
    cast(null as double)                                                            as usuarios_activos,
    cast(null as double)                                                            as duracion_engagement_seg,
    cast(null as double)                                                            as eventos,
    sum({{ ga4_num('bouncerate') }} * {{ ga4_num('screenpageviews') }})             as rebote_ponderado
from src
group by 1,2,3
