-- ¿Mi web rinde igual en móvil que en escritorio? Brecha de conversión vs el promedio del mes.
with t as (
    select cast(date_trunc('month', fecha) as date) mes, dispositivo, sistema_operativo, navegador,
        sum(sesiones) sesiones, sum(sesiones_engagement) eng, sum(eventos_clave) conv,
        sum(duracion_engagement_seg) seg
    from {{ ref('stg_ga4__tecnologia') }} group by 1,2,3,4
)
select mes, dispositivo, sistema_operativo, navegador, sesiones,
    sesiones / sum(sesiones) over (partition by mes)          as participacion,
    {{ safe_div('eng','sesiones') }}                          as tasa_engagement,
    {{ safe_div('conv','sesiones') }}                         as tasa_conversion,
    {{ safe_div('seg','sesiones') }}                          as seg_por_sesion,
    {{ safe_div('conv','sesiones') }}
      - {{ safe_div('sum(conv) over (partition by mes)','sum(sesiones) over (partition by mes)') }} as brecha_conv_vs_mes
from t
