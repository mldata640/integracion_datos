-- Dimensión común de fecha para Instagram y la web: un día por fila, desde el primer dato de cualquiera de los
-- dos hasta hoy (hora de Paraguay). Todas las tablas del cruce se unen por `fecha`.
with lim as (
    select least((select min(fecha) from {{ source('ga4_marts', 'mart_kpis_diarios') }}),
                 (select min(fecha) from {{ source('ga4_marts', 'fct_trafico_diario') }}),
                 (select min(fecha) from {{ source('ig_marts', 'mart_ig_perfil_diario') }}),
                 (select min(fecha) from {{ source('ig_marts', 'mart_ig_publicaciones') }}),
                 (select min(fecha) from {{ source('ig_marts', 'mart_ig_historias') }})) as ini,
           cast(timezone('America/Asuncion', now()) as date) as hoy
),
d as (select cast(g.fecha as date) as fecha, lim.hoy from lim, generate_series(lim.ini, lim.hoy, interval 1 day) as g(fecha))
select
    fecha,
    case dayofweek(fecha) when 0 then 'domingo' when 1 then 'lunes' when 2 then 'martes' when 3 then 'miércoles'
         when 4 then 'jueves' when 5 then 'viernes' else 'sábado' end as dia_nombre,
    case dayofweek(fecha) when 0 then 'dom' when 1 then 'lun' when 2 then 'mar' when 3 then 'mié'
         when 4 then 'jue' when 5 then 'vie' else 'sáb' end || ' ' || strftime(fecha, '%d/%m') as dia_etiqueta,
    isodow(fecha) as dia_semana,                                  -- 1 = lunes … 7 = domingo
    cast(date_trunc('week', fecha) as date) as semana_inicio,     -- lunes
    cast(date_trunc('month', fecha) as date) as mes_inicio,
    isodow(fecha) >= 6 as es_fin_de_semana,
    hoy - fecha as dias_atras,                                    -- 1 = ayer
    fecha - 7 as fecha_semana_anterior                            -- el mismo día, una semana antes
from d
