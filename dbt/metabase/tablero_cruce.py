#!/usr/bin/env python3
"""Tablero «Instagram + web · El día o el período que elijas», sobre la fecha común de dbt (analytics_cruce).

    python3 metabase/tablero_cruce.py             # crea el tablero si no existe
    python3 metabase/tablero_cruce.py --rehacer   # lo vuelve a armar en el lugar (misma dirección)

Todas las tarjetas comparten el filtro «Período» (un día, un rango, «últimos 7 días», «este mes»…). Vacío = ayer, o el
último día con datos de las dos plataformas. El período se compara solo:
  · menos de 7 días  → los mismos días de la semana anterior (lunes con lunes, así no engaña el día de la semana);
  · 7 días o más     → el mismo largo inmediatamente antes (p. ej. 1–30 nov contra 2–31 oct).
Instagram va en índigo, la web en azul señal y el paso de uno a otro (visitas a la web que llegan desde Instagram) en
amarillo. El termómetro marca cada indicador como Bien / Normal / A mirar / Mal (o «Pocos datos» si la muestra no
alcanza) con los umbrales de KPIS, explicados en el propio tablero. Idempotente: si el tablero existe, no lo repite.
Después de crearlo, correr `python3 metabase/tableros_recientes.py --solo-nav` para las barras de navegación.
"""
import sys
import uuid

import ampliar_tableros as at
from ampliar_tableros import AZUL, INDIGO, AMARILLO, EXITO, ERROR, ayuda, t, guia, seccion, mb, colecciones, tableros
from build_dashboards import pct

X = "analytics_cruce"
IG = "analytics_instagram_marts"
GA = "analytics_ga4_marts"
HOY = "cast(timezone('America/Asuncion', now()) as date)"
CAMPO_FECHA = (X, "dim_fecha", "fecha")   # el filtro «Período» se aplica sobre esta columna
COLECCION = "ML DATA — Instagram + web"
NOMBRE = "01 - Instagram + web · El día o el período que elijas"
NOMBRES_VIEJOS = ["01 - Instagram + web · El día y una semana antes"]
IG_COL, WEB_COL = "Instagram", "Web"
# En tablas Metabase pinta el fondo de la celda: se usan tintes claros del índigo y del azul para que el texto se lea
TINTE_IG, TINTE_WEB = "#bdbcec", "#c9d6f7"

# p(ini, fin, n, cini, cfin): período elegido y período de comparación.
# Con el filtro vacío Metabase deja pasar todas las fechas: se reconoce así y se muestra ayer (o el último día con datos).
P = f"""p0 as (select min(fecha) as ini, max(fecha) as fin, count(*) as n from {X}.dim_fecha where {{{{periodo}}}}),
    ref as (select least({HOY} - 1, max(case when web_visitas is not null then fecha end),
                         max(case when ig_alcance is not null then fecha end)) as d from {X}.fct_cruce_diario),
    p1 as (select case when p0.n = (select count(*) from {X}.dim_fecha) then ref.d else p0.ini end as ini,
                  case when p0.n = (select count(*) from {X}.dim_fecha) then ref.d else least(p0.fin, {HOY}) end as fin,
                  p0.n = (select count(*) from {X}.dim_fecha) as vacio
           from p0, ref),
    p2 as (select ini, fin, vacio, cast(fin - ini + 1 as integer) as n from p1),
    p as (select ini, fin, vacio, n,
                 case when n < 7 then ini - 7 else ini - n end as cini,
                 case when n < 7 then fin - 7 else ini - 1 end as cfin
          from p2)"""

# a: una fila por ventana con todo lo necesario para los indicadores.
# w = 1 período · 2 comparación · 3 los 7 días que terminan en el último día del período · 4 los 7 que terminan en el de la comparación
AGG = f"""v as (select 1 as w, ini as desde, fin as hasta from p union all select 2, cini, cfin from p
                union all select 3, fin - 6, fin from p union all select 4, cfin - 6, cfin from p),
    d as (select v.w, sum(c.ig_alcance) as alc, count(c.ig_alcance) as dias_alc, sum(c.ig_nuevos_seguidores) as seg_nuevos,
                 arg_max(c.ig_seguidores, c.fecha) filter (where c.ig_seguidores is not null) as seguidores,
                 sum(c.ig_publicaciones) as pubs, sum(c.ig_historias) as hist,
                 sum(c.web_visitas) as vis, count(c.web_visitas) as dias_web, sum(c.web_visitas_que_se_quedaron) as vis_q,
                 sum(c.web_visitas_desde_ig) as vis_ig, sum(c.web_visitas_desde_ig_se_quedaron) as vis_ig_q
          from v join {X}.fct_cruce_diario c on c.fecha between v.desde and v.hasta group by v.w),
    k as (select v.w, sum(k.vistas_pagina) as vistas, sum(k.duracion_seg) as dur
          from v join {GA}.mart_kpis_diarios k on k.fecha between v.desde and v.hasta group by v.w),
    e as (select v.w, sum(e.conteo) filter (where e.evento = 'form_start') as fstart,
                 sum(e.conteo) filter (where e.evento = 'form_submit') as fsubmit,
                 sum(e.conteo) filter (where e.evento = 'cta_click') as cta
          from v join {GA}.mart_eventos_diario e on e.fecha between v.desde and v.hasta group by v.w),
    pu as (select v.w, count(*) as npub, sum(x.alcance) as pu_alc, sum(x.interacciones) filter (where x.alcance is not null) as pu_int,
                  sum(coalesce(x.guardados, 0) + coalesce(x.compartidos, 0)) filter (where x.alcance is not null) as pu_gc,
                  sum(x.visitas_perfil) filter (where x.alcance is not null) as pu_vp
           from v join {IG}.mart_ig_publicaciones x on x.fecha between v.desde and v.hasta group by v.w),
    hi as (select v.w, count(*) as nh, sum(h.alcance) as hi_alc, sum(h.visitas_perfil) as hi_vp, sum(h.respuestas) as hi_resp
           from v join {IG}.mart_ig_historias h on h.fecha between v.desde and v.hasta group by v.w),
    a as (select v.w, v.desde, v.hasta, cast(v.hasta - v.desde + 1 as integer) as dias,
                 d.alc, d.dias_alc, d.seg_nuevos, coalesce(d.seguidores, (select max(seguidores) from {IG}.mart_ig_perfil)) as seguidores,
                 coalesce(d.pubs, 0) as pubs, coalesce(d.hist, 0) as hist, d.vis, d.dias_web, d.vis_q, coalesce(e.fsubmit, 0) as forms, d.vis_ig, d.vis_ig_q,
                 k.vistas, k.dur, coalesce(e.fstart, 0) as fstart, coalesce(e.cta, 0) as cta,
                 coalesce(pu.npub, 0) as npub, pu.pu_alc, pu.pu_int, pu.pu_gc, pu.pu_vp,
                 coalesce(hi.nh, 0) as nh, hi.hi_alc, hi.hi_vp, hi.hi_resp
          from v left join d using (w) left join k using (w) left join e using (w) left join pu using (w) left join hi using (w))"""

