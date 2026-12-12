select
    cast(d as date)                                         as fecha,
    cast(date_trunc('week', d) as date)                     as semana_inicio,
    cast(date_trunc('month', d) as date)                    as mes_inicio,
    extract(year from d)::int                               as anio,
    isodow(d)                                               as dia_semana_num,
    case isodow(d) when 1 then 'Lunes' when 2 then 'Martes' when 3 then 'Miércoles'
         when 4 then 'Jueves' when 5 then 'Viernes' when 6 then 'Sábado' else 'Domingo' end as dia_semana,
    isodow(d) >= 6                                          as es_fin_de_semana
from range(
    (select fecha_min from {{ ref('int_ga4__fecha_ref') }}),
    (select fecha_ref + 1 from {{ ref('int_ga4__fecha_ref') }}),
    interval 1 day) t(d)
