-- Rendimiento por hashtag (una publicación cuenta una vez por hashtag).
with h as (
    select cuenta_id, publicacion_id, alcance, tasa_interaccion, fecha,
           unnest(list_distinct(regexp_extract_all(lower(texto), '#[\p{L}\p{N}_]+'))) as hashtag
    from {{ ref('mart_ig_publicaciones') }}
)
select
    cuenta_id, hashtag,
    count(*)                 as publicaciones,
    median(alcance)          as alcance_tipico,
    median(tasa_interaccion) as tasa_interaccion,
    max(fecha)               as ultimo_uso,
    count(*) >= {{ var('ig_min_publicaciones') }} as muestra_suficiente
from h
group by 1, 2
