#!/usr/bin/env python3
"""Construye en Metabase los 5 tableros de Google Analytics (explicados para no expertos).

Uso:  METABASE_API_KEY=mb_xxx python3 build_dashboards.py
Es idempotente: archiva la colección anterior y la vuelve a crear.
La clave NO se guarda en ningún archivo.
"""
import json, os, sys, urllib.request, urllib.error

URL = os.environ.get("METABASE_URL", "http://localhost:3000")
KEY = os.environ["METABASE_API_KEY"]
DB = int(os.environ.get("METABASE_DB_ID", "2"))
COLECCION = "Mi web — Google Analytics"
DESCRIPCION = "Tableros de Google Analytics 4, generados con dbt + MotherDuck. Reconstruibles con metabase/build_dashboards.py"

# Fecha "de hoy" de los datos: el último día cargado (los datos llegan con 1 día de retraso)
R = "(select fecha_ref from analytics_ga4_marts.mart_fecha_ref)"

# Paleta categórica validada (orden fijo; el color sigue a la entidad, no a su ranking)
AZUL, AZUL_SUAVE, NARANJA, AQUA, AMARILLO, MAGENTA, VIOLETA, GRIS = (
    "#257de0", "#a8c9f2", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#6a4ce2", "#9c9c9c")
COLOR_CANAL = {
    "Directo": AZUL, "Redes sociales": NARANJA, "Buscadores (Google, Bing)": AQUA,
    "Otros sitios que te enlazan": AMARILLO, "Anuncios en redes": MAGENTA,
    "Asistentes de IA (ChatGPT...)": VIOLETA, "Otros": GRIS, "Sin dato": GRIS,
}


def api(method, path, body=None, fatal=True):
    req = urllib.request.Request(
        URL + path, method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"x-api-key": KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        msg = f"ERROR {method} {path}: {e.code} {e.read().decode()[:600]}"
        if fatal:
            sys.exit(msg)
        return {"status": "failed", "error": msg}


def canal_es(col="canal"):
    return f"""case {col}
        when 'Direct' then 'Directo' when 'Social' then 'Redes sociales'
        when 'Organic Search' then 'Buscadores (Google, Bing)' when 'Referral' then 'Otros sitios que te enlazan'
        when 'Paid Social' then 'Anuncios en redes' when 'IA / Asistentes' then 'Asistentes de IA (ChatGPT...)'
        when '(sin dato)' then 'Sin dato' else 'Otros' end"""


def pct(*cols, dec=1):
    return {json.dumps(["name", c]): {"number_style": "percent", "decimals": dec} for c in cols}


# ---------------------------------------------------------------- tarjetas
CARDS = []  # (clave, nombre, descripción, display, sql, settings)


def card(key, name, desc, display, sql, **settings):
    CARDS.append((key, name, desc, display, sql.replace("@R@", R), settings))


def scalar(key, name, desc, sql, percent=False):
    s = {"column_settings": pct("valor")} if percent else {}
    card(key, name, desc, "scalar", sql, **s)


# ---- 1. Resumen
scalar("k_visitas", "Visitas en los últimos 30 días",
       "QUÉ MIDE: cuántas veces entró alguien a tu web en los últimos 30 días (cada entrada es una 'visita').",
       "select sum(sesiones) as valor from analytics_ga4_marts.fct_trafico_diario where fecha > @R@ - 30")
scalar("k_cambio", "Cambio frente a los 30 días anteriores",
       "QUÉ MIDE: compara las visitas de estos 30 días con los 30 anteriores. +50% = recibes la mitad más de visitas.",
       """select (a - b) / nullif(b, 0) as valor from (
            select sum(case when fecha > @R@ - 30 then sesiones end) a,
                   sum(case when fecha <= @R@ - 30 and fecha > @R@ - 60 then sesiones end) b
            from analytics_ga4_marts.fct_trafico_diario where fecha > @R@ - 60)""", percent=True)
scalar("k_nuevos", "Personas nuevas (30 días)",
       "QUÉ MIDE: personas que visitaron tu web por primera vez en los últimos 30 días.",
       "select sum(usuarios_nuevos) as valor from analytics_ga4_marts.fct_trafico_diario where fecha > @R@ - 30")
scalar("k_engage", "Visitas que se quedaron (30 días)",
       "QUÉ MIDE: de cada 100 visitas, cuántas 'se quedaron': duraron más de 10 segundos, vieron 2 páginas o hicieron una acción. Lo contrario es el 'rebote' (entrar y salirse enseguida).",
       "select sum(sesiones_engagement) / nullif(sum(sesiones), 0) as valor from analytics_ga4_marts.fct_trafico_diario where fecha > @R@ - 30",
       percent=True)
scalar("k_forms", "Formularios enviados (30 días)",
       "QUÉ MIDE: cuántas veces alguien terminó y envió un formulario de tu web (evento 'form_submit'). Es tu conversión principal.",
       "select coalesce(sum(conteo), 0) as valor from analytics_ga4_marts.mart_eventos_diario where evento = 'form_submit' and fecha > @R@ - 30")
scalar("k_dau", "Personas distintas por día (promedio)",
       "QUÉ MIDE: en promedio, cuántas personas diferentes te visitan cada día (últimos 30 días).",
       "select round(avg(dau), 1) as valor from analytics_ga4_marts.mart_actividad_usuarios where fecha > @R@ - 30")
scalar("k_hasta", "Datos actualizados hasta",
       "El último día para el que ya hay datos. GA4 entrega los datos con aproximadamente 1 día de retraso.",
       "select strftime(@R@, '%d/%m/%Y') as valor")
card("c_diario", "Tus visitas día a día",
     "QUÉ MIDE: cuántas visitas tuviste cada día (línea clara) y su promedio de los últimos 7 días (línea azul fuerte). CÓMO LEERLO: la línea azul fuerte muestra la tendencia real; los picos sueltos de la clara son días puntuales (un post compartido, una campaña).",
     "line", """select fecha as "Fecha", sesiones as "Visitas del día", round(sesiones_prom_7d, 1) as "Promedio de 7 días"
                from analytics_ga4_marts.mart_kpis_diarios where fecha > @R@ - 180 order by 1""",
     **{"graph.dimensions": ["Fecha"], "graph.metrics": ["Visitas del día", "Promedio de 7 días"],
        "graph.y_axis.title_text": "Visitas", "graph.x_axis.title_text": "",
        "series_settings": {"Visitas del día": {"color": AZUL_SUAVE, "line.size": "S", "line.marker_enabled": False},
                            "Promedio de 7 días": {"color": AZUL, "line.size": "L", "line.marker_enabled": False}}})
card("c_raros", "Días fuera de lo normal",
     "QUÉ MIDE: días en que las visitas fueron muy distintas a lo habitual. Cada día se compara con los mismos días de la semana (ej.: un martes contra los 6 martes anteriores) para no confundir el fin de semana con una caída. CÓMO LEERLO: 'Veces lo normal' = 3 significa que ese día hubo el triple de visitas de lo esperado.",
     "table", """select fecha as "Fecha", sesiones as "Visitas ese día",
                       round(base_28d, 0)::int as "Lo normal para ese día",
                       case anomalia when 'pico' then 'Subió mucho' else 'Cayó mucho' end as "Qué pasó",
                       round(sesiones / nullif(base_28d, 0), 1) as "Veces lo normal"
                from analytics_ga4_marts.mart_kpis_diarios where anomalia is not null order by fecha desc limit 12""")
card("c_semanal", "Visitas semana a semana",
     "QUÉ MIDE: total de visitas por semana (últimas 26). CÓMO LEERLO: sirve para ver si tu web crece de forma sostenida. La última barra puede ser más baja porque la semana todavía no terminó.",
     "bar", """select semana_inicio as "Semana (lunes)", sesiones as "Visitas"
               from analytics_ga4_marts.mart_ejecutivo_semanal where semana_inicio > @R@ - 182 order by 1""",
     **{"graph.dimensions": ["Semana (lunes)"], "graph.metrics": ["Visitas"], "graph.y_axis.title_text": "Visitas",
        "series_settings": {"Visitas": {"color": AZUL}}})

# ---- 2. Adquisición
card("a_canal", "¿Por dónde llegan tus visitantes? (90 días)",
     "QUÉ MIDE: de dónde viene la gente que entra a tu web: escribe tu dirección directamente (Directo), te encuentra en Google, viene desde redes sociales, desde anuncios, etc. CÓMO LEERLO: la barra más larga es el canal que más visitas trae.",
     "row", f"""select {canal_es()} as "Canal", sum(sesiones) as "Visitas"
                from analytics_ga4_marts.fct_trafico_diario where fecha > @R@ - 90 group by 1 order by 2 desc""",
     **{"graph.dimensions": ["Canal"], "graph.metrics": ["Visitas"], "graph.show_values": True,
        "series_settings": {"Visitas": {"color": AZUL}}})
card("a_calidad", "¿Qué canal trae visitas que sí se quedan? (90 días)",
     "QUÉ MIDE: de cada 100 visitas de un canal, cuántas 'se quedaron' (más de 10 segundos, 2+ páginas o una acción). CÓMO LEERLO: más alto = visitantes más interesados. Solo se muestran canales con al menos 30 visitas, porque con menos el porcentaje no es confiable.",
     "row", f"""select {canal_es()} as "Canal", sum(sesiones_engagement) / nullif(sum(sesiones), 0) as "Se quedaron"
                from analytics_ga4_marts.fct_trafico_diario where fecha > @R@ - 90
                group by 1 having sum(sesiones) >= 30 order by 2 desc""",
     **{"graph.dimensions": ["Canal"], "graph.metrics": ["Se quedaron"], "graph.show_values": True,
        "column_settings": pct("Se quedaron", dec=0), "series_settings": {"Se quedaron": {"color": AQUA}}})
card("a_mensual", "Evolución mensual de visitas por canal (12 meses)",
     "QUÉ MIDE: cuántas visitas aportó cada canal cada mes. CÓMO LEERLO: cada color es un canal (siempre el mismo color). Si una franja se ensancha, ese canal gana peso; si se achica, lo pierde.",
     "bar", f"""select mes as "Mes", {canal_es()} as "Canal", sum(sesiones) as "Visitas"
                from analytics_ga4_marts.mart_canales_mensual
                where mes >= date_trunc('month', @R@) - interval 11 month group by 1, 2 order by 1""",
     **{"graph.dimensions": ["Mes", "Canal"], "graph.metrics": ["Visitas"], "stackable.stack_type": "stacked",
        "graph.y_axis.title_text": "Visitas", "series_settings": {k: {"color": v} for k, v in COLOR_CANAL.items()}})
card("a_fuentes", "Fuentes de visitas: ¿suben o bajan?",
     "QUÉ MIDE: cada fuente concreta (por ejemplo 'google / organic' = Google sin pagar) con sus visitas de los últimos 30 días frente a los 30 anteriores. CÓMO LEERLO: 'Subiendo' o 'Bajando' aparece cuando el cambio es mayor al 10%. 'Nueva' = antes no traía visitas.",
     "table", """select fuente as "Fuente", medio as "Tipo", sesiones_actual as "Visitas (30 días)",
                        sesiones_previo as "Visitas (30 días antes)", variacion as "Cambio",
                        case tendencia when 'creciendo' then 'Subiendo' when 'cayendo' then 'Bajando'
                             when 'estable' then 'Estable' when 'nueva' then 'Nueva' else 'Sin visitas ahora' end as "Tendencia"
                 from analytics_ga4_marts.mart_fuentes_30d order by sesiones_actual desc, sesiones_previo desc limit 20""",
     **{"column_settings": pct("Cambio", dec=0)})
card("a_accion", "¿Dónde poner más esfuerzo? (90 días)",
     "QUÉ MIDE: cruza CUÁNTAS visitas trae una fuente con QUÉ TAN BUENAS son (qué parte se queda). CÓMO LEERLO: 'Potenciar' = mucho volumen y buena calidad, ahí conviene invertir. 'Mejorar' = trae mucha gente pero se va rápido: revisa lo que ve al llegar. 'Probar más' = pocas visitas pero muy buenas. Solo fuentes con 30+ visitas.",
     "table", """select fuente as "Fuente", medio as "Tipo", sesiones as "Visitas (90 días)",
                        tasa_engagement as "Se quedaron",
                        case left(accion_sugerida, 1)
                            when '1' then 'Potenciar: mucho volumen y buena calidad'
                            when '2' then 'Mejorar: trae mucha gente, pero se va rápido'
                            when '3' then 'Probar más: pocas visitas pero de buena calidad'
                            else 'Vigilar: poco volumen y poca calidad' end as "Qué hacer"
                 from analytics_ga4_marts.mart_calidad_trafico order by sesiones desc""",
     **{"column_settings": pct("Se quedaron", dec=0)})

# ---- 3. Contenido
card("p_top", "Las 10 páginas más vistas (30 días)",
     "QUÉ MIDE: las páginas con más vistas en los últimos 30 días. '/' es tu portada. CÓMO LEERLO: aquí está lo que más atrae; mira abajo cuáles de ellas además retienen a la gente.",
     "row", """select ruta as "Página", vistas as "Vistas" from analytics_ga4_marts.mart_paginas_30d order by vistas desc limit 10""",
     **{"graph.dimensions": ["Página"], "graph.metrics": ["Vistas"], "graph.show_values": True,
        "series_settings": {"Vistas": {"color": AZUL}}})
card("p_tabla", "Diagnóstico de cada página (30 días)",
     "QUÉ MIDE: para cada página, cuántas vistas tuvo, cómo cambió y qué parte de los lectores NO se fue de inmediato. Se compara contra el promedio de tu propio sitio. CÓMO LEERLO: 'Estrella' = muchas vistas y buena lectura. 'Oportunidad' = muchas vistas pero la gente se va rápido: es la que más conviene mejorar. 'Joya oculta' = pocas vistas pero se lee muy bien: promociónala. Con menos de 5 vistas no se opina.",
     "table", """select ruta as "Página", vistas as "Vistas", variacion as "Cambio vs 30 días antes",
                        tasa_no_rebote as "Siguieron leyendo",
                        case when clasificacion like 'Estrella%' then 'Estrella: muchas vistas y buena lectura'
                             when clasificacion like 'Oportunidad%' then 'Oportunidad: muchas vistas, pero se van rápido'
                             when clasificacion like 'Joya%' then 'Joya oculta: pocas vistas, se lee muy bien'
                             when clasificacion like 'Bajo%' then 'Muy pocas vistas para opinar' else 'Normal' end as "Diagnóstico"
                 from analytics_ga4_marts.mart_paginas_30d order by vistas desc limit 30""",
     **{"column_settings": pct("Cambio vs 30 días antes", "Siguieron leyendo", dec=0)})
card("p_secciones", "¿Qué secciones de tu web se leen más? (6 meses)",
     "QUÉ MIDE: las vistas de cada sección (lo que va después de la primera '/' en la dirección: /blog, /insights, /cuenta…) mes a mes. CÓMO LEERLO: te dice en qué parte de tu web pone la atención la gente. Las 5 secciones más vistas van por separado y el resto se junta en 'Otras'.",
     "bar", """with s as (
                    select mes, case when seccion = '(home)' then 'Portada' else '/' || seccion end as seccion, vistas
                    from analytics_ga4_marts.mart_secciones_mensual where mes >= date_trunc('month', @R@) - interval 5 month),
                top as (select seccion from s group by 1 order by sum(vistas) desc limit 5)
                select mes as "Mes", case when seccion in (select seccion from top) then seccion else 'Otras' end as "Sección",
                       sum(vistas) as "Vistas" from s group by 1, 2 order by 1""",
     **{"graph.dimensions": ["Mes", "Sección"], "graph.metrics": ["Vistas"], "stackable.stack_type": "stacked",
        "graph.y_axis.title_text": "Vistas",
        "series_settings": {"Portada": {"color": AZUL}, "Otras": {"color": GRIS}}})

# ---- 4. Audiencia
card("u_paises", "¿De qué países te visitan? (30 días)",
     "QUÉ MIDE: visitas por país en los últimos 30 días, con el porcentaje que representa cada uno. CÓMO LEERLO: tu público principal es el país con la barra más larga.",
     "row", """select pais as "País", sesiones as "Visitas" from analytics_ga4_marts.mart_paises_30d order by sesiones desc limit 8""",
     **{"graph.dimensions": ["País"], "graph.metrics": ["Visitas"], "graph.show_values": True,
        "series_settings": {"Visitas": {"color": AZUL}}})
card("u_paises_t", "Países: cuánto pesa cada uno y qué tan bien responde",
     "QUÉ MIDE: por país, las visitas, qué porcentaje del total representa y cuántas de esas visitas 'se quedaron' (más de 10 segundos, 2+ páginas o una acción).",
     "table", """select pais as "País", sesiones as "Visitas (30 días)", participacion as "% del total", tasa_engagement as "Se quedaron"
                 from analytics_ga4_marts.mart_paises_30d order by sesiones desc limit 12""",
     **{"column_settings": pct("% del total", "Se quedaron", dec=0)})
card("u_ciudades", "Ciudades principales (30 días)",
     "QUÉ MIDE: las ciudades desde donde más te visitan. Si ves '(sin dato)', GA4 no pudo saber la ciudad (suele pasar con VPN o privacidad activada).",
     "table", """select ciudad as "Ciudad", pais as "País", sesiones as "Visitas" from analytics_ga4_marts.mart_ciudades_30d
                 order by sesiones desc limit 10""")
card("u_disp", "¿Desde qué aparato te visitan? (3 meses)",
     "QUÉ MIDE: qué parte de tus visitas llega desde celular, computadora o tableta. CÓMO LEERLO: si la mayoría viene del celular, tu web debe verse y cargar muy bien en pantallas chicas.",
     "row", """select case dispositivo when 'mobile' then 'Celular' when 'desktop' then 'Computadora' when 'tablet' then 'Tableta' else 'Otro' end as "Aparato",
                      sum(sesiones) as "Visitas" from analytics_ga4_marts.mart_tecnologia_mensual
               where mes >= date_trunc('month', @R@) - interval 2 month group by 1 order by 2 desc""",
     **{"graph.dimensions": ["Aparato"], "graph.metrics": ["Visitas"], "graph.show_values": True,
        "series_settings": {"Visitas": {"color": AZUL}}})
card("u_disp_q", "¿En qué aparato se quedan más? (3 meses)",
     "QUÉ MIDE: de cada 100 visitas desde cada aparato, cuántas 'se quedaron'. CÓMO LEERLO: si un aparato rinde mucho peor que otro, es señal de que tu web se ve o funciona peor ahí.",
     "row", """select case dispositivo when 'mobile' then 'Celular' when 'desktop' then 'Computadora' when 'tablet' then 'Tableta' else 'Otro' end as "Aparato",
                      sum(sesiones * tasa_engagement) / nullif(sum(sesiones), 0) as "Se quedaron"
               from analytics_ga4_marts.mart_tecnologia_mensual
               where mes >= date_trunc('month', @R@) - interval 2 month group by 1 having sum(sesiones) >= 30 order by 2 desc""",
     **{"graph.dimensions": ["Aparato"], "graph.metrics": ["Se quedaron"], "graph.show_values": True,
        "column_settings": pct("Se quedaron", dec=0), "series_settings": {"Se quedaron": {"color": AQUA}}})
card("u_nav", "Navegadores y sistemas más usados (3 meses)",
     "QUÉ MIDE: el programa con el que la gente abre tu web (Chrome, Safari…) y su sistema (Android, iOS, Windows…). Útil para probar que tu web funcione bien justo en lo que más se usa.",
     "table", """select navegador as "Navegador", sistema_operativo as "Sistema", sum(sesiones) as "Visitas",
                        sum(sesiones * tasa_engagement) / nullif(sum(sesiones), 0) as "Se quedaron"
                 from analytics_ga4_marts.mart_tecnologia_mensual where mes >= date_trunc('month', @R@) - interval 2 month
                 group by 1, 2 order by 3 desc limit 10""",
     **{"column_settings": pct("Se quedaron", dec=0)})

# ---- 5. Comportamiento y retención
EV = """case evento
    when 'page_view' then 'Vio una página' when 'session_start' then 'Empezó una visita'
    when 'first_visit' then 'Primera visita de una persona nueva' when 'user_engagement' then 'Estuvo leyendo o interactuando'
    when 'scroll' then 'Bajó hasta el final de la página' when 'landing_view' then 'Vio una página de aterrizaje'
    when 'form_start' then 'Empezó a llenar un formulario' when 'form_submit' then 'Envió un formulario'
    when 'click' then 'Hizo clic en un enlace que sale de tu web' when 'engaged_read' then 'Lectura completa de un artículo'
    when 'registration_form_started' then 'Empezó el registro' when 'hero_registration_click' then 'Clic en el botón de registro de la portada'
    else evento end"""
card("b_eventos", "¿Qué hace la gente en tu web? (30 días)",
     "QUÉ MIDE: las acciones que registra tu web (cada una se llama 'evento'). Mostramos las 10 más frecuentes con su nombre en palabras simples. CÓMO LEERLO: 'Vio una página' y 'Empezó una visita' son lo normal; lo interesante son las acciones que muestran interés real: bajar hasta el final, leer completo, llenar un formulario.",
     "row", f"""select {EV} as "Acción", sum(conteo) as "Veces" from analytics_ga4_marts.mart_eventos_diario
                where fecha > @R@ - 30 group by 1 order by 2 desc limit 10""",
     **{"graph.dimensions": ["Acción"], "graph.metrics": ["Veces"], "graph.show_values": True,
        "series_settings": {"Veces": {"color": AZUL}}})
scalar("b_embudo", "De cada 100 que empiezan un formulario, ¿cuántos lo envían? (90 días)",
       "QUÉ MIDE: la proporción de formularios que se terminan frente a los que se empiezan. CÓMO LEERLO: 75% = de cada 100 personas que empiezan, 75 lo envían. Si es bajo, el formulario puede ser largo o confuso. Si supera 100%, algún formulario se envía sin pasar por el evento de inicio.",
       """select sum(case when evento = 'form_submit' then conteo end) / nullif(sum(case when evento = 'form_start' then conteo end), 0) as valor
          from analytics_ga4_marts.mart_eventos_diario where fecha > @R@ - 90""", percent=True)
card("b_forms", "Formularios enviados por semana",
     "QUÉ MIDE: cuántos formularios se enviaron cada semana (últimas 52). CÓMO LEERLO: son tus 'resultados' reales. Un salto suele coincidir con una campaña, un post o un correo: compáralo con el tablero de Adquisición.",
     "bar", """select semana_inicio as "Semana (lunes)", conteo as "Formularios enviados"
               from analytics_ga4_marts.mart_eventos_semanal where es_conversion and semana_inicio > @R@ - 364 order by 1""",
     **{"graph.dimensions": ["Semana (lunes)"], "graph.metrics": ["Formularios enviados"],
        "graph.y_axis.title_text": "Formularios", "series_settings": {"Formularios enviados": {"color": NARANJA}}})
card("b_dau", "¿Cuántas personas distintas te visitan por día? (120 días)",
     "QUÉ MIDE: personas diferentes que entraron cada día (línea clara) y su promedio de 7 días (línea fuerte). CÓMO LEERLO: una misma persona que entra 3 veces el mismo día cuenta una sola vez. Es el mejor termómetro de tu audiencia real.",
     "line", """select fecha as "Fecha", dau as "Personas ese día", round(dau_prom_7d, 1) as "Promedio de 7 días"
                from analytics_ga4_marts.mart_actividad_usuarios where fecha > @R@ - 120 order by 1""",
     **{"graph.dimensions": ["Fecha"], "graph.metrics": ["Personas ese día", "Promedio de 7 días"],
        "graph.y_axis.title_text": "Personas", "graph.x_axis.title_text": "",
        "series_settings": {"Personas ese día": {"color": AZUL_SUAVE, "line.size": "S", "line.marker_enabled": False},
                            "Promedio de 7 días": {"color": AZUL, "line.size": "L", "line.marker_enabled": False}}})
card("b_glosario", "Diccionario de acciones de tu web (30 días)",
     "Qué significa cada acción que registra tu web y cuántas veces ocurrió. Los nombres técnicos son los que ves en Google Analytics. Los significados de las acciones propias de tu web (form_*, landing_view, engaged_read, hero_registration_click…) están deducidos de su nombre: confírmalos con quien configuró el sitio.",
     "table", f"""select evento as "Nombre técnico", {EV} as "Qué significa", sum(conteo) as "Veces (30 días)"
                  from analytics_ga4_marts.mart_eventos_diario where fecha > @R@ - 30 group by evento order by 3 desc limit 20""")

# ---------------------------------------------------------------- tableros
GLOSARIO = """**Palabras que verás en todos los tableros**

- **Visita (sesión):** cada vez que alguien entra a tu web. Una persona puede hacer varias visitas.
- **Persona (usuario):** alguien distinto. Si entra 5 veces, sigue siendo 1 persona.
- **Se quedó (interacción):** una visita donde la persona estuvo más de 10 segundos, vio 2 o más páginas, o hizo una acción importante.
- **Rebote:** lo contrario: entró y se fue enseguida sin hacer nada. Un rebote alto en una página que quieres que se lea es una señal de alerta.
- **Canal / fuente:** el camino por el que llegó: escribió tu dirección, te encontró en Google, vino desde una red social, etc."""

DASHBOARDS = [
    {"name": "1. Resumen: ¿cómo va mi web?",
     "description": "Visión general en 1 minuto: cuánta gente llega, si crece, y qué días fueron raros.",
     "rows": [
         [("t", 18, 5, "# ¿Cómo va mi web?\nEste es el tablero para mirar primero. En **10 segundos** te dice si tu web crece o se estanca; más abajo ves el detalle día por día.\n\n"
                      "**Cómo usarlo:** mira los números de arriba (últimos 30 días) y luego la línea de tendencia. Pasa el mouse por cualquier gráfico para ver el valor exacto; "
                      "el icono **ⓘ** de cada tarjeta explica qué mide.\n\n" + "_Nota: tu web tiene pocas visitas por día, así que es normal ver altibajos grandes. Fíjate en la tendencia, no en un día suelto._"),
          ("c", 6, 5, "k_hasta")],
         [("c", 4, 4, "k_visitas"), ("c", 4, 4, "k_cambio"), ("c", 4, 4, "k_nuevos"), ("c", 4, 4, "k_engage"),
          ("c", 4, 4, "k_forms"), ("c", 4, 4, "k_dau")],
         [("t", 24, 2, "## Tu tendencia\nLa línea fuerte es la que importa: si sube, tu web gana visitas.")],
         [("c", 24, 7, "c_diario")],
         [("t", 24, 2, "## Semana a semana\nUna mirada más calmada: sumando las visitas de cada semana.")],
         [("c", 24, 6, "c_semanal")],
         [("t", 24, 2, "## Días que se salieron de lo normal\nSi un día se disparó o se hundió, aparece aquí. Los picos suelen tener explicación: un post compartido, una campaña, un correo.")],
         [("c", 24, 6, "c_raros")],
         [("t", 24, 6, GLOSARIO)],
     ]},
    {"name": "2. ¿De dónde llegan mis visitantes?",
     "description": "Qué canales y fuentes traen gente, y cuáles traen gente que de verdad se interesa.",
     "rows": [
         [("t", 24, 4, "# ¿De dónde llegan mis visitantes?\nNo todas las visitas valen lo mismo: algunas llegan, miran 3 segundos y se van; otras leen y vuelven. Este tablero separa **cantidad** (cuánta gente trae cada canal) de **calidad** (cuánta se queda).\n\n"
                      "**Idea clave:** el mejor canal no es el que más trae, sino el que trae gente que se queda.")],
         [("c", 12, 7, "a_canal"), ("c", 12, 7, "a_calidad")],
         [("t", 24, 2, "## ¿Cómo cambió con el tiempo?\nSi un canal crece mes a mes, lo que estás haciendo ahí funciona.")],
         [("c", 24, 7, "a_mensual")],
         [("t", 24, 2, "## Fuente por fuente\nEl detalle de cada fuente concreta y si está subiendo o bajando respecto al mes anterior.")],
         [("c", 24, 8, "a_fuentes")],
         [("t", 24, 2, "## ¿Dónde pongo más esfuerzo?\nUna recomendación simple para cada fuente según su volumen y su calidad.\n\n_Aviso: tu GA4 no entrega 'conversiones por fuente', por eso la calidad se mide con 'se quedaron'._")],
         [("c", 24, 8, "a_accion")],
     ]},
    {"name": "3. ¿Qué contenido funciona?",
     "description": "Qué páginas y secciones atraen y retienen, cuáles hay que mejorar y cuáles promocionar.",
     "rows": [
         [("t", 24, 5, "# ¿Qué contenido funciona?\nPara quien escribe posts: aquí ves **qué se lee** y **qué se abandona**.\n\n"
                      "**Cómo leer los diagnósticos:** ⭐ *Estrella* = muchas vistas y buena lectura (hazlo más). ⚠️ *Oportunidad* = muchas vistas pero la gente se va rápido (mejora el inicio, el título o la carga). 💎 *Joya oculta* = pocas vistas pero se lee muy bien (compártela más).")],
         [("c", 12, 8, "p_top"), ("c", 12, 8, "p_secciones")],
         [("t", 24, 2, "## El diagnóstico de cada página\nLas 30 páginas más vistas, con su veredicto.")],
         [("c", 24, 10, "p_tabla")],
         [("t", 24, 3, "_Próximamente: con la sincronización de los 'reportes personalizados' de Airbyte se activará el análisis de **páginas de entrada** (cuál es la primera página que ve la gente y cuál la hace huir)._")],
     ]},
    {"name": "4. ¿Quién me visita?",
     "description": "País, ciudad y aparato desde donde te visitan, y qué tan bien responde cada grupo.",
     "rows": [
         [("t", 24, 4, "# ¿Quién me visita?\nConocer a tu público te ayuda a decidir **en qué idioma, a qué hora y con qué formato** escribir.\n\n"
                      "Aquí ves de qué países y ciudades vienen, y con qué aparato entran. Si la mayoría usa celular, tu web debe estar pensada primero para pantallas chicas.")],
         [("c", 12, 7, "u_paises"), ("c", 12, 7, "u_paises_t")],
         [("c", 24, 6, "u_ciudades")],
         [("t", 24, 2, "## ¿Con qué aparato entran?\nCelular, computadora o tableta, y en cuál se quedan más.")],
         [("c", 12, 6, "u_disp"), ("c", 12, 6, "u_disp_q")],
         [("c", 24, 7, "u_nav")],
     ]},
    {"name": "5. ¿Qué hacen y vuelven?",
     "description": "Acciones dentro de la web, formularios enviados y cuántas personas distintas te visitan cada día.",
     "rows": [
         [("t", 24, 4, "# ¿Qué hace la gente y si vuelve?\nAcá ves lo que pasa **después** de que llegan: qué acciones hacen, si completan tus formularios y cuántas personas distintas te visitan cada día.\n\n"
                      "Los **formularios enviados** son tu resultado más concreto: son personas que dieron el paso de contactarte o registrarse.")],
         [("c", 8, 5, "b_embudo"), ("c", 16, 7, "b_eventos")],
         [("t", 24, 2, "## Tus resultados en el tiempo\nCuántos formularios se enviaron cada semana.")],
         [("c", 24, 6, "b_forms")],
         [("t", 24, 2, "## Tu audiencia real\nPersonas distintas por día: la forma más honesta de medir cuánta gente te lee.")],
         [("c", 24, 7, "b_dau")],
         [("t", 24, 2, "## Diccionario\nQué significa cada acción que registra tu web.")],
         [("c", 24, 9, "b_glosario")],
     ]},
]


def main():
    # 1) colección limpia
    for c in api("GET", "/api/collection"):
        if c.get("name") == COLECCION and not c.get("archived"):
            api("PUT", f"/api/collection/{c['id']}", {"archived": True})
    col = api("POST", "/api/collection", {"name": COLECCION,
              "description": DESCRIPCION})
    cid = col["id"]

    # 2) tarjetas
    ids = {}
    for key, name, desc, display, sql, settings in CARDS:
        body = {"name": name, "description": desc, "display": display, "collection_id": cid, "type": "question",
                "dataset_query": {"database": DB, "type": "native", "native": {"query": " ".join(sql.split()), "template-tags": {}}},
                "visualization_settings": settings}
        ids[key] = api("POST", "/api/card", body)["id"]
    print(f"{len(ids)} tarjetas creadas")

    # 3) tableros
    nuevo = -1
    for d in DASHBOARDS:
        dash = api("POST", "/api/dashboard", {"name": d["name"], "description": d["description"], "collection_id": cid})
        dashcards, row = [], 0
        for fila in d["rows"]:
            col_, alto = 0, max(i[2] for i in fila)
            for tipo, w, h, x in fila:
                base = {"id": nuevo, "row": row, "col": col_, "size_x": w, "size_y": h, "parameter_mappings": []}
                nuevo -= 1
                if tipo == "c":
                    base.update(card_id=ids[x], visualization_settings={})
                else:
                    base.update(card_id=None, visualization_settings={
                        "virtual_card": {"name": None, "display": "text", "visualization_settings": {}, "dataset_query": {}, "archived": False},
                        "text": x})
                    if x.startswith("!["):   # cabecera de imagen: sin marco
                        base["visualization_settings"]["dashcard.background"] = False
                dashcards.append(base)
                col_ += w
            row += alto
        api("PUT", f"/api/dashboard/{dash['id']}", {"dashcards": dashcards})
        print(f"tablero: {d['name']}  ->  {URL}/dashboard/{dash['id']}")

    # 4) verificación: ejecutar cada tarjeta
    malas = 0
    for key, cid_ in ids.items():
        r = api("POST", f"/api/card/{cid_}/query", {}, fatal=False)
        if r.get("status") != "completed" or r.get("error"):
            malas += 1
            print(f"  FALLA {key}: {str(r.get('error'))[:300]}")
        else:
            print(f"  ok {key:12s} {len(r['data']['rows'])} filas")
    print("TARJETAS CON ERROR:", malas)


if __name__ == "__main__":
    main()
    import cabeceras_web
    cabeceras_web.aplicar()   # cabeceras de marca, las mismas de los tableros de Instagram
