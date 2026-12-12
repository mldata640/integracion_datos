-- Solo lo que está dentro de la carpeta de proyectos.
select
    l.extraido_en,
    l.raiz_id,
    l.elemento_id,
    l.nombre,
    l.carpeta_id,
    l.tipo_mime,
    l.tipo_mime = 'application/vnd.google-apps.folder' as es_carpeta,
    coalesce(try_cast(l.tamano as bigint), 0) as bytes,
    {{ drive_local('l.creado') }} as creado_en,
    {{ drive_local('l.modificado') }} as modificado_en,
    coalesce(l.modificador, l.modificador_email, 'Sin dato') as modificado_por,
    l.modificador_email as modificado_por_email,
    coalesce(l.propietario, 'Sin dato') as propietario,
    l.visibilidad,
    l.huella,
    l.enlace
from {{ ref('stg_drive__listado') }} l
semi join {{ ref('int_drive__rutas') }} r using (extraido_en, elemento_id)
