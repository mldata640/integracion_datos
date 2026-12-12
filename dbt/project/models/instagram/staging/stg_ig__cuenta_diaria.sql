-- Métricas diarias de la cuenta. Meta fecha cada día con su hora de CIERRE (medianoche del Pacífico),
-- por eso el día medido es el anterior.
with t as (
    {{ ga4_latest(source('instagram', 'user_insights'), ['business_account_id', 'date']) }}
)
select
    cast(t.business_account_id as varchar) as cuenta_id,
    cast({{ ig_utc('t."date"') }} at time zone 'America/Los_Angeles' as date) - 1 as fecha,
    t.reach                                as alcance,
    t.reach_week                           as alcance_7d,
    t.reach_days_28                        as alcance_28d,
    t.follower_count                       as nuevos_seguidores,
    cast(t.online_followers as json)       as seguidores_en_linea
from t
join {{ ref('stg_ig__cuenta') }} c on c.cuenta_id = cast(t.business_account_id as varchar)
where t."date" is not null   -- el conector deja una fila vacía sin fecha
qualify row_number() over (partition by cuenta_id, fecha order by t._airbyte_extracted_at desc) = 1
