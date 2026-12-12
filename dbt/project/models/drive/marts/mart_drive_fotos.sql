-- Cómo cambia la carpeta de una foto a otra: archivos y peso por proyecto en cada sincronización.
-- Con una sola foto hay una sola fila por proyecto; la serie se completa con las sincronizaciones diarias.
select
    {{ drive_local("cast(e.extraido_en as varchar) || '+00'") }} as foto_tomada,
    r.proyecto,
    count(*)                                  as archivos,
    round(sum(e.bytes) / 1048576.0, 1)        as mb
from {{ ref('stg_drive__elementos') }} e
join {{ ref('int_drive__rutas') }} r using (extraido_en, elemento_id)
where not e.es_carpeta
group by 1, 2
