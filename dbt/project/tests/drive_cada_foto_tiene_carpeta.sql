{{ config(enabled=target.name == 'demo') }}
-- Falla si en alguna foto no aparece nada dentro de la carpeta (cuenta equivocada o carpeta movida).
select extraido_en from {{ ref('stg_drive__listado') }}
except
select extraido_en from {{ ref('stg_drive__elementos') }}
