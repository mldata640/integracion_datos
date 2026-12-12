{{ config(enabled=target.name == 'ga4') }}
-- Las sesiones totales tienen que ser las mismas en el hecho base, los KPIs diarios y el resumen por canal.
-- Si no cuadran, algún mart filtra, duplica o pierde días.
with t as (
    select
        (select sum(sesiones) from {{ ref('fct_trafico_diario') }})   as fct,
        (select sum(sesiones) from {{ ref('mart_kpis_diarios') }})    as kpis,
        (select sum(sesiones) from {{ ref('mart_canales_mensual') }}) as canales
)
select * from t
where abs(fct - kpis) > 0.5 or abs(fct - canales) > 0.5
