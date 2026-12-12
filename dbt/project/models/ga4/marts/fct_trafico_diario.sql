{{ config(
    materialized='incremental',
    unique_key='trafico_key',
    incremental_strategy='delete+insert'
) }}
-- Hecho base. Incremental con "lookback" de 3 días: GA4 reprocesa datos recientes.
-- OJO: `usuarios` NO es aditivo entre dimensiones (un usuario cuenta en varios canales).
select
    md5(concat_ws('|', fecha, canal, fuente, medio, campana)) as trafico_key,
    *
from {{ ref('stg_ga4__trafico') }}
{% if is_incremental() %}
where fecha >= (select max(fecha) - 3 from {{ this }})
{% endif %}
