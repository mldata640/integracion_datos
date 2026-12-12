-- Archivos del mismo proyecto cuyo nombre solo difiere en fecha, número, "copia", "v2", "final" o formato.
with f as (
    select * from {{ ref('mart_drive_archivos') }}
    where length(familia) >= 4 and not es_temporal
    qualify count(*) over (partition by proyecto, familia) > 1
),
g as (
    select proyecto, familia, count(distinct lower(nombre)) as nombres, count(distinct bytes) as tamanos
    from f group by 1, 2 having count(distinct lower(nombre)) > 1 or count(distinct bytes) > 1
)
select
    f.proyecto, f.familia,
    count(*) over (partition by f.proyecto, f.familia) as archivos_en_familia,
    case when g.nombres = 1 then 'Mismo nombre, distinto tamaño' else 'Nombres parecidos' end as tipo,
    f.nombre, f.extension, f.mb, f.fecha_en_nombre, f.modificado_en, f.modificado_por, f.carpeta, f.enlace, f.elemento_id
from f join g using (proyecto, familia)
