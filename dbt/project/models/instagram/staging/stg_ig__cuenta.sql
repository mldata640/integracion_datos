-- Perfil(es) a analizar. El token de Meta puede ver varias páginas: aquí se filtra por var('ig_usuario').
with u as (
    {{ ga4_latest(source('instagram', 'users'), ['id']) }}
)
select
    cast(id as varchar)     as cuenta_id,
    username                as usuario,
    name                    as nombre,
    biography               as biografia,
    website                 as sitio_web,
    followers_count         as seguidores,
    follows_count           as seguidos,
    media_count             as publicaciones_totales
from u
{% if var('ig_usuario') %}
where lower(username) = lower('{{ var("ig_usuario") }}')
{% endif %}
