with crudo as (
    select conjunto, count(*) as filas_crudas, max(_airbyte_extracted_at) as cargado_en
    from {{ ref('stg_demo__filas') }} group by 1
),
limpio as (
    select 'listas' as conjunto, count(*) as registros from {{ ref('stg_demo__listas') }}
    union all select 'interaccion', count(*) from {{ ref('stg_demo__interaccion') }}
    union all select 'contactos', count(*) from {{ ref('stg_demo__contactos') }}
    union all select 'publicaciones', count(*) from {{ ref('stg_demo__publicaciones') }}
    union all select 'preguntas', count(*) from {{ ref('stg_demo__preguntas') }}
    union all select conjunto, count(*) from {{ ref('stg_demo__respuestas') }} group by 1
)
select
    c.conjunto,
    case c.conjunto
        when 'listas' then 'Listas de usuarios de Instagram'
        when 'interaccion' then 'Interacción por usuario'
        when 'contactos' then 'Agenda de contactos'
        when 'publicaciones' then 'Publicaciones de @asukasingluten'
        when 'preguntas' then 'Catálogo de preguntas'
        when 'inscripcion_2024' then 'Inscripción 2024'
        when 'capacitacion_2017' then 'Capacitación 2017'
        when 'encuesta_candidatos_2022' then 'Encuesta sobre candidatos 2022'
        when 'registro_2018' then 'Registro 2018'
        else 'Sin clasificar' end as nombre,
    c.filas_crudas,
    coalesce(l.registros, 0) as registros_limpios,
    c.cargado_en
from crudo c left join limpio l using (conjunto)
