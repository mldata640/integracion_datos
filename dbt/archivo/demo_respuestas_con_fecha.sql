{{ config(enabled=target.name == 'demo') }}
select * from {{ ref('stg_demo__respuestas') }} where fecha is null
