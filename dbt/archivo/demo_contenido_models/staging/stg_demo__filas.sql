-- La tabla cruda mezcla varios CSV y no guarda el nombre del archivo:
-- cada fila se asigna a su conjunto según las columnas que trae.
select
    case
        when luliinvierte is not null then 'listas'
        when usuarios is not null then 'interaccion'
        when numero is not null then 'contactos'
        when id_post is not null then 'publicaciones'
        when tema_id_pregunta_pregunta is not null then 'preguntas'
        when org_inst is not null then 'inscripcion_2024'
        when origen_respuestas is not null then 'capacitacion_2017'
        when barrio is not null then 'encuesta_candidatos_2022'
        when marca_temporal is not null then 'registro_2018'
        else 'sin_clasificar'
    end as conjunto,
    *
from {{ source('gdrive', 'csv_crudos') }}
