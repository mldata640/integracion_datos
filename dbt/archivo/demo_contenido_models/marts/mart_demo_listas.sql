with u as (
    select usuario_id, count(*) as n, min(lista) as lista from {{ ref('stg_demo__listas') }} group by 1
)
select
    case when n > 1 then 'En las dos listas' else 'Solo ' || lista end as grupo,
    count(*) as usuarios
from u group by 1
