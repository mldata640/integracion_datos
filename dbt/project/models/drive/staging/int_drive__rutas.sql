-- Ruta de cada elemento que cuelga de la carpeta raíz, en cada foto. Lo de fuera de la carpeta queda excluido.
with recursive arbol as (
    select extraido_en, elemento_id, nombre as ruta, '(raíz de la carpeta)' as carpeta,
           case when tipo_mime = 'application/vnd.google-apps.folder' then nombre else '(archivos sueltos)' end as proyecto,
           1 as nivel
    from {{ ref('stg_drive__listado') }}
    where carpeta_id = raiz_id
    union all
    select e.extraido_en, e.elemento_id, a.ruta || ' / ' || e.nombre, a.ruta, a.proyecto, a.nivel + 1
    from {{ ref('stg_drive__listado') }} e
    join arbol a on a.extraido_en = e.extraido_en and a.elemento_id = e.carpeta_id
)
select * from arbol
