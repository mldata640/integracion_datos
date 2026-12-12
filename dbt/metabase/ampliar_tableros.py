#!/usr/bin/env python3
"""Agrega tarjetas nuevas a los tableros que ya están en Metabase y crea el tablero «Salud de los datos».

    python3 metabase/ampliar_tableros.py

Trabaja EN EL LUGAR: no recrea colecciones ni tableros, así que conserva los nombres, las direcciones y los
ajustes hechos a mano. Antes de tocar un tablero guarda una copia en metabase/backup/. Es idempotente: si una
sección ya está (se reconoce por el nombre de su primera tarjeta), no la repite.

Línea gráfica (Manual de identidad ML DATA v1.2): azul señal = el dato; amarillo = lo que lleva a la decisión,
una vez por tarjeta; índigo y cielo para categorías; verde y rojo solo como estado. Textos con voseo, sin
exclamaciones y «ML DATA» en dos palabras. Toma METABASE_API_KEY del entorno o de dbt/.env.
"""
import json, os, re, time

AQUI = os.path.dirname(os.path.abspath(__file__))
if "METABASE_API_KEY" not in os.environ:
    with open(os.path.join(AQUI, "..", ".env")) as f:
        for linea in f:
            if linea.startswith("METABASE_API_KEY="):
                os.environ["METABASE_API_KEY"] = linea.split("=", 1)[1].strip().strip("\"'")

import build_dashboards as mb
from build_dashboards import pct

BRAND_URL = os.environ.get("BRAND_URL", "/brand")
AZUL, INDIGO, CIELO, AMARILLO = "#3d6bff", "#2b2a8c", "#c9d6f7", "#ffb020"
EXITO, ERROR = "#3ddc97", "#ff5a63"

GA, IG, DR, S = "analytics_ga4_marts", "analytics_instagram_marts", "analytics_drive_marts", "analytics_salud"
R_GA = f"(select fecha_ref from {GA}.mart_fecha_ref)"
R_IG = f"(select fecha_ref from {IG}.mart_ig_fecha_ref)"
FUENTES_IG = "(fuente in ('ig', 'l.instagram.com', 'instagram.com') or fuente like '%instagram%')"


def local(col):
    """Marca de tiempo UTC (sin zona) a hora de Paraguay."""
    return f"timezone('America/Asuncion', timezone('UTC', {col}))"


def hace(horas):
    return (f"case when {horas} < 1 then 'menos de 1 h' when {horas} < 48 then cast(round({horas}) as integer) || ' h' "
            f"else cast(round({horas} / 24) as integer) || ' días' end")


def ayuda(mide, leer, hacer):
    return f"QUÉ MIDE: {mide} CÓMO LEERLO: {leer} QUÉ HACER: {hacer}"


# ---------------------------------------------------------------- tarjetas
CARDS = {}   # clave -> dict(name, desc, display, sql, settings, db)


def card(key, name, desc, display, sql, db="web", **settings):
    CARDS[key] = dict(name=name, desc=desc, display=display, sql=" ".join(sql.split()), settings=settings, db=db)


def tabla(key, name, desc, sql, porcentajes=(), dec=1, enlaces=(), texto=(), db="web", **extra):
    cs = pct(*porcentajes, dec=dec) if porcentajes else {}
    for c in enlaces:
        cs[f'["name","{c}"]'] = {"view_as": "link", "link_text": "Abrir"}
    for c in texto:
        cs[f'["name","{c}"]'] = {"text_wrapping": True}
    card(key, name, desc, "table", sql, db=db, **{"column_settings": cs, **extra})


def barras(key, name, desc, sql, dim, metrica, display="bar", db="web", porcentaje=False, **extra):
    s = {"graph.dimensions": [dim], "graph.metrics": [metrica], "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
         "series_settings": {metrica: {"color": AZUL}}}
    if porcentaje:
        s["column_settings"] = pct(metrica, dec=0)
    s.update(extra)
    card(key, name, desc, display, sql, db=db, **s)


def destacado(key, name, desc, sql, dim, clave, resto, display="row", db="web", **extra):
    """Una categoría en amarillo (columna `clave`) y las demás en azul señal (columna `resto`)."""
    s = {"graph.dimensions": [dim], "graph.metrics": [clave, resto], "stackable.stack_type": "stacked",
         "graph.show_values": True, "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
         "series_settings": {clave: {"color": AMARILLO}, resto: {"color": AZUL}}}
    s.update(extra)
    card(key, name, desc, display, sql, db=db, **s)


def escalar(key, name, desc, sql, porcentaje=False, db="web"):
    card(key, name, desc, "scalar", sql, db=db, **({"column_settings": pct("valor", dec=0)} if porcentaje else {}))


# ================================================================ salud de los datos
ULTIMO_ESTADO = f"""
    with u as (select * from {S}.estado_fuentes
               qualify row_number() over (partition by fuente, tabla order by registrado_en desc) = 1),
    t as (select *, date_diff('minute', ultima_carga, timezone('UTC', now())) / 60.0 as horas from u)"""
ULTIMOS_TESTS = f"""
    c as (select area, corrida_id, max(corrida_en) as en from {S}.resultados_dbt where tipo = 'test' group by 1, 2
          qualify row_number() over (partition by area order by en desc) = 1),
    r as (select x.* from {S}.resultados_dbt x join c using (area, corrida_id) where x.tipo = 'test')"""
ORDEN_AREA = "case area when 'Web' then 1 when 'Instagram' then 2 else 3 end"
ESTADO = """case when max(horas - error_horas) > 0 then 'Cortada: revisá Airbyte'
                 when max(horas - aviso_horas) > 0 then 'Atrasada' else 'Al día' end"""


def colores_estado(columna):
    return [{"columns": [columna], "type": "single", "operator": "=", "value": v, "color": col, "highlight_row": False}
            for v, col in (("Al día", EXITO), ("Todo bien", EXITO), ("Atrasada", AMARILLO), ("Con avisos", AMARILLO),
                           ("Cortada: revisá Airbyte", ERROR), ("Hay que revisar", ERROR))]


