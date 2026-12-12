-- ¿Cuántos días sigue creciendo una publicación? Se llena a medida que se acumulan sincronizaciones.
select
    p.cuenta_id, s.publicacion_id, p.formato, p.fecha as fecha_publicacion, s.fecha_foto,
    date_diff('day', p.fecha, s.fecha_foto) as dia_de_vida,
    s.alcance, s.me_gusta, s.guardados, s.compartidos,
    s.alcance - lag(s.alcance) over (partition by s.publicacion_id order by s.fecha_foto) as alcance_ganado
from {{ ref('stg_ig__publicaciones_snapshots') }} s
join {{ ref('stg_ig__publicaciones') }} p using (publicacion_id)
