-- Una fila por respuesta de formulario (encuestas, inscripciones y registros), sin datos que identifiquen.
with f as (
    select *, {{ demo_fecha_form('marca_temporal') }} as fecha
    from {{ ref('stg_demo__filas') }}
    where conjunto in ('encuesta_candidatos_2022', 'inscripcion_2024', 'capacitacion_2017', 'registro_2018')
    qualify row_number() over (
        partition by conjunto, marca_temporal, coalesce(nombre_y_apellido, email, '')
        order by _airbyte_extracted_at desc) = 1
)
select
    conjunto,
    case conjunto
        when 'capacitacion_2017' then '2017 · Capacitación'
        when 'registro_2018' then '2018 · Registro'
        when 'encuesta_candidatos_2022' then '2022 · Encuesta sobre candidatos'
        else '2024 · Inscripción' end as formulario,
    fecha,
    case when conjunto in ('encuesta_candidatos_2022', 'capacitacion_2017') then {{ demo_txt('edad') }} end as edad,
    case when conjunto = 'capacitacion_2017' then {{ demo_txt('sexo') }} end as sexo,
    case when conjunto = 'capacitacion_2017' then {{ demo_txt('origen_respuestas') }} end as origen,
    case when conjunto = 'encuesta_candidatos_2022' then {{ demo_ciudad('ciudad') }} end as ciudad,
    case when conjunto = 'encuesta_candidatos_2022' then
        case
            when marca_la_respuesta_correcta like 'Hay otros temas importantes%' then 'Vida y Familia es clave para decidir el voto'
            when marca_la_respuesta_correcta like 'Si bien%' then 'Hay otros temas más importantes'
            else 'Sin respuesta' end
    end as postura_voto,
    case when conjunto = 'inscripcion_2024' then
        case
            when org_inst is null or lower(trim(org_inst)) in ('', 'ninguna', 'ninguno', 'no', '-') then 'Sin organización'
            when regexp_matches(lower(strip_accents(org_inst)), 'colegio|school|esc\.|escuela|liceo|universidad|instituto|educativ|fedapar') then 'Educativa'
            when regexp_matches(lower(strip_accents(org_inst)), 'parroqui|pastoral|iglesia|capilla|catolic|carita|lectio|^iam') then 'Religiosa'
            else 'Otra' end
    end as tipo_organizacion
from f
