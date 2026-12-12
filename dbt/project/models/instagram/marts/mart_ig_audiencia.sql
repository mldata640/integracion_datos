-- Demografía de seguidores. Meta entrega solo las 45 categorías principales de cada desglose.
with base as (
    select cuenta_id, 'país' as dimension, categoria, seguidores from {{ ref('stg_ig__audiencia') }} where desglose = 'country'
    union all
    select cuenta_id, 'ciudad', categoria, seguidores from {{ ref('stg_ig__audiencia') }} where desglose = 'city'
    union all
    select cuenta_id, 'edad', split_part(categoria, ',', 1), sum(seguidores)
    from {{ ref('stg_ig__audiencia') }} where desglose = 'age,gender' group by 1, 3
    union all
    select cuenta_id, 'género',
           case split_part(categoria, ',', 2) when 'F' then 'Mujeres' when 'M' then 'Hombres' else 'Sin especificar' end,
           sum(seguidores)
    from {{ ref('stg_ig__audiencia') }} where desglose = 'age,gender' group by 1, 3
    union all
    select cuenta_id, 'edad y género', replace(categoria, ',', ' · '), seguidores
    from {{ ref('stg_ig__audiencia') }} where desglose = 'age,gender'
)
select *, seguidores / sum(seguidores) over (partition by cuenta_id, dimension) as participacion
from base
