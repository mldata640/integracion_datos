-- Todas las fotos, tal como llegan: la inicial (cargada a mano) y las de Airbyte (todo lo que ve la cuenta).
-- depends_on: {{ source('gdrive_meta', 'drive_metadatos') }}
with manual as (
    select
        extraido_en, raiz_id, id as elemento_id, title as nombre, "parentId" as carpeta_id, "mimeType" as tipo_mime,
        "fileSize" as tamano, "md5Checksum" as huella, "createdTime" as creado, "modifiedTime" as modificado,
        "lastModifyingUserName" as modificador, "lastModifyingUserEmail" as modificador_email,
        coalesce("ownerName", owner) as propietario, visibility as visibilidad, "viewUrl" as enlace
    from {{ source('gdrive_meta', 'elementos') }}
)
{% set airbyte = source('gdrive_meta', 'drive_metadatos') %}
{% if execute and adapter.get_relation(airbyte.database, airbyte.schema, airbyte.identifier) %}
, marcas as (
    -- Airbyte agrega en cada sincronización: un salto de más de 5 minutos separa una foto de la siguiente
    select *, case when date_diff('second', lag(_airbyte_extracted_at) over (order by _airbyte_extracted_at), _airbyte_extracted_at) <= 300
                   then 0 else 1 end as inicio
    from {{ airbyte }}
),
grupos as (
    select *, sum(inicio) over (order by _airbyte_extracted_at rows unbounded preceding) as foto from marcas
),
automatico as (
    select
        date_trunc('second', cast(min(_airbyte_extracted_at) over (partition by foto) as timestamp)) as extraido_en,
        '{{ var("drive_raiz_id") }}' as raiz_id, elemento_id, nombre, nullif(carpeta_id, '') as carpeta_id, tipo_mime,
        nullif(tamano_bytes, '') as tamano, nullif(huella, '') as huella, nullif(creado_en, '') as creado,
        nullif(modificado_en, '') as modificado, nullif(modificador_nombre, '') as modificador,
        nullif(modificador_email, '') as modificador_email,
        coalesce(nullif(propietario_nombre, ''), nullif(propietario_email, '')) as propietario,
        case when compartido = 'si' then 'SHARED' else 'PRIVATE' end as visibilidad, nullif(enlace, '') as enlace
    from grupos
    qualify row_number() over (partition by foto, elemento_id order by _airbyte_extracted_at desc) = 1
)
select * from manual union all by name select * from automatico
{% else %}
select * from manual
{% endif %}
