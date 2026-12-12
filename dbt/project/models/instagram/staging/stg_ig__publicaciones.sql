-- Una fila por publicación (última versión extraída).
with m as (
    {{ ga4_latest(source('instagram', 'media'), ['id']) }}
),
base as (
    select
        cast(m.id as varchar)                  as publicacion_id,
        cast(m.business_account_id as varchar) as cuenta_id,
        {{ ig_local('m."timestamp"') }}        as publicado_en,
        case
            when m.media_product_type = 'REELS' then 'Reel'
            when m.media_type = 'CAROUSEL_ALBUM' then 'Carrusel'
            when m.media_type = 'VIDEO' then 'Video'
            when m.media_type = 'IMAGE' then 'Imagen'
            else 'Otro'
        end                                    as formato,
        coalesce(m.caption, '')                as texto,
        m.permalink                            as enlace,
        coalesce(m.thumbnail_url, m.media_url) as miniatura,
        m.like_count                           as me_gusta,
        m.comments_count                       as comentarios,
        m._airbyte_extracted_at                as extraido_en
    from m
    join {{ ref('stg_ig__cuenta') }} c on c.cuenta_id = cast(m.business_account_id as varchar)
)
select *,
    cast(publicado_en as date)  as fecha,
    hour(publicado_en)          as hora,
    isodow(publicado_en)        as dia_semana,
    {{ ig_dia_nombre('publicado_en') }} as dia_nombre
from base
