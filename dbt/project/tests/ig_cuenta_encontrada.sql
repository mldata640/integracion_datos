{{ config(enabled=target.name in ['instagram', 'ig_local']) }}
-- Falla si el perfil var('ig_usuario') no está entre las cuentas que ve el token (tableros quedarían vacíos).
select 'perfil no encontrado' as problema
where not exists (select 1 from {{ ref('stg_ig__cuenta') }})
