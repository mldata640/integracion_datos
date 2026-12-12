#!/usr/bin/env python3
"""Construye en Metabase los tableros de Instagram (@ml.data) con la identidad de ML DATA.

    python3 metabase/build_dashboards_instagram.py

Toma METABASE_API_KEY del entorno o de dbt/.env (la clave no se imprime).
Es idempotente: archiva su colección y la recrea. No toca la de Google Analytics.
Línea gráfica (Manual de identidad v1.2): azul señal = el dato; amarillo = lo que lleva a la decisión,
una sola vez por tablero; índigo y cielo para categorías; textos en voseo y «ML DATA» en dos palabras.
Cabeceras: metabase/brand/make_banners.py, servidas por el servicio `brand` de docker compose.
"""
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
if "METABASE_API_KEY" not in os.environ:
    with open(os.path.join(AQUI, "..", ".env")) as f:
        for linea_env in f:
            if linea_env.startswith("METABASE_API_KEY="):
                os.environ["METABASE_API_KEY"] = linea_env.split("=", 1)[1].strip().strip("\"'")

import build_dashboards as mb
from build_dashboards import card, scalar, pct

mb.COLECCION = "ML DATA — Instagram"
mb.DESCRIPCION = "Tableros del perfil @ml.data (dbt + MotherDuck). Se regeneran con metabase/build_dashboards_instagram.py"
mb.CARDS.clear()

BRAND_URL = os.environ.get("BRAND_URL", "/brand")
AZUL, INDIGO, CIELO, AMARILLO = "#3d6bff", "#2b2a8c", "#c9d6f7", "#ffb020"
M = "analytics_instagram_marts"
R = f"(select fecha_ref from {M}.mart_ig_fecha_ref)"


def ayuda(mide, leer, hacer):
    return f"QUÉ MIDE: {mide} CÓMO LEERLO: {leer} QUÉ HACER: {hacer}"


def destacado(key, name, desc, sql, dim, clave, resto, display="row", porcentaje=False, **extra):
    """Barras con UNA categoría en amarillo (columna `clave`) y las demás en azul señal (columna `resto`)."""
    s = {"graph.dimensions": [dim], "graph.metrics": [clave, resto], "stackable.stack_type": "stacked",
         "graph.show_values": True, "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
         "series_settings": {clave: {"color": AMARILLO}, resto: {"color": AZUL}}}
    if porcentaje:
        s["column_settings"] = pct(clave, resto)
    s.update(extra)
    card(key, name, desc, display, sql, **s)


def tabla(key, name, desc, sql, porcentajes=(), dec=1, enlaces=(), texto=(), **extra):
    cs = pct(*porcentajes, dec=dec) if porcentajes else {}
    for c in enlaces:
        cs[f'["name","{c}"]'] = {"view_as": "link", "link_text": "Abrir"}
    for c in texto:
        cs[f'["name","{c}"]'] = {"text_wrapping": True}
    card(key, name, desc, "table", sql, **{"column_settings": cs, **extra})


# ================================================================ 01 · resumen y plan
scalar("seg", "Seguidores",
       ayuda("cuántas cuentas te siguen hoy.", "es el total de la última sincronización.",
             "miralo una vez por semana; los saltos de un solo día importan poco."),
       f"select sum(seguidores) as valor from {M}.mart_ig_kpis_30d")
scalar("nuevos", "Seguidores nuevos · 30 días",
       ayuda("personas que empezaron a seguirte.", "no resta a quienes dejaron de seguirte.",
             "cuando suba un día, buscá qué publicaste y repetí la idea."),
       f"select sum(nuevos_seguidores) as valor from {M}.mart_ig_kpis_30d")
scalar("alc", "Alcance sumado · 30 días",
       ayuda("la suma del alcance de cada día.", "una persona que te vio dos días cuenta dos veces.",
             "usalo para comparar un mes contra otro, no como cantidad de personas."),
       f"select sum(alcance_sumado) as valor from {M}.mart_ig_kpis_30d")
