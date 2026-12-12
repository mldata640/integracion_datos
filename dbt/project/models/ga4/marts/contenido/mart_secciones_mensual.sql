-- ¿Qué secciones del sitio ganan o pierden atención mes a mes?
with s as (
    select cast(date_trunc('month', fecha) as date) mes,
        coalesce(nullif(regexp_extract(ruta, '^/([^/?#]+)', 1), ''), '(home)') seccion,
        sum(vistas) vistas, sum(duracion_engagement_seg) seg
    from {{ ref('stg_ga4__paginas') }} group by 1,2
)
select *, vistas / sum(vistas) over (partition by mes) participacion,
    {{ safe_div('seg','vistas') }} seg_por_vista,
    {{ pct_change('vistas','lag(vistas) over (partition by seccion order by mes)') }} var_mom
from s
