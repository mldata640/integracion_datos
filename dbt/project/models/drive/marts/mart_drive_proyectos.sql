with a as (select * from {{ ref('mart_drive_archivos') }}),
d as (select proyecto, count(*) as candidatos_duplicado, sum(mb_sobrante) as mb_sobrante from {{ ref('mart_drive_duplicados') }} group by 1)
select
    a.proyecto,
    count(*) as archivos,
    count(distinct a.carpeta) as carpetas_con_archivos,
    round(sum(a.mb), 1) as mb,
    max(a.modificado_en) as ultima_modificacion,
    arg_max(a.modificado_por, a.modificado_en) as ultimo_en_modificar,
    arg_max(a.nombre, a.modificado_en) as ultimo_archivo,
    min(a.dias_sin_modificar) as dias_sin_modificar,
    count(*) filter (where a.editado_despues_de_subir) as editados_despues_de_subir,
    count(a.fecha_en_nombre) as con_fecha_en_nombre,
    max(a.fecha_en_nombre) as fecha_en_nombre_mas_reciente,
    coalesce(any_value(d.candidatos_duplicado), 0) as candidatos_duplicado,
    round(coalesce(any_value(d.mb_sobrante), 0), 1) as mb_sobrante,
    count(*) filter (where a.es_temporal) as temporales
from a left join d using (proyecto)
group by 1
