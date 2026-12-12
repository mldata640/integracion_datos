-- Último día con datos: referencia "hoy" para los tableros.
select max(fecha) as fecha_ref from {{ ref('stg_ig__perfil_snapshots') }}
