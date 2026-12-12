{# Fecha de GA4: llega como 'YYYYMMDD' (texto) o ya como DATE/ISO. #}
{% macro ga4_date(col) -%}
coalesce(try_strptime(cast("{{ col }}" as varchar), '%Y%m%d')::date, try_cast("{{ col }}" as date))
{%- endmacro %}

{# Dimensión de texto limpia: '(not set)' y vacíos pasan a un valor explícito. #}
{% macro ga4_dim(col, default='(sin dato)') -%}
coalesce(nullif(nullif(trim(cast("{{ col }}" as varchar)), '(not set)'), ''), '{{ default }}')
{%- endmacro %}

{# Métrica numérica segura (GA4 puede entregar strings). #}
{% macro ga4_num(col) -%}
coalesce(try_cast("{{ col }}" as double), 0)
{%- endmacro %}

{# Airbyte hace append: se conserva solo la última extracción por grano. #}
{% macro ga4_latest(rel, keys) -%}
select * from {{ rel }}
qualify row_number() over (
    partition by {% for k in keys %}"{{ k }}"{{ ", " if not loop.last }}{% endfor %}
    order by _airbyte_extracted_at desc
) = 1
{%- endmacro %}

{% macro safe_div(n, d) -%}
(({{ n }}) / nullif(({{ d }}), 0))
{%- endmacro %}

{# Variación porcentual entre actual y previo. #}
{% macro pct_change(actual, previo) -%}
(({{ actual }}) - ({{ previo }})) / nullif(({{ previo }}), 0)
{%- endmacro %}

{# Canal agrupado (aprox. del "Default channel group" de GA4) a partir de fuente/medio.
   Los streams estándar de Airbyte no lo traen; se deriva con reglas editables. #}
{% macro ga4_canal(src, med) -%}
case
    when lower({{ med }}) = '(none)' and lower({{ src }}) = '(direct)'                         then 'Direct'
    when lower({{ med }}) in ('cpc','ppc','paid','paidsearch','paid-search')
         and lower({{ src }}) in ('google','bing')                                              then 'Paid Search'
    when lower({{ med }}) in ('paid','cpc','ppc','paid_social','paidsocial')                    then 'Paid Social'
    when lower({{ med }}) = 'organic'                                                           then 'Organic Search'
    when lower({{ med }}) in ('social','social-network','sm')
         or regexp_matches(lower({{ src }}), '(facebook|instagram|^ig$|^fb$|linkedin|tiktok|twitter|^t\.co$|youtube|pinterest|whatsapp)')
                                                                                                then 'Social'
    when lower({{ med }}) = 'email'                                                             then 'Email'
    when lower({{ med }}) = 'ai-assistant'                                                      then 'IA / Asistentes'
    when lower({{ med }}) = 'referral'                                                          then 'Referral'
    when {{ med }} = '(not set)'                                                                then '(sin dato)'
    else 'Otros'
end
{%- endmacro %}
