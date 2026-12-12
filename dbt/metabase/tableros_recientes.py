#!/usr/bin/env python3
"""Tableros «¿Qué pasó ayer?» y «Últimos 7 días» (web e Instagram) + barra de navegación entre tableros.

    python3 metabase/tableros_recientes.py            # crea lo que falta y actualiza las barras
    python3 metabase/tableros_recientes.py --solo-nav # solo las barras de navegación
    python3 metabase/tableros_recientes.py --rehacer  # vuelve a armar los 4 tableros en el lugar (misma dirección)

Trabaja EN EL LUGAR, como ampliar_tableros.py: no recrea colecciones ni toca las tarjetas que ya están; si un tablero
existe (mismo nombre) no lo repite. Antes de cambiar un tablero existente guarda una copia en metabase/backup/.

«Ayer» = el último día completo con datos: ayer según la hora de Paraguay, o el último día cargado si todavía no llegó.
«Últimos 7 días» = los 7 días que terminan en ese día, comparados con los 7 anteriores.

Las direcciones de imágenes y enlaces son relativas (/brand/..., /dashboard/...): funcionan desde esta máquina y
desde la red interna, porque el proxy `web` (docker-compose) sirve las imágenes y Metabase en el mismo puerto.
"""
import sys

import ampliar_tableros as at
from ampliar_tableros import (AZUL, INDIGO, CIELO, AMARILLO, GA, IG, FUENTES_IG, CARDS, card, tabla, ayuda, t, c,
                              seccion, guia, dashcards, respaldar, coleccion, tableros, numero, texto_de, bases, CAMPOS, mb)
from build_dashboards import pct

BRAND = "/brand"
HOY = "cast(timezone('America/Asuncion', now()) as date)"
D_GA = f"(select least({HOY} - 1, fecha_ref) from {GA}.mart_fecha_ref)"
# Instagram informa el alcance de un día con 1-2 días de demora: «ayer» = el último día con alcance informado
D_IG = f"(select least({HOY} - 1, max(fecha)) from {IG}.mart_ig_perfil_diario where alcance is not null)"
DET = f"{GA}.mart_detalle_diario"
DIAS = "case dayofweek({0}) when 0 then 'domingo' when 1 then 'lunes' when 2 then 'martes' when 3 then 'miércoles' " \
       "when 4 then 'jueves' when 5 then 'viernes' else 'sábado' end"
DIAS_CORTO = "case dayofweek({0}) when 0 then 'dom' when 1 then 'lun' when 2 then 'mar' when 3 then 'mié' " \
             "when 4 then 'jue' when 5 then 'vie' else 'sáb' end || ' ' || strftime({0}, '%d/%m')"
EV = """case evento
    when 'page_view' then 'Vio una página' when 'session_start' then 'Empezó una visita'
    when 'first_visit' then 'Primera visita de una persona nueva' when 'user_engagement' then 'Estuvo leyendo o interactuando'
    when 'scroll' then 'Bajó hasta el final de la página' when 'landing_view' then 'Vio una página de aterrizaje'
    when 'form_start' then 'Empezó a llenar un formulario' when 'form_submit' then 'Envió un formulario'
    when 'click' then 'Hizo clic en un enlace que sale de tu web' when 'engaged_read' then 'Lectura completa de un artículo'
    when 'registration_form_started' then 'Empezó el registro' when 'hero_registration_click' then 'Clic en el botón de registro de la portada'
    else evento end"""


def ventanas(d, modo, col="fecha"):
    """(condición período actual, condición período de comparación, etiqueta actual, etiqueta comparación)."""
    if modo == "ayer":
        return f"{col} = {d}", f"{col} = {d} - 7", "Ayer", "Hace 7 días"
    return f"{col} between {d} - 6 and {d}", f"{col} between {d} - 13 and {d} - 7", "7 días", "7 días previos"


