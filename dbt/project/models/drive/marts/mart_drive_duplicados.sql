-- Con huella (foto tomada por la API) el duplicado es exacto; sin ella es solo un candidato a confirmar.
with identicos as (
    select *, 'Contenido idéntico (huella)' as criterio, huella as clave
    from {{ ref('mart_drive_archivos') }}
    where huella is not null and bytes > 0
    qualify count(*) over (partition by huella) > 1
),
exactos as (
    select *, 'Mismo nombre y tamaño' as criterio, lower(nombre) || '|' || bytes as clave
    from {{ ref('mart_drive_archivos') }}
    where bytes > 0 and huella is null
    qualify count(*) over (partition by lower(nombre), bytes) > 1
),
renombrados as (
    select *, 'Mismo tamaño y tipo, otro nombre' as criterio, extension || '|' || bytes as clave
    from {{ ref('mart_drive_archivos') }}
    where huella is null and bytes > 10240 and extension not like 'Google %'
      and elemento_id not in (select elemento_id from exactos)
    qualify count(*) over (partition by extension, bytes) > 1
),
t as (select * from identicos union all select * from exactos union all select * from renombrados)
select
    dense_rank() over (order by criterio, clave) as grupo,
    criterio, nombre, proyecto, carpeta, mb, modificado_en, modificado_por, enlace, elemento_id,
    count(*) over (partition by criterio, clave) as copias,
    -- espacio que sobra si se conserva una sola copia, repartido en las demás
    case when row_number() over (partition by criterio, clave order by creado_en, elemento_id) > 1 then mb else 0 end as mb_sobrante
from t
