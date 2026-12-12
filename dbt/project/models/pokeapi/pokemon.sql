select
    p.pokemon_id,
    p.name,
    d.tipo_primario,
    d.tipo_secundario,
    d.altura_dm,
    d.peso_hg,
    d.base_experience
from {{ ref('stg_pokemon') }} p
left join {{ ref('stg_pokemon_detail') }} d using (pokemon_id)