tabla("s_estado", "¿Llegaron los datos a tiempo?",
      ayuda("cuánto hace que Airbyte cargó cada fuente, según la tabla más atrasada de cada una.",
            "«Atrasada» pasó el umbral de aviso (36 h; 26 h en Instagram). «Cortada» lleva más de 72 h sin cargar.",
            "si no dice «Al día», abrí Airbyte y revisá la última sincronización de esa conexión."),
      f"""{ULTIMO_ESTADO}
          select area as "Fuente", {ESTADO} as "Estado",
                 {hace('max(horas)')} as "Cargó hace",
                 arg_max(tabla, horas) as "Tabla más atrasada", count(*) as "Tablas revisadas",
                 strftime({local('max(registrado_en)')}, '%d/%m %H:%M') as "Revisado el"
          from t group by area order by {ORDEN_AREA}""",
      **{"table.column_formatting": colores_estado("Estado")})
tabla("s_tests", "¿Pasaron los controles?",
      ayuda("el resultado de la última revisión automática de cada área (dbt).",
            "cada control prueba una regla: sin repetidos, sin datos faltantes, totales que cuadran, números en rango.",
            "si algo falla, mirá «Qué revisar» antes de usar los números de esa área."),
      f"""with {ULTIMOS_TESTS.strip()},
          m as (select area, max(corrida_en) as en from {S}.resultados_dbt where tipo = 'model' and estado = 'success' group by 1)
          select r.area as "Área", strftime({local('any_value(c.en)')}, '%d/%m %H:%M') as "Revisado el",
                 coalesce(strftime({local('any_value(m.en)')}, '%d/%m %H:%M'), 'Sin registro aún') as "Tableros recalculados el",
                 count(*) filter (where estado = 'pass') as "Pasan", count(*) filter (where estado = 'warn') as "Avisos",
                 count(*) filter (where estado in ('fail', 'error')) as "Fallan",
                 case when count(*) filter (where estado in ('fail', 'error')) > 0 then 'Hay que revisar'
                      when count(*) filter (where estado = 'warn') > 0 then 'Con avisos' else 'Todo bien' end as "Resultado"
          from r join c using (area) left join m using (area) group by r.area order by {ORDEN_AREA.replace('area', 'r.area')}""",
      **{"table.column_formatting": colores_estado("Resultado")})
QUE_REVISA = """case when nodo like '%unique%' then 'Filas repetidas: un número puede estar inflado'
                     when nodo like 'not_null%' then 'Faltan datos en una columna clave'
                     when nodo like 'accepted_values%' then 'Apareció una etiqueta que el tablero no conoce'
                     when nodo like 'relationships%' then 'Algo apunta a un elemento que no existe'
                     when nodo like '%recency%' then 'Los datos dejaron de llegar'
                     when nodo like '%cuadran%' then 'Los totales no coinciden entre tableros'
                     when nodo like '%between%' or nodo like '%sum_to_be%' then 'Un número fuera de rango'
                     when nodo like '%row_count%' then 'Una tabla quedó vacía o con filas de más'
                     else 'Regla propia del área' end"""
tabla("s_problemas", "Qué revisar",
      ayuda("los controles que fallaron o avisaron en la última revisión.", "«Qué significa» traduce la regla; «Detalle» es el mensaje técnico.",
            "pasáselo a quien mantiene los datos. Hasta que se resuelva, tomá con cuidado los números de esa área."),
      f"""with {ULTIMOS_TESTS.strip()},
          p as (select area, case estado when 'warn' then 'Aviso' else 'Falla' end as gravedad, {QUE_REVISA} as significa,
                       nodo, fallas, mensaje from r where estado in ('warn', 'fail', 'error'))
          select area as "Área", gravedad as "Gravedad", significa as "Qué significa", nodo as "Control",
                 fallas as "Filas con problema", mensaje as "Detalle" from p
          union all
          select 'Todas', 'Ninguna', 'Todos los controles pasaron en la última revisión', null, null, null
          where not exists (select 1 from p)
          order by 1, 2""", texto=("Qué significa", "Detalle"),
      **{"table.column_widths": [100, 90, 300, 260, 120, 300]})
