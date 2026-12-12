select
    segmento,
    count(*) as usuarios,
    sum(interacciones) as interacciones,
    {{ safe_div('count(*)', 'sum(count(*)) over ()') }} as peso_usuarios,
    {{ safe_div('sum(interacciones)', 'sum(sum(interacciones)) over ()') }} as peso_interacciones
from {{ ref('mart_demo_usuarios') }}
group by 1
