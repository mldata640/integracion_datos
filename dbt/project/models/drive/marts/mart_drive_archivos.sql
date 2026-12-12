-- Un archivo por fila, según la foto más reciente.
with ultima as (select max(extraido_en) as extraido_en from {{ ref('stg_drive__elementos') }}),
a as (
    select e.*, r.ruta, r.carpeta, r.proyecto, r.nivel,
           cast({{ drive_local("cast(e.extraido_en as varchar) || '+00'") }} as date) as fecha_foto,
           lower(nullif(regexp_extract(e.nombre, '\.([A-Za-z0-9]{1,5})$', 1), '')) as ext,
           {{ drive_fecha_nombre('e.nombre') }} as fecha_leida
    from {{ ref('stg_drive__elementos') }} e
    join ultima using (extraido_en)
    join {{ ref('int_drive__rutas') }} r using (extraido_en, elemento_id)
    where not e.es_carpeta
),
b as (select *, case when fecha_leida <= fecha_foto then fecha_leida end as fecha_en_nombre from a)
select
    elemento_id, nombre, proyecto, carpeta, ruta, nivel, enlace,
    case
        when tipo_mime = 'application/vnd.google-apps.document' then 'Google Docs'
        when tipo_mime = 'application/vnd.google-apps.spreadsheet' then 'Google Sheets'
        when tipo_mime = 'application/vnd.google-apps.presentation' then 'Google Slides'
        else coalesce(ext, 'sin extensión') end as extension,
    case
        when tipo_mime like 'image/%' then 'Imagen'
        when tipo_mime like 'video/%' then 'Video'
        when tipo_mime like 'audio/%' then 'Audio'
        when tipo_mime = 'application/pdf' then 'PDF'
        when tipo_mime = 'text/csv' or ext = 'csv' then 'Datos CSV'
        when tipo_mime like '%spreadsheet%' or ext in ('xlsx', 'xls') then 'Hoja de cálculo'
        when tipo_mime like '%presentation%' or ext in ('pptx', 'ppt') then 'Presentación'
        when tipo_mime like '%document%' or tipo_mime = 'application/msword' or ext in ('docx', 'doc') then 'Documento'
        when ext in ('ipynb', 'py', 'r', 'sql', 'js') then 'Código y notebooks'
        when tipo_mime = 'text/html' then 'Página HTML'
        else 'Otros' end as categoria,
    huella, bytes,
    round(bytes / 1048576.0, 3) as mb,
    creado_en, modificado_en, modificado_por, modificado_por_email, propietario, visibilidad,
    date_diff('second', creado_en, modificado_en) > 60 as editado_despues_de_subir,
    fecha_foto,
    date_diff('day', cast(modificado_en as date), fecha_foto) as dias_sin_modificar,
    fecha_en_nombre,
    date_diff('day', fecha_en_nombre, fecha_foto) as dias_desde_fecha_en_nombre,
    {{ drive_familia('nombre') }} as familia,
    regexp_matches(lower(nombre), '^copia de |^copy of |\(\d+\)') as parece_copia,
    ruta like '%.ipynb_checkpoints%' or nombre like '~$%' or lower(nombre) in ('desktop.ini', '.ds_store', 'thumbs.db') as es_temporal
from b
