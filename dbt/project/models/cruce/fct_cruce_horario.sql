-- Hora por hora (hora de Paraguay): cuándo publicaste en Instagram y cuándo llegaron visitas a la web.
-- GA4 no da la fuente por hora: las visitas son el total de la web. Cubre los días que guarda mart_detalle_diario (60).
with horas as (select cast(range as integer) as hora from range(24)),
base as (
    select f.fecha, h.hora from {{ ref('dim_fecha') }} f cross join horas h
    where f.fecha >= (select min(fecha) from {{ source('ga4_marts', 'mart_detalle_diario') }})
),
web as (
    select fecha, cast(left(categoria, 2) as integer) as hora, sum(sesiones) as visitas
    from {{ source('ga4_marts', 'mart_detalle_diario') }} where dimension = 'hora' group by 1, 2
),
pub as (
    select fecha, hora, count(*) as publicaciones from {{ source('ig_marts', 'mart_ig_publicaciones') }} group by 1, 2
),
his as (
    select fecha, hour(publicado_en) as hora, count(*) as historias from {{ source('ig_marts', 'mart_ig_historias') }} group by 1, 2
)
select b.fecha, b.hora, lpad(cast(b.hora as varchar), 2, '0') || ':00' as hora_etiqueta,
       coalesce(pub.publicaciones, 0) as ig_publicaciones, coalesce(his.historias, 0) as ig_historias,
       coalesce(pub.publicaciones, 0) + coalesce(his.historias, 0) as ig_piezas,
       coalesce(web.visitas, 0) as web_visitas
from base b
left join web using (fecha, hora)
left join pub using (fecha, hora)
left join his using (fecha, hora)
