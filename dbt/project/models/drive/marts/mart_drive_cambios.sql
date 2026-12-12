-- Diferencias entre fotos consecutivas. Queda vacío hasta que haya al menos dos.
with fotos as (
    select extraido_en, lag(extraido_en) over (order by extraido_en) as anterior
    from (select distinct extraido_en from {{ ref('stg_drive__elementos') }})
),
e as (
    select s.*, r.ruta, r.proyecto from {{ ref('stg_drive__elementos') }} s
    join {{ ref('int_drive__rutas') }} r using (extraido_en, elemento_id)
),
nuevos_o_cambiados as (
    select f.extraido_en, n.elemento_id, n.proyecto, n.ruta, n.modificado_en, n.modificado_por,
        case when v.elemento_id is null then 'Nuevo'
             when v.ruta <> n.ruta then 'Movido o renombrado'
             else 'Modificado' end as cambio
    from fotos f
    join e n on n.extraido_en = f.extraido_en
    left join e v on v.extraido_en = f.anterior and v.elemento_id = n.elemento_id
    where f.anterior is not null
      and (v.elemento_id is null or v.ruta <> n.ruta or (not n.es_carpeta and v.modificado_en <> n.modificado_en))
),
eliminados as (
    select f.extraido_en, v.elemento_id, v.proyecto, v.ruta, v.modificado_en, v.modificado_por, 'Ya no está' as cambio
    from fotos f
    join e v on v.extraido_en = f.anterior
    left join e n on n.extraido_en = f.extraido_en and n.elemento_id = v.elemento_id
    where n.elemento_id is null
)
select * from nuevos_o_cambiados union all select * from eliminados
