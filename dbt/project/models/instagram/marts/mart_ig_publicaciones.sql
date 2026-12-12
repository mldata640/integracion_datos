-- Ficha de cada publicación: métricas actuales, tasas y diagnóstico.
with ult as (
    select * from {{ ref('stg_ig__publicaciones_snapshots') }}
    qualify row_number() over (partition by publicacion_id order by extraido_en desc) = 1
),
j as (
    select
        p.publicacion_id, p.cuenta_id, p.publicado_en, p.fecha, p.hora, p.dia_semana, p.dia_nombre,
        p.formato, p.texto,
        -- primeras ~90 letras, cortadas en una palabra completa y con «…» si el texto sigue
        case when length(regexp_replace(p.texto, '\s+', ' ', 'g')) <= 90 then regexp_replace(p.texto, '\s+', ' ', 'g')
             else regexp_replace(left(regexp_replace(p.texto, '\s+', ' ', 'g'), 90), '\s+\S*$', '') || '…' end as titulo,
        p.enlace, p.miniatura,
        u.alcance,
        u.reproducciones,
        -- los carruseles y videos no traen likes/comentarios en insights: se usan los del objeto media
        coalesce(u.me_gusta, p.me_gusta, 0)        as me_gusta,
        coalesce(u.comentarios, p.comentarios, 0)  as comentarios,
        u.guardados, u.compartidos, u.seguimientos, u.visitas_perfil,
        u.reel_seg_promedio, u.reel_seg_totales,
        date_diff('day', p.fecha, f.fecha_ref)     as dias_publicada
    from {{ ref('stg_ig__publicaciones') }} p
    left join ult u using (publicacion_id)
    cross join {{ ref('mart_ig_fecha_ref') }} f
),
c as (
    select *,
        me_gusta + comentarios + coalesce(guardados, 0) + coalesce(compartidos, 0) as interacciones
    from j
),
v as (
    -- Menos alcance que 'me gusta' + comentarios es imposible: Instagram midió solo una parte (pasa en piezas
    -- antiguas). Ese alcance se descarta para no inflar tasas; el valor informado queda en alcance_informado.
    select * replace (case when alcance < me_gusta + comentarios or alcance < interacciones then null else alcance end as alcance),
        alcance as alcance_informado,
        coalesce(alcance < interacciones, false) as metricas_incompletas
    from c
),
t as (
    select *,
        -- sin insights (p. ej. anteriores a la cuenta profesional) las tasas quedan vacías
        {{ safe_div('interacciones', 'alcance') }} as tasa_interaccion,
        {{ safe_div('guardados', 'alcance') }}     as tasa_guardado,
        {{ safe_div('compartidos', 'alcance') }}   as tasa_compartido
    from v
),
ref as (
    select cuenta_id,
        median(alcance) as alcance_p50, quantile_cont(alcance, 0.75) as alcance_p75,
        median(tasa_interaccion) as tasa_p50, quantile_cont(tasa_interaccion, 0.75) as tasa_p75
    from t where alcance > 0 and dias_publicada >= 2 group by 1
)
select t.*,
    case
        when t.metricas_incompletas then 'métricas incompletas'
        when t.alcance is null or t.alcance = 0 then 'sin métricas'
        when t.dias_publicada < 2 then 'muy reciente'
        when t.alcance >= r.alcance_p75 and t.tasa_interaccion >= r.tasa_p50 then 'estrella'
        when t.alcance >= r.alcance_p75 then 'mucho alcance, poca interacción'
        when t.alcance < r.alcance_p50 and t.tasa_interaccion >= r.tasa_p75 then 'joya oculta'
        when t.alcance < r.alcance_p50 and t.tasa_interaccion < r.tasa_p50 then 'floja'
        else 'normal'
    end as diagnostico
from t
left join ref r using (cuenta_id)
