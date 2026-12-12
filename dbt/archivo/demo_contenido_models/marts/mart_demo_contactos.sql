select pais, count(*) as contactos, {{ safe_div('count(*)', 'sum(count(*)) over ()') }} as participacion
from {{ ref('stg_demo__contactos') }}
group by 1
