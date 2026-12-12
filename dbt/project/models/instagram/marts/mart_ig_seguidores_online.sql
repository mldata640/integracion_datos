-- ¿Cuándo están conectados tus seguidores? Promedio por día de semana y hora local.
select
    cuenta_id, isodow(fecha) as dia_semana, {{ ig_dia_nombre('fecha') }} as dia_nombre, hora,
    avg(seguidores)       as seguidores_promedio,
    count(distinct fecha) as dias_observados
from {{ ref('stg_ig__seguidores_online') }}
group by 1, 2, 3, 4