CARDS = {}


def card(key, name, desc, display, sql, **settings):
    CARDS[key] = dict(name=name, desc=desc, display=display, sql=" ".join(sql.split()), settings=settings)


def nombre_dia(col, largo=True):
    campo = "dia_nombre || ' ' || strftime(fecha, '%d/%m')" if largo else "dia_etiqueta"
    return f"(select {campo} from {X}.dim_fecha where fecha = {col})"


# ---------------------------------------------------------------- formatos (las celdas del termómetro son texto)
def f_n0(x):
    return f"replace(format('{{:,.0f}}', cast({x} as double)), ',', '.')"


def f_n1(x):
    return f"replace(format('{{:.1f}}', cast({x} as double)), '.', ',')"


def f_pct(x):
    return f"replace(format('{{:.1f}}', 100.0 * {x}), '.', ',') || ' %'"


def f_seg(x):
    return f"format('{{:.0f}}', cast({x} as double)) || ' s'"


FMT = {"n0": f_n0, "n1": f_n1, "pct": f_pct, "seg": f_seg}

# ---------------------------------------------------------------- indicadores
# (plataforma, indicador, expresión sobre `a`, formato, tipo, umbrales, «bueno si…», muestra, mínimo, ventanas, explicación)
#   tipo «vol»  = cantidad: se juzga contra la comparación (≥ +10 % Bien · hasta −10 % Normal · hasta −30 % A mirar · peor Mal)
#   tipo «tasa» = calidad: se juzga contra un umbral fijo (≥ u1 Bien · ≥ u2 Normal · ≥ u3 A mirar · menos Mal)
#   muestra/mínimo: si la base es más chica que el mínimo, el estado es «Pocos datos» (no hay que sacar conclusiones)
KPIS = [
    ("Instagram", "Cuentas alcanzadas por día", "alc / nullif(dias_alc, 0)", "n1", "vol", None,
     "sube frente a la comparación", "alc", 5, (1, 2)),
    ("Instagram", "Piezas subidas (publicaciones e historias)", "pubs + hist", "n0", "vol", None,
     "sube o se mantiene", "pubs + hist", 2, (1, 2)),
    ("Instagram", "Ritmo: piezas en los últimos 7 días", "pubs + hist", "n0", "tasa", (4, 2, 1),
     "4 o más por semana", "1", 0, (3, 4)),
    ("Instagram", "Seguidores nuevos", "seg_nuevos", "n0", "vol", None,
     "sube frente a la comparación", "seg_nuevos", 3, (1, 2)),
    ("Instagram", "Alcance diario sobre seguidores", "(alc / nullif(dias_alc, 0)) / nullif(seguidores, 0)", "pct", "tasa",
     (0.20, 0.10, 0.05), "20 % o más de tus seguidores", "dias_alc", 1, (1, 2)),
    ("Instagram", "Interacción de lo publicado", "pu_int / nullif(pu_alc, 0)", "pct", "tasa", (0.06, 0.03, 0.01),
     "6 % o más del alcance", "pu_alc", 50, (1, 2)),
    ("Instagram", "Guardados y compartidos", "pu_gc / nullif(pu_alc, 0)", "pct", "tasa", (0.02, 0.01, 0.005),
     "2 % o más del alcance", "pu_alc", 50, (1, 2)),
    ("Instagram", "Visitas al perfil desde lo publicado",
     "(coalesce(pu_vp, 0) + coalesce(hi_vp, 0)) / nullif(coalesce(pu_alc, 0) + coalesce(hi_alc, 0), 0)", "pct", "tasa",
     (0.03, 0.015, 0.005), "3 % o más del alcance", "coalesce(pu_alc, 0) + coalesce(hi_alc, 0)", 50, (1, 2)),
    ("Instagram", "Seguidores ganados cada 1.000 alcanzados", "1000.0 * seg_nuevos / nullif(alc, 0)", "n1", "tasa",
     (10, 5, 2), "10 o más", "alc", 100, (1, 2)),
    ("Instagram", "Historias: vistas sobre seguidores", "(hi_alc / nullif(nh, 0)) / nullif(seguidores, 0)", "pct", "tasa",
     (0.10, 0.05, 0.02), "10 % o más por historia", "nh", 1, (1, 2)),
    ("Instagram → web", "Visitas a la web desde Instagram", "vis_ig", "n0", "vol", None,
     "sube frente a la comparación", "vis_ig", 3, (1, 2)),
    ("Instagram → web", "Visitas desde Instagram cada 1.000 alcanzados", "1000.0 * vis_ig / nullif(alc, 0)", "n1", "tasa",
     (10, 5, 2), "10 o más", "alc", 100, (1, 2)),
    ("Instagram → web", "Visitas desde Instagram que se quedaron", "vis_ig_q / nullif(vis_ig, 0)", "pct", "tasa",
     (0.60, 0.40, 0.25), "60 % o más", "vis_ig", 5, (1, 2)),
    ("Instagram → web", "Parte de las visitas web que vino de Instagram", "vis_ig / nullif(vis, 0)", "pct", "tasa",
     (0.20, 0.10, 0.05), "20 % o más", "vis", 10, (1, 2)),
    ("Web", "Visitas por día", "vis / nullif(dias_web, 0)", "n1", "vol", None,
     "sube frente a la comparación", "vis", 5, (1, 2)),
    ("Web", "Visitas que se quedaron", "vis_q / nullif(vis, 0)", "pct", "tasa", (0.60, 0.45, 0.30),
     "60 % o más", "vis", 10, (1, 2)),
    ("Web", "Tiempo promedio por visita", "dur / nullif(vis, 0)", "seg", "tasa", (60, 30, 15),
     "60 s o más", "vis", 10, (1, 2)),
    ("Web", "Páginas vistas por visita", "vistas / nullif(vis, 0)", "n1", "tasa", (2, 1.5, 1.2),
     "2 o más", "vis", 10, (1, 2)),
    ("Web", "Visitas que empezaron un formulario", "fstart / nullif(vis, 0)", "pct", "tasa", (0.05, 0.02, 0.01),
     "5 % o más", "vis", 20, (1, 2)),
    ("Web", "Formularios enviados", "forms", "n0", "vol", None,
     "sube frente a la comparación", "forms", 2, (1, 2)),
    ("Web", "Tasa de conversión (formularios / visitas)", "forms / nullif(vis, 0)", "pct", "tasa", (0.03, 0.01, 0.005),
     "3 % o más", "vis", 20, (1, 2)),
    ("Web", "Formularios terminados de los empezados", "least(1.0, forms / nullif(fstart, 0))", "pct", "tasa", (0.60, 0.40, 0.20),
     "60 % o más", "fstart", 3, (1, 2)),
]


