-- "Hoy" de los datos (último día cargado). Metabase lo usa para ventanas "últimos N días"
-- sin depender de vistas que lean de otra base.
select fecha_ref, fecha_min from {{ ref('int_ga4__fecha_ref') }}
