{# El destino MotherDuck guarda los instantes como TIMESTAMP sin zona, en UTC. #}
{% macro ig_utc(col) -%}
(cast({{ col }} as timestamp) at time zone 'UTC')
{%- endmacro %}

{# Instante UTC convertido a hora local del perfil. #}
{% macro ig_local(col) -%}
({{ ig_utc(col) }} at time zone '{{ var("ig_zona_horaria") }}')
{%- endmacro %}

{# Nombre corto del día; isodow 1 = lunes. #}
{% macro ig_dia_nombre(col) -%}
case isodow({{ col }}) when 1 then '1. Lunes' when 2 then '2. Martes' when 3 then '3. Miércoles'
    when 4 then '4. Jueves' when 5 then '5. Viernes' when 6 then '6. Sábado' else '7. Domingo' end
{%- endmacro %}
