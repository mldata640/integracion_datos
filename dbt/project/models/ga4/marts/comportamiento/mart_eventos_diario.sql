-- Eventos por día (tabla materializada para BI): acciones del usuario y conversiones.
select fecha, evento, conteo, usuarios, es_conversion
from {{ ref('stg_ga4__eventos') }}
