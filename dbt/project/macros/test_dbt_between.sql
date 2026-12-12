{# Test genérico propio: el valor debe estar entre min y max (ignora nulos). #}
{% test dbt_between(model, column_name, min, max) %}
select * from {{ model }}
where {{ column_name }} is not null and ({{ column_name }} < {{ min }} or {{ column_name }} > {{ max }})
{% endtest %}
