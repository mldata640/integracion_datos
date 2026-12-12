with e as (
    select * from {{ ref('stg_drive__elementos') }}
    where extraido_en = (select max(extraido_en) from {{ ref('stg_drive__elementos') }})
)
select
    (select count(*) from {{ ref('mart_drive_archivos') }}) as archivos,
    count(*) filter (where es_carpeta) as carpetas,
    count(*) as elementos,
    (select count(*) from {{ ref('mart_drive_proyectos') }}) as proyectos,
    round(sum(bytes) / 1048576.0, 1) as mb,
    max(modificado_en) as ultima_modificacion,
    {{ drive_local("cast(max(extraido_en) as varchar) || '+00'") }} as foto_tomada,
    (select count(distinct extraido_en) from {{ ref('stg_drive__elementos') }}) as fotos
from e
