select
    {{ demo_anon('usuarios') }} as usuario_id,
    cast(coalesce(try_cast(cant_mg as double), 0) as integer) as me_gusta,
    cast(coalesce(try_cast(comentarios as double), 0) as integer) as comentarios
from {{ ref('stg_demo__filas') }}
where conjunto = 'interaccion' and nullif(trim(usuarios), '') is not null
qualify row_number() over (partition by lower(trim(usuarios)) order by _airbyte_extracted_at desc) = 1
