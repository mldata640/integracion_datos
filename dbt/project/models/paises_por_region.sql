select region, count(*) as paises, sum(poblacion_millones) as poblacion_total
from {{ ref('paises') }}
group by region
