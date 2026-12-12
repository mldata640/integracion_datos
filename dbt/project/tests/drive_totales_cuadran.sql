{{ config(enabled=target.name == 'demo') }}
-- Los tres marts cuentan los mismos archivos: el resumen, la suma por proyecto y el detalle.
with t as (
    select
        (select archivos from {{ ref('mart_drive_resumen') }})        as resumen,
        (select sum(archivos) from {{ ref('mart_drive_proyectos') }}) as por_proyecto,
        (select count(*) from {{ ref('mart_drive_archivos') }})       as detalle
)
select * from t where resumen <> por_proyecto or resumen <> detalle