def _estado(tipo, umbrales, minimo):
    if tipo == "vol":
        return f"""case when a is null then 'Sin datos'
                        when greatest(a, coalesce(b, 0)) < {minimo} then 'Pocos datos'
                        when b is null then 'Sin comparación'
                        when b = 0 then case when a > 0 then 'Bien' else 'Normal' end
                        when (a - b) / b >= 0.10 then 'Bien' when (a - b) / b >= -0.10 then 'Normal'
                        when (a - b) / b >= -0.30 then 'A mirar' else 'Mal' end"""
    u1, u2, u3 = umbrales
    return f"""case when a is null and coalesce(m, 0) = 0 then 'Pocos datos'
                    when coalesce(m, 0) < {minimo} then 'Pocos datos'
                    when a is null then 'Sin datos'
                    when a >= {u1} then 'Bien' when a >= {u2} then 'Normal' when a >= {u3} then 'A mirar' else 'Mal' end"""


def _cambio(fmt):
    if fmt == "pct":   # en porcentajes, la diferencia en puntos se entiende mejor que «+40 % de un 5 %»
        return """case when a is null or b is null then '—'
                       else case when a >= b then '+' else '' end || replace(format('{:.1f}', cast(100.0 * (a - b) as double)), '.', ',') || ' pts' end"""
    return """case when a is null or b is null or b = 0 then '—'
                   else case when a >= b then '+' else '' end || format('{:.0f}', cast(100.0 * (a - b) / b as double)) || ' %' end"""


def _kpi_rama(i, k):
    plat, ind, expr, fmt, tipo, umb, bueno, muestra, minimo, (wa, wb) = k
    f = FMT[fmt]
    return f"""select {i} as n, '{plat}' as plataforma, '{ind}' as indicador,
                      case when a is null then '—' else {f('a')} end as periodo,
                      case when b is null then '—' else {f('b')} end as comparacion,
                      {_cambio(fmt)} as cambio, '{bueno}' as bueno, {_estado(tipo, umb, minimo)} as estado
               from (select max(case when w = {wa} then {expr} end) as a, max(case when w = {wb} then {expr} end) as b,
                            max(case when w = {wa} then {muestra} end) as m from a) x"""


KPI_CTE = "kpi as (" + "\n union all ".join(_kpi_rama(i, k) for i, k in enumerate(KPIS, 1)) + ")"
COLOR_ESTADO = [{"columns": ["Estado"], "type": "single", "operator": "=", "value": v, "color": col, "highlight_row": False}
                for v, col in (("Bien", EXITO), ("A mirar", AMARILLO), ("Mal", ERROR))]
