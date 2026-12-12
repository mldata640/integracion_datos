-- Personas activas por día (DAU), 7 días (WAU) y 28 días (MAU).
-- Con usa_custom_reports lee r_usuarios_activos (trae las tres); si no, solo DAU del stream estándar.
{% if var('usa_custom_reports') %}
with src as (
    {{ ga4_latest(source('ga4', 'r_usuarios_activos'), ['date']) }}
)
select
    {{ ga4_date('date') }}              as fecha,
    {{ ga4_num('active1dayusers') }}    as dau,
    {{ ga4_num('active7dayusers') }}    as wau,
    {{ ga4_num('active28dayusers') }}   as mau
from src
-- GA4 informa días que todavía no terminaron (hoy y mañana, según la zona horaria): se quedan afuera
where {{ ga4_date('date') }} < cast(timezone('{{ var("ig_zona_horaria") }}', now()) as date)
{% else %}
with src as (
    {{ ga4_latest(source('ga4_std', 'daily_active_users'), ['date']) }}
)
select
    {{ ga4_date('date') }}              as fecha,
    {{ ga4_num('active1dayusers') }}    as dau,
    cast(null as double)                as wau,
    cast(null as double)                as mau
from src
{% endif %}
