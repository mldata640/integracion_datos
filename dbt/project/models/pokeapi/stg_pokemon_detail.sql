select
    id as pokemon_id,
    name,
    height as altura_dm,
    weight as peso_hg,
    base_experience,
    is_default,
    json_extract_string(types, '$[0].type.name') as tipo_primario,
    json_extract_string(types, '$[1].type.name') as tipo_secundario,
    _airbyte_extracted_at as extraido_en
from {{ source('pokeapi', 'pokemon_detail') }}
