{# Visitas de GA4 que llegan desde Instagram (mismo criterio que los tableros de Metabase). #}
{% macro ig_fuente_es_instagram(col) -%}
    ({{ col }} in ('ig', 'l.instagram.com', 'instagram.com') or {{ col }} like '%instagram%')
{%- endmacro %}
