{#
  Salud de los datos: al final de cada `dbt build`, `run` o `test` contra MotherDuck guarda en
  web_analytics.analytics_salud lo que muestra el tablero «Salud de los datos» de Metabase:

    resultados_dbt   una fila por modelo o test de cada corrida (historial).
    estado_fuentes   cuándo cargó Airbyte cada tabla, con los umbrales de `freshness` de los sources (historial).
    cargas_diarias   filas cargadas por día y tabla, últimos 45 días (se reemplaza en cada corrida).

  Metabase solo lee web_analytics, por eso esto se guarda ahí aunque la corrida sea de otro target.
  Los umbrales salen de los `freshness` declarados en los sources: no se repiten acá.
#}

{% macro salud_area(nombre) -%}
  {{ return({'ga4': 'Web', 'ga4_std': 'Web', 'instagram': 'Instagram', 'demo': 'Drive', 'gdrive_meta': 'Drive'}.get(nombre, nombre)) }}
{%- endmacro %}

{% macro salud_horas(umbral) -%}
  {%- if umbral and umbral.count -%}
    {{ umbral.count * {'minute': 1 / 60, 'hour': 1, 'day': 24}[umbral.period] }}
  {%- else -%}null{%- endif -%}
{%- endmacro %}

{% macro salud_texto(valor) -%}
  {%- if valor is none -%}null{%- else -%}'{{ (valor | string)[:500] | replace("'", "''") }}'{%- endif -%}
{%- endmacro %}

{% macro registrar_salud(results) %}
  {% if not execute or flags.WHICH not in ['build', 'run', 'test'] %}{{ return('') }}{% endif %}
  {% if target.type != 'duckdb' or not (target.path | string).startswith('md:') %}{{ return('') }}{% endif %}
  {% set S = 'web_analytics.analytics_salud' %}

  {% set sql = [] %}
  {% set ddl %}
    create schema if not exists {{ S }};
    create table if not exists {{ S }}.resultados_dbt (
        corrida_id varchar, corrida_en timestamp, area varchar, comando varchar,
        tipo varchar, nodo varchar, estado varchar, fallas bigint, mensaje varchar, segundos double);
    create table if not exists {{ S }}.estado_fuentes (
        registrado_en timestamp, area varchar, fuente varchar, tabla varchar,
        ultima_carga timestamp, filas bigint, aviso_horas double, error_horas double);
  {% endset %}
  {% do sql.append(ddl) %}

  {# 1. Resultados de esta corrida #}
  {% set filas = [] %}
  {% for r in results if r.node is not none %}
    {% do filas.append("('" ~ invocation_id ~ "', timezone('UTC', now()), '" ~ salud_area(target.name) ~ "', '" ~ flags.WHICH ~ "', '"
        ~ r.node.resource_type ~ "', " ~ salud_texto(r.node.name) ~ ", '" ~ r.status ~ "', "
        ~ (r.failures if r.failures is not none else 'null') ~ ", " ~ salud_texto(r.message) ~ ", "
        ~ (r.execution_time | round(3)) ~ ")") %}
  {% endfor %}
  {% if filas %}
    {% do sql.append('insert into ' ~ S ~ '.resultados_dbt values ' ~ filas | join(',\n') ~ ';') %}
  {% endif %}

  {# 2. Estado de cada fuente con freshness declarado #}
  {% set fuentes = [] %}
  {% for s in graph.sources.values() if s.loaded_at_field and s.freshness and s.freshness.error_after.count %}
    {% set rel = '"' ~ s.database ~ '"."' ~ s.schema ~ '"."' ~ s.identifier ~ '"' %}
    {% do fuentes.append({'area': salud_area(s.source_name), 'fuente': s.source_name, 'tabla': s.name, 'rel': rel,
                          'campo': s.loaded_at_field, 'aviso': salud_horas(s.freshness.warn_after),
                          'error': salud_horas(s.freshness.error_after)}) %}
  {% endfor %}
  {% if fuentes %}
    {% set cargas %}
      insert into {{ S }}.estado_fuentes
      {% for f in fuentes %}
      select timezone('UTC', now()), '{{ f.area }}', '{{ f.fuente }}', '{{ f.tabla }}',
             max({{ f.campo }}), count(*), {{ f.aviso }}, {{ f.error }} from {{ f.rel }}
      {% if not loop.last %}union all{% endif %}
      {% endfor %};

      create or replace table {{ S }}.cargas_diarias as
      {% for f in fuentes %}
      select '{{ f.area }}' as area, '{{ f.tabla }}' as tabla, cast({{ f.campo }} as date) as dia, count(*) as filas
      from {{ f.rel }} where {{ f.campo }} >= current_date - 45 group by all
      {% if not loop.last %}union all{% endif %}
      {% endfor %};
    {% endset %}
    {% do sql.append(cargas) %}
  {% endif %}
  {{ log('Salud de los datos: ' ~ filas | length ~ ' resultados y ' ~ fuentes | length ~ ' fuentes registradas', info=True) }}
  {# Se devuelve el SQL para que dbt lo ejecute como hook, fuera de transacción (si no, no se confirma). #}
  {{ return(sql | join('\n')) }}
{% endmacro %}