scalar("pubs", "Publicaciones · 30 días",
       ayuda("piezas publicadas en los últimos 30 días, sin historias.", "comparalo con la tarjeta de al lado.",
             "si bajó, fijá un mínimo semanal y agendalo."),
       f"select sum(publicaciones) as valor from {M}.mart_ig_kpis_30d")
scalar("pubs_ant", "Publicaciones · 30 días anteriores",
       ayuda("lo publicado entre hace 60 y hace 30 días.", "es tu referencia de ritmo.",
             "no hace falta igualar un pico; sí sostener una frecuencia."),
       f"select sum(publicaciones_previas) as valor from {M}.mart_ig_kpis_30d")
scalar("tasa", "Interacción típica · 30 días",
       ayuda("interacciones por cada 100 cuentas alcanzadas, en la publicación del medio.",
             "interacción = me gusta, comentarios, guardados y compartidos.",
             "si baja, revisá el primer segundo del reel y el cierre del texto."),
       f"select max(tasa_interaccion) as valor from {M}.mart_ig_kpis_30d", percent=True)
scalar("hasta", "Datos hasta",
       ayuda("la fecha de la última sincronización.", "Instagram puede demorar hasta 48 horas.",
             "si quedó vieja, revisá la conexión en Airbyte y volvé a correr dbt."),
       f"select strftime(fecha_ref, '%d/%m/%Y') as valor from {M}.mart_ig_fecha_ref")

