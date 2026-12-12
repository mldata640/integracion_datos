-- Métricas de cada publicación, una foto por día de extracción (son acumuladas desde que se publicó).
select
    cast(i.id as varchar)                                    as publicacion_id,
    cast({{ ig_local('i._airbyte_extracted_at') }} as date)  as fecha_foto,
    i.reach                                                  as alcance,
    i.views                                                  as reproducciones,
    i.likes                                                  as me_gusta,
    i.comments                                               as comentarios,
    i.saved                                                  as guardados,
    i.shares                                                 as compartidos,
    i.follows                                                as seguimientos,
    i.profile_visits                                         as visitas_perfil,
    i.ig_reels_avg_watch_time / 1000.0                       as reel_seg_promedio,
    i.ig_reels_video_view_total_time / 1000.0                as reel_seg_totales,
    i._airbyte_extracted_at                                  as extraido_en
from {{ source('instagram', 'media_insights') }} i
join {{ ref('stg_ig__cuenta') }} c on c.cuenta_id = cast(i.business_account_id as varchar)
qualify row_number() over (partition by publicacion_id, fecha_foto order by i._airbyte_extracted_at desc) = 1
