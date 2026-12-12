-- Línea de tiempo común: cada cosa que pasó en Instagram o en la web, con fecha (y hora si se conoce).
-- `plataforma` distingue el origen: 'Instagram' o 'Web'. Sirve para leer en orden qué vino antes de qué.
with pubs as (
    select fecha, hora, strftime(publicado_en, '%H:%M') as momento, 'Instagram' as plataforma,
           'Publicaste: ' || lower(formato) as que_paso, titulo as detalle,
           alcance as valor, 'cuentas alcanzadas hasta hoy' as unidad, enlace
    from {{ source('ig_marts', 'mart_ig_publicaciones') }}
),
hist as (
    select fecha, hour(publicado_en), strftime(publicado_en, '%H:%M'), 'Instagram',
           'Subiste una historia', case upper(tipo) when 'IMAGE' then 'Imagen' when 'VIDEO' then 'Video' else tipo end,
           alcance, 'cuentas la vieron', enlace
    from {{ source('ig_marts', 'mart_ig_historias') }}
),
suman as (
    select e.fecha_foto, null, 'en el día', 'Instagram',
           'Siguió sumando alcance', 'Publicada el ' || strftime(p.fecha, '%d/%m') || ': ' || p.titulo,
           e.alcance_ganado, 'cuentas nuevas ese día', p.enlace
    from {{ source('ig_marts', 'mart_ig_evolucion') }} e
    join {{ source('ig_marts', 'mart_ig_publicaciones') }} p using (publicacion_id)
    where e.alcance_ganado >= 3 and e.fecha_foto > p.fecha
    -- solo las 3 que más sumaron ese día: el resto (1 o 2 cuentas) es ruido en la línea de tiempo
    qualify row_number() over (partition by e.fecha_foto order by e.alcance_ganado desc) <= 3
),
seg as (
    select fecha, null, 'en el día', 'Instagram', 'Ganaste seguidores', null, nuevos_seguidores, 'seguidores nuevos', null
    from {{ source('ig_marts', 'mart_ig_perfil_diario') }} where nuevos_seguidores > 0
),
web_ig as (
    select fecha, null, 'en el día', 'Web', 'Llegaron visitas desde Instagram',
           fuente || ' / ' || medio || coalesce(' · campaña ' || nullif(campana, '(referral)'), '')
           || ' · ' || cast(sum(sesiones_engagement) as integer) || ' se quedaron',
           sum(sesiones), 'visitas', null
    from {{ source('ga4_marts', 'fct_trafico_diario') }}
    where {{ ig_fuente_es_instagram('fuente') }}
    group by fecha, fuente, medio, campana
),
forms as (
    select fecha, null, 'en el día', 'Web', 'Enviaron un formulario', null, sum(conteo), 'formularios', null
    from {{ source('ga4_marts', 'mart_eventos_diario') }} where es_conversion group by fecha having sum(conteo) > 0
),
picos as (
    select fecha, null, 'en el día', 'Web',
           case anomalia when 'pico' then 'Día con más visitas que lo normal' else 'Día con menos visitas que lo normal' end,
           'Lo normal para ese día de la semana: ' || cast(round(base_28d) as integer) || ' visitas',
           sesiones, 'visitas', null
    from {{ source('ga4_marts', 'mart_kpis_diarios') }} where anomalia is not null
),
todo as (
    select * from pubs union all select * from hist union all select * from suman union all select * from seg
    union all select * from web_ig union all select * from forms union all select * from picos
)
select fecha, hora, momento, plataforma, que_paso, detalle, valor, unidad, enlace,
       row_number() over (order by fecha, hora nulls last, plataforma, que_paso, detalle) as orden
from todo