PLAN = f"""
with f as (select fecha_ref from {M}.mart_ig_fecha_ref),
k as (select * from {M}.mart_ig_kpis_30d limit 1),
fm as (select formato, alcance_tipico, con_metricas, row_number() over (order by alcance_tipico desc) as n
       from {M}.mart_ig_formatos where con_metricas >= 5),
f1 as (select * from fm where n = 1), f2 as (select * from fm where n = 2),
h as (select dia_nombre, franja, publicaciones, alcance_tipico from {M}.mart_ig_horario
      where muestra_suficiente order by alcance_tipico desc, publicaciones desc limit 1),
top as (select fecha, formato, alcance, titulo from {M}.mart_ig_publicaciones, f
        where fecha > fecha_ref - 90 and alcance is not null order by alcance desc limit 1),
g as (select coalesce(sum(guardados), 0) as guardados, coalesce(sum(compartidos), 0) as compartidos, count(*) as n
      from {M}.mart_ig_publicaciones, f where fecha > fecha_ref - 30),
ciu as (select string_agg(split_part(categoria, ',', 1), ' y ' order by seguidores desc) as nombres, sum(participacion) as peso
        from (select * from {M}.mart_ig_audiencia where dimension = 'ciudad' order by seguidores desc limit 2)),
ed as (select categoria, participacion from {M}.mart_ig_audiencia where dimension = 'edad' order by seguidores desc limit 1),
hi as (select count(*) as n from {M}.mart_ig_historias, f where fecha > fecha_ref - 30),
plan as (
  select 1 as orden, 'Ritmo' as tema,
    'Publicaste ' || k.publicaciones || ' piezas en 30 días; en los 30 anteriores, ' || k.publicaciones_previas || '.' as datos,
    case when k.publicaciones < 12 then 'Agendá al menos 3 piezas por semana y dejá la próxima semana programada.'
         when k.publicaciones < k.publicaciones_previas * 0.7 then 'El ritmo bajó: programá la próxima semana completa.'
         else 'Sostené el ritmo actual.' end as hacer,
    'Alta: es un conteo' as confianza from k
  union all
  select 2, 'Formato',
    f1.formato || ': alcance típico ' || cast(round(f1.alcance_tipico) as integer) || ', contra ' ||
    cast(round(f2.alcance_tipico) as integer) || ' de ' || f2.formato || ' (180 días).',
    'Que al menos 1 de cada 2 piezas de la semana sea ' || f1.formato || '.',
    case when f1.con_metricas >= 20 and f2.con_metricas >= 20 then 'Media' else 'Baja: solo ' || f1.con_metricas || ' piezas del formato líder' end
    from f1, f2
  union all
  select 3, 'Horario',
    'La franja con mayor alcance típico es ' || substr(dia_nombre, 4) || ' ' || franja || ' (' || cast(round(alcance_tipico) as integer) || ').',
    'Programá una pieza en esa franja durante 4 semanas y compará.',
    case when publicaciones >= 8 then 'Media' else 'Baja: ' || publicaciones || ' publicaciones en la franja' end from h
  union all
  select 4, 'Repetir lo que llegó',
    'Tu pieza de mayor alcance en 90 días (' || strftime(fecha, '%d/%m') || ', ' || formato || ', ' || alcance || '): ' || left(titulo, 60) || '…',
    'Hacé una segunda parte o la misma pregunta desde otro ángulo.', 'Media: un caso' from top
  union all
  select 5, 'Guardados y compartidos',
    guardados || ' guardados y ' || compartidos || ' compartidos en ' || n || ' piezas de 30 días.',
    case when guardados + compartidos < n then 'Cerrá cada pieza con «guardá este post y compartilo» y dales algo que valga guardar: lista, paso a paso o señal de alerta.'
         else 'Identificá qué piezas se guardan más y convertilas en serie.' end,
    case when n >= 15 then 'Media' else 'Baja: pocas piezas' end from g
  union all
  select 6, 'Para quién escribís',
    ciu.nombres || ' suman ' || cast(round(ciu.peso * 100) as integer) || ' % de tus seguidores; el grupo de ' || ed.categoria || ' años es el ' ||
    cast(round(ed.participacion * 100) as integer) || ' %.',
    'Usá ejemplos y llamados pensados para ese lugar y esa edad.', 'Alta: dato de Instagram' from ciu, ed
  union all
  select 7, 'Historias',
    case when n = 0 then 'No se capturó ninguna historia en 30 días.' else n || ' historias capturadas en 30 días.' end,
    case when n < 12 then 'Dejá al menos una historia activa a las 08:00 y a las 20:00: a esa hora se sincroniza.'
         else 'Revisá cuáles reciben respuestas y repetí el recurso.' end,
    'Solo se ven las activas al sincronizar' from hi
)
select orden as "N.º", tema as "Tema", datos as "Lo que dicen los datos", hacer as "Qué hacer", confianza as "Confianza"
from plan order by orden"""
tabla("plan", "Qué hacer esta semana",
      ayuda("siete acciones calculadas con tus datos.", "«Confianza» dice cuánto pesa la evidencia: con baja, tratalo como prueba.",
            "elegí dos acciones, no siete, y revisá el resultado la semana siguiente."),
      PLAN, texto=("Lo que dicen los datos", "Qué hacer", "Confianza"),
      **{"table.column_widths": [45, 185, 290, 300, 165]})

destacado("alc_dia", "Alcance por día · en amarillo, el mejor",
          ayuda("cuentas distintas que vieron tu contenido cada día (últimos 30 días disponibles).",
                "la barra amarilla es tu mejor día.", "abrí Instagram, mirá qué publicaste ese día y el anterior, y repetí la idea."),
          f"""with d as (select fecha, alcance from {M}.mart_ig_perfil_diario where alcance is not null and fecha > {R} - 31),
              m as (select max(alcance) as tope from d)
              select fecha as "Fecha", case when alcance = tope then alcance end as "Mejor día",
                     case when alcance < tope then alcance end as "Otros días" from d, m order by 1""",
          "Fecha", "Mejor día", "Otros días", "bar", **{"graph.show_values": False})
card("nuevos_dia", "Seguidores nuevos por día",
     ayuda("quiénes empezaron a seguirte cada día.", "compará los picos con el gráfico de alcance.",
           "si hubo alcance sin seguidores nuevos, falta una razón para seguirte: decila al cierre."),
     "bar", f"""select fecha as "Fecha", nuevos_seguidores as "Seguidores nuevos" from {M}.mart_ig_perfil_diario
                where nuevos_seguidores is not null and fecha > {R} - 31 order by 1""",
     **{"graph.dimensions": ["Fecha"], "graph.metrics": ["Seguidores nuevos"], "graph.x_axis.title_text": "",
        "graph.y_axis.title_text": "", "series_settings": {"Seguidores nuevos": {"color": AZUL}}})
