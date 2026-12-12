select
    cast(date_trunc('month', fecha) as date) as mes,
    formato,
    count(*) as publicaciones,
    sum(me_gusta) as me_gusta,
    sum(comentarios) as comentarios
from {{ ref('mart_demo_publicaciones') }}
group by 1, 2
