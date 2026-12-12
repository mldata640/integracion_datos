{{ config(enabled=target.name in ['instagram', 'ig_local']) }}
-- El resumen mensual cuenta las mismas publicaciones que el detalle.
-- (mart_ig_formatos no entra: mira solo los últimos 180 días a propósito.)
with t as (
    select
        (select count(*) from {{ ref('mart_ig_publicaciones') }})      as detalle,
        (select sum(publicaciones) from {{ ref('mart_ig_mensual') }}) as mensual
)
select * from t where detalle <> mensual
