{# Marca de tiempo de Google Forms: d/m/aaaa h:mm:ss #}
{% macro demo_fecha_form(col) -%}
cast(try_strptime(trim({{ col }}), '%d/%m/%Y %H:%M:%S') as date)
{%- endmacro %}

{# Texto limpio: recorta y convierte vacíos en un valor explícito. #}
{% macro demo_txt(col, defecto='Sin dato') -%}
coalesce(nullif(trim({{ col }}), ''), '{{ defecto }}')
{%- endmacro %}

{# Seudónimo estable de un usuario o contacto; nunca se expone el original. #}
{% macro demo_anon(col) -%}
substr(md5(lower(trim({{ col }}))), 1, 12)
{%- endmacro %}

{# Ciudades escritas a mano: unifica tildes, espacios, mayúsculas y abreviaturas. #}
{% macro demo_ciudad(col) -%}
case
    when {{ col }} is null or trim({{ col }}) = '' then 'Sin dato'
    else case lower(strip_accents(trim({{ col }})))
        when 'asuncion' then 'Asunción' when 'luque' then 'Luque' when 'luwue' then 'Luque'
        when 'mariano roque alonso' then 'Mariano Roque Alonso' when 'mariano r. alonso' then 'Mariano Roque Alonso'
        when 'san antonio' then 'San Antonio' when 'lambare' then 'Lambaré' when 'villa elisa' then 'Villa Elisa'
        when 'fernando de la mora' then 'Fernando de la Mora' when 'fernando' then 'Fernando de la Mora'
        when 'san lorenzo' then 'San Lorenzo' when 'capiata' then 'Capiatá' when 'nemby' then 'Ñemby'
        when 'cde' then 'Ciudad del Este' when 'ciudad del este' then 'Ciudad del Este'
        when 'aregua' then 'Areguá'
        else 'Otras o no reconocidas' end
end
{%- endmacro %}