COLOR_PLAT = [
    {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": "Instagram", "color": TINTE_IG, "highlight_row": False},
    {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": "Web", "color": TINTE_WEB, "highlight_row": False},
    {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": "Instagram → web", "color": AMARILLO, "highlight_row": False}]


# ---------------------------------------------------------------- tarjetas
def corto(col):
    return f"strftime({col}, '%d/%m')"


card("c_periodo", "Período elegido",
     ayuda("el día o los días que elegiste con el filtro «Período».",
           "con el filtro vacío se muestra ayer (o el último día con datos completos).",
           "cambiá el filtro para mirar un día, una semana, un mes o un rango a medida."),
     "scalar", f"""with {P}
        select case when p.ini is null then 'Sin días'
                    when p.n = 1 then {nombre_dia('p.ini', largo=False)}
                    else {corto('p.ini')} || ' al ' || {corto('p.fin')} || ' · ' || p.n || ' días' end as valor from p""")

card("c_compara", "Se compara con",
     ayuda("el período contra el que se comparan todas las flechas y el termómetro.",
           "si elegís menos de 7 días, son los mismos días de la semana anterior (lunes con lunes); si elegís 7 o más, el mismo largo justo antes.",
           "si la comparación cae en días raros (feriados, una campaña), tenelo en cuenta al leer las flechas."),
     "scalar", f"""with {P}
        select case when p.ini is null then '—'
                    when p.n = 1 then {nombre_dia('p.cini', largo=False)}
                    else {corto('p.cini')} || ' al ' || {corto('p.cfin')} end
               || case when p.n < 7 then ' · semana antes' else '' end as valor from p""")

card("c_datos", "¿Están todos los datos?",
     ayuda("si las dos fuentes ya informaron todos los días del período.",
           "Instagram completa el alcance de un día durante las 24-48 h siguientes y GA4 puede ajustar sus números al día siguiente.",
           "si dice que falta algo, mirá ese día de nuevo mañana o revisá «Salud de los datos»."),
     "scalar", f"""with {P}
        select case when p.ini is null then 'Período sin días'
                    when p.fin > (select max(fecha) from {X}.fct_cruce_diario where web_visitas is not null) then 'Falta la web'
                    when p.fin > (select max(fecha) from {X}.fct_cruce_diario where ig_alcance is not null) then 'Falta Instagram'
                    when p.fin >= {HOY} then 'Hoy está en curso'
                    when p.vacio and p.fin < {HOY} - 1 then 'Ayer aún sin datos'
                    else 'Completos' end as valor from p""")


def conteo(key, titulo, estado, explicacion, hacer):
    card(key, titulo,
         ayuda(f"cuántos de los indicadores del termómetro están en «{estado}» en el período.", explicacion, hacer),
         "scalar", f"""with {P}, {AGG}, {KPI_CTE} select count(*) filter (where estado = '{estado}') as valor from kpi""")


conteo("c_n_bien", "Indicadores en verde", "Bien", "son los que mejoraron o superan la referencia.", "repetí lo que hiciste en el período.")
conteo("c_n_normal", "Indicadores normales", "Normal", "están dentro de lo esperable.", "no hace falta actuar.")
conteo("c_n_mirar", "Indicadores a mirar", "A mirar", "empeoran o están flojos, sin ser graves.", "vigilalos en el próximo período.")
conteo("c_n_mal", "Indicadores en rojo", "Mal", "cayeron mucho o están lejos de la referencia. Los «Pocos datos» no se cuentan.",
       "buscalos en el termómetro (filas en rojo) y empezá por ahí.")


def comparado(key, name, mide, expr, porcentaje=False, minimo_txt="con números chicos, una diferencia de 1 o 2 no es una tendencia.",
              semana_si_corto=False):
    """Número del período con flecha contra el período de comparación (columna «Comparación»).
    semana_si_corto: si el período tiene menos de 7 días, usa los 7 días que terminan en él (para tasas que necesitan publicaciones)."""
    s = {"scalar.field": name,
         "scalar.comparisons": [{"id": "anterior", "type": "anotherColumn", "column": "Comparación", "label": "comparación"}],
         "column_settings": {'["name","Desde"]': {"date_style": "D/M/YYYY"}}}
    if porcentaje:
        s["column_settings"].update(pct(name, dec=1))
        s["column_settings"].update(pct("Comparación", dec=1))
    wa, wb = ("case when (select n from p) < 7 then 3 else 1 end", "case when (select n from p) < 7 then 4 else 2 end") \
        if semana_si_corto else ("1", "2")
    card(key, name, ayuda(mide, "el número grande es el del período elegido; debajo, la flecha lo compara con el período de comparación (verde sube, rojo baja). «N/A» = el período de comparación no tiene ese dato.",
                          minimo_txt),
         "smartscalar", f"""with {P}, {AGG}
            select (select ini from p) as "Desde", max(case when w = {wa} then {expr} end) as "{name}",
                   max(case when w = {wb} then {expr} end) as "Comparación" from a""", **s)


comparado("c_ig_alcance", "Instagram · Cuentas alcanzadas", "cuántas cuentas vieron algo del perfil en el período (suma de cada día).", "alc")
comparado("c_ig_piezas", "Instagram · Publicaciones e historias", "cuántas piezas subiste en el período (publicaciones, reels e historias).",
          "pubs + hist")
comparado("c_ig_seg", "Instagram · Nuevos seguidores", "cuántas cuentas empezaron a seguirte en el período.", "seg_nuevos")
comparado("c_web_visitas", "Web · Visitas", "cuántas visitas tuvo mldata.com.py en el período, vengan de donde vengan.", "vis")
comparado("c_web_ig", "Web · Visitas desde Instagram", "cuántas visitas a la web llegaron desde Instagram en el período.", "vis_ig")
comparado("c_web_forms", "Web · Formularios enviados", "cuántas veces alguien envió un formulario de la web en el período (evento form_submit de GA4).", "forms")
comparado("c_k_inter", "Tasa de interacción", "de cada 100 cuentas que vieron lo que publicaste, cuántas dieron me gusta, comentaron, guardaron o compartieron. Si elegís menos de 7 días, se calcula con las publicaciones de los 7 días que terminan en el período (un día suelto casi nunca tiene publicaciones).",
          "coalesce(pu_int / nullif(pu_alc, 0), 0)", True, "bien: 6 % o más · normal: 3 a 6 % · a mirar: 1 a 3 % · mal: menos de 1 %. 0 % sin flecha = no hubo publicaciones. Con menos de 50 cuentas alcanzadas no saques conclusiones.",
          semana_si_corto=True)
comparado("c_k_ctr", "IG → web c/1.000", "cuántas visitas llevó Instagram a la web por cada 1.000 cuentas que te vieron: la eficacia del paso de Instagram a la web.",
          "1000.0 * vis_ig / nullif(alc, 0)", False, "bien: 10 o más · normal: 5 a 10 · a mirar: 2 a 5 · mal: menos de 2. Si es bajo, poné un llamado claro a la web (enlace en la bio, sticker de enlace).")
comparado("c_k_quedan", "Visitas que se quedaron", "de cada 100 visitas a la web, cuántas se quedaron de verdad (más de 10 segundos, 2 páginas o una acción; criterio de GA4).",
          "vis_q / nullif(vis, 0)", True, "bien: 60 % o más · normal: 45 a 60 % · a mirar: 30 a 45 % · mal: menos de 30 %. Si es bajo, revisá que la página a la que llegan cumpla lo que prometía el enlace.")
comparado("c_k_conv", "Tasa de conversión web", "de cada 100 visitas a la web, cuántas terminaron en un formulario enviado.",
          "forms / nullif(vis, 0)", True, "bien: 3 % o más · normal: 1 a 3 % · a mirar: 0,5 a 1 % · mal: menos de 0,5 %. Con menos de 20 visitas no saques conclusiones.")

card("c_termometro", "Termómetro: ¿está bien o mal?",
     ayuda("los indicadores clave del período, en las dos plataformas, con su estado.",
           "«Período» y «Comparación» son los valores de cada período; «Cambio» es la diferencia (en puntos si es un porcentaje). "
           "Las cantidades (alcance, visitas, formularios) se juzgan contra la comparación: Bien si suben 10 % o más, Normal entre −10 % y +10 %, A mirar hasta −30 %, Mal si caen más. "
           "Las tasas (calidad) se juzgan contra el número de la columna «Bueno si…». «Pocos datos» = la base es tan chica que el número no es confiable.",
           "empezá por las filas en rojo, después las amarillas. Una fila en verde es algo para repetir."),
     "table", f"""with {P}, {AGG}, {KPI_CTE}
        select plataforma as "Plataforma", indicador as "Indicador", periodo as "Período", comparacion as "Comparación",
               cambio as "Cambio", bueno as "Bueno si…", estado as "Estado"
        from kpi order by n""",
     **{"table.column_widths": [135, 280, 95, 120, 90, 185, 115],
        "table.column_formatting": COLOR_ESTADO + COLOR_PLAT,
        "column_settings": {'["name","Indicador"]': {"text_wrapping": True}, '["name","Bueno si…"]': {"text_wrapping": True}}})


def embudo(key, name, mide, leer, hacer, pasos):
    filas = "\n union all ".join(f"select {i} as o, '{eti}' as paso, coalesce({expr}, 0) as cant from a where w = 1"
                                 for i, (eti, expr) in enumerate(pasos, 1))
    card(key, name, ayuda(mide, leer, hacer), "table",
         f"""with {P}, {AGG}, f as ({filas})
            select paso as "Paso", cant as "Cantidad",
                   case when o = 1 then null else cant / nullif(lag(cant) over (order by o), 0) end as "Del anterior",
                   cant / nullif(first_value(cant) over (order by o), 0) as "Del total"
            from f order by o""",
         **{"table.column_widths": [190, 120, 105, 90],
            "column_settings": {'["name","Cantidad"]': {"show_mini_bar": True},
                                '["name","Del anterior"]': {"number_style": "percent", "decimals": 1},
                                '["name","Del total"]': {"number_style": "percent", "decimals": 1},
                                '["name","Paso"]': {"text_wrapping": True}},
            "table.column_formatting": [{"columns": ["Del anterior"], "type": "range", "colors": ["#ffffff", AZUL],
                                         "min_type": "custom", "min_value": 0, "max_type": "custom", "max_value": 1}]})


embudo("c_emb_ig", "Embudo: de Instagram a la web",
       "cuánta gente pasó cada paso en el período: te vio en Instagram, entró a tu perfil, fue a la web y se quedó.",
       "«Del anterior» = de los que llegaron al paso anterior, cuántos pasaron a este; «Del total» = sobre los del primer paso. «Entraron al perfil» cuenta solo las visitas que Instagram atribuye a las publicaciones e historias del período. No llega hasta el formulario porque GA4 no dice desde qué fuente vino cada formulario (falta marcarlo como evento clave).",
       "el paso donde más gente se pierde es el que hay que trabajar: si caen entre perfil y web, mejorá la bio y el enlace; si caen en la web, la página de llegada.",
       [("1. Te vieron en Instagram", "alc"), ("2. Entraron a tu perfil", "coalesce(pu_vp, 0) + coalesce(hi_vp, 0)"),
        ("3. Fueron a la web", "vis_ig"), ("4. Se quedaron en la web", "vis_ig_q")])
embudo("c_emb_web", "Embudo: de la visita al formulario",
       "todas las visitas a la web del período (vengan de donde vengan) y cuántas avanzaron hasta enviar un formulario.",
       "«Del anterior» = de las que llegaron al paso anterior, cuántas pasaron a este; «Del total» = sobre todas las visitas. Lo sano: 60 % o más se queda y 60 % o más de los que empiezan un formulario lo termina.",
       "si muchos empiezan el formulario y pocos lo envían, acortalo o revisá si da error. Si casi nadie lo empieza, hacé más visible el botón.",
       [("1. Visitas", "vis"), ("2. Se quedaron", "vis_q"), ("3. Empezaron un formulario", "fstart"), ("4. Enviaron un formulario", "forms")])

PUENTE = [   # (plataforma, indicador, expresión sobre `a`)
    ("Instagram", "Cuentas alcanzadas", "alc"),
    ("Instagram", "Publicaciones", "pubs"),
    ("Instagram", "Historias", "hist"),
    ("Instagram → web", "Visitas a la web desde Instagram", "vis_ig"),
    ("Instagram → web", "De esas, las que se quedaron", "vis_ig_q"),
    ("Instagram → web", "Visitas desde Instagram cada 1.000 alcanzados", "round(1000.0 * vis_ig / nullif(alc, 0), 1)"),
    ("Web", "Visitas en total", "vis"),
    ("Web", "% de las visitas que vino de Instagram", "round(100.0 * vis_ig / nullif(vis, 0))"),
    ("Web", "Formularios enviados", "forms"),
]
_filas = "\n        union all ".join(
    f"select {i} as n, '{pl}' as \"Plataforma\", '{q}' as \"Indicador\", "
    f"max(case when w = 1 then {e} end) as \"Período\", max(case when w = 2 then {e} end) as \"Comparación\", "
    f"max(case when w = 3 then {e} end) as \"7 días al final\", max(case when w = 4 then {e} end) as \"7 días previos\" from a"
    for i, (pl, q, e) in enumerate(PUENTE))
card("c_puente", "Del perfil a la web: período y comparación",
     ayuda("lo que pasó en Instagram al lado de las visitas a la web que llegaron desde Instagram: el período elegido, el de comparación y los 7 días que terminan en el último día de cada uno.",
           "las filas amarillas son el paso de Instagram a la web. «cada 1.000 alcanzados» = cuántas visitas llevó Instagram a la web por cada 1.000 cuentas que te vieron. Las columnas de 7 días sirven cuando elegís un solo día: muestran el efecto de lo publicado en los días anteriores.",
           "si publicaste y la web no se movió, sumá un llamado claro a la web (enlace en la bio, sticker de enlace en historias)."),
     "table", f"""with {P}, {AGG}
        select * exclude (n) from ({_filas}) order by n""",
     **{"table.column_widths": [150, 300, 105, 130, 155, 150], "table.column_formatting": COLOR_PLAT,
        "column_settings": {'["name","Indicador"]': {"text_wrapping": True}}})


def horas(key, ventana, titulo, cual):
    desde, hasta = ("p.ini", "p.fin") if ventana == 1 else ("p.cini", "p.cfin")
    card(key, titulo,
         ayuda(f"a qué hora subiste piezas a Instagram (línea índigo, eje derecho) y a qué hora llegaron visitas a la web (azul, eje izquierdo) en {cual}. Si el período tiene varios días, se suman.",
               "si las barras azules suben en las horas siguientes a un pico de la línea índigo, la publicación movió gente hacia la web. GA4 no dice de dónde vino cada visita por hora: son todas las visitas. Solo hay detalle por hora de los últimos 60 días.",
               "si después de publicar no pasa nada en la web, probá con un enlace o un llamado más directo."),
         "combo", f"""with {P}
            select h.hora_etiqueta as "Hora", sum(h.web_visitas) as "Web · visitas", sum(h.ig_piezas) as "Instagram · piezas subidas"
            from {X}.fct_cruce_horario h, p where h.fecha between {desde} and {hasta} group by h.hora, h.hora_etiqueta order by h.hora""",
         **{"graph.dimensions": ["Hora"], "graph.metrics": ["Web · visitas", "Instagram · piezas subidas"],
            "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
            "series_settings": {"Web · visitas": {"display": "bar", "color": AZUL, "axis": "left"},
                                "Instagram · piezas subidas": {"display": "line", "color": INDIGO, "axis": "right",
                                                               "line.marker_enabled": True, "line.size": "L"}}})


horas("c_horas_d", 1, "Hora por hora · período elegido", "el período elegido")
horas("c_horas_s", 2, "Hora por hora · comparación", "el período de comparación")

card("c_14", "Día por día: comparación y período",
     ayuda("cada día desde el comienzo de la comparación hasta el final del período: cuentas alcanzadas en Instagram (línea índigo, eje derecho), visitas a la web (azul) y visitas que llegaron desde Instagram (amarillo).",
           "a la izquierda está el período de comparación y a la derecha el período elegido (los últimos días del gráfico). Cuando la línea índigo sube y la barra amarilla acompaña, Instagram está llevando gente a la web.",
           "mirá qué publicaste los días en que suben juntas y repetilo."),
     "combo", f"""with {P}
        select c.fecha as "Día", c.web_visitas as "Web · visitas", c.web_visitas_desde_ig as "Web · visitas desde Instagram",
               c.ig_alcance as "Instagram · cuentas alcanzadas"
        from {X}.fct_cruce_diario c, p where c.fecha between least(p.cini, p.ini) and p.fin order by 1""",
     **{"graph.dimensions": ["Día"], "graph.metrics": ["Web · visitas", "Web · visitas desde Instagram", "Instagram · cuentas alcanzadas"],
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Web · visitas": {"display": "bar", "color": AZUL, "axis": "left"},
                            "Web · visitas desde Instagram": {"display": "bar", "color": AMARILLO, "axis": "left"},
                            "Instagram · cuentas alcanzadas": {"display": "line", "color": INDIGO, "axis": "right",
                                                               "line.marker_enabled": True}}})

card("c_posts", "¿Cada publicación llevó gente a la web?",
     ayuda("cada publicación del período (si elegís un solo día, las de los 7 días que terminan ese día) con su alcance, su interacción y las visitas a la web desde Instagram ese día y los 2 siguientes.",
           "«Interacción» = me gusta, comentarios, guardados y compartidos sobre el alcance. «¿Rindió?» la compara con la mediana de todas tus publicaciones: Arriba (verde) si es 25 % mejor, Debajo (rojo) si es 25 % peor. El alcance es el acumulado hasta hoy: las publicaciones de las últimas 48 h todavía están sumando. «Web» es una pista, no una prueba: puede venir de otra pieza o de la bio.",
           "las que están «Arriba» y además traen visitas son las que conviene repetir."),
     "table", f"""with {P},
        med as (select median(tasa_interaccion) as m from {IG}.mart_ig_publicaciones where alcance >= 10)
        select strftime(pu.publicado_en, '%d/%m %H:%M') as "Publicada", pu.formato as "Formato", pu.titulo as "Texto",
               pu.alcance as "Alcance", pu.tasa_interaccion as "Interacción",
               coalesce(pu.guardados, 0) + coalesce(pu.compartidos, 0) as "Guard.+comp.",
               (select sum(web_visitas_desde_ig) from {X}.fct_cruce_diario c where c.fecha between pu.fecha and pu.fecha + 2) as "Web 3 días",
               case when pu.alcance is null or pu.alcance < 10 then 'Pocos datos'
                    when pu.tasa_interaccion >= 1.25 * med.m then 'Arriba'
                    when pu.tasa_interaccion <= 0.75 * med.m then 'Debajo' else 'Normal' end as "¿Rindió?",
               pu.enlace as "Ver"
        from {IG}.mart_ig_publicaciones pu, p, med
        where pu.fecha between case when p.n = 1 then p.fin - 6 else p.ini end and p.fin
        union all
        select '—', null, 'No hubo publicaciones en este período', null, null, null, null, null, null from p
        where not exists (select 1 from {IG}.mart_ig_publicaciones pu
                          where pu.fecha between case when p.n = 1 then p.fin - 6 else p.ini end and p.fin)
        order by 1 desc""",
     **{"column_settings": {'["name","Ver"]': {"view_as": "link", "link_text": "Abrir"},
                            '["name","Texto"]': {"text_wrapping": True},
                            '["name","Interacción"]': {"number_style": "percent", "decimals": 1}},
        "table.column_widths": [100, 90, 215, 85, 125, 130, 115, 110, 55],
        "table.column_formatting": [
            {"columns": ["¿Rindió?"], "type": "single", "operator": "=", "value": "Arriba", "color": EXITO, "highlight_row": False},
            {"columns": ["¿Rindió?"], "type": "single", "operator": "=", "value": "Debajo", "color": ERROR, "highlight_row": False},
            {"columns": ["Web 3 días"], "type": "single", "operator": ">", "value": 0, "color": AMARILLO, "highlight_row": False}]})

card("c_historias", "Historias del período",
     ayuda("cada historia del período (si elegís un solo día, las de los 7 días que terminan ese día) con lo que generó.",
           "«Vistas» = cuentas que la vieron. Una historia sana llega al 10 % o más de tus seguidores; «Respuestas», «Al perfil» (visitas al perfil) y «Siguieron» (cuentas que te siguieron desde la historia) son señales de interés fuerte.",
           "repetí el tipo de historia que más respuestas o visitas al perfil trajo; usá el sticker de enlace para llevar a la web."),
     "table", f"""with {P}
        select strftime(h.publicado_en, '%d/%m %H:%M') as "Subida", case upper(h.tipo) when 'IMAGE' then 'Imagen' when 'VIDEO' then 'Video' else h.tipo end as "Tipo",
               h.alcance as "Vistas", round(h.alcance / nullif((select max(seguidores) from {IG}.mart_ig_perfil), 0), 3) as "% seguidores",
               h.respuestas as "Respuestas", h.compartidos as "Compartidas", h.visitas_perfil as "Al perfil",
               h.seguimientos as "Siguieron", h.enlace as "Ver"
        from {IG}.mart_ig_historias h, p
        where h.fecha between case when p.n = 1 then p.fin - 6 else p.ini end and p.fin
        union all
        select '—', 'No subiste historias en este período', null, null, null, null, null, null, null from p
        where not exists (select 1 from {IG}.mart_ig_historias h
                          where h.fecha between case when p.n = 1 then p.fin - 6 else p.ini end and p.fin)
        order by 1 desc""",
     **{"column_settings": {'["name","Ver"]': {"view_as": "link", "link_text": "Abrir"},
                            '["name","% seguidores"]': {"number_style": "percent", "decimals": 1},
                            '["name","Tipo"]': {"text_wrapping": True}},
        "table.column_widths": [100, 190, 80, 130, 115, 123, 110, 110, 55],
        "table.column_formatting": [
            {"columns": ["% seguidores"], "type": "single", "operator": ">=", "value": 0.10, "color": EXITO, "highlight_row": False}]})

card("c_origen", "¿De dónde llegaron las visitas?",
     ayuda("las fuentes que trajeron visitas a la web en el período.",
           "las filas amarillas son Instagram. «Se quedaron» = parte de esas visitas que se quedó de verdad: 60 % o más es bueno. «Seg./visita» = tiempo de lectura promedio: 60 s o más es bueno.",
           "invertí tiempo en las fuentes que traen gente que se queda y lee."),
     "table", f"""with {P}
        select case when {at.FUENTES_IG} then 'Instagram (' || fuente || ')' else fuente || ' / ' || medio end as "Origen",
               sum(sesiones) as "Visitas", sum(sesiones_engagement) / nullif(sum(sesiones), 0) as "Se quedaron",
               round(sum(duracion_engagement_seg) / nullif(sum(sesiones), 0)) as "Seg./visita"
        from {GA}.fct_trafico_diario, p where fecha between p.ini and p.fin group by 1 order by 2 desc limit 12""",
     **{"column_settings": {'["name","Se quedaron"]': {"number_style": "percent", "decimals": 0},
                            '["name","Origen"]': {"text_wrapping": True}},
        "table.column_widths": [160, 80, 120, 125],
        "table.column_formatting": [
            {"columns": ["Origen"], "type": "single", "operator": "starts-with", "value": "Instagram", "color": AMARILLO, "highlight_row": True}]})

card("c_entrada", "¿Por qué página entraron?",
     ayuda("las páginas de mldata.com.py por las que entró la gente en el período.",
           "«Se quedaron» = parte de las visitas que entraron por esa página y se quedaron: 60 % o más es bueno. «Seg./visita» = tiempo de lectura promedio. Solo hay este detalle para los últimos 60 días.",
           "si una página trae mucha gente pero pocos se quedan, revisá que cumpla lo que promete el enlace que lleva a ella."),
     "table", f"""with {P}
        select categoria as "Página de entrada", sum(sesiones) as "Visitas",
               sum(sesiones_engagement) / nullif(sum(sesiones), 0) as "Se quedaron",
               round(sum(seg) / nullif(sum(sesiones), 0)) as "Seg./visita"
        from {GA}.mart_detalle_diario, p where dimension = 'entrada' and fecha between p.ini and p.fin
        group by 1 order by 2 desc limit 12""",
     **{"column_settings": {'["name","Se quedaron"]': {"number_style": "percent", "decimals": 0},
                            '["name","Página de entrada"]': {"text_wrapping": True}},
        "table.column_widths": [170, 80, 120, 125],
        "table.column_formatting": [
            {"columns": ["Se quedaron"], "type": "single", "operator": ">=", "value": 0.6, "color": EXITO, "highlight_row": False}]})

card("c_linea", "Qué pasó, en orden",
     ayuda("todo lo que pasó en el período, en las dos plataformas, ordenado por día y hora: la película completa.",
           "la columna «Plataforma» dice de dónde viene cada fila: Instagram (fondo lila) o Web (fondo celeste). Las filas «en el día» no tienen hora (GA4 y el alcance diario de Instagram no la dan). La fila amarilla son las visitas que llegaron desde Instagram.",
           "leé de arriba hacia abajo: qué publicaste, qué siguió sumando y si después llegaron visitas desde Instagram."),
     "table", f"""with {P}
        select {nombre_dia('e.fecha', largo=False)} as "Día",
               e.momento as "Hora", e.plataforma as "Plataforma", e.que_paso as "Qué pasó", e.detalle as "Detalle",
               cast(cast(e.valor as integer) as varchar) || ' ' || case when cast(e.valor as integer) = 1 then
                   replace(replace(replace(replace(e.unidad, 'visitas', 'visita'), 'seguidores nuevos', 'seguidor nuevo'),
                                   'formularios', 'formulario'), 'cuentas nuevas', 'cuenta nueva') else e.unidad end as "Cuánto", e.enlace as "Ver"
        from {X}.fct_cruce_eventos e, p where e.fecha between p.ini and p.fin
        order by e.fecha, e.hora nulls last, e.plataforma, e.que_paso, e.valor desc limit 400""",
     **{"column_settings": {'["name","Ver"]': {"view_as": "link", "link_text": "Abrir"},
                            '["name","Detalle"]': {"text_wrapping": True}, '["name","Qué pasó"]': {"text_wrapping": True},
                            '["name","Cuánto"]': {"text_wrapping": True}},
        "table.column_widths": [105, 80, 125, 210, 275, 165, 60],
        "table.column_formatting": [
            {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": IG_COL, "color": TINTE_IG, "highlight_row": False},
            {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": WEB_COL, "color": TINTE_WEB, "highlight_row": False},
            {"columns": ["Qué pasó"], "type": "single", "operator": "=", "value": "Llegaron visitas desde Instagram",
             "color": AMARILLO, "highlight_row": False}]})

SEMAFOROS = (
    "## CÓMO SABER SI ESTÁ BIEN O MAL\n"
    "Cada indicador del termómetro tiene un estado. **Bien** (verde): algo para repetir. **Normal**: dentro de lo esperable. "
    "**A mirar** (amarillo): empeora o está flojo, vigilalo. **Mal** (rojo): hay que actuar. "
    "**Pocos datos**: la base es tan chica (menos de 50 cuentas alcanzadas, menos de 10 o 20 visitas) que el número no es confiable.\n\n"
    "**Cantidades** (alcance, visitas, seguidores, formularios): se juzgan contra la comparación. Bien si suben 10 % o más, "
    "Normal entre −10 % y +10 %, A mirar si caen hasta 30 %, Mal si caen más. "
    "**Tasas** (interacción, se quedaron, conversión…): se juzgan contra un número de referencia para cuentas y sitios chicos, "
    "que está en la columna «Bueno si…».")

PIE = ("**Fuente y criterio.** Instagram Graph API y Google Analytics 4 → Airbyte → MotherDuck → dbt. Las dos fuentes se unen por la "
       "fecha común `analytics_cruce.dim_fecha` (hora de Paraguay). Período de comparación: los mismos días de la semana anterior si "
       "elegís menos de 7 días; si no, el mismo largo justo antes. Visitas desde Instagram = fuentes «ig», «l.instagram.com» e «instagram.com» "
       "de GA4. «Se quedaron» = sesiones con interacción de GA4 (más de 10 s, 2 páginas o una acción). Instagram completa el alcance de un "
       "día durante las 24-48 h siguientes y GA4 puede ajustar sus números al día siguiente. Referencias de las tasas: valores habituales "
       "de cuentas de menos de 10.000 seguidores y sitios de servicios B2B; ajustalas a medida que tengas historia propia. "
       "Colores: índigo = Instagram, azul = web, amarillo = el paso de Instagram a la web; verde y rojo solo para estados. "
       "El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n"
       "**ML DATA** · Transformamos datos en decisiones.")


def img(archivo, alt, alto=1, ancho=24):
    return ("t", ancho, alto, f"![{alt}](/brand/{archivo})")


def c(key, ancho, alto):
    return ("c", ancho, alto, key)


FILAS = [
    [img("cx01.png", "ML DATA · Instagram + web", 6)],
    [t(guia("ver juntos Instagram y la web en el día o el período que elijas, saber qué está bien y qué está mal, y si lo que publicás lleva gente a tu sitio.",
            "todas las mañanas (con el filtro vacío muestra ayer), los lunes con «semana pasada» y a fin de mes con «mes pasado».",
            ["Elegí el día o el período con el filtro «Período» de arriba (un día, un rango, «últimos 7 días», «mes pasado»…).",
             "Mirá los cuatro contadores y el termómetro: empezá por lo que está en rojo.",
             "Seguí la película: embudos, día por día, hora por hora y publicación por publicación.",
             "Terminá en «Qué pasó, en orden» para ver qué vino antes de qué."]), 6)],
    [c("c_periodo", 8, 3), c("c_compara", 8, 3), c("c_datos", 8, 3)],
    [c("c_n_bien", 6, 3), c("c_n_normal", 6, 3), c("c_n_mirar", 6, 3), c("c_n_mal", 6, 3)],
    [img("tag-ig.svg", "Instagram")],
    [c("c_ig_alcance", 8, 4), c("c_ig_piezas", 8, 4), c("c_ig_seg", 8, 4)],
    [img("tag-web.svg", "Web")],
    [c("c_web_visitas", 8, 4), c("c_web_ig", 8, 4), c("c_web_forms", 8, 4)],
    [seccion("Los cuatro números de calidad", "si la flecha es verde y el número está en la zona «bien» que explica el ícono ⓘ.",
             "si alguno baja dos períodos seguidos, buscá la causa en el termómetro y en la película de abajo.")],
    [c("c_k_inter", 6, 4), c("c_k_ctr", 6, 4), c("c_k_quedan", 6, 4), c("c_k_conv", 6, 4)],
    [t(SEMAFOROS, 5)],
    [c("c_termometro", 24, 21)],
    [seccion("Los embudos", "en qué paso se pierde más gente (el «Del anterior» más bajo, con el azul más claro).",
             "trabajá ese paso primero: perfil y bio, enlace a la web, página de llegada o formulario.")],
    [c("c_emb_ig", 12, 6), c("c_emb_web", 12, 6)],
    [img("tag-puente.svg", "Instagram → web")],
    [c("c_puente", 24, 9)],
    [seccion("Día por día", "si la línea índigo (Instagram) y la barra amarilla (visitas desde Instagram) suben juntas.",
             "anotá qué publicaste esos días para repetirlo.")],
    [c("c_14", 24, 7)],
    [seccion("Hora por hora", "si las barras azules suben después de un pico de la línea índigo.",
             "publicá con un llamado a la web una o dos horas antes de tu mejor hora de visitas.")],
    [c("c_horas_d", 12, 7), c("c_horas_s", 12, 7)],
    [seccion("Publicación por publicación", "la columna «¿Rindió?» y las celdas amarillas de visitas a la web.",
             "repetí el formato y el llamado de las piezas que están «Arriba» y traen visitas.")],
    [c("c_posts", 24, 12)],
    [c("c_historias", 24, 7)],
    [seccion("Qué hicieron en la web", "qué fuentes traen gente que se queda y por qué páginas entran.",
             "llevá tráfico a las páginas que retienen y revisá las que pierden gente.")],
    [c("c_origen", 12, 12), c("c_entrada", 12, 12)],
    [seccion("Qué pasó, en orden", "la columna «Plataforma» y la fila amarilla de visitas desde Instagram.",
             "buscá qué pieza de Instagram vino justo antes de las visitas.")],
    [c("c_linea", 24, 12)],
    [t(PIE, 6)],
]

PARAM = {"id": "periodo_cruce", "name": "Período", "slug": "periodo", "type": "date/all-options", "sectionId": "date"}


def campo_fecha(db_id):
    esquema, tabla, col = CAMPO_FECHA
    m = mb.api("GET", f"/api/database/{db_id}/metadata?include_hidden=true")
    return next(f["id"] for t_ in m["tables"] if t_["schema"] == esquema and t_["name"] == tabla
                for f in t_["fields"] if f["name"] == col)


def crear_tarjeta(key, col_id, db_id, field_id):
    k = CARDS[key]
    tags = {}
    if "{{periodo}}" in k["sql"]:
        tags = {"periodo": {"id": str(uuid.uuid4()), "name": "periodo", "display-name": "Período", "type": "dimension",
                            "dimension": ["field", field_id, None], "widget-type": "date/all-options"}}
    body = {"name": k["name"], "description": k["desc"], "display": k["display"], "collection_id": col_id, "type": "question",
            "dataset_query": {"database": db_id, "type": "native", "native": {"query": k["sql"], "template-tags": tags}},
            "visualization_settings": k["settings"]}
    return mb.api("POST", "/api/card", body)["id"]


def main():
    db_id = at.bases()["web"]
    field_id = campo_fecha(db_id)
    col = next((c_ for c_ in colecciones() if c_["name"] == COLECCION), None)
    if col is None:
        col = mb.api("POST", "/api/collection", {"name": COLECCION, "description":
                     "Instagram y la web juntos, sobre la fecha común de dbt (analytics_cruce). Se crea con metabase/tablero_cruce.py"})
    existente = next((d for d in tableros(col["id"]) if d["name"] in [NOMBRE] + NOMBRES_VIEJOS), None)
    if existente and "--rehacer" not in sys.argv:
        print("ya existe:", existente["name"])
        return
    descripcion = ("Un día o un período (ayer, o el que elijas) comparado con el período anterior, en Instagram y en la web, "
                   "con termómetro de indicadores (bien / mal), embudos y la película de lo que pasó.")
    if existente:   # misma dirección; las tarjetas viejas van al archivo de Metabase
        dash_id = existente["id"]
        viejo = mb.api("GET", f"/api/dashboard/{dash_id}")
        at.respaldar(viejo)
        for x in viejo["dashcards"]:
            if x.get("card_id"):
                mb.api("PUT", f"/api/card/{x['card_id']}", {"archived": True}, fatal=False)
        mb.api("PUT", f"/api/dashboard/{dash_id}", {"name": NOMBRE, "description": descripcion})
    else:
        dash_id = mb.api("POST", "/api/dashboard", {"name": NOMBRE, "collection_id": col["id"], "description": descripcion})["id"]
    creadas, dashcards, fila, ident = {}, [], 0, -1
    for f in FILAS:
        x, alto = 0, max(i[2] for i in f)
        for tipo, ancho, h, valor in f:
            base = {"id": ident, "row": fila, "col": x, "size_x": ancho, "size_y": h, "parameter_mappings": []}
            ident -= 1
            if tipo == "c":
                creadas[valor] = crear_tarjeta(valor, col["id"], db_id, field_id)
                base.update(card_id=creadas[valor], visualization_settings={},
                            parameter_mappings=[{"parameter_id": PARAM["id"], "card_id": creadas[valor],
                                                 "target": ["dimension", ["template-tag", "periodo"]]}])
            else:
                base.update(card_id=None, visualization_settings={
                    "virtual_card": {"name": None, "display": "text", "visualization_settings": {}, "dataset_query": {}, "archived": False},
                    "text": valor, **({"dashcard.background": False} if valor.startswith("![") else {})})
            dashcards.append(base)
            x += ancho
        fila += alto
    mb.api("PUT", f"/api/dashboard/{dash_id}", {"parameters": [PARAM], "dashcards": dashcards})
    print(f"tablero: {NOMBRE}  /dashboard/{dash_id}")
    malas = 0
    # se consulta a través del tablero, como cuando alguien lo abre (la consulta suelta de la tarjeta ignora el filtro)
    dc = {x["card_id"]: x["id"] for x in mb.api("GET", f"/api/dashboard/{dash_id}")["dashcards"] if x.get("card_id")}
    for key, cid in creadas.items():
        for valor in (None, "2026-12-05", "2026-11-01~2026-11-30", "past7days"):   # vacío (ayer), un día, un mes, relativo
            params = [] if valor is None else [{"id": PARAM["id"], "type": "date/all-options", "value": valor}]
            r = mb.api("POST", f"/api/dashboard/{dash_id}/dashcard/{dc[cid]}/card/{cid}/query", {"parameters": params}, fatal=False)
            if r.get("status") != "completed" or r.get("error"):
                malas += 1
                print(f"  FALLA {key} ({valor or 'vacío'}): {str(r.get('error'))[:300]}")
            else:
                filas = r["data"]["rows"]
                muestra = filas[-1] if CARDS[key]["display"] in ("scalar", "smartscalar") and filas else f"{len(filas)} filas"
                print(f"  ok {key:14s} {valor or 'vacío':22s} {str(muestra)[:150]}")
    print("TARJETAS:", len(creadas), "· CON ERROR:", malas)


if __name__ == "__main__":
    main()
