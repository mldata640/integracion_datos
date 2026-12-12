#!/usr/bin/env python3
"""Construye en Metabase los tableros de la base mldata_demo (CSV de Google Drive) con la identidad de ML DATA.

    python3 metabase/build_dashboards_demo.py

Toma METABASE_API_KEY del entorno o de dbt/.env. Agrega la conexión md:mldata_demo si falta.
Es idempotente: archiva su colección y la recrea. No toca las de Google Analytics ni Instagram.
Metabase solo muestra las tablas de analytics_demo_marts (agregadas o con seudónimos).
"""
import time

import build_dashboards_instagram as ig   # carga la API key y los ayudantes de marca
from build_dashboards_instagram import AZUL, INDIGO, CIELO, ayuda, c, destacado, guia, seccion, tabla, texto
import build_dashboards as mb
from build_dashboards import card, scalar, pct

NOMBRE_BD = "ML DATA — Demo Drive"
M = "analytics_demo_marts"

mb.COLECCION = "ML DATA — Demo Drive"
mb.DESCRIPCION = "CSV de Google Drive (dbt + MotherDuck). Se regeneran con metabase/build_dashboards_demo.py"
mb.CARDS.clear()


def conexion():
    """Id de la conexión a md:mldata_demo; la crea si no existe y oculta lo que no son marts."""
    bases = mb.api("GET", "/api/database")["data"]
    bd = next((b for b in bases if b.get("details", {}).get("database_file") == "md:mldata_demo"), None)
    if bd is None:
        modelo = next(b for b in bases if b.get("details", {}).get("database_file") == "md:web_analytics")
        detalles = {k: v for k, v in modelo["details"].items() if v is not None}
        detalles["database_file"] = "md:mldata_demo"
        bd = mb.api("POST", "/api/database", {"engine": "duckdb", "name": NOMBRE_BD, "details": detalles})
    mb.api("POST", f"/api/database/{bd['id']}/sync_schema", {})
    for _ in range(30):
        tablas = mb.api("GET", f"/api/database/{bd['id']}/metadata?include_hidden=true").get("tables", [])
        if any(t["schema"] == M for t in tablas):
            break
        time.sleep(4)
    ocultas = [t["id"] for t in tablas if t["schema"] != M]
    for t in ocultas:
        mb.api("PUT", f"/api/table/{t}", {"visibility_type": "hidden"})
    print(f"conexión {bd['id']}: {len(tablas) - len(ocultas)} marts visibles, {len(ocultas)} tablas ocultas")
    return bd["id"]


def barras(key, name, desc, sql, dim, metrica, display="row", **extra):
    card(key, name, desc, display, sql, **{
        "graph.dimensions": [dim], "graph.metrics": [metrica], "graph.show_values": True,
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {metrica: {"color": AZUL}}, **extra})


def total(key, name, mide, leer, hacer, sql, percent=False):
    scalar(key, name, ayuda(mide, leer, hacer), sql, percent=percent)


# ================================================================ 01 · resumen
total("conj", "Conjuntos de datos", "cuántos archivos distintos se reconocieron en la carga de Drive.",
      "cada uno tiene sus propias columnas.", "si agregás un archivo nuevo, hay que sumarlo al modelo de dbt.",
      f"select count(*) as valor from {M}.mart_demo_inventario")
total("regs", "Registros limpios", "registros sin repetir, sumando todos los conjuntos.",
      "no son personas únicas: alguien puede estar en varios.", "usalo para controlar que la carga no pierda datos.",
      f"select sum(registros_limpios) as valor from {M}.mart_demo_inventario")
total("carga", "Datos cargados el", "la fecha de la última carga desde Drive (hora UTC).",
      "no es la fecha de los datos, que va de 2017 a 2024.", "si cambiaste un archivo, volvé a sincronizar y correr dbt.",
      f"select strftime(max(cargado_en), '%d/%m/%Y') as valor from {M}.mart_demo_inventario")
