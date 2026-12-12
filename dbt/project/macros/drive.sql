{# Instante ISO (UTC) convertido a hora local. #}
{% macro drive_local(col) -%}
(cast({{ col }} as timestamptz) at time zone '{{ var("ig_zona_horaria") }}')
{%- endmacro %}

{# Fecha escrita en el nombre del archivo (NULL si no hay una reconocible). #}
{% macro drive_fecha_nombre(n) -%}
cast(coalesce(
    try_strptime(nullif(regexp_extract({{ n }}, '(\d{2}[_-]\d{2}[_-]20\d{2})', 1), '').replace('-', '_'), '%d_%m_%Y'),
    try_strptime(nullif(regexp_extract({{ n }}, '(20\d{2}-\d{2}-\d{2})', 1), ''), '%Y-%m-%d'),
    try_strptime(nullif(regexp_extract({{ n }}, '(?:GMT|_)(20\d{6})[-_]', 1), ''), '%Y%m%d'),
    case when regexp_matches({{ n }}, '^1[6-9]\d{8}_') then cast(to_timestamp(cast(left({{ n }}, 10) as bigint)) as timestamp) end,
    try_strptime(nullif(regexp_extract({{ n }}, '(20\d{2}-(?:0[1-9]|1[0-2]))', 1), ''), '%Y-%m')
) as date)
{%- endmacro %}

{# "Familia" de un archivo: el nombre sin extensión, copias, numeración, versiones ni fechas. #}
{% macro drive_familia(n) -%}
trim(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(
    regexp_replace(lower(strip_accents({{ n }})), '\.[a-z0-9]{1,5}$', ''),
    '[ _-]+', ' ', 'g'),
    '^(copia de |copy of )+', ''),
    '\(\d+\)|\b(copia|copy|final|definitivo|corregido|v\d+|version ?\d+)\b', '', 'g'),
    '\b(\d{2} \d{2} 20\d{2}|20\d{2} \d{2}( \d{2})?)\b', '', 'g'),
    ' +', ' ', 'g'))
{%- endmacro %}
