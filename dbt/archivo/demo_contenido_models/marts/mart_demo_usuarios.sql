select
    usuario_id, me_gusta, comentarios,
    me_gusta + comentarios as interacciones,
    case
        when me_gusta + comentarios >= 10 then '4. Muy fieles (10 o más)'
        when me_gusta + comentarios >= 4 then '3. Frecuentes (4 a 9)'
        when me_gusta + comentarios >= 2 then '2. Repiten (2 o 3)'
        when me_gusta + comentarios = 1 then '1. Una sola vez'
        else '0. Sin interacción' end as segmento
from {{ ref('stg_demo__interaccion') }}
