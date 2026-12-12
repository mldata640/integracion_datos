-- Evolución mensual por formato (según el mes en que se publicó).
select
    cuenta_id, cast(date_trunc('month', fecha) as date) as mes, formato,
    count(*)                 as publicaciones,
    sum(alcance)             as alcance,
    sum(interacciones)       as interacciones,
    sum(guardados)           as guardados,
    sum(compartidos)         as compartidos,
    median(tasa_interaccion) as tasa_interaccion
from {{ ref('mart_ig_publicaciones') }}
group by 1, 2, 3