tabla("inv", "Qué hay en la carga de Drive",
      ayuda("filas recibidas y registros limpios por conjunto.",
            "menos registros que filas = había repetidos. En las listas hay más porque cada fila trae dos usuarios.",
            "si «Interacción por usuario» llega duplicada, revisá si el archivo está dos veces en Drive."),
      f"""select nombre as "Conjunto", filas_crudas as "Filas recibidas", registros_limpios as "Registros limpios"
          from {M}.mart_demo_inventario order by 3 desc""")
destacado("inv_bar", "Registros limpios por conjunto · en amarillo, el más grande",
          ayuda("el tamaño de cada conjunto.", "la barra amarilla concentra más datos.",
                "grande no es lo mismo que útil: priorizá el que responda tu pregunta."),
          f"""with t as (select nombre, registros_limpios as v, row_number() over (order by registros_limpios desc) as n from {M}.mart_demo_inventario)
              select nombre as "Conjunto", case when n = 1 then v end as "El más grande", case when n > 1 then v end as "Resto" from t order by n""",
          "Conjunto", "El más grande", "Resto")

# ================================================================ 02 · publicaciones
P = f"{M}.mart_demo_publicaciones"
total("p_n", "Publicaciones", "piezas de @asukasingluten incluidas en el archivo.", "cubren de noviembre 2022 a julio 2023.",
      "es una foto de ese período, no el estado actual.", f"select count(*) as valor from {P}")
total("p_mg", "Me gusta", "la suma de me gusta de esas piezas.", "se mide al momento de la extracción.",
      "comparalo por mes y por formato.", f"select sum(me_gusta) as valor from {P}")
total("p_com", "Comentarios", "la suma de comentarios.", "incluye respuestas de la propia cuenta si las hubo.",
      "buscá qué piezas abrieron conversación.", f"select sum(comentarios) as valor from {P}")
total("p_med", "Interacción típica", "me gusta más comentarios de la publicación del medio.",
      "la mitad de las piezas logra más y la mitad menos.", "usalo como vara: lo que la supera, repetilo.",
      f"select median(interacciones) as valor from {P}")
