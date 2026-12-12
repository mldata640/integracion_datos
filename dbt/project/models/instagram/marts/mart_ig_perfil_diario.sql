-- Serie diaria del perfil: seguidores, alcance y actividad de publicación.
with limites as (
    select cuenta_id, min(fecha) as desde from (
        select cuenta_id, fecha from {{ ref('stg_ig__cuenta_diaria') }}
        union all select cuenta_id, fecha from {{ ref('stg_ig__perfil_snapshots') }}
    ) group by 1
),
cal as (
    select cuenta_id, cast(unnest(generate_series(desde, fecha_ref, interval 1 day)) as date) as fecha
    from limites cross join {{ ref('mart_ig_fecha_ref') }}
),
pubs as (
    select cuenta_id, fecha, count(*) as publicaciones
    from {{ ref('stg_ig__publicaciones') }} group by 1, 2
)
select
    cal.cuenta_id, cal.fecha,
    s.seguidores, s.seguidos, s.publicaciones_totales,
    s.seguidores - lag(s.seguidores) over (partition by cal.cuenta_id order by cal.fecha) as cambio_neto_seguidores,
    d.nuevos_seguidores,
    d.alcance, d.alcance_7d, d.alcance_28d,
    avg(d.alcance) over (partition by cal.cuenta_id order by cal.fecha rows between 6 preceding and current row) as alcance_prom_7d,
    coalesce(pubs.publicaciones, 0) as publicaciones
from cal
left join {{ ref('stg_ig__perfil_snapshots') }} s using (cuenta_id, fecha)
left join {{ ref('stg_ig__cuenta_diaria') }} d using (cuenta_id, fecha)
left join pubs using (cuenta_id, fecha)
