-- ¿Qué día y hora (local) conviene publicar? Se agrupa en franjas de 3 horas.
select
    cuenta_id, dia_semana, dia_nombre, (hora // 3) * 3 as franja_inicio,
    printf('%02d-%02d h', (hora // 3) * 3, (hora // 3) * 3 + 3) as franja,
    count(*)                 as publicaciones,
    median(alcance)          as alcance_tipico,
    median(tasa_interaccion) as tasa_interaccion,
    count(*) >= {{ var('ig_min_publicaciones') }} as muestra_suficiente
from {{ ref('mart_ig_publicaciones') }}
where alcance > 0
group by 1, 2, 3, 4, 5
