-- "Hoy" de los datos: la última fecha con tráfico (así todo funciona igual con datos reales o demo).
select max(fecha) as fecha_ref, min(fecha) as fecha_min
from {{ ref('stg_ga4__trafico') }}
