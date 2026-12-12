-- Seguidores conectados por hora. Meta entrega las horas en hora del Pacífico: se pasan a hora local.
with e as (
    select cuenta_id, fecha,
           unnest(map_entries(from_json(seguidores_en_linea, '"MAP(VARCHAR, BIGINT)"'))) as par
    from {{ ref('stg_ig__cuenta_diaria') }}
    where seguidores_en_linea is not null
),
l as (
    select cuenta_id,
           ((cast(fecha as timestamp) + to_hours(cast(par.key as integer))) at time zone 'America/Los_Angeles')
               at time zone '{{ var("ig_zona_horaria") }}' as momento,
           par.value as seguidores
    from e
)
select cuenta_id, momento, cast(momento as date) as fecha, hour(momento) as hora, seguidores
from l
