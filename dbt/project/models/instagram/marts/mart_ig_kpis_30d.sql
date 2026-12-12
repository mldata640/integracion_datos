-- Una fila por cuenta: últimos 30 días frente a los 30 anteriores.
with f as (select fecha_ref from {{ ref('mart_ig_fecha_ref') }}),
pubs as (
    select cuenta_id,
        count(*) filter (where fecha > fecha_ref - 30)                                       as publicaciones,
        count(*) filter (where fecha <= fecha_ref - 30 and fecha > fecha_ref - 60)           as publicaciones_previas,
        sum(interacciones) filter (where fecha > fecha_ref - 30)                             as interacciones,
        sum(interacciones) filter (where fecha <= fecha_ref - 30 and fecha > fecha_ref - 60) as interacciones_previas,
        median(tasa_interaccion) filter (where fecha > fecha_ref - 30)                       as tasa_interaccion,
        median(tasa_interaccion) filter (where fecha <= fecha_ref - 30 and fecha > fecha_ref - 60) as tasa_interaccion_previa,
        sum(guardados) filter (where fecha > fecha_ref - 30)                                 as guardados,
        sum(compartidos) filter (where fecha > fecha_ref - 30)                               as compartidos
    from {{ ref('mart_ig_publicaciones') }} cross join f group by 1
),
dia as (
    select cuenta_id,
        sum(alcance) filter (where fecha > fecha_ref - 30)           as alcance_sumado,
        sum(nuevos_seguidores) filter (where fecha > fecha_ref - 30) as nuevos_seguidores,
        count(alcance) filter (where fecha > fecha_ref - 30)         as dias_con_alcance
    from {{ ref('mart_ig_perfil_diario') }} cross join f group by 1
)
select
    c.cuenta_id, c.usuario, c.seguidores, f.fecha_ref,
    dia.alcance_sumado, dia.nuevos_seguidores, dia.dias_con_alcance,
    coalesce(pubs.publicaciones, 0)         as publicaciones,
    coalesce(pubs.publicaciones_previas, 0) as publicaciones_previas,
    pubs.interacciones, pubs.interacciones_previas,
    {{ pct_change('pubs.interacciones', 'pubs.interacciones_previas') }} as var_interacciones,
    pubs.tasa_interaccion, pubs.tasa_interaccion_previa,
    pubs.guardados, pubs.compartidos
from {{ ref('stg_ig__cuenta') }} c
cross join f
left join pubs using (cuenta_id)
left join dia using (cuenta_id)
