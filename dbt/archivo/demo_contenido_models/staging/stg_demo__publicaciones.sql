select
    id_post as publicacion_id,
    pagina as cuenta,
    case type when 'reel' then 'Reel' else 'Foto o carrusel' end as formato,
    {{ ig_local("cast(try_cast(datetime_publicacion as timestamptz) at time zone 'UTC' as timestamp)") }} as publicado_en,
    cast(coalesce(try_cast(cant_me_gusta as double), 0) as integer) as me_gusta,
    -- una entrada por comentario en la lista de comentaristas
    cast(len(regexp_extract_all(coalesce(comentaristas, ''), '''[^'']+''')) as integer) as comentarios,
    nullif(trim(regexp_replace(texto_post, '\s+', ' ', 'g')), '') as texto,
    link_to_post as enlace
from {{ ref('stg_demo__filas') }}
where conjunto = 'publicaciones'
qualify row_number() over (partition by id_post order by _airbyte_extracted_at desc) = 1
