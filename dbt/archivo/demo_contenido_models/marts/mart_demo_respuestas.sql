-- Agregado: sin filas individuales.
select conjunto, formulario, fecha, edad, sexo, origen, ciudad, postura_voto, tipo_organizacion, count(*) as respuestas
from {{ ref('stg_demo__respuestas') }}
group by all
