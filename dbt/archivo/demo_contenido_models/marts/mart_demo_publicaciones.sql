select
    publicacion_id, cuenta, formato,
    cast(publicado_en as date) as fecha,
    {{ ig_dia_nombre('publicado_en') }} as dia_nombre,
    hour(publicado_en) as hora,
    me_gusta, comentarios,
    me_gusta + comentarios as interacciones,
    row_number() over (order by me_gusta + comentarios desc, publicado_en desc) as puesto,
    coalesce(left(texto, 90), '(sin texto)') as titulo,
    enlace
from {{ ref('stg_demo__publicaciones') }}