card("p_mes", "Interacciones por mes y formato",
     ayuda("me gusta y comentarios acumulados según el mes de publicación.", "el primer y el último mes están incompletos.",
           "mirá qué meses subieron y qué se publicó."),
     "bar", f"""select mes as "Mes", formato as "Formato", me_gusta + comentarios as "Interacciones" from {M}.mart_demo_mensual order by 1, 2""",
     **{"graph.dimensions": ["Mes", "Formato"], "graph.metrics": ["Interacciones"], "stackable.stack_type": "stacked",
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Reel": {"color": AZUL}, "Foto o carrusel": {"color": CIELO}}})
barras("p_fmt", "Interacción típica por formato",
       ayuda("la mediana de interacciones de cada formato.", "con 24 piezas por formato, diferencias chicas no dicen nada.",
             "si están parejos, elegí por costo de producción."),
       f"""select formato as "Formato", interaccion_tipica as "Interacción típica" from {M}.mart_demo_formatos order by 2 desc""",
       "Formato", "Interacción típica")
barras("p_dia", "Interacción típica por día de publicación",
       ayuda("la mediana según el día de la semana.", "son pocas piezas por día: tratalo como pista.",
             "probá el mejor día durante 4 semanas antes de decidir."),
       f"""select substr(dia_nombre, 4) as "Día", median(interacciones) as "Interacción típica" from {P} group by dia_nombre order by dia_nombre""",
       "Día", "Interacción típica", display="bar")
destacado("p_top", "Las 10 piezas con más interacción · en amarillo, la primera",
          ayuda("las diez publicaciones con más me gusta y comentarios.", "la amarilla es la referencia a repetir.",
                "buscá el tema común entre las tres primeras."),
          f"""select puesto || '. ' || strftime(fecha, '%d/%m/%y') || ' · ' || formato as "Pieza",
                     case when puesto = 1 then interacciones end as "La primera", case when puesto > 1 then interacciones end as "Las demás"
              from {P} where puesto <= 10 order by puesto""", "Pieza", "La primera", "Las demás")
tabla("p_tabla", "Detalle de las publicaciones",
      ayuda("cada pieza con su texto y enlace.", "ordenadas por interacción.", "abrí las primeras y anotá gancho, tema y formato."),
      f"""select puesto as "N.º", strftime(fecha, '%d/%m/%y') as "Fecha", formato as "Formato", titulo as "Texto",
                 me_gusta as "Me gusta", comentarios as "Comentarios", enlace as "Ver" from {P} order by puesto""",
      enlaces=("Ver",), texto=("Texto",), **{"table.column_widths": [45, 85, 120, 420, 90, 110, 60]})

# ================================================================ 03 · comunidad
total("u_n", "Usuarios con registro", "usuarios distintos del archivo de interacción.", "se muestran con seudónimo.",
      "mirá abajo cuántos repiten.", f"select count(*) as valor from {M}.mart_demo_usuarios")
total("u_rep", "Vuelven a interactuar", "de cada 100 usuarios, cuántos interactuaron 2 veces o más.", "más alto = comunidad que regresa.",
      "invitá a quienes interactuaron una vez a una segunda acción.",
      f"select count(*) filter (where interacciones >= 2) / count(*) as valor from {M}.mart_demo_usuarios", percent=True)
total("u_con", "Contactos en agenda", "teléfonos distintos en la agenda.", "no indica consentimiento para escribirles.",
      "antes de una campaña, confirmá que aceptaron recibir mensajes.", f"select sum(contactos) as valor from {M}.mart_demo_contactos")
destacado("u_seg", "De dónde sale la interacción · en amarillo, los más fieles",
          ayuda("qué parte de las interacciones aporta cada grupo.", "compará con la cantidad de usuarios de al lado.",
                "cuidá al grupo más fiel: son pocos y pesan mucho."),
          f"""select substr(segmento, 4) as "Grupo", case when segmento like '4%' then peso_interacciones end as "Muy fieles",
                     case when segmento not like '4%' then peso_interacciones end as "Otros grupos" from {M}.mart_demo_segmentos order by segmento""",
          "Grupo", "Muy fieles", "Otros grupos", porcentaje=True)
barras("u_cant", "Usuarios en cada grupo",
       ayuda("cuántos usuarios hay según sus interacciones.", "lo normal es que la mayoría interactúe una sola vez.",
             "tu meta: pasar gente del primer grupo al segundo."),
       f"""select substr(segmento, 4) as "Grupo", usuarios as "Usuarios" from {M}.mart_demo_segmentos order by segmento""",
       "Grupo", "Usuarios")
barras("u_listas", "Cruce entre las dos listas de usuarios",
       ayuda("cuántos usuarios están en una lista, en la otra o en ambas.", "casi no se superponen: son públicos distintos.",
             "no asumas que un mensaje para una lista sirve para la otra."),
       f"""select grupo as "Grupo", usuarios as "Usuarios" from {M}.mart_demo_listas order by 2 desc""", "Grupo", "Usuarios")
barras("u_pais", "Contactos por país del teléfono",
       ayuda("el país según el prefijo del número.", "indica dónde se registró la línea, no dónde vive la persona.",
             "ajustá horarios y moneda al país principal."),
       f"""select pais as "País", contactos as "Contactos" from {M}.mart_demo_contactos order by 2 desc""", "País", "Contactos")

# ================================================================ 04 · formularios y encuestas
Q = f"{M}.mart_demo_respuestas"
E = f"{Q} where conjunto = 'encuesta_candidatos_2022'"
K = f"{Q} where conjunto = 'capacitacion_2017'"
barras("f_form", "Respuestas por formulario",
       ayuda("cuántas personas completaron cada formulario.", "son campañas distintas, de años distintos.",
             "usalo para estimar la convocatoria de la próxima."),
       f"""select formulario as "Formulario", sum(respuestas) as "Respuestas" from {Q} group by 1 order by 1""", "Formulario", "Respuestas")
tabla("f_ritmo", "Cuánto tardan en llegar las respuestas",
      ayuda("duración de cada formulario y peso de sus dos primeros días.", "alto en los primeros días = el empuje inicial define el resultado.",
            "prepará el envío fuerte y un recordatorio antes del tercer día."),
      f"""with a as (select formulario, fecha, sum(respuestas) as n from {Q} group by 1, 2),
               b as (select *, min(fecha) over (partition by formulario) as ini from a)
          select formulario as "Formulario", strftime(min(fecha), '%d/%m/%y') as "Primera", strftime(max(fecha), '%d/%m/%y') as "Última",
                 sum(n) as "Respuestas", coalesce(sum(n) filter (where fecha <= ini + 1), 0) / sum(n) as "En los 2 primeros días"
          from b group by 1 order by 1""", porcentajes=("En los 2 primeros días",), dec=0)
destacado("f_voto", "Encuesta 2022: peso del tema al decidir el voto",
          ayuda("la respuesta elegida en la encuesta sobre candidatos.", "responde un público convocado por la organización: no representa a la población.",
                "usalo para conocer a tu audiencia, no para proyectar resultados."),
          f"""with t as (select postura_voto, sum(respuestas) as v from {E} group by 1),
                   r as (select *, row_number() over (order by v desc) as n from t)
              select postura_voto as "Respuesta", case when n = 1 then v end as "Mayoritaria", case when n > 1 then v end as "Otras" from r order by n""",
          "Respuesta", "Mayoritaria", "Otras")
barras("f_edad", "Encuesta 2022: edad",
       ayuda("las respuestas por rango de edad.", "los rangos son los del formulario original.", "escribí pensando en el rango más numeroso."),
       f"""select edad as "Edad", sum(respuestas) as "Respuestas" from {E} group by 1
           order by case when edad like 'menor%' then 0 when edad like 'mayor%' then 99 else coalesce(try_cast(left(edad, 2) as integer), 100) end""",
       "Edad", "Respuestas")
barras("f_ciudad", "Encuesta 2022: ciudad",
       ayuda("las respuestas por ciudad, unificando la escritura.", "las no reconocidas quedan agrupadas.",
             "en el próximo formulario, usá una lista de ciudades en vez de texto libre."),
       f"""select ciudad as "Ciudad", sum(respuestas) as "Respuestas" from {E} group by 1 order by 2 desc""", "Ciudad", "Respuestas")
barras("f_org", "Inscripción 2024: tipo de organización",
       ayuda("a qué clase de organización pertenece quien se inscribió.", "se deduce del nombre escrito; «Otra» incluye lo no identificado.",
             "armá la invitación siguiente para el tipo con más inscritos."),
       f"""select tipo_organizacion as "Tipo", sum(respuestas) as "Inscripciones" from {Q} where conjunto = 'inscripcion_2024' group by 1 order by 2 desc""",
       "Tipo", "Inscripciones")
card("f_cap", "Capacitación 2017: origen y sexo",
     ayuda("de qué sede o actividad vino cada respuesta.", "son pocas respuestas: mirá cantidades, no porcentajes.",
           "repetí en las sedes con más participación."),
     "bar", f"""select origen as "Origen", sexo as "Sexo", sum(respuestas) as "Respuestas" from {K} group by 1, 2 order by 1, 2""",
     **{"graph.dimensions": ["Origen", "Sexo"], "graph.metrics": ["Respuestas"], "stackable.stack_type": "stacked",
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Mujer": {"color": AZUL}, "Hombre": {"color": INDIGO}, "Sin dato": {"color": CIELO}}})
tabla("f_preg", "Catálogo de preguntas (sin respuestas cargadas)",
      ayuda("las preguntas de un cuestionario, agrupadas por tema.", "el archivo trae las preguntas, no las respuestas.",
            "si tenés las respuestas, subilas a Drive para analizarlas."),
      f"""select tema as "Tema", pregunta as "Pregunta" from {M}.mart_demo_preguntas order by 1, 2""",
      texto=("Pregunta",), **{"table.column_widths": [220, 900]})


def banner(n):
    return texto(f"![ML DATA]({ig.BRAND_URL}/dm{n:02d}.png)", 5)


FUENTE = ("**Fuente y criterio.** CSV de Google Drive → Airbyte → MotherDuck → dbt. No se muestran nombres, correos ni teléfonos; "
          "los usuarios aparecen con seudónimo. Típico = mediana. El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n"
          "**ML DATA** · Transformamos datos en decisiones.")

mb.DASHBOARDS = [
    {"name": "Demo 01 · Qué datos tenés", "description": "Inventario de lo cargado desde Drive.", "rows": [
        [banner(1)],
        [texto(guia("saber qué llegó desde Drive antes de sacar conclusiones.", "después de cada carga.",
                    ["Controlá la fecha de carga.", "Compará filas recibidas contra registros limpios.",
                     "Entrá al tablero del conjunto que te interesa."]), 5)],
        [c("conj", 8, 4), c("regs", 8, 4), c("carga", 8, 4)],
        [c("inv_bar", 14, 8), c("inv", 10, 8)],
        [texto(FUENTE, 3)]]},
    {"name": "Demo 02 · Publicaciones de @asukasingluten", "description": "Qué funcionó entre 2022 y 2023.", "rows": [
        [banner(2)],
        [texto(guia("decidir qué repetir.", "al armar el calendario de contenido.",
                    ["Fijá la interacción típica como vara.", "Compará formatos y días.", "Abrí las tres primeras piezas y buscá el patrón."]), 5)],
        [c("p_n", 6, 4), c("p_mg", 6, 4), c("p_com", 6, 4), c("p_med", 6, 4)],
        [seccion(1, "Evolución y formato", "meses fuertes y diferencia entre formatos.", "repetí lo que se publicó en los meses altos.")],
        [c("p_mes", 24, 7)],
        [c("p_fmt", 10, 6), c("p_dia", 14, 6)],
        [seccion(2, "Pieza por pieza", "la barra amarilla y el texto de las primeras.", "producí una segunda parte de la mejor.")],
        [c("p_top", 24, 9)],
        [c("p_tabla", 24, 12)],
        [texto(FUENTE, 3)]]},
    {"name": "Demo 03 · Comunidad y contactos", "description": "Quiénes repiten y dónde están.", "rows": [
        [banner(3)],
        [texto(guia("distinguir curiosos de comunidad.", "antes de una campaña.",
                    ["Mirá cuántos vuelven.", "Identificá cuánto pesan los muy fieles.", "Confirmá consentimiento antes de contactar."]), 5)],
        [c("u_n", 8, 4), c("u_rep", 8, 4), c("u_con", 8, 4)],
        [seccion(1, "Fidelidad", "cuánta interacción sale de pocos usuarios.", "agradecé y convocá al grupo fiel.")],
        [c("u_seg", 14, 7), c("u_cant", 10, 7)],
        [seccion(2, "Alcance de las listas y la agenda", "el cruce entre listas y el país principal.", "segmentá los mensajes según la lista.")],
        [c("u_listas", 12, 6), c("u_pais", 12, 6)],
        [texto(FUENTE, 3)]]},
    {"name": "Demo 04 · Formularios y encuestas", "description": "Convocatoria y perfil de quienes responden.", "rows": [
        [banner(4)],
        [texto(guia("conocer a quien responde y preparar la próxima convocatoria.", "antes de lanzar un formulario.",
                    ["Compará la respuesta de cada formulario.", "Revisá edad y ciudad.", "Planificá el envío y un recordatorio temprano."]), 5)],
        [c("f_form", 12, 6), c("f_ritmo", 12, 6)],
        [seccion(1, "Encuesta 2022", "quiénes contestaron y qué eligieron.", "tomalo como retrato de tu audiencia, no de la población.")],
        [c("f_voto", 24, 5)],
        [c("f_edad", 12, 7), c("f_ciudad", 12, 7)],
        [seccion(2, "Inscripciones y capacitaciones", "de qué organizaciones y sedes llega la gente.", "reforzá los canales que ya responden.")],
        [c("f_org", 12, 6), c("f_cap", 12, 6)],
        [c("f_preg", 24, 9)],
        [texto(FUENTE, 3)]]},
]

if __name__ == "__main__":
    mb.DB = conexion()
    mb.main()
