{{ config(enabled=target.name == 'demo', severity='warn') }}
-- Avisa si la última foto trae menos de la mitad de elementos que la anterior (listado cortado o borrado masivo).
with n as (select extraido_en, count(*) as total from {{ ref('stg_drive__elementos') }} group by 1),
c as (select *, lag(total) over (order by extraido_en) as anterior from n)
select * from c where extraido_en = (select max(extraido_en) from n) and total < anterior / 2
