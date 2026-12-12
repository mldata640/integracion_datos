{{ config(enabled=target.name == 'demo') }}
-- La última foto de mart_drive_fotos cuenta los mismos archivos que el detalle.
select * from (
    select (select sum(archivos) from {{ ref('mart_drive_fotos') }}
            where foto_tomada = (select max(foto_tomada) from {{ ref('mart_drive_fotos') }})) as fotos,
           (select count(*) from {{ ref('mart_drive_archivos') }}) as detalle
) where fotos <> detalle
