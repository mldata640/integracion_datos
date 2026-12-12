select
    cast(regexp_extract(url, '/pokemon/(\d+)/', 1) as integer) as pokemon_id,
    name,
    url,
    _airbyte_extracted_at as extraido_en
from {{ source('pokeapi', 'pokemon') }}
