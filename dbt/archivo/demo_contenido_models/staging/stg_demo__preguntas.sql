select distinct
    split_part(tema_id_pregunta_pregunta, ';', 2) as pregunta_id,
    split_part(tema_id_pregunta_pregunta, ';', 3) as pregunta,
    case
        when tema_id_pregunta_pregunta like ';p_aborto%' or tema_id_pregunta_pregunta like ';p_vida%' then 'Vida y aborto'
        when tema_id_pregunta_pregunta like ';p_sexualidad%' or tema_id_pregunta_pregunta like ';p_ideologia%' then 'Sexualidad y género'
        when tema_id_pregunta_pregunta like ';p_anticoncepcion%' or tema_id_pregunta_pregunta like ';p_fiv%' then 'Fertilidad y anticoncepción'
        when tema_id_pregunta_pregunta like ';p_familia%' then 'Familia'
        else 'Ética' end as tema
from {{ ref('stg_demo__filas') }}
where conjunto = 'preguntas'
