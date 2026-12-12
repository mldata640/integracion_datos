-- Dos listas de usuarios de Instagram, una por columna. Solo sale el seudónimo.
with u as (
    select 'luliinvierte' as lista, luliinvierte as usuario from {{ ref('stg_demo__filas') }} where conjunto = 'listas'
    union all
    select 'mispropiasfinanzas', mispropiasfinanzas from {{ ref('stg_demo__filas') }} where conjunto = 'listas'
)
select distinct lista, {{ demo_anon('usuario') }} as usuario_id
from u where nullif(trim(usuario), '') is not null