tabla("seg_hist", "Total de seguidores en cada sincronización",
      ayuda("el total de seguidores, un registro por día sincronizado.", "la historia empieza el 03/12/2026: Instagram no entrega totales anteriores.",
            "revisalo cada lunes; «Cambio neto» ya descuenta a quienes se fueron."),
      f"""select strftime(fecha, '%d/%m/%y') as "Fecha", seguidores as "Seguidores", cambio_neto_seguidores as "Cambio neto", publicaciones_totales as "Piezas"
          from {M}.mart_ig_perfil_diario where seguidores is not null order by fecha desc limit 30""",
      **{"table.column_widths": [90, 100, 110, 70]})

# ================================================================ 02 · contenido
destacado("fmt_alc", "Alcance típico por formato · 180 días",
          ayuda("la mediana de cuentas alcanzadas por publicación de cada formato.", "en amarillo, el formato que más llega.",
                "usá ese formato para lo que querés que vea gente nueva."),
          f"""with t as (select formato, round(alcance_tipico) as v, row_number() over (order by alcance_tipico desc) as n
                        from {M}.mart_ig_formatos where con_metricas > 0)
              select formato as "Formato", case when n = 1 then v end as "El que más llega", case when n > 1 then v end as "Otros formatos"
              from t order by n""", "Formato", "El que más llega", "Otros formatos")
card("fmt_tasa", "Interacción por formato · 180 días",
     ayuda("interacciones por cada 100 cuentas alcanzadas.", "alto = quienes lo ven reaccionan.",
           "un formato con poco alcance pero buena interacción sirve para tu comunidad actual."),
     "row", f"""select formato as "Formato", tasa_interaccion as "Interacción" from {M}.mart_ig_formatos where con_metricas > 0 order by 2 desc""",
     **{"graph.dimensions": ["Formato"], "graph.metrics": ["Interacción"], "graph.show_values": True,
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "column_settings": pct("Interacción"), "series_settings": {"Interacción": {"color": AZUL}}})
tabla("fmt_tabla", "Comparación completa de formatos · 180 días",
      ayuda("volumen, alcance, guardados y compartidos por formato.", "mirá primero «Piezas»: con menos de 10, la conclusión es débil.",
            "publicá más del formato con pocas piezas antes de descartarlo."),
      f"""select formato as "Formato", publicaciones as "Piezas", round(alcance_tipico) as "Alcance típico",
                 round(interacciones_tipicas, 1) as "Interacciones típicas", tasa_guardado as "Guardan", tasa_compartido as "Comparten",
                 round(reel_seg_promedio, 1) as "Segundos vistos (reel)" from {M}.mart_ig_formatos order by 3 desc""",
      porcentajes=("Guardan", "Comparten"), dec=2)
