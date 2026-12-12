select h.*, cast(publicado_en as date) as fecha,
       {{ safe_div('respuestas', 'alcance') }} as tasa_respuesta
from {{ ref('stg_ig__historias') }} h
