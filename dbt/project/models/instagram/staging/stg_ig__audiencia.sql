-- Demografía de seguidores (foto más reciente). 'value' es un objeto {categoría: cantidad}.
with t as (
    {{ ga4_latest(source('instagram', 'user_lifetime_insights'), ['business_account_id', 'breakdown']) }}
),
e as (
    select cast(t.business_account_id as varchar) as cuenta_id, t.breakdown as desglose,
           unnest(map_entries(from_json(cast(t."value" as json), '"MAP(VARCHAR, BIGINT)"'))) as par
    from t
    join {{ ref('stg_ig__cuenta') }} c on c.cuenta_id = cast(t.business_account_id as varchar)
)
select cuenta_id, desglose, par.key as categoria, par.value as seguidores
from e
