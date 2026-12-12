-- Foto diaria del perfil (seguidores totales). La historia empieza en la primera sincronización.
select
    cast(u.id as varchar)                              as cuenta_id,
    cast({{ ig_local('u._airbyte_extracted_at') }} as date) as fecha,
    u.followers_count                                  as seguidores,
    u.follows_count                                    as seguidos,
    u.media_count                                      as publicaciones_totales
from {{ source('instagram', 'users') }} u
join {{ ref('stg_ig__cuenta') }} c on c.cuenta_id = cast(u.id as varchar)
qualify row_number() over (partition by cuenta_id, fecha order by u._airbyte_extracted_at desc) = 1
