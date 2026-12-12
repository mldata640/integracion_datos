-- ¿Por qué dirección entra la gente? Lo normal es un solo dominio. Si aparecen la IP del servidor o
-- el dominio con y sin «www» por separado, el sitio responde en varias direcciones (contenido duplicado para Google).
with m as (
    select cast(date_trunc('month', fecha) as date) as mes, host, sum(vistas) as vistas, count(distinct ruta) as paginas
    from {{ ref('stg_ga4__paginas') }}
    group by 1, 2
)
select
    mes, host, vistas, paginas,
    vistas / sum(vistas) over (partition by mes) as participacion,
    case
        when regexp_full_match(host, '[0-9.]+')                    then 'Dirección IP del servidor'
        when host = 'mldata.com.py'                                 then 'Dominio principal'
        when host like '%mldata.com.py'                             then 'Variante del dominio'
        else 'Otro sitio que usa tu medición'
    end as tipo
from m
