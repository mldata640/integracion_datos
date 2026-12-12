-- ¿Qué acciones hacen los usuarios y cómo cambian semana a semana?
with e as (
    select cast(date_trunc('week', fecha) as date) semana_inicio, evento, bool_or(es_conversion) es_conversion,
           sum(conteo) conteo, sum(usuarios) usuarios_dia
    from {{ ref('stg_ga4__eventos') }} group by 1,2
)
select *, {{ safe_div('conteo','usuarios_dia') }} eventos_por_usuario,
    {{ pct_change('conteo','lag(conteo) over (partition by evento order by semana_inicio)') }} var_wow
from e