card("s_cargas", "Filas que cargó Airbyte por día · 30 días",
     ayuda("cuántas filas nuevas llegaron cada día, por fuente.", "una fuente que desaparece unos días es una carga que se cortó.",
           "si una barra falta o cae a casi nada, revisá esa conexión en Airbyte."),
     "bar", f"""select dia as "Día", area as "Fuente", sum(filas) as "Filas" from {S}.cargas_diarias
                where dia > current_date - 30 group by 1, 2 order by 1""",
     **{"graph.dimensions": ["Día", "Fuente"], "graph.metrics": ["Filas"], "stackable.stack_type": "stacked",
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Web": {"color": AZUL}, "Instagram": {"color": INDIGO}, "Drive": {"color": CIELO}}})
tabla("s_tablas", "Detalle por tabla",
      ayuda("la última carga de cada tabla de Airbyte y los umbrales que usa el control.", "Instagram tiene umbral más corto: se sincroniza cada 12 h.",
            "si una sola tabla está atrasada, el problema es ese stream, no toda la conexión."),
      f"""{ULTIMO_ESTADO}
          select area as "Fuente", tabla as "Tabla", strftime({local('ultima_carga')}, '%d/%m %H:%M') as "Última carga",
                 {hace('horas')} as "Hace", filas as "Filas en total",
                 case when horas > error_horas then 'Cortada: revisá Airbyte' when horas > aviso_horas then 'Atrasada' else 'Al día' end as "Estado",
                 cast(aviso_horas as integer) || ' h / ' || cast(error_horas as integer) || ' h' as "Aviso / corte"
          from t order by {ORDEN_AREA}, horas desc""",
      **{"table.column_formatting": colores_estado("Estado")})


def indicador(key, area):
    escalar(key, f"Estado de los datos · {area}",
            ayuda(f"si los datos de {area} llegaron a tiempo y si pasaron los controles automáticos.",
                  "«Datos al día» = Airbyte cargó dentro del plazo. Hacé clic para ver el detalle.",
                  "si dice «atrasada» o «cortada», no uses estos números para decidir hasta revisarlo."),
            f"""{ULTIMO_ESTADO},
                e as (select max(horas - error_horas) as sobre_corte, max(horas - aviso_horas) as sobre_aviso, max(horas) as h
                      from t where area = '{area}'),
                {ULTIMOS_TESTS.strip()},
                k as (select count(*) filter (where estado = 'pass') as bien, count(*) as total from r where area = '{area}')
                select case when sobre_corte > 0 then 'Carga cortada' when sobre_aviso > 0 then 'Carga atrasada' else 'Datos al día' end
                       || ' · cargados hace ' || {hace('h')} || ' · ' || bien || ' de ' || total || ' controles bien' as valor
                from e, k""")


indicador("e_web", "Web")
indicador("e_ig", "Instagram")
indicador("e_drive", "Drive")

# ================================================================ web (GA4)
tabla("g_picos", "¿De dónde vino cada pico?",
      ayuda("para cada día fuera de lo normal, la fuente que trajo más visitas ese día.",
            "si una sola fuente explica más de la mitad, el pico tiene una causa concreta.",
            "buscá qué publicaste o quién te enlazó ese día y repetilo."),
      f"""with p as (select fecha, sesiones, base_28d, anomalia from {GA}.mart_kpis_diarios where anomalia is not null order by fecha desc limit 12),
          f as (select fecha, fuente || ' / ' || medio as origen, sum(sesiones) as s from {GA}.fct_trafico_diario
                where fecha in (select fecha from p) group by 1, 2),
          t as (select *, s / sum(s) over (partition by fecha) as parte, row_number() over (partition by fecha order by s desc) as n from f)
          select strftime(p.fecha, '%d/%m/%y') as "Día", case p.anomalia when 'pico' then 'Subió' else 'Bajó' end as "Qué pasó",
                 p.sesiones as "Visitas", cast(round(p.base_28d) as integer) as "Lo normal",
                 t.origen as "De dónde vino la mayoría", t.parte as "Parte de las visitas"
          from p join t on t.fecha = p.fecha and t.n = 1 order by p.fecha desc""",
      porcentajes=("Parte de las visitas",), dec=0)
escalar("g_ia_90", "Visitas desde IA (90 días)",
        ayuda("visitas que llegaron desde ChatGPT, Perplexity, Gemini y similares.", "es un canal nuevo: cualquier número mayor a cero ya es una señal.",
              "si crece, revisá qué páginas te citan y escribí más contenido que responda preguntas concretas."),
        f"select coalesce(sum(sesiones), 0) as valor from {GA}.fct_trafico_diario where canal = 'IA / Asistentes' and fecha > {R_GA} - 90")
escalar("g_ia_parte", "% desde IA (90 días)",
        ayuda("qué porcentaje de todas tus visitas vino de un asistente de IA.", "compará con el mes anterior más que con otros canales.",
              "si sube, cuidá que las páginas que te citan estén actualizadas."),
        f"""select sum(sesiones) filter (where canal = 'IA / Asistentes') / nullif(sum(sesiones), 0) as valor
            from {GA}.fct_trafico_diario where fecha > {R_GA} - 90""", porcentaje=True)
barras("g_ia_mes", "Visitas desde asistentes de IA, mes a mes",
       ayuda("visitas por mes que llegaron desde un asistente de IA (12 meses).", "los meses sin barra no tuvieron ninguna.",
             "usalo para ver si tu contenido empieza a aparecer en las respuestas de la IA."),
       f"""with meses as (select distinct mes from {GA}.mart_canales_mensual where mes >= date_trunc('month', {R_GA}) - interval 11 month)
           select meses.mes as "Mes", coalesce(c.sesiones, 0) as "Visitas desde IA"
           from meses left join {GA}.mart_canales_mensual c on c.mes = meses.mes and c.canal = 'IA / Asistentes' order by 1""",
       "Mes", "Visitas desde IA")
tabla("g_ia_fuentes", "Qué asistentes de IA te mandan visitas · 12 meses",
      ayuda("cada asistente de IA con sus visitas y cuántas se quedaron.", "«Primera vez» muestra desde cuándo te cita.",
            "si uno solo concentra todo, probá preguntarle por tu tema y fijate qué página tuya recomienda."),
      f"""select fuente as "Asistente", sum(sesiones) as "Visitas", sum(sesiones_engagement) / nullif(sum(sesiones), 0) as "Se quedaron",
                 strftime(min(fecha), '%d/%m/%y') as "Primera vez", strftime(max(fecha), '%d/%m/%y') as "Última vez"
          from {GA}.fct_trafico_diario where canal = 'IA / Asistentes' and fecha > {R_GA} - 365 group by 1 order by 2 desc""",
      porcentajes=("Se quedaron",), dec=0)
tabla("g_dominios", "¿Por qué dirección entra la gente? · 6 meses",
      ayuda("vistas de página según la dirección con la que se abrió tu web.",
            "lo sano es que casi todo entre por mldata.com.py. La IP del servidor o «www» por separado son la misma web en otra dirección.",
            "pedí a quien administra el sitio una redirección 301 de todas las variantes a mldata.com.py."),
      f"""select host as "Dirección", any_value(tipo) as "Qué es", sum(vistas) as "Vistas", max(paginas) as "Páginas distintas (máx. por mes)",
                 sum(vistas) / sum(sum(vistas)) over () as "Parte de las vistas",
                 case any_value(tipo) when 'Dominio principal' then 'Todo bien'
                      when 'Variante del dominio' then 'Redirigí a mldata.com.py'
                      when 'Dirección IP del servidor' then 'Bloqueá el acceso por IP o redirigilo al dominio'
                      else 'Revisá si alguien copió tu código de medición' end as "Qué hacer"
          from {GA}.mart_dominios_mensual where mes >= date_trunc('month', {R_GA}) - interval 5 month
          group by 1 order by 3 desc""", porcentajes=("Parte de las vistas",), dec=1, texto=("Qué hacer",))
barras("g_dominios_mes", "Vistas que no entraron por mldata.com.py, mes a mes",
       ayuda("qué parte de las vistas llegó por otra dirección (IP o «www»).", "debería tender a cero.",
             "después de la redirección, esta línea tiene que caer y quedarse abajo."),
       f"""select mes as "Mes", coalesce(sum(participacion) filter (where tipo <> 'Dominio principal'), 0) as "Fuera del dominio principal"
           from {GA}.mart_dominios_mensual where mes >= date_trunc('month', {R_GA}) - interval 11 month group by 1 order by 1""",
       "Mes", "Fuera del dominio principal", display="line", porcentaje=True)


# ---- reportes personalizados de GA4 (activos desde el 04/12/2026)
LANDING_DIAG = """case diagnostico when 'FUGA: revisar' then 'Se van rápido: revisá lo que ven al llegar'
    when 'Convierte bien: dirigir más tráfico' then 'Convierte: mandale más tráfico'
    when 'Retiene bien: dirigir más tráfico' then 'Retiene bien: mandale más tráfico' else 'Normal' end"""
tabla("g_landing", "Páginas de entrada: cuáles retienen y cuáles pierden gente · 30 días",
      ayuda("la primera página que vio cada visita, con cuántas se quedaron.",
            "solo aparecen las que recibieron 30 visitas o más. «(sin dato)» son visitas en las que GA4 no registró ninguna página.",
            "arreglá primero las que dicen «Se van rápido»: título, primera pantalla y velocidad de carga."),
      f"""select landing as "Página de entrada", canal_principal as "Canal principal", sesiones as "Visitas",
                 tasa_engagement as "Se quedaron", {LANDING_DIAG} as "Qué hacer"
          from {GA}.mart_landing_efectividad order by sesiones desc""",
      porcentajes=("Se quedaron",), dec=0, texto=("Qué hacer",), **{"table.column_formatting": [
          {"columns": ["Qué hacer"], "type": "single", "operator": "contains", "value": "Se van rápido", "color": AMARILLO, "highlight_row": False}]})
DIAS_GA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
_cols = ", ".join(f'round(avg(sesiones_prom) filter (where dia_semana = \'{d}\'), 1) as "{d}"' for d in DIAS_GA)
tabla("g_horario", "¿Qué día y a qué hora llega más gente?",
      ayuda("visitas promedio por día de la semana y hora (la zona horaria de tu propiedad de GA4), con toda la historia.",
            "más azul = más visitas. Sirve para elegir cuándo publicar o mandar un correo.",
            "programá tus publicaciones y envíos una hora antes del bloque más intenso."),
      f'select hora as "Hora", {_cols} from {GA}.mart_horario_heatmap group by 1 order by 1',
      **{"table.column_formatting": [{"columns": DIAS_GA, "type": "range", "colors": ["#ffffff", AZUL]}]})
escalar("g_recurrentes", "Visitas de gente que vuelve · 3 meses",
        ayuda("qué parte de las visitas es de personas que ya habían entrado antes.",
              "un sitio que solo atrae gente nueva depende de publicar sin parar; uno con gente que vuelve tiene audiencia propia.",
              "si es bajo, sumá un motivo para volver: boletín, serie de artículos o recurso actualizado."),
        f"""select sum(sesiones) filter (where tipo_usuario = 'recurrente') / nullif(sum(sesiones), 0) as valor
            from {GA}.mart_nuevos_vs_recurrentes where mes >= date_trunc('month', {R_GA}) - interval 2 month""", porcentaje=True)
card("g_nuevos_mes", "Gente nueva y gente que vuelve, mes a mes",
     ayuda("visitas de cada mes según si la persona era nueva o ya había venido.", "«Sin dato» son visitas que GA4 no pudo clasificar.",
           "lo sano es que la franja de los que vuelven crezca con el tiempo."),
     "bar", f"""select mes as "Mes", case tipo_usuario when 'nuevo' then 'Nuevos' when 'recurrente' then 'Vuelven' else 'Sin dato' end as "Tipo",
                       sesiones as "Visitas" from {GA}.mart_nuevos_vs_recurrentes
                where mes >= date_trunc('month', {R_GA}) - interval 11 month order by 1""",
     **{"graph.dimensions": ["Mes", "Tipo"], "graph.metrics": ["Visitas"], "stackable.stack_type": "stacked",
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Nuevos": {"color": AZUL}, "Vuelven": {"color": INDIGO}, "Sin dato": {"color": CIELO}}})
card("g_wau_mau", "Personas activas en la última semana y en el último mes",
     ayuda("cuántas personas distintas entraron en los últimos 7 días (WAU) y en los últimos 28 (MAU), día por día.",
           "es tu audiencia real, sin contar dos veces a quien vuelve.", "si la línea de 28 días crece, tu web gana público aunque haya días flojos."),
     "line", f"""select fecha as "Fecha", wau as "Últimos 7 días", mau as "Últimos 28 días" from {GA}.mart_actividad_usuarios
                 where fecha > {R_GA} - 180 and mau is not null order by 1""",
     **{"graph.dimensions": ["Fecha"], "graph.metrics": ["Últimos 7 días", "Últimos 28 días"],
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Últimos 7 días": {"color": AZUL, "line.marker_enabled": False},
                            "Últimos 28 días": {"color": INDIGO, "line.marker_enabled": False}}})
escalar("g_fidelidad", "Fidelidad: de cada 100 del mes, cuántos entran en un día · 30 días",
        ayuda("personas activas por día sobre personas activas en 28 días (DAU/MAU).",
              "en sitios de contenido es normal entre 5 % y 15 %; más alto = la gente vuelve seguido.",
              "si baja, revisá cada cuánto publicás y si avisás cuando hay algo nuevo."),
        f"select avg(stickiness_dau_mau) as valor from {GA}.mart_actividad_usuarios where fecha > {R_GA} - 30", porcentaje=True)

# ================================================================ instagram
tabla("i_seguidores", "Las publicaciones que más seguidores trajeron · 365 días",
      ayuda("seguidores nuevos y visitas al perfil que generó cada pieza.",
            "«Por cada 1.000 alcanzados» permite comparar piezas grandes con chicas. Instagram solo informa esto en las piezas recientes.",
            "estas son tus piezas que convierten: repetí su tema y su llamado a seguirte."),
      f"""select strftime(fecha, '%d/%m/%y') as "Fecha", formato as "Formato", titulo as "Texto", alcance as "Alcance",
                 visitas_perfil as "Visitas al perfil", seguimientos as "Seguidores nuevos",
                 round(1000.0 * seguimientos / nullif(alcance, 0), 1) as "Por cada 1.000 alcanzados", enlace as "Ver"
          from {IG}.mart_ig_publicaciones where seguimientos is not null and fecha > {R_IG} - 365
          order by seguimientos desc, visitas_perfil desc limit 15""",
      enlaces=("Ver",), texto=("Texto",), **{"table.column_widths": [85, 90, 330, 85, 125, 135, 175, 65]})
card("i_reels", "¿Los reels que se miran más tiempo llegan más lejos?",
     ayuda("cada punto es un reel: cuántos segundos se mira en promedio y a cuántas cuentas llegó.",
           "si los puntos suben hacia la derecha, retener más hace que Instagram lo muestre a más gente.",
           "mirá los dos o tres reels de más arriba a la derecha y copiá cómo empiezan."),
     "scatter", f"""select reel_seg_promedio as "Segundos que se mira en promedio", alcance as "Alcance"
                    from {IG}.mart_ig_publicaciones where formato = 'Reel' and reel_seg_promedio is not null and alcance is not null""",
     **{"graph.dimensions": ["Segundos que se mira en promedio"], "graph.metrics": ["Alcance"],
        "graph.x_axis.title_text": "Segundos que se mira en promedio", "graph.y_axis.title_text": "Alcance",
        "series_settings": {"Alcance": {"color": AZUL}}})

# ---- 06 · Instagram y web (tablero nuevo, cruza las dos fuentes)
escalar("x_visitas", "Visitas a la web desde Instagram · 90 días",
        ayuda("visitas a mldata.com.py que llegaron desde Instagram (enlace de la bio, historias o publicaciones).",
              "solo cuenta a quien tocó un enlace; quien te ve y escribe la dirección aparece como «Directo».",
              "usá el enlace de la bio con etiqueta (utm) para que no se pierda ninguna."),
        f"select coalesce(sum(sesiones), 0) as valor from {GA}.fct_trafico_diario where {FUENTES_IG} and fecha > {R_GA} - 90")
escalar("x_parte", "Parte de tus visitas que llega desde Instagram · 90 días",
        ayuda("qué porcentaje de las visitas a tu web vino de Instagram.", "compará con los otros canales del tablero de adquisición.",
              "si es bajo, sumá un llamado a la web en las piezas que más llegan."),
        f"""select sum(sesiones) filter (where {FUENTES_IG}) / nullif(sum(sesiones), 0) as valor
            from {GA}.fct_trafico_diario where fecha > {R_GA} - 90""", porcentaje=True)
escalar("x_quedan", "De las que llegan desde Instagram, se quedan · 90 días",
        ayuda("de cada 100 visitas desde Instagram, cuántas se quedaron (más de 10 segundos, 2 páginas o una acción).",
              "compará con el promedio de tu web en el tablero de adquisición.",
              "si es bajo, revisá que el enlace lleve a una página que continúe lo que prometió la publicación."),
        f"""select sum(sesiones_engagement) / nullif(sum(sesiones), 0) as valor
            from {GA}.fct_trafico_diario where {FUENTES_IG} and fecha > {R_GA} - 90""", porcentaje=True)
SEMANAS = f"""
    with w as (select cast(date_trunc('week', fecha) as date) as semana, sum(sesiones) as visitas
               from {GA}.fct_trafico_diario where {FUENTES_IG} and fecha > {R_GA} - 182 group by 1),
    p as (select cast(date_trunc('week', fecha) as date) as semana, count(*) as piezas, sum(alcance) as alcance,
                 arg_max(titulo, alcance) as pieza, arg_max(enlace, alcance) as enlace
          from {IG}.mart_ig_publicaciones where fecha > {R_GA} - 182 group by 1),
    s as (select coalesce(w.semana, p.semana) as semana, coalesce(w.visitas, 0) as visitas, coalesce(p.piezas, 0) as piezas,
                 p.alcance, p.pieza, p.enlace from w full join p on w.semana = p.semana)"""
destacado("x_semanal", "Visitas a la web desde Instagram, semana a semana · en amarillo, la mejor",
          ayuda("visitas desde Instagram por semana (26 semanas).", "la barra amarilla es la semana que más gente llevó a tu web.",
                "mirá en la tabla de abajo qué publicaste esa semana y repetí el llamado."),
          f"""{SEMANAS}
              select semana as "Semana (lunes)", case when visitas = max(visitas) over () and visitas > 0 then visitas end as "La mejor",
                     case when visitas < max(visitas) over () or visitas = 0 then visitas end as "Otras semanas"
              from s order by 1""", "Semana (lunes)", "La mejor", "Otras semanas", display="bar", **{"graph.show_values": False})
tabla("x_tabla", "Qué publicaste cada semana y cuántas visitas llevó",
      ayuda("por semana: piezas publicadas, su alcance y las visitas que llegaron a tu web desde Instagram.",
            "no todas las visitas vienen de la pieza de esa semana: la bio y las historias también cuentan.",
            "si una semana con poco alcance trajo muchas visitas, esa pieza tenía un buen llamado a la web: copialo."),
      f"""{SEMANAS}
          select strftime(semana, '%d/%m/%y') as "Semana (lunes)", piezas as "Piezas", alcance as "Alcance de las piezas",
                 visitas as "Visitas a la web", pieza as "Pieza de mayor alcance", enlace as "Ver"
          from s order by semana desc limit 26""", enlaces=("Ver",), texto=("Pieza de mayor alcance",),
      **{"table.column_widths": [130, 70, 160, 140, 420, 65]})

# ================================================================ drive
escalar("d_comp", "Archivos compartidos", ayuda("archivos que Drive marca como compartidos con otra persona o por enlace.",
        "estos datos no dicen con quién ni si el enlace es público.", "revisá en Drive los de proyectos cerrados y quitá el acceso que ya no haga falta."),
        f"select count(*) filter (where visibilidad = 'SHARED') as valor from {DR}.mart_drive_archivos", db="drive")
escalar("d_comp_parte", "Parte de los archivos que está compartida", ayuda("qué porcentaje de los archivos de la carpeta está compartido.",
        "en carpetas de clientes, lo esperable es que sea bajo.", "si es alto, definí una regla: compartir la carpeta del proyecto, no archivo por archivo."),
        f"select count(*) filter (where visibilidad = 'SHARED') / count(*) as valor from {DR}.mart_drive_archivos", porcentaje=True, db="drive")
destacado("d_comp_proy", "Archivos compartidos por proyecto · en amarillo, el que más tiene",
          ayuda("cuántos archivos compartidos hay en cada proyecto.", "el amarillo es por donde conviene empezar a revisar.",
                "abrí ese proyecto en Drive y confirmá que cada acceso siga siendo necesario."),
          f"""with t as (select proyecto as etiqueta, count(*) as v from {DR}.mart_drive_archivos where visibilidad = 'SHARED' group by 1),
                  r as (select *, row_number() over (order by v desc, etiqueta) as n from t)
              select etiqueta as "Proyecto", case when n = 1 then v end as "Revisar primero", case when n > 1 then v end as "Otros"
              from r order by n""", "Proyecto", "Revisar primero", "Otros", db="drive")
tabla("d_comp_tabla", "Archivos compartidos", ayuda("la lista de archivos compartidos, del más reciente al más viejo.",
      "«Abrir» lleva al archivo en Drive, donde se ve con quién está compartido.", "quitá el acceso a lo que ya se entregó."),
      f"""select proyecto as "Proyecto", nombre as "Archivo", categoria as "Tipo", strftime(modificado_en, '%d/%m/%y %H:%M') as "Modificado",
                 modificado_por as "Quién", enlace as "Abrir" from {DR}.mart_drive_archivos where visibilidad = 'SHARED'
          order by modificado_en desc limit 100""", enlaces=("Abrir",), texto=("Archivo",), db="drive")
barras("d_fotos", "Archivos en la carpeta, foto por foto",
       ayuda("cuántos archivos había en cada sincronización.", "con pocas fotos se ve poco; la serie se arma sola con las sincronizaciones diarias.",
             "si cae de golpe, alguien movió o borró archivos: mirá «Cambios entre fotos» en el tablero 02."),
       f"""select strftime(foto_tomada, '%d/%m %H:%M') as "Foto", sum(archivos) as "Archivos" from {DR}.mart_drive_fotos group by foto_tomada order by foto_tomada""",
       "Foto", "Archivos", db="drive", **{"graph.show_values": True})
tabla("d_fotos_tabla", "Cómo cambió cada proyecto desde la primera foto",
      ayuda("archivos y MB de cada proyecto en la primera y en la última foto.", "«Diferencia» positiva = se sumaron archivos.",
            "un proyecto que crece mucho es uno activo; uno que pierde archivos merece una pregunta."),
      f"""with f as (select *, min(foto_tomada) over () as primera, max(foto_tomada) over () as ultima from {DR}.mart_drive_fotos)
          select proyecto as "Proyecto", sum(archivos) filter (where foto_tomada = primera) as "Archivos al inicio",
                 sum(archivos) filter (where foto_tomada = ultima) as "Archivos ahora",
                 coalesce(sum(archivos) filter (where foto_tomada = ultima), 0) - coalesce(sum(archivos) filter (where foto_tomada = primera), 0) as "Diferencia",
                 sum(mb) filter (where foto_tomada = ultima) as "MB ahora"
          from f group by 1 order by abs("Diferencia") desc, "Archivos ahora" desc""", db="drive")
card("d_semana", "Cambios por semana",
     ayuda("cuántos archivos fueron nuevos, modificados, movidos o desaparecieron cada semana.",
           "necesita al menos dos fotos; hasta entonces queda vacío.", "una semana sin cambios en un proyecto activo es una señal para preguntar."),
     "bar", f"""select cast(date_trunc('week', extraido_en) as date) as "Semana (lunes)", cambio as "Cambio", count(*) as "Archivos"
                from {DR}.mart_drive_cambios group by 1, 2 order by 1""", db="drive",
     **{"graph.dimensions": ["Semana (lunes)", "Cambio"], "graph.metrics": ["Archivos"], "stackable.stack_type": "stacked",
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Nuevo": {"color": AZUL}, "Modificado": {"color": INDIGO}, "Movido o renombrado": {"color": CIELO},
                            "Ya no está": {"color": ERROR}}})


# ---------------------------------------------------------------- secciones
def t(md, alto, ancho=24):
    return ("t", ancho, alto, md)


def c(key, ancho, alto):
    return ("c", ancho, alto, key)


def seccion(titulo, mirar, hacer, alto=3):
    return t(f"## {titulo.upper()}\n**Qué mirar:** {mirar}\n\n**Qué hacer:** {hacer}", alto)


def guia(para, cuando, pasos):
    lista = "\n".join(f"{i}. {p}" for i, p in enumerate(pasos, 1))
    return f"**Para qué sirve:** {para}\n\n**Cuándo mirarlo:** {cuando}\n\n**Qué hacer, en orden:**\n\n{lista}"


# (colección, número de tablero, dónde, filas). «arriba» = debajo de la cabecera; «abajo» = antes del pie.
SECCIONES = [
    ("Google Analytics", 1, "arriba", [[c("e_web", 24, 2)]]),
    ("Google Analytics", 1, "abajo", [
        [seccion("De dónde vino cada pico", "la última columna: si una fuente explica la mayor parte, ahí está la causa.",
                 "anotá qué pasó ese día (post, correo, enlace) para poder repetirlo.")],
        [c("g_picos", 24, 6)]]),
    ("Google Analytics", 2, "abajo", [
        [seccion("Asistentes de IA", "si ChatGPT y similares empiezan a mandarte visitas, y cuáles se quedan.",
                 "escribí páginas que respondan preguntas concretas de tu rubro: es lo que la IA cita.")],
        [c("g_ia_90", 6, 4), c("g_ia_parte", 6, 4), c("g_ia_mes", 12, 6)],
        [c("g_ia_fuentes", 24, 5)]]),
    ("Google Analytics", 3, "abajo", [
        [seccion("Por qué dirección entran", "que casi todo entre por mldata.com.py.",
                 "si aparecen la IP del servidor o «www» por separado, pedí una redirección 301: Google castiga el contenido duplicado.")],
        [c("g_dominios", 14, 6), c("g_dominios_mes", 10, 6)]]),
    ("Google Analytics", 3, "abajo", [
        [seccion("Páginas de entrada", "las páginas por las que la gente entra y si se queda.",
                 "empezá por las marcadas en amarillo: son puertas por las que se pierde gente.")],
        [c("g_landing", 24, 6)]]),
    ("Google Analytics", 5, "abajo", [
        [seccion("Cuándo llega la gente", "los bloques más azules.",
                 "publicá y mandá correos una hora antes de esos bloques.")],
        [c("g_horario", 24, 14)],
        [seccion("¿Vuelven?", "la parte de visitas de gente que ya te conocía y su evolución.",
                 "si casi todo es gente nueva, sumá motivos para volver: boletín o series.")],
        [c("g_recurrentes", 8, 4), c("g_fidelidad", 8, 4), c("g_nuevos_mes", 8, 7)],
        [c("g_wau_mau", 24, 7)]]),
    ("Instagram", 1, "arriba", [[c("e_ig", 24, 2)]]),
    ("Instagram", 2, "abajo", [
        [seccion("Qué publicaciones traen seguidores", "la columna «Por cada 1.000 alcanzados»: separa las piezas que convierten de las que solo llegan.",
                 "hacé una segunda parte de las tres primeras y cerrá con una razón concreta para seguirte.")],
        [c("i_seguidores", 24, 8)],
        [seccion("Retención de los reels", "si los puntos suben hacia la derecha.",
                 "si retener más trae más alcance, trabajá los primeros 3 segundos y cortá lo que sobra.")],
        [c("i_reels", 24, 7)]]),
    ("Drive", 1, "arriba", [[c("e_drive", 24, 2)]]),
    ("Drive", 1, "abajo", [
        [seccion("Qué está compartido", "cuántos archivos tienen acceso de otras personas o por enlace, y en qué proyectos.",
                 "en proyectos cerrados, quitá los accesos que ya no hagan falta.")],
        [c("d_comp", 6, 4), c("d_comp_parte", 6, 4), c("d_comp_proy", 12, 7)],
        [c("d_comp_tabla", 24, 7)],
        [seccion("Cómo crece la carpeta", "la cantidad de archivos en cada foto y qué proyecto cambió más.",
                 "esta vista se completa con las sincronizaciones diarias: volvé en unas semanas.")],
        [c("d_fotos", 12, 6), c("d_fotos_tabla", 12, 6)]]),
    ("Drive", 2, "abajo", [
        [seccion("Semana a semana", "cuántos archivos cambiaron cada semana y de qué manera.",
                 "si un proyecto activo pasa semanas sin cambios, preguntá cómo va.")],
        [c("d_semana", 24, 6)]]),
]

PIE_SALUD = ("**Fuente y criterio.** Al final de cada corrida de dbt se guarda el resultado de los controles y la última carga de cada tabla de Airbyte "
             "(web_analytics.analytics_salud). «Atrasada» = pasó el umbral de aviso; «cortada» = más de 72 h. Los umbrales son los `freshness` de los sources de dbt. "
             "El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n**ML DATA** · Transformamos datos en decisiones.")
PIE_IG_WEB = ("**Fuente y criterio.** Instagram Graph API y Google Analytics 4 → Airbyte → MotherDuck → dbt. Visitas desde Instagram = fuentes «ig», "
              "«l.instagram.com» e «instagram.com». La etiqueta «ig» se usa desde el 23/09/2026; antes, esas visitas pueden figurar como «Directo». "
              "El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n**ML DATA** · Transformamos datos en decisiones.")

# Tableros nuevos: (colección o None para crearla, nombre, descripción, filas)
NUEVOS = [
    ("ML DATA — Salud de los datos", "01 - Salud de los datos", "Si las cargas llegan a tiempo y si los controles pasan.", [
        [t(f"![ML DATA · Salud de los datos]({BRAND_URL}/sd01.png)", 6)],
        [t(guia("saber si podés confiar en los números de los otros tableros.", "antes de mirar cualquier tablero o de presentar números.",
                ["Mirá el estado de cada fuente: verde es al día.",
                 "Si una fuente está atrasada o cortada, abrí Airbyte y revisá la última sincronización.",
                 "Si un control falla, leé «Qué revisar» antes de usar los números de esa área."]), 5)],
        [seccion("Cargas", "la columna «Estado»: verde al día, amarillo atrasada, rojo cortada.",
                 "si una fuente no está al día, revisá su conexión en Airbyte y volvé a correr dbt.")],
        [c("s_estado", 24, 4)],
        [c("s_cargas", 24, 7)],
        [c("s_tablas", 24, 8)],
        [seccion("Controles", "la columna «Resultado» y la fecha en que se recalcularon los tableros.",
                 "si algo falla, leé «Qué significa»: dice qué número puede estar mal.")],
        [c("s_tests", 24, 4)],
        [c("s_problemas", 24, 6)],
        [t(PIE_SALUD, 3)]]),
    ("Instagram", "06 - Instagram · ¿Lleva gente a tu web?", "Visitas a mldata.com.py que llegan desde Instagram, semana a semana.", [
        [t(f"![ML DATA · Instagram]({BRAND_URL}/ig06.png)", 6)],
        [t(guia("saber si Instagram, además de alcance, te trae visitas a la web.", "una vez por mes, y después de cada campaña.",
                ["Mirá cuántas visitas llegaron desde Instagram y si se quedaron.",
                 "Ubicá la semana en amarillo.",
                 "Buscá en la tabla qué publicaste esa semana y repetí el llamado a la web."]), 5)],
        [c("x_visitas", 8, 4), c("x_parte", 8, 4), c("x_quedan", 8, 4)],
        [seccion("Semana a semana", "la barra amarilla y las semanas en cero.",
                 "en cada pieza que quieras que lleve a la web, decí qué hay del otro lado y dejá el enlace en la bio con etiqueta.")],
        [c("x_semanal", 24, 7)],
        [c("x_tabla", 24, 9)],
        [t(PIE_IG_WEB, 3)]]),
]


# ---------------------------------------------------------------- aplicación
CAMPOS = ("id", "card_id", "row", "col", "size_x", "size_y", "parameter_mappings", "visualization_settings",
          "series", "dashboard_tab_id", "inline_parameters", "action_id")


def bases():
    ids = {}
    for b in mb.api("GET", "/api/database")["data"]:
        archivo = b.get("details", {}).get("database_file")
        if archivo == "md:web_analytics":
            ids["web"] = b["id"]
        elif archivo == "md:mldata_demo":
            ids["drive"] = b["id"]
    return ids


def colecciones():
    return [c_ for c_ in mb.api("GET", "/api/collection") if not c_.get("archived") and not c_.get("personal_owner_id")]


def coleccion(parte):
    """Primero la colección cuyo nombre termina en `parte` (evita confundir «Instagram» con «Instagram + web»)."""
    cs = colecciones()
    return next((c_ for c_ in cs if c_["name"].endswith(parte)), None) or next((c_ for c_ in cs if parte in c_["name"]), None)


def tableros(col_id):
    return mb.api("GET", f"/api/collection/{col_id}/items?models=dashboard")["data"]


def numero(nombre):
    m = re.match(r"\s*0*(\d+)", nombre)
    return int(m.group(1)) if m else None


def texto_de(d):
    return d.get("visualization_settings", {}).get("text") if d.get("card_id") is None else None


def nombres_en(dash):
    return {(d.get("card") or {}).get("name") for d in dash["dashcards"] if d.get("card_id")}


def crear_tarjeta(key, col_id, db_ids):
    k = CARDS[key]
    body = {"name": k["name"], "description": k["desc"], "display": k["display"], "collection_id": col_id, "type": "question",
            "dataset_query": {"database": db_ids[k["db"]], "type": "native", "native": {"query": k["sql"], "template-tags": {}}},
            "visualization_settings": k["settings"]}
    return mb.api("POST", "/api/card", body)["id"]


def dashcards(filas, fila0, col_id, db_ids, creadas, enlace_salud=None):
    nuevas, fila, ident = [], fila0, -1 - len(creadas) * 100
    for f in filas:
        x, alto = 0, max(i[2] for i in f)
        for tipo, ancho, h, valor in f:
            base = {"id": ident, "row": fila, "col": x, "size_x": ancho, "size_y": h, "parameter_mappings": []}
            ident -= 1
            if tipo == "c":
                creadas[valor] = crear_tarjeta(valor, col_id, db_ids)
                vs = {}
                if valor.startswith("e_") and enlace_salud:
                    vs["click_behavior"] = {"type": "link", "linkType": "dashboard", "targetId": enlace_salud, "parameterMapping": {}}
                base.update(card_id=creadas[valor], visualization_settings=vs)
            else:
                base.update(card_id=None, visualization_settings={
                    "virtual_card": {"name": None, "display": "text", "visualization_settings": {}, "dataset_query": {}, "archived": False},
                    "text": valor, **({"dashcard.background": False} if valor.startswith("![") else {})})
            nuevas.append(base)
            x += ancho
        fila += alto
    return nuevas, fila - fila0


def respaldar(dash):
    os.makedirs(os.path.join(AQUI, "backup"), exist_ok=True)
    with open(os.path.join(AQUI, "backup", f"dashboard_{dash['id']}_{time.strftime('%Y%m%d_%H%M%S')}.json"), "w") as f:
        json.dump(dash, f, ensure_ascii=False, indent=1)


def agregar(dash_id, donde, filas, col_id, db_ids, creadas, enlace_salud):
    dash = mb.api("GET", f"/api/dashboard/{dash_id}")
    primera = next(v for fila in filas for (tipo, _, _, v) in fila if tipo == "c")
    if CARDS[primera]["name"] in nombres_en(dash):
        print(f"  ya estaba: «{CARDS[primera]['name']}» en {dash['name']}")
        return
    respaldar(dash)
    actuales = dash["dashcards"]
    if donde == "arriba":
        cab = [d for d in actuales if (texto_de(d) or "").startswith("![")]
        inicio = max((d["row"] + d["size_y"] for d in cab), default=0)
    else:
        pie = [d for d in actuales if "Fuente y criterio" in (texto_de(d) or "")]
        inicio = min((d["row"] for d in pie), default=max((d["row"] + d["size_y"] for d in actuales), default=0))
    nuevas, alto = dashcards(filas, inicio, col_id, db_ids, creadas, enlace_salud)
    for d in actuales:
        if d["row"] >= inicio:
            d["row"] += alto
    todas = [{k: d[k] for k in CAMPOS if k in d} for d in actuales] + nuevas
    mb.api("PUT", f"/api/dashboard/{dash_id}", {"dashcards": todas})
    despues = mb.api("GET", f"/api/dashboard/{dash_id}")["dashcards"]
    antes_ids = sorted(d["card_id"] for d in actuales if d["card_id"])
    assert sorted(d["card_id"] for d in despues if d["card_id"] and d["card_id"] in antes_ids) == antes_ids, "se perdió una tarjeta"
    print(f"  + {len(nuevas)} piezas en {dash['name']} ({donde})  {mb.URL}/dashboard/{dash_id}")


QUITAR_TEXTOS = [("Google Analytics", 3, "Próximamente")]   # avisos que quedaron viejos


def quitar_textos():
    for col_nombre, n, marca in QUITAR_TEXTOS:
        col = coleccion(col_nombre)
        dash = next(d for d in tableros(col["id"]) if numero(d["name"]) == n)
        d = mb.api("GET", f"/api/dashboard/{dash['id']}")
        viejos = [x for x in d["dashcards"] if marca in (texto_de(x) or "")]
        if not viejos:
            continue
        respaldar(d)
        quedan = [x for x in d["dashcards"] if x not in viejos]
        for v in viejos:   # sube lo que estaba debajo para no dejar un hueco
            for x in quedan:
                if x["row"] >= v["row"] + v["size_y"]:
                    x["row"] -= v["size_y"]
        mb.api("PUT", f"/api/dashboard/{d['id']}", {"dashcards": [{k: x[k] for k in CAMPOS if k in x} for x in quedan]})
        print(f"  - aviso «{marca}…» quitado de {d['name']}")


def main():
    db_ids, creadas = bases(), {}
    quitar_textos()

    # 1) tableros nuevos (primero el de salud, para que los indicadores puedan enlazarlo)
    enlace_salud = None
    for col_nombre, nombre, desc, filas in NUEVOS:
        col = coleccion(col_nombre)
        if col is None:
            col = mb.api("POST", "/api/collection", {"name": col_nombre,
                         "description": "Estado de las cargas y de los controles de datos. Se amplía con metabase/ampliar_tableros.py"})
        existente = next((d for d in tableros(col["id"]) if d["name"] == nombre), None)
        if existente:
            print(f"ya existe el tablero {nombre}")
            dash_id = existente["id"]
        else:
            dash_id = mb.api("POST", "/api/dashboard", {"name": nombre, "description": desc, "collection_id": col["id"]})["id"]
            nuevas, _ = dashcards(filas, 0, col["id"], db_ids, creadas)
            mb.api("PUT", f"/api/dashboard/{dash_id}", {"dashcards": nuevas})
            print(f"tablero nuevo: {nombre}  {mb.URL}/dashboard/{dash_id}")
        if "Salud" in nombre:
            enlace_salud = dash_id

    # 2) secciones en los tableros existentes
    for col_nombre, n, donde, filas in SECCIONES:
        col = coleccion(col_nombre)
        dash = next(d for d in tableros(col["id"]) if numero(d["name"]) == n)
        agregar(dash["id"], donde, filas, col["id"], db_ids, creadas, enlace_salud)

    # 3) verificación: ejecutar cada tarjeta nueva
    malas = 0
    for key, cid in creadas.items():
        r = mb.api("POST", f"/api/card/{cid}/query", {}, fatal=False)
        if r.get("status") != "completed" or r.get("error"):
            malas += 1
            print(f"  FALLA {key}: {str(r.get('error'))[:300]}")
        else:
            filas = r["data"]["rows"]
            muestra = filas[0][0] if filas and CARDS[key]["display"] == "scalar" else f"{len(filas)} filas"
            print(f"  ok {key:14s} {muestra}")
    print("TARJETAS NUEVAS:", len(creadas), "· CON ERROR:", malas)


if __name__ == "__main__":
    main()