card("mensual", "Ritmo: publicaciones por mes y formato",
     ayuda("cuántas piezas publicaste cada mes.", "el mes en curso está incompleto.",
           "buscá parejo antes que mucho: los meses vacíos cortan el alcance."),
     "bar", f"""select mes as "Mes", formato as "Formato", publicaciones as "Piezas" from {M}.mart_ig_mensual
                where mes >= date_trunc('month', {R}) - interval 11 month order by 1, 2""",
     **{"graph.dimensions": ["Mes", "Formato"], "graph.metrics": ["Piezas"], "stackable.stack_type": "stacked",
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Reel": {"color": AZUL}, "Carrusel": {"color": INDIGO}, "Imagen": {"color": CIELO}, "Video": {"color": "#8aa6f0"}}})
DIAG = """case diagnostico when 'estrella' then 'Estrella: repetila' when 'joya oculta' then 'Joya oculta: volvé a compartirla'
    when 'mucho alcance, poca interacción' then 'Llega pero no mueve: mejorá el cierre' when 'floja' then 'Floja: cambiá tema o gancho'
    when 'muy reciente' then 'Muy reciente: esperá 2 días' when 'sin métricas' then 'Sin métricas' when 'métricas incompletas' then 'Métricas incompletas' else 'Normal' end"""
tabla("top", "Las 20 publicaciones que más llegaron · 90 días",
      ayuda("tus piezas ordenadas por alcance.", "«Diagnóstico» compara cada una con el resto de tu perfil.",
            "abrí las tres primeras y anotá qué tienen en común: tema, primera frase y duración."),
      f"""select strftime(fecha, '%d/%m/%y') as "Fecha", formato as "Formato", titulo as "Texto", alcance as "Alcance", {DIAG} as "Diagnóstico", enlace as "Ver",
                 tasa_interaccion as "Interacción", interacciones as "Interacciones", guardados as "Guardados", compartidos as "Compartidos"
          from {M}.mart_ig_publicaciones where fecha > {R} - 90 and alcance is not null order by alcance desc limit 20""",
      porcentajes=("Interacción",), enlaces=("Ver",), texto=("Texto", "Diagnóstico"),
      **{"table.column_widths": [85, 100, 305, 90, 250, 70, 110, 120, 105, 120]})
tabla("joyas", "Joyas ocultas · 365 días",
      ayuda("piezas que vio poca gente pero que gustaron mucho.", "el tema funciona; falló la distribución.",
            "rehacelas como reel, con un gancho nuevo en el primer segundo."),
      f"""select fecha as "Fecha", formato as "Formato", titulo as "Texto", alcance as "Alcance", tasa_interaccion as "Interacción", enlace as "Ver"
          from {M}.mart_ig_publicaciones where diagnostico = 'joya oculta' and fecha > {R} - 365 order by tasa_interaccion desc limit 10""",
      porcentajes=("Interacción",), enlaces=("Ver",), texto=("Texto",))

# ================================================================ 03 · cuándo y con qué
destacado("franjas", "Mejores franjas para publicar · en amarillo, la primera",
          ayuda("alcance típico por día y franja de 3 horas, hora local, con 3 publicaciones o más.",
                "es todo tu historial; pocas piezas por franja.", "probá la franja amarilla 4 semanas antes de darla por buena."),
          f"""with t as (select substr(dia_nombre, 4) || ' ' || franja || ' (' || publicaciones || ')' as f, round(alcance_tipico) as v,
                               row_number() over (order by alcance_tipico desc, publicaciones desc) as n
                        from {M}.mart_ig_horario where muestra_suficiente)
              select f as "Franja (piezas)", case when n = 1 then v end as "Probá esta", case when n > 1 then v end as "Otras"
              from t where n <= 10 order by n""", "Franja (piezas)", "Probá esta", "Otras")
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
columnas = ", ".join(f'round(avg(seguidores_promedio) filter (where dia_semana = {i})) as "{d}"' for i, d in enumerate(DIAS, 1))
tabla("online", "Seguidores conectados por hora",
      ayuda("promedio de seguidores en línea por día y hora local.", "más azul = más gente. Una celda vacía aún no tiene datos.",
            "publicá una hora antes del bloque más intenso."),
      f"select hora as \"Hora\", {columnas} from {M}.mart_ig_seguidores_online group by 1 order by 1",
      **{"table.column_formatting": [{"columns": DIAS, "type": "range", "colors": ["#ffffff", AZUL]}]})
tabla("tags", "Hashtags y alcance",
      ayuda("alcance típico de las piezas que usan cada hashtag (3 usos o más).", "acompañar no es causar: el tema pesa más que la etiqueta.",
            "usá 3 a 5 relacionados con el tema y retirá los que siempre quedan abajo."),
      f"""select hashtag as "Hashtag", publicaciones as "Usos", round(alcance_tipico) as "Alcance típico", tasa_interaccion as "Interacción", ultimo_uso as "Último uso"
          from {M}.mart_ig_hashtags where muestra_suficiente order by alcance_tipico desc limit 25""", porcentajes=("Interacción",))

# ================================================================ 04 · audiencia
def audiencia(key, dim, titulo, n, hacer):
    card(key, titulo, ayuda(f"reparto de tus seguidores por {dim}.", "porcentaje sobre las categorías que entrega Instagram (hasta 45).", hacer),
         "row", f"""select split_part(categoria, ',', 1) as "Categoría", participacion as "% de seguidores" from {M}.mart_ig_audiencia
                    where dimension = '{dim}' order by participacion desc limit {n}""",
         **{"graph.dimensions": ["Categoría"], "graph.metrics": ["% de seguidores"], "graph.show_values": True,
            "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
            "column_settings": pct("% de seguidores", dec=0), "series_settings": {"% de seguidores": {"color": AZUL}}})


destacado("edad", "Edad de tus seguidores · en amarillo, el grupo principal",
          ayuda("reparto por rango de edad.", "la barra amarilla es tu público principal.",
                "escribí pensando en esa persona: sus preocupaciones y sus palabras."),
          f"""with t as (select categoria, participacion as v, row_number() over (order by participacion desc) as n
                        from {M}.mart_ig_audiencia where dimension = 'edad')
              select categoria as "Edad", case when n = 1 then v end as "Grupo principal", case when n > 1 then v end as "Otros"
              from t order by categoria""", "Edad", "Grupo principal", "Otros", "bar", porcentaje=True)
audiencia("genero", "género", "Género", 3, "revisá que tus ejemplos e imágenes hablen a todos los que están.")
audiencia("pais", "país", "Países", 6, "usá la hora y el vocabulario del país principal.")
audiencia("ciudad", "ciudad", "Ciudades", 10, "para eventos presenciales o menciones locales, empezá por las dos primeras.")
tabla("eg", "Edad y género combinados",
      ayuda("el cruce de ambos datos.", "F mujeres, M hombres, U sin especificar.", "elegí los dos grupos mayores como lectores imaginarios al redactar."),
      f"""select categoria as "Grupo", seguidores as "Seguidores", participacion as "%" from {M}.mart_ig_audiencia
          where dimension = 'edad y género' order by seguidores desc limit 10""", porcentajes=("%",))

# ================================================================ 05 · historias y evolución
tabla("historias", "Historias capturadas · 30 días",
      ayuda("las historias que estaban activas al sincronizar.", "si no aparece ninguna, no había historias activas a esa hora.",
            "mantené una activa a las 08:00 y a las 20:00 y sumá una pregunta o encuesta."),
      f"""with h as (select publicado_en, tipo, alcance, reproducciones, respuestas, compartidos, visitas_perfil, seguimientos, enlace
                    from {M}.mart_ig_historias where fecha > {R} - 30),
          todo as (select strftime(publicado_en, '%d/%m %H:%M') as publicada, tipo, alcance, reproducciones, respuestas, compartidos, visitas_perfil, seguimientos, enlace, publicado_en from h
                   union all
                   select 'Todavía ninguna', 'Subí una historia antes de las 08:00 o las 20:00', null, null, null, null, null, null, null, null
                   where not exists (select 1 from h))
          select publicada as "Publicada", tipo as "Tipo", alcance as "Alcance", reproducciones as "Vistas", respuestas as "Respuestas",
                 compartidos as "Compartidos", visitas_perfil as "Visitas al perfil", seguimientos as "Seguidores nuevos", enlace as "Ver"
          from todo order by publicado_en desc limit 50""", enlaces=("Ver",), texto=("Tipo",),
      **{"table.column_widths": [140, 300]})
tabla("evol", "Publicaciones recientes, día por día",
      ayuda("cuánto suma cada pieza de los últimos 14 días en cada sincronización.", "«Ganado» compara con el día anterior registrado; el primer registro no lo tiene.",
            "si una pieza sigue creciendo al tercer día, compartila en historias para empujarla."),
      f"""select strftime(e.fecha_publicacion, '%d/%m/%y') as "Publicada", e.formato as "Formato", p.titulo as "Texto", strftime(e.fecha_foto, '%d/%m/%y') as "Registro",
                 e.dia_de_vida as "Día", e.alcance as "Alcance", e.alcance_ganado as "Ganado", p.enlace as "Ver"
          from {M}.mart_ig_evolucion e join {M}.mart_ig_publicaciones p using (publicacion_id)
          where e.fecha_publicacion > {R} - 14 order by e.fecha_publicacion desc, e.fecha_foto desc limit 60""",
      enlaces=("Ver",), texto=("Texto",), **{"table.column_widths": [110, 85, 330, 110, 55, 80, 90, 65]})


# ---------------------------------------------------------------- tableros
def banner(n):
    return ("t", 24, 6, f"![ML DATA · Instagram]({BRAND_URL}/ig0{n}.png)")


def texto(md, alto, ancho=24):
    return ("t", ancho, alto, md)


def c(key, ancho, alto):
    return ("c", ancho, alto, key)


def guia(para, cuando, pasos):
    lista = "\n".join(f"{i}. {p}" for i, p in enumerate(pasos, 1))
    return f"**Para qué sirve:** {para}\n\n**Cuándo mirarlo:** {cuando}\n\n**Qué hacer, en orden:**\n\n{lista}"


def seccion(n, titulo, mirar, hacer, alto=3):
    return texto(f"## {n:02d} / {titulo.upper()}\n**Qué mirar:** {mirar}\n\n**Qué hacer:** {hacer}", alto)


FUENTE = ("**Fuente y criterio.** Instagram Graph API → Airbyte → MotherDuck → dbt. Alcance = cuentas distintas; el de piezas antiguas con menos alcance que «me gusta» se descarta. "
          "Típico = mediana (la publicación del medio, para que un viral no distorsione). El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n"
          "**ML DATA** · Transformamos datos en decisiones.")

mb.DASHBOARDS = [
    {"name": "Instagram 01 · Resumen y plan", "description": "Cómo va el perfil y qué hacer esta semana.",
     "rows": [
         [banner(1)],
         [texto(guia("saber en un minuto cómo va @ml.data y decidir la semana.", "cada lunes.",
                     ["Mirá los números de arriba y compará las publicaciones con los 30 días anteriores.",
                      "Leé «Qué hacer esta semana» y elegí **dos** acciones.",
                      "Revisá el mejor día de alcance y anotá qué publicaste."]), 5, 18), c("hasta", 6, 5)],
         [c("seg", 8, 4), c("nuevos", 8, 4), c("alc", 8, 4)],
         [c("pubs", 8, 4), c("pubs_ant", 8, 4), c("tasa", 8, 4)],
         [seccion(1, "El plan", "las siete señales y, sobre todo, la columna «Confianza».",
                  "elegí dos acciones. Con confianza baja, hacé la prueba durante 4 semanas antes de sacar conclusiones.")],
         [c("plan", 24, 12)],
         [seccion(2, "El pulso diario", "el día en amarillo y los días en que se aplana.",
                  "repetí la idea del mejor día. Si pasás varios días planos, publicá o subí historias.")],
         [c("alc_dia", 24, 7)],
         [c("nuevos_dia", 14, 7), c("seg_hist", 10, 7)],
         [texto(FUENTE, 3)],
     ]},
    {"name": "Instagram 02 · Qué contenido funciona", "description": "Formatos y publicaciones: qué repetir y qué cambiar.",
     "rows": [
         [banner(2)],
         [texto(guia("decidir qué producir.", "antes de armar el calendario del mes.",
                     ["Compará los formatos: cuál **llega** más y cuál **mueve** más.",
                      "Abrí las tres publicaciones de mayor alcance y buscá el patrón.",
                      "Rescatá una joya oculta y volvé a producirla."]), 5)],
         [seccion(1, "Formatos", "la barra amarilla (alcance) frente a la interacción de cada formato.",
                  "usá el formato líder para llegar a gente nueva. Revisá cuántas piezas respaldan cada número.")],
         [c("fmt_alc", 12, 6), c("fmt_tasa", 12, 6)],
         [c("fmt_tabla", 24, 5)],
         [seccion(2, "Ritmo", "meses fuertes y meses vacíos.", "definí cuántas piezas por semana podés sostener y agendalas.")],
         [c("mensual", 24, 7)],
         [seccion(3, "Publicación por publicación", "la columna «Diagnóstico»: dice qué hacer con cada pieza.",
                  "**Estrella:** hacé una segunda parte. **Llega pero no mueve:** cerrá con una pregunta o con «guardá este post». **Floja:** cambiá el gancho.")],
         [c("top", 24, 12)],
         [c("joyas", 24, 6)],
         [texto(FUENTE, 3)],
     ]},
    {"name": "Instagram 03 · Cuándo y con qué publicar", "description": "Horarios, seguidores conectados y hashtags.",
     "rows": [
         [banner(3)],
         [texto(guia("elegir día, hora y etiquetas.", "al programar la semana.",
                     ["Tomá la franja en amarillo como hipótesis.",
                      "Cruzala con las horas de seguidores conectados.",
                      "Programá, esperá 4 semanas y volvé a comparar."]), 5)],
         [seccion(1, "Tus mejores franjas", "el alcance y el número entre paréntesis: cuántas piezas lo respaldan.",
                  "con menos de 8 piezas, tratalo como una prueba, no como una regla.")],
         [c("franjas", 24, 8)],
         [seccion(2, "Cuándo están tus seguidores", "los bloques más azules. Los datos se acumulan desde que se conectó Instagram.",
                  "publicá una hora antes del bloque intenso y respondé comentarios en esa primera hora.")],
         [c("online", 24, 18)],
         [seccion(3, "Hashtags", "los de arriba que además usaste varias veces.",
                  "armá grupos de 3 a 5 por tema. Probá cambiar uno por vez.")],
         [c("tags", 24, 10)],
         [texto(FUENTE, 3)],
     ]},
    {"name": "Instagram 04 · Quién te sigue", "description": "Edad, género y lugar de tus seguidores.",
     "rows": [
         [banner(4)],
         [texto(guia("escribir para personas concretas.", "una vez por mes y antes de una campaña.",
                     ["Identificá el grupo principal de edad y de ciudad.",
                      "Comparalo con el público al que querés venderle.",
                      "Si no coinciden, hacé piezas dirigidas al público que buscás."]), 5)],
         [seccion(1, "Quiénes son", "el grupo en amarillo.", "revisá tus últimas 5 piezas: ¿le hablan a esa persona?")],
         [c("edad", 16, 7), c("genero", 8, 7)],
         [c("eg", 24, 8)],
         [seccion(2, "De dónde son", "cuánto pesan tus dos ciudades principales.",
                  "usá referencias locales y horarios de ese lugar. Para llegar a otra ciudad, colaborá con una cuenta de allí.")],
         [c("pais", 10, 7), c("ciudad", 14, 7)],
         [texto(FUENTE, 3)],
     ]},
    {"name": "Instagram 05 · Historias y evolución", "description": "Historias capturadas y crecimiento de las publicaciones recientes.",
     "rows": [
         [banner(5)],
         [texto(guia("ver lo que Instagram no conserva.", "dos o tres veces por semana.",
                     ["Confirmá que tus historias estén apareciendo.",
                      "Mirá qué publicaciones recientes siguen creciendo.",
                      "Empujá con una historia las que todavía suman alcance."]), 5)],
         [seccion(1, "Historias", "respuestas y visitas al perfil, más que las vistas.",
                  "repetí el recurso que genera respuestas. Duran 24 horas: solo quedan las activas a las 08:00 o 20:00.")],
         [c("historias", 24, 4)],
         [seccion(2, "Cómo crece cada publicación", "la columna «Ganado». Esta vista se completa con los días.",
                  "si al tercer día sigue sumando, compartila en historias. Si se frenó, pasá a la siguiente idea.")],
         [c("evol", 24, 8)],
         [texto(FUENTE, 3)],
     ]},
]

if __name__ == "__main__":
    mb.main()
