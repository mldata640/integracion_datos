-- Stickiness: ¿vuelve la gente? DAU/MAU alto = hábito.
select fecha, dau, wau, mau,
    {{ safe_div('dau','mau') }} as stickiness_dau_mau,
    {{ safe_div('wau','mau') }} as ratio_wau_mau,
    avg(dau) over (order by fecha rows between 6 preceding and current row) as dau_prom_7d
from {{ ref('stg_ga4__usuarios_activos') }}
