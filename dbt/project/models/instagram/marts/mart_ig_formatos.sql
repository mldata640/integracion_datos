-- ¿Qué formato rinde más? Últimos 180 días; la mediana evita que un viral distorsione.
select
    cuenta_id, formato,
    count(*)                    as publicaciones,
    count(alcance)              as con_metricas,
    median(alcance)             as alcance_tipico,
    median(interacciones)       as interacciones_tipicas,
    median(tasa_interaccion)    as tasa_interaccion,
    median(tasa_guardado)       as tasa_guardado,
    median(tasa_compartido)     as tasa_compartido,
    median(reel_seg_promedio)   as reel_seg_promedio
from {{ ref('mart_ig_publicaciones') }} cross join {{ ref('mart_ig_fecha_ref') }}
where fecha > fecha_ref - 180
group by 1, 2
