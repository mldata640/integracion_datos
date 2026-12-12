select
    formato,
    count(*) as publicaciones,
    median(interacciones) as interaccion_tipica,
    median(me_gusta) as me_gusta_tipico,
    median(comentarios) as comentarios_tipicos,
    sum(interacciones) as interacciones_totales
from {{ ref('mart_demo_publicaciones') }}
group by 1
