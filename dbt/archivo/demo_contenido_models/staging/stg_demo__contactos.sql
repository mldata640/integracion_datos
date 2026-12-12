with c as (
    select regexp_replace(celular, '[^0-9]', '', 'g') as digitos, _airbyte_extracted_at
    from {{ ref('stg_demo__filas') }} where conjunto = 'contactos'
)
select
    {{ demo_anon('digitos') }} as contacto_id,
    case
        when digitos like '595%' then 'Paraguay'
        when digitos like '598%' then 'Uruguay'
        when digitos like '591%' then 'Bolivia'
        when digitos like '54%' then 'Argentina'
        when digitos like '55%' then 'Brasil'
        when digitos like '56%' then 'Chile'
        when digitos like '57%' then 'Colombia'
        when digitos like '58%' then 'Venezuela'
        when digitos like '51%' then 'Perú'
        when digitos like '52%' then 'México'
        when digitos like '34%' then 'España'
        when digitos like '1%' then 'EE. UU. o Canadá'
        else 'Otro o sin prefijo'
    end as pais
from c where digitos <> ''
qualify row_number() over (partition by digitos order by _airbyte_extracted_at desc) = 1