def alto_tabla(filas):
    """Alto (en filas de la grilla, ~45 px) para que entren título, encabezado y `filas` renglones sin cortar."""
    return max(4, -(-(150 + 36 * filas) // 45))


def comparado(key, name, desc, sql, campo, porcentaje=False, db="web"):
    """Número grande con la comparación contra la fila anterior (dos filas: período anterior y actual)."""
    s = {"scalar.field": campo, "scalar.comparisons": [{"id": "anterior", "type": "previousValue"}]}
    if porcentaje:
        s["column_settings"] = pct(campo, dec=0)
    card(key, name, desc, "smartscalar", sql, db=db, **s)


def estado(key, d, fuente, nota):
    card(key, f"Qué día estás viendo · {fuente}",
         ayuda("qué día se muestra como «ayer».", "si los datos de ayer todavía no llegaron, se usa el último día cargado y lo avisa.",
               "si dice que faltan datos, volvé a mirar más tarde o revisá «Salud de los datos»."),
         "scalar", f"""select 'Ayer = ' || {DIAS.format(d)} || ' ' || strftime({d}, '%d/%m')
                       || case when {d} < {HOY} - 1 then ' · todavía no llegaron los datos del ' || strftime({HOY} - 1, '%d/%m')
                               || ': se muestra el último día cargado' else ' · {nota}' end as valor""")


# ================================================================ web (GA4)
def web(modo):
    d = D_GA
    act, prev, la, lp = ventanas(d, modo)
    p = "a" if modo == "ayer" else "s"          # prefijo de claves: wa_ (ayer) / ws_ (semana)
    k = f"w{p}_"
    cuando = "ayer" if modo == "ayer" else "en los últimos 7 días"
    contra = "el mismo día de la semana pasada" if modo == "ayer" else "los 7 días anteriores"
    # filas por tabla: un día tiene poco movimiento; 7 días, más
    L = ({"canal": 5, "paginas": 6, "entradas": 6, "eventos": 7} if modo == "ayer"
         else {"canal": 7, "paginas": 10, "entradas": 8, "eventos": 10})

    # --- números principales: dos filas (anterior y actual) para que el número muestre la comparación
    if modo == "ayer":
        def kpi(expr, desde=f"{GA}.mart_kpis_diarios"):
            return f"""select fecha as "Día", {expr} as valor from {desde} where fecha in ({d}, {d} - 7) order by 1"""
        visitas, vistas, forms = (kpi("sesiones"), kpi("vistas_pagina"), kpi("coalesce(eventos_clave, 0)"))
        quedan = kpi("tasa_engagement")
        personas = kpi("usuarios_activos")
    else:
        def kpi(expr):
            return f"""select case when fecha > {d} - 7 then {d} else {d} - 7 end as "Día", {expr} as valor
                       from {GA}.mart_kpis_diarios where fecha between {d} - 13 and {d} group by 1 order by 1"""
        visitas, vistas, forms = kpi("sum(sesiones)"), kpi("sum(vistas_pagina)"), kpi("coalesce(sum(eventos_clave), 0)")
        quedan = kpi("sum(sesiones_engagement) / nullif(sum(sesiones), 0)")
        personas = f"""select fecha as "Día", wau as valor from {GA}.mart_actividad_usuarios where fecha in ({d}, {d} - 7) order by 1"""
    for clave, nombre, sql, mide, pct_ in (
            ("visitas", "Visitas", visitas, f"cuántas visitas (sesiones) tuvo tu web {cuando}.", False),
            ("personas", "Personas", personas, f"cuántas personas distintas entraron {cuando}.", False),
            ("vistas", "Páginas vistas", vistas, f"cuántas páginas se abrieron {cuando}.", False),
            ("forms", "Formularios", forms, f"cuántas veces alguien envió un formulario {cuando}: tu conversión principal.", False),
            ("quedan", "Se quedaron", quedan, f"qué parte de las visitas {cuando} leyó o interactuó (más de 10 s, 2 páginas o una acción).", True)):
        comparado(k + clave, nombre, ayuda(mide, f"la flecha compara con {contra}.",
                                           "con pocos números, una diferencia chica no es una tendencia: mirá el detalle de abajo."),
                  sql.replace("valor", f'"{nombre}"'), nombre, porcentaje=pct_)

    # --- día por día (solo semana) y hora por hora
    if modo == "semana":
        card(k + "dias", "Visitas por día: esta semana y la anterior",
             ayuda("las visitas de cada uno de los últimos 7 días al lado del mismo día de la semana anterior.",
                   "azul = esta semana; celeste = la semana anterior.", "si un día se despega, buscá qué publicaste o enviaste ese día."),
             "bar", f"""select {DIAS_CORTO.format('a.fecha')} as "Día", a.sesiones as "Esta semana", b.sesiones as "Semana anterior"
                        from {GA}.mart_kpis_diarios a join {GA}.mart_kpis_diarios b on b.fecha = a.fecha - 7
                        where a.fecha between {d} - 6 and {d} order by a.fecha""",
             **{"graph.dimensions": ["Día"], "graph.metrics": ["Esta semana", "Semana anterior"], "graph.show_values": True,
                "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
                "series_settings": {"Esta semana": {"color": AZUL}, "Semana anterior": {"color": CIELO}}})
    at.destacado(k + "horas", f"Visitas por hora · {la.lower()}",
                 ayuda(f"a qué hora llegaron las visitas {cuando} (hora de Paraguay).",
                       "la barra amarilla es la hora con más visitas.", "programá publicaciones y correos un poco antes de esa hora."),
                 f"""with h as (select range as n from range(24)),
                         x as (select categoria, sum(sesiones) as s from {DET} where dimension = 'hora' and {act} group by 1),
                         y as (select lpad(cast(n as varchar), 2, '0') || ':00' as hora, coalesce(s, 0) as s
                               from h left join x on x.categoria = lpad(cast(n as varchar), 2, '0') || ':00'),
                         z as (select *, row_number() over (order by s desc, hora) = 1 and s > 0 as top from y)
                    select hora as "Hora", case when top then s end as "Hora con más visitas",
                           case when top then null else s end as "Visitas"
                    from z order by hora""", "Hora", "Hora con más visitas", "Visitas", display="bar",
                 **{"graph.show_values": False, "graph.y_axis.auto_split": False})

    # --- tablas de detalle
    def detalle(clave, nombre, mide, hacer, dim, etiqueta, met="sesiones", limite=12, extra_detalle=None, forms=True):
        cols_extra = f', max(detalle) as "{extra_detalle}"' if extra_detalle else ""
        if met == "sesiones":
            calidad = (f', sum(case when {act} then sesiones_engagement end) / nullif(sum(case when {act} then sesiones end), 0) as "Se quedaron"'
                       + (f', coalesce(sum(case when {act} then eventos_clave end), 0) as "Formularios"' if forms else ''))
            porc = ("Se quedaron",)
        else:
            calidad = f', round(sum(case when {act} then seg end) / nullif(sum(case when {act} then vistas end), 0)) as "Seg. por vista"'
            porc = ()
        tabla(k + clave, nombre, ayuda(mide, f"«{la}» contra «{lp}». «Dif.» es la resta entre los dos.", hacer),
              f"""select categoria as "{etiqueta}"{cols_extra},
                         coalesce(sum(case when {act} then {met} end), 0) as "{la}",
                         coalesce(sum(case when {prev} then {met} end), 0) as "{lp}",
                         coalesce(sum(case when {act} then {met} end), 0) - coalesce(sum(case when {prev} then {met} end), 0) as "Dif."
                         {calidad}
                  from {DET} where dimension = '{dim}' and ({act} or {prev})
                  group by categoria having coalesce(sum(case when {act} then {met} end), 0) > 0
                  order by coalesce(sum(case when {act} then {met} end), 0) desc,
                           coalesce(sum(case when {prev} then {met} end), 0) desc limit {limite}""", porcentajes=porc, dec=0, texto=(etiqueta,),
              **({} if forms else {"table.column_widths": [150, 70, 110, 55, 105]}))

    detalle("canal", f"Por qué camino llegaron · {la.lower()}", "el tipo de camino por el que llegó cada visita.",
            "si un canal crece, reforzalo; si uno que solía traer gente cae a cero, revisá qué cambió.", "canal", "Canal", limite=L["canal"], forms=False)
    detalle("fuente", f"Qué sitio o red los mandó · {la.lower()}", "la fuente concreta de cada visita (sitio / medio).",
            "«ig / social» es Instagram con tu etiqueta; «(direct) / (none)» es quien escribió la dirección o llegó sin rastro.",
            "fuente", "Fuente / medio", limite=L["canal"], forms=False)
    detalle("paginas", f"Qué páginas miraron · {la.lower()}", "las páginas más vistas y cuánto tiempo se quedó la gente en cada una.",
            "si una página nueva aparece arriba, compartila de nuevo; si una vista mucho dura pocos segundos, revisá su comienzo.",
            "pagina", "Página", met="vistas", extra_detalle="Título", limite=L["paginas"])
    detalle("entradas", f"Por qué página entraron · {la.lower()}", "la primera página que vio cada visita.",
            "si una puerta de entrada tiene pocas visitas que se quedan, mejorá su primer párrafo y su llamado a la acción.",
            "entrada", "Página de entrada", limite=L["entradas"])
    detalle("ciudades", f"Desde dónde · {la.lower()}", "la ciudad (y el país) desde donde entró cada visita.",
            "si aparece una ciudad nueva con varias visitas, pensá si hay un cliente o una mención detrás.",
            "ciudad", "Ciudad", extra_detalle="País", limite=L["entradas"])
    detalle("aparatos", f"Con qué aparato · {la.lower()}", "si entraron desde celular, computadora o tablet.",
            "si casi todo es celular, revisá tus páginas principales desde un teléfono.", "aparato", "Aparato", limite=3, forms=False)
    detalle("visitante", f"Gente nueva o que ya te conocía · {la.lower()}", "si la visita era la primera de esa persona o ya había venido.",
            "si casi todo es gente nueva, sumá motivos para volver (boletín, series de contenido).", "visitante", "Visitante", limite=3, forms=False)
    tabla(k + "eventos", f"Qué hicieron · {la.lower()}",
          ayuda("las acciones registradas en tu web, con su nombre en palabras simples.",
                f"«{la}» contra «{lp}». Las filas de formularios son las que más importan.",
                "si «Empezó a llenar un formulario» sube pero «Envió un formulario» no, el formulario tiene una traba."),
          f"""select {EV} as "Acción",
                     coalesce(sum(case when {act} then conteo end), 0) as "{la}",
                     coalesce(sum(case when {prev} then conteo end), 0) as "{lp}",
                     case when bool_or(es_conversion) then 'Sí' else '' end as "¿Formulario?"
              from {GA}.mart_eventos_diario where {act} or {prev}
              group by 1 having coalesce(sum(case when {act} then conteo end), 0) > 0 order by 2 desc limit {L["eventos"]}""",
          texto=("Acción",))

    nombre = "6. ¿Qué pasó ayer en mi web?" if modo == "ayer" else "7. ¿Cómo fue mi semana en la web?"
    desc = ("El último día: visitas, horarios, origen, páginas y acciones, contra el mismo día de la semana pasada."
            if modo == "ayer" else "Los últimos 7 días comparados con los 7 anteriores.")
    img = "ga06" if modo == "ayer" else "ga07"
    filas = [
        [t(f"![ML DATA · {nombre}]({BRAND}/{img}.png)", 6)],
        [t(guia(f"saber en un minuto qué pasó en tu web {cuando}, sin abrir los otros tableros.",
                "todas las mañanas." if modo == "ayer" else "los lunes, para planificar la semana.",
                ["Mirá los números de arriba: la flecha dice si fue mejor o peor que " + contra + ".",
                 "Ubicá la barra amarilla: la hora con más visitas.",
                 "Recorré las tablas: de dónde vino la gente, qué miró y qué hizo."]), 5)],
        [c("wa_estado" if modo == "ayer" else "ws_estado", 24, 2)],
        [c(k + "visitas", 5, 4), c(k + "personas", 5, 4), c(k + "vistas", 5, 4), c(k + "forms", 5, 4), c(k + "quedan", 4, 4)],
    ]
    if modo == "semana":
        filas += [[seccion("Día por día", "qué días se despegan de la semana anterior.",
                           "anotá qué publicaste o enviaste los días buenos para repetirlo.")],
                  [c(k + "dias", 24, 6)]]
    filas += [
        [seccion("Cuándo llegaron", "la barra amarilla.", "publicá y mandá correos un poco antes de esa hora.")],
        [c(k + "horas", 24, 6)],
        [seccion("De dónde llegaron", "la columna «Dif.» (diferencia) y la de visitas que se quedaron.",
                 "reforzá los caminos que crecen y traen gente que se queda.")],
        [c(k + "canal", 12, alto_tabla(L["canal"])), c(k + "fuente", 12, alto_tabla(L["canal"]))],
        [seccion("Qué miraron", "las páginas de arriba y su tiempo de lectura.",
                 "compartí de nuevo lo que funciona y mejorá las puertas de entrada donde la gente se va rápido.")],
        [c(k + "paginas", 24, alto_tabla(L["paginas"]))],
        [c(k + "entradas", 24, alto_tabla(L["entradas"]))],
        [seccion("Quiénes y qué hicieron", "ciudad, aparato, si eran nuevos y las acciones.",
                 "si los formularios no acompañan a las visitas, revisá el formulario y su llamado.")],
        [c(k + "ciudades", 24, alto_tabla(L["entradas"]))],
        [c(k + "aparatos", 12, alto_tabla(3)), c(k + "visitante", 12, alto_tabla(3))],
        [c(k + "eventos", 24, alto_tabla(L["eventos"]))],
        [t(PIE_WEB, 3)],
    ]
    return nombre, desc, filas


PIE_WEB = ("**Fuente y criterio.** Google Analytics 4 → Airbyte → MotherDuck → dbt (mart_detalle_diario, mart_kpis_diarios). "
           "«Ayer» es el último día completo cargado; GA4 puede ajustar los números de un día durante las 24 h siguientes. "
           "Los totales por ciudad o por tipo de visitante pueden diferir un poco del total de visitas: GA4 los cuenta en informes separados. "
           "El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n**ML DATA** · Transformamos datos en decisiones.")


# ================================================================ Instagram
def instagram(modo):
    d = D_IG
    act, prev, la, lp = ventanas(d, modo)
    k = "ia_" if modo == "ayer" else "is_"
    cuando = "ayer" if modo == "ayer" else "en los últimos 7 días"
    contra = "el mismo día de la semana pasada" if modo == "ayer" else "los 7 días anteriores"
    PD = f"{IG}.mart_ig_perfil_diario"

    if modo == "ayer":
        def kpi(expr, desde=PD, f="fecha"):
            return f"""select {f} as "Día", {expr} as valor from {desde} where {f} in ({d}, {d} - 7) group by 1 order by 1"""
        alcance, nuevos, pubs = kpi("sum(alcance)"), kpi("sum(nuevos_seguidores)"), kpi("sum(publicaciones)")
        seguidores = kpi("max(seguidores)")
        historias = f"""select g.fecha as "Día", count(h.historia_id) as valor
                        from (select unnest([{d} - 7, {d}]) as fecha) g left join {IG}.mart_ig_historias h using (fecha) group by 1 order by 1"""
        web_ig = f"""select g.fecha as "Día", coalesce(sum(t.sesiones), 0) as valor
                     from (select unnest([{d} - 7, {d}]) as fecha) g
                     left join {GA}.fct_trafico_diario t on t.fecha = g.fecha and {FUENTES_IG.replace('fuente', 't.fuente')} group by 1 order by 1"""
    else:
        def periodo(f="fecha"):
            return f"case when {f} > {d} - 7 then {d} else {d} - 7 end"
        def kpi(expr, desde=PD):
            return f"""select {periodo()} as "Día", {expr} as valor from {desde} where fecha between {d} - 13 and {d} group by 1 order by 1"""
        alcance, nuevos, pubs = kpi("sum(alcance)"), kpi("sum(nuevos_seguidores)"), kpi("sum(publicaciones)")
        seguidores = f"""select fecha as "Día", max(seguidores) as valor from {PD} where fecha in ({d}, {d} - 7) group by 1 order by 1"""
        historias = f"""select g.p as "Día", count(h.historia_id) as valor
                        from (select unnest([{d} - 7, {d}]) as p) g
                        left join {IG}.mart_ig_historias h on h.fecha between g.p - 6 and g.p group by 1 order by 1"""
        web_ig = f"""select g.p as "Día", coalesce(sum(t.sesiones), 0) as valor
                     from (select unnest([{d} - 7, {d}]) as p) g
                     left join {GA}.fct_trafico_diario t on t.fecha between g.p - 6 and g.p and {FUENTES_IG.replace('fuente', 't.fuente')}
                     group by 1 order by 1"""
    for clave, nombre, sql, mide in (
            ("alcance", "Cuentas alcanzadas", alcance, f"cuántas cuentas vieron algo tuyo {cuando} (publicaciones, reels o historias)."),
            ("nuevos", "Nuevos seguidores", nuevos, f"cuántas cuentas empezaron a seguirte {cuando}."),
            ("seguidores", "Seguidores en total", seguidores, "cuántos seguidores tenía el perfil al final del período."),
            ("pubs", "Publicaciones", pubs, f"cuántas publicaciones y reels subiste {cuando}."),
            ("nhist", "Historias", historias, f"cuántas historias subiste {cuando}."),
            ("web", "Visitas a la web desde Instagram", web_ig, f"cuántas visitas llegaron a mldata.com.py desde Instagram {cuando}.")):
        comparado(k + clave, nombre, ayuda(mide, f"la flecha compara con {contra}. Sin flecha = no hay dato de esa fecha todavía.",
                                           "con números chicos, una diferencia de 1 o 2 no es una tendencia."),
                  sql.replace(" as valor", f' as "{nombre}"'), nombre)

    if modo == "semana":
        at.destacado(k + "dias", "Cuentas alcanzadas por día",
                     ayuda("cuántas cuentas alcanzó el perfil cada uno de los últimos 7 días.",
                           "la barra amarilla es el mejor día.", "mirá qué publicaste ese día (tabla de abajo) y repetí la idea."),
                     f"""with x as (select fecha, coalesce(alcance, 0) as a from {PD} where fecha between {d} - 6 and {d})
                         select {DIAS_CORTO.format('fecha')} as "Día",
                                case when a = (select max(a) from x) and a > 0 then a end as "Mejor día",
                                case when a = (select max(a) from x) and a > 0 then null else a end as "Cuentas alcanzadas"
                         from x order by fecha""", "Día", "Mejor día", "Cuentas alcanzadas", display="bar")

    tabla(k + "posts", f"Lo que publicaste · {la.lower()}",
          ayuda(f"cada publicación o reel que subiste {cuando}, con sus resultados hasta hoy.",
                "las publicaciones siguen sumando alcance varios días: las más nuevas todavía están creciendo.",
                "si una funciona mejor que el resto, hacé una segunda parte."),
          f"""select * exclude (orden) from (
              select publicado_en as orden, strftime(publicado_en, '%d/%m %H:%M') as "Publicada", formato as "Formato", titulo as "Texto",
                     alcance as "Alcance", interacciones as "Interacciones", seguimientos as "Seguidores",
                     diagnostico as "Cómo va", enlace as "Ver"
              from {IG}.mart_ig_publicaciones where {act}
              union all select null, null, null, 'No hubo publicaciones en este período', null, null, null, null, null
              where not exists (select 1 from {IG}.mart_ig_publicaciones where {act})
              ) order by orden desc nulls last""",
          enlaces=("Ver",), texto=("Texto",),
          **{"table.column_widths": [105, 100, 320, 95, 125, 115, 140, 60]})
    tabla(k + "historias", f"Historias · {la.lower()}",
          ayuda(f"cada historia que subiste {cuando} y cuántas cuentas la vieron.",
                "las respuestas y las visitas al perfil muestran interés real.", "repetí el tipo de historia que más respuestas trajo."),
          f"""select * exclude (orden) from (
              select publicado_en as orden, strftime(publicado_en, '%d/%m %H:%M') as "Publicada",
                     case upper(tipo) when 'IMAGE' then 'Imagen' when 'VIDEO' then 'Video' else tipo end as "Tipo",
                     alcance as "Alcance",
                     respuestas as "Respuestas", visitas_perfil as "Visitas al perfil", seguimientos as "Seguidores",
                     enlace as "Ver"
              from {IG}.mart_ig_historias where {act}
              union all select null, null, 'No hubo historias en este período', null, null, null, null, null
              where not exists (select 1 from {IG}.mart_ig_historias where {act})
              ) order by orden desc nulls last""", enlaces=("Ver",))
    tabla(k + "suman", f"Qué publicaciones sumaron alcance · {la.lower()}",
          ayuda(f"cuántas cuentas nuevas sumó cada publicación (de cualquier fecha) {cuando}, según las fotos diarias del perfil.",
                "una publicación vieja que sigue sumando es contenido que la gente busca o comparte.",
                "volvé a compartir en historias las que siguen sumando."),
          f"""select strftime(p.publicado_en, '%d/%m') as "Publicada el", p.formato as "Formato", p.titulo as "Texto",
                     sum(e.alcance_ganado) as "Alcance sumado", max(e.alcance) as "Alcance total", p.enlace as "Ver"
              from {IG}.mart_ig_evolucion e join {IG}.mart_ig_publicaciones p using (publicacion_id)
              where {ventanas(d, modo, 'e.fecha_foto')[0]} and e.alcance_ganado > 0
              group by p.publicado_en, p.formato, p.titulo, p.enlace order by 4 desc limit 6""",
          enlaces=("Ver",), texto=("Texto",), **{"table.column_widths": [115, 100, 430, 140, 130, 60]})

    nombre = "07 - Instagram · ¿Qué pasó ayer?" if modo == "ayer" else "08 - Instagram · Últimos 7 días"
    desc = ("El último día: alcance, seguidores, publicaciones e historias." if modo == "ayer"
            else "Los últimos 7 días comparados con los 7 anteriores.")
    img = "ig07" if modo == "ayer" else "ig08"
    filas = [
        [t(f"![ML DATA · Instagram]({BRAND}/{img}.png)", 6)],
        [t(guia(f"saber en un minuto cómo le fue al perfil {cuando}.",
                "todas las mañanas." if modo == "ayer" else "los lunes, para planificar la semana.",
                ["Mirá los números de arriba: la flecha dice si fue mejor o peor que " + contra + ".",
                 "Revisá lo que publicaste y cómo va cada pieza.",
                 "Mirá qué publicaciones siguen sumando alcance y volvé a compartirlas."]), 5)],
        [c("ia_estado" if modo == "ayer" else "is_estado", 24, 2)],
        [c(k + "alcance", 8, 4), c(k + "nuevos", 8, 4), c(k + "seguidores", 8, 4)],
        [c(k + "pubs", 8, 4), c(k + "nhist", 8, 4), c(k + "web", 8, 4)],
    ]
    if modo == "semana":
        filas += [[seccion("Día por día", "la barra amarilla: el mejor día de la semana.",
                           "buscá qué publicaste ese día en la tabla de abajo.")],
                  [c(k + "dias", 24, 6)]]
    filas += [
        [seccion("Lo que publicaste", "la columna «Cómo va» y los seguidores que trajo cada pieza.",
                 "hacé una segunda parte de lo que funcionó; lo «muy reciente» todavía está creciendo.")],
        [c(k + "posts", 24, alto_tabla(4 if modo == "ayer" else 9))],
        [c(k + "historias", 24, alto_tabla(3 if modo == "ayer" else 7))],
        [seccion("Lo que siguió sumando", "publicaciones de otras fechas que sumaron alcance en el período.",
                 "compartilas de nuevo en historias.")],
        [c(k + "suman", 24, alto_tabla(9))],
        [t(PIE_IG, 3)],
    ]
    return nombre, desc, filas


PIE_IG = ("**Fuente y criterio.** Instagram Graph API y Google Analytics 4 → Airbyte → MotherDuck → dbt. «Ayer» es el último día completo; "
          "Instagram puede completar el alcance de un día durante las 24-48 h siguientes, así que el número de ayer puede subir. "
          "«Alcance sumado» sale de comparar las fotos diarias de cada publicación. Visitas desde Instagram = fuentes «ig», «l.instagram.com» e «instagram.com». "
          "El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n**ML DATA** · Transformamos datos en decisiones.")

estado("wa_estado", D_GA, "web", "último día cargado de Google Analytics")
estado("ia_estado", D_IG, "Instagram", "Instagram puede seguir sumando alcance a ese día")


def estado7(key, d, fuente):
    card(key, f"Qué días estás viendo · {fuente}",
         ayuda("qué 7 días se muestran y con cuáles se comparan.",
               "terminan en el último día completo con datos.", "si faltan días recientes, revisá «Salud de los datos»."),
         "scalar", f"""select 'Del ' || {DIAS_CORTO.format(d + ' - 6')} || ' al ' || {DIAS_CORTO.format(d)}
                       || ', comparado con la semana anterior (' || strftime({d} - 13, '%d/%m') || ' al ' || strftime({d} - 7, '%d/%m') || ')'
                       as valor""")


estado7("ws_estado", D_GA, "web")
estado7("is_estado", D_IG, "Instagram")

# ================================================================ navegación
NAV_MARCA = "**Tableros de "
CORTOS = {
    "Google Analytics": ("la web", {1: "Resumen", 2: "De dónde llegan", 3: "Contenido", 4: "Quién visita", 5: "Qué hacen y vuelven",
                                    6: "Ayer", 7: "Últimos 7 días"}),
    "Instagram": ("Instagram", {1: "Resumen y plan", 2: "Contenido", 3: "Cuándo publicar", 4: "Seguidores", 5: "Historias",
                                6: "Instagram → web", 7: "Ayer", 8: "Últimos 7 días"}),
    "Instagram + web": ("Instagram + web", {1: "El día y una semana antes"}),
}


def primer_tablero(parte):
    col = coleccion(parte)
    return min(tableros(col["id"]), key=lambda x: numero(x["name"]) or 99)["id"] if col else None


def barra(area, actual):
    titulo, cortos = CORTOS[area]
    col = coleccion(area)
    enlaces = []
    for d in sorted(tableros(col["id"]), key=lambda x: numero(x["name"]) or 99):
        etiqueta = cortos.get(numero(d["name"]), d["name"])
        enlaces.append(f"**▸ {etiqueta}**" if d["id"] == actual else f"[{etiqueta}](/dashboard/{d['id']})")
    otros = [("la web", "Google Analytics"), ("Instagram", "Instagram"), ("Instagram + web", "Instagram + web"),
             ("Salud de los datos", "Salud de los datos")]
    ir = [f"[{n}](/dashboard/{primer_tablero(p)})" for n, p in otros if n != titulo and primer_tablero(p)]
    return f"{NAV_MARCA}{titulo}:** " + " · ".join(enlaces) + "   |   Ir a: " + " · ".join(ir)


def poner_barra(dash_id, texto):
    dash = mb.api("GET", f"/api/dashboard/{dash_id}")
    actuales = dash["dashcards"]
    nav = [x for x in actuales if (texto_de(x) or "").startswith(NAV_MARCA)]
    if nav and nav[0]["visualization_settings"]["text"] == texto:
        return False
    respaldar(dash)
    if nav:
        nav[0]["visualization_settings"]["text"] = texto
    else:
        for x in actuales:
            x["row"] += 2
        actuales.append({"id": -1, "card_id": None, "row": 0, "col": 0, "size_x": 24, "size_y": 2, "parameter_mappings": [],
                         "visualization_settings": {"virtual_card": {"name": None, "display": "text", "visualization_settings": {},
                                                                     "dataset_query": {}, "archived": False},
                                                    "text": texto, "dashcard.background": True}})
    antes = sorted(x["card_id"] for x in actuales if x.get("card_id"))
    mb.api("PUT", f"/api/dashboard/{dash_id}", {"dashcards": [{k_: x[k_] for k_ in CAMPOS if k_ in x} for x in actuales]})
    despues = sorted(x["card_id"] for x in mb.api("GET", f"/api/dashboard/{dash_id}")["dashcards"] if x.get("card_id"))
    assert antes == despues, f"cambiaron las tarjetas del tablero {dash_id}"
    return True


def navegacion():
    for area in CORTOS:
        col = coleccion(area)
        for d in tableros(col["id"]):
            cambio = poner_barra(d["id"], barra(area, d["id"]))
            print(f"  {'barra actualizada' if cambio else 'barra al día     '}: {d['name']}")
    salud = primer_tablero("Salud de los datos")
    texto = (f"{NAV_MARCA}control:** **▸ Salud de los datos**   |   Ir a: [la web](/dashboard/{primer_tablero('Google Analytics')})"
             f" · [Instagram](/dashboard/{primer_tablero('Instagram')})"
             f" · [Instagram + web](/dashboard/{primer_tablero('Instagram + web')})")
    print(f"  {'barra actualizada' if poner_barra(salud, texto) else 'barra al día     '}: Salud de los datos")


def main():
    if "--solo-nav" not in sys.argv:
        db_ids, creadas = bases(), {}
        for area, (nombre, desc, filas) in [("Google Analytics", web("ayer")), ("Google Analytics", web("semana")),
                                             ("Instagram", instagram("ayer")), ("Instagram", instagram("semana"))]:
            col = coleccion(area)
            existente = next((d for d in tableros(col["id"]) if d["name"] == nombre), None)
            if existente and "--rehacer" not in sys.argv:
                print(f"ya existe: {nombre}")
                continue
            if existente:   # misma dirección; las tarjetas viejas van al archivo de Metabase
                dash_id = existente["id"]
                viejo = mb.api("GET", f"/api/dashboard/{dash_id}")
                respaldar(viejo)
                for x in viejo["dashcards"]:
                    if x.get("card_id"):
                        mb.api("PUT", f"/api/card/{x['card_id']}", {"archived": True}, fatal=False)
            else:
                dash_id = mb.api("POST", "/api/dashboard", {"name": nombre, "description": desc, "collection_id": col["id"]})["id"]
            nuevas, _ = dashcards(filas, 0, col["id"], db_ids, creadas)
            mb.api("PUT", f"/api/dashboard/{dash_id}", {"dashcards": nuevas})
            print(f"tablero nuevo: {nombre}  /dashboard/{dash_id}")
        malas = 0
        for key, cid in creadas.items():
            r = mb.api("POST", f"/api/card/{cid}/query", {}, fatal=False)
            if r.get("status") != "completed" or r.get("error"):
                malas += 1
                print(f"  FALLA {key}: {str(r.get('error'))[:300]}")
            else:
                filas_ = r["data"]["rows"]
                print(f"  ok {key:16s} {filas_[-1] if CARDS[key]['display'] in ('scalar', 'smartscalar') and filas_ else f'{len(filas_)} filas'}")
        print("TARJETAS NUEVAS:", len(creadas), "· CON ERROR:", malas)
    navegacion()


if __name__ == "__main__":
    main()
