#!/usr/bin/env python3
"""Construye en Metabase los tableros de metadatos de la carpeta Clientes_Proyectos de Drive, con la identidad de ML DATA.

    python3 metabase/build_dashboards_drive.py

Toma METABASE_API_KEY del entorno o de dbt/.env. Agrega la conexión md:mldata_demo si falta.
Es idempotente: archiva su colección y la recrea. No toca las de Google Analytics ni Instagram.
Metabase solo muestra las tablas de analytics_drive_marts.
"""
import time

import build_dashboards_instagram as ig   # carga la API key y los ayudantes de marca
from build_dashboards_instagram import AZUL, INDIGO, CIELO, ayuda, c, destacado, guia, seccion, tabla, texto
import build_dashboards as mb
from build_dashboards import card, scalar, pct

NOMBRE_BD = "ML DATA — Demo Drive"
M = "analytics_drive_marts"

mb.COLECCION = "ML DATA — Drive: Proyectos"
mb.DESCRIPCION = "Metadatos de la carpeta Clientes_Proyectos (dbt + MotherDuck). Se regeneran con metabase/build_dashboards_drive.py"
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
    for t in tablas:
        if t["schema"] == M:
            mb.api("PUT", f"/api/table/{t['id']}", {"visibility_type": None})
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


A = f"{M}.mart_drive_archivos"
PR = f"{M}.mart_drive_proyectos"
D = f"{M}.mart_drive_duplicados"
V = f"{M}.mart_drive_versiones"
R = f"{M}.mart_drive_resumen"
FECHA = "strftime({}, '%d/%m/%y %H:%M')"
ENL = {"enlaces": ("Abrir",)}


def uno_amarillo(key, name, desc, sql_base, dim, destacada, resto):
    """sql_base devuelve (etiqueta, v) ordenable por v; la mayor va en amarillo."""
    destacado(key, name, desc,
              f"""with t as ({sql_base}), r as (select *, row_number() over (order by v desc, etiqueta) as n from t)
                  select etiqueta as "{dim}", case when n = 1 then v end as "{destacada}", case when n > 1 then v end as "{resto}"
                  from r order by n""", dim, destacada, resto)


# ================================================================ 01 · resumen
total("r_arch", "Archivos", "archivos dentro de Clientes_Proyectos, en todos los niveles.", "no cuenta carpetas.",
      "usalo como línea de base entre una foto y otra.", f"select archivos as valor from {R}")
total("r_carp", "Carpetas", "carpetas y subcarpetas.", "muchas carpetas para pocos archivos complican encontrar cosas.",
      "uní las que tengan uno o dos archivos.", f"select carpetas as valor from {R}")
total("r_mb", "Tamaño (MB)", "el peso sumado de los archivos.", "los documentos de Google pesan poco o informan solo su cuota.",
      "mirá el tablero de tipos y peso.", f"select mb as valor from {R}")
total("r_ult", "Última modificación", "el cambio más reciente en cualquier elemento (hora de Paraguay).", "si es vieja, nadie tocó la carpeta desde entonces.",
      "comparala con lo que esperabas.", f"select strftime(ultima_modificacion, '%d/%m/%Y %H:%M') as valor from {R}")
total("r_foto", "Foto tomada el", "cuándo se leyeron los metadatos.", "todo lo posterior no está reflejado.",
      "tomá una foto nueva para ver cambios.", f"select strftime(foto_tomada, '%d/%m/%Y %H:%M') as valor from {R}")
uno_amarillo("r_proy", "Archivos por proyecto · en amarillo, el que más tiene",
             ayuda("cuántos archivos tiene cada proyecto o cliente.", "cada barra es una carpeta de primer nivel.", "empezá a ordenar por el más cargado."),
             f"select proyecto as etiqueta, archivos as v from {PR}", "Proyecto", "El más cargado", "Otros")
tabla("r_tabla", "Ficha de cada proyecto",
      ayuda("volumen, última modificación, quién la hizo y alertas.", "«Fecha en nombres» es la más reciente escrita en un nombre de archivo.",
            "priorizá los proyectos con duplicados o temporales."),
      f"""select proyecto as "Proyecto", archivos as "Archivos", mb as "MB", {FECHA.format('ultima_modificacion')} as "Última modificación",
                 ultimo_en_modificar as "Quién", ultimo_archivo as "Último archivo", strftime(fecha_en_nombre_mas_reciente, '%d/%m/%y') as "Fecha en nombres",
                 candidatos_duplicado as "Posibles duplicados", temporales as "Temporales" from {PR} order by ultima_modificacion desc""",
      texto=("Último archivo",), **{"table.column_widths": [170, 75, 65, 140, 100, 230, 120, 130, 90]})

# ================================================================ 02 · actividad
total("a_pers", "Personas que modificaron", "cuentas distintas que figuran como último modificador de algún archivo.",
      "Drive informa solo la última persona, no todas.", "si esperabas más personas, revisá con qué cuenta se subieron los archivos.",
      f"select count(distinct modificado_por) as valor from {A}")
total("a_edit", "Editados después de subirse", "archivos modificados más de un minuto después de su creación en Drive.",
      "0 = nadie editó nada desde que se cargó.", "revisalo después de cada foto nueva.",
      f"select count(*) filter (where editado_despues_de_subir) as valor from {A}")
total("a_dias", "Días desde el último cambio", "días entre la última modificación de un archivo y la foto.", "cuanto más alto, más quieta la carpeta.",
      "definí un plazo de revisión.", f"select min(dias_sin_modificar) as valor from {A}")
tabla("a_quien", "Quién modificó, cuánto y cuándo",
      ayuda("archivos por última persona que los modificó.", "«Primera» y «Última» marcan el período de sus cambios.",
            "si una sola cuenta concentra todo, pedí que cada persona edite con la suya."),
      f"""select modificado_por as "Persona", modificado_por_email as "Correo", count(*) as "Archivos", count(distinct proyecto) as "Proyectos",
                 {FECHA.format('min(modificado_en)')} as "Primera", {FECHA.format('max(modificado_en)')} as "Última",
                 string_agg(distinct propietario, ', ') as "Propietario" from {A} group by 1, 2 order by 3 desc""")
card("a_cuando", "Archivos según el momento de su última modificación",
     ayuda("cuántos archivos tuvieron su último cambio en cada minuto.", "un bloque compacto indica una carga o copia masiva, no trabajo diario.",
           "no leas estas fechas como antigüedad real del trabajo."),
     "bar", f"""select strftime(date_trunc('minute', modificado_en), '%d/%m %H:%M') as "Momento", count(*) as "Archivos"
                from {A} group by 1 order by 1""",
     **{"graph.dimensions": ["Momento"], "graph.metrics": ["Archivos"], "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Archivos": {"color": AZUL}}})
tabla("a_ultimas", "Últimas 50 modificaciones",
      ayuda("los archivos cambiados más recientemente.", "ordenados del más nuevo al más viejo.", "abrí los que no esperabas ver arriba."),
      f"""select {FECHA.format('modificado_en')} as "Modificado", modificado_por as "Quién", proyecto as "Proyecto", nombre as "Archivo",
                 {FECHA.format('creado_en')} as "Creado en Drive", enlace as "Abrir" from {A} order by modificado_en desc limit 50""",
      texto=("Archivo",), **ENL)
tabla("a_cambios", "Cambios entre fotos",
      ayuda("qué es nuevo, qué se modificó, se movió o ya no está respecto de la foto anterior.", "vacío mientras haya una sola foto.",
            "revisalo cada semana."),
      f"""select strftime(extraido_en, '%d/%m/%y') as "Foto", cambio as "Cambio", proyecto as "Proyecto", ruta as "Ruta",
                 modificado_por as "Quién", {FECHA.format('modificado_en')} as "Modificado" from {M}.mart_drive_cambios order by extraido_en desc, cambio""",
      texto=("Ruta",))

# ================================================================ 03 · sin tocar
def tramos(col):
    return f"""case when {col} <= 30 then '1. Hasta 30 días' when {col} <= 90 then '2. 31 a 90 días'
               when {col} <= 365 then '3. 3 a 12 meses' when {col} <= 730 then '4. 1 a 2 años' else '5. Más de 2 años' end"""

total("s_90", "Sin modificar hace más de 90 días", "archivos sin cambios en Drive en los últimos 90 días.",
      "cuenta desde la fecha de Drive, que se reinició con la carga masiva.", "va a ser útil a medida que pase el tiempo.",
      f"select count(*) filter (where dias_sin_modificar > 90) as valor from {A}")
total("s_nom", "Con fecha en el nombre", "archivos cuyo nombre incluye una fecha reconocible.", "es la única pista de antigüedad real disponible.",
      "nombrá los archivos nuevos con AAAA-MM-DD.", f"select count(fecha_en_nombre) as valor from {A}")
total("s_ano", "Con fecha en el nombre de hace más de 2 años", "de los fechados, cuántos tienen más de 730 días.", "son candidatos a archivar.",
      "confirmá con el responsable antes de mover.", f"select count(*) filter (where dias_desde_fecha_en_nombre > 730) as valor from {A}")
barras("s_drive", "Antigüedad según Drive",
       ayuda("archivos por tiempo desde su última modificación en Drive.", "hoy todos caen en el primer tramo por la carga reciente.",
             "volvé a mirarlo en tres meses."),
       f"""select substr(t, 4) as "Sin modificar", count(*) as "Archivos" from (select {tramos('dias_sin_modificar')} as t from {A}) group by t order by t""",
       "Sin modificar", "Archivos", display="bar")
barras("s_nombre", "Antigüedad según la fecha escrita en el nombre",
       ayuda("lo mismo, usando la fecha del nombre del archivo.", "solo incluye los archivos que la tienen.", "usalo como estimación, no como dato oficial."),
       f"""select substr(t, 4) as "Antigüedad", count(*) as "Archivos" from (select {tramos('dias_desde_fecha_en_nombre')} as t from {A} where fecha_en_nombre is not null)
           group by t order by t""", "Antigüedad", "Archivos", display="bar")
uno_amarillo("s_proy", "Días sin cambios por proyecto · en amarillo, el más quieto",
             ayuda("días desde el último cambio de cada proyecto.", "el amarillo es el que hace más que no se toca.", "preguntá si sigue activo."),
             f"select proyecto as etiqueta, dias_sin_modificar as v from {PR}", "Proyecto", "El más quieto", "Otros")
tabla("s_tabla", "Archivos más antiguos",
      ayuda("los 60 archivos con la fecha más vieja (la del nombre si existe; si no, la de Drive).", "«Origen de la fecha» dice cuál se usó.",
            "decidí: archivar, actualizar o borrar."),
      f"""select strftime(coalesce(fecha_en_nombre, cast(modificado_en as date)), '%d/%m/%Y') as "Fecha de referencia",
                 case when fecha_en_nombre is null then 'Drive' else 'Nombre' end as "Origen de la fecha",
                 proyecto as "Proyecto", nombre as "Archivo", {FECHA.format('modificado_en')} as "Modificado en Drive", modificado_por as "Quién", enlace as "Abrir"
          from {A} order by coalesce(fecha_en_nombre, cast(modificado_en as date)), modificado_en limit 60""", texto=("Archivo",), **ENL)

# ================================================================ 04 · duplicados y versiones
total("d_grupos", "Grupos de posibles duplicados", "conjuntos de archivos que parecen el mismo.", "se comparan nombre, tipo y tamaño, no el contenido.",
      "abrí cada grupo y confirmá.", f"select count(distinct grupo) as valor from {D}")
total("d_arch", "Archivos involucrados", "archivos que están en algún grupo.", "incluye el que conviene conservar.", "dejá una sola copia oficial.",
      f"select count(*) as valor from {D}")
total("d_mb", "MB recuperables", "espacio que sobra si dejás una copia por grupo.", "estimado.", "si es poco, el beneficio es el orden, no el espacio.",
      f"select round(coalesce(sum(mb_sobrante), 0), 1) as valor from {D}")
total("d_copia", "Nombres con «copia» o (1)", "archivos cuyo nombre delata que son una copia.", "no siempre existe el original en la carpeta.",
      "renombrá los que sean definitivos.", f"select count(*) filter (where parece_copia) as valor from {A}")
total("d_temp", "Archivos temporales", "copias automáticas como .ipynb_checkpoints.", "no son trabajo propio.", "se pueden eliminar tras revisarlos.",
      f"select count(*) filter (where es_temporal) as valor from {A}")
uno_amarillo("d_proy", "Posibles duplicados por proyecto · en amarillo, el primero a revisar",
             ayuda("archivos en grupos de duplicados, por proyecto.", "el amarillo concentra más.", "empezá la limpieza ahí."),
             f"select proyecto as etiqueta, count(*) as v from {D} group by 1", "Proyecto", "Revisar primero", "Otros")
tabla("d_tabla", "Posibles duplicados",
      ayuda("cada grupo comparte número.", "«Mismo tamaño y tipo, otro nombre» es una señal más débil.", "abrí y compará antes de borrar."),
      f"""select grupo as "Grupo", criterio as "Criterio", nombre as "Archivo", carpeta as "Carpeta", mb as "MB",
                 {FECHA.format('modificado_en')} as "Modificado", modificado_por as "Quién", enlace as "Abrir" from {D} order by grupo, carpeta""",
      texto=("Archivo", "Carpeta"), **ENL)
tabla("d_vers", "Versiones y variantes de un mismo archivo",
      ayuda("archivos de un proyecto con nombres casi iguales o el mismo nombre y distinto tamaño.",
            "puede ser otra versión o el mismo contenido en otro formato.", "marcá cuál es la vigente."),
      f"""select proyecto as "Proyecto", familia as "Familia", tipo as "Qué cambia", nombre as "Archivo", extension as "Formato", mb as "MB",
                 strftime(fecha_en_nombre, '%d/%m/%y') as "Fecha en nombre", {FECHA.format('modificado_en')} as "Modificado", enlace as "Abrir"
          from {V} order by proyecto, familia, modificado_en desc""", texto=("Familia", "Archivo"), **ENL)

# ================================================================ 05 · tipos y peso
uno_amarillo("t_mb", "MB por tipo de archivo · en amarillo, el que más pesa",
             ayuda("cuánto espacio ocupa cada tipo.", "el amarillo explica la mayor parte del peso.", "revisá si todo eso debe quedar en la carpeta de proyectos."),
             f"select categoria as etiqueta, round(sum(mb), 1) as v from {A} group by 1", "Tipo", "El más pesado", "Otros")
barras("t_n", "Archivos por tipo", ayuda("cantidad de archivos de cada tipo.", "cantidad y peso cuentan historias distintas.", "compará con el gráfico de MB."),
       f"""select categoria as "Tipo", count(*) as "Archivos" from {A} group by 1 order by 2 desc""", "Tipo", "Archivos")
tabla("t_ext", "Detalle por extensión", ayuda("archivos y peso por extensión.", "los documentos de Google no tienen extensión.", "unificá formatos repetidos."),
      f"""select extension as "Extensión", categoria as "Tipo", count(*) as "Archivos", round(sum(mb), 2) as "MB", count(distinct proyecto) as "Proyectos"
          from {A} group by 1, 2 order by 4 desc""")
tabla("t_matriz", "Tipos por proyecto", ayuda("qué clase de archivos tiene cada proyecto.", "cada número es una cantidad de archivos.",
      "detectá proyectos sin documentos o solo con imágenes."),
      f"""select proyecto as "Proyecto", count(*) filter (where categoria = 'Imagen') as "Imágenes",
                 count(*) filter (where categoria in ('Hoja de cálculo', 'Datos CSV')) as "Planillas y datos",
                 count(*) filter (where categoria in ('Documento', 'PDF', 'Presentación')) as "Documentos",
                 count(*) filter (where categoria = 'Video') as "Videos",
                 count(*) filter (where categoria in ('Código y notebooks', 'Página HTML', 'Otros', 'Audio')) as "Código y otros",
                 count(*) as "Total" from {A} group by 1 order by "Total" desc""")
tabla("t_peso", "Los 20 archivos más pesados", ayuda("los que más espacio ocupan.", "pocos archivos suelen explicar casi todo.", "mové a un archivo histórico lo que ya no se usa."),
      f"""select nombre as "Archivo", proyecto as "Proyecto", categoria as "Tipo", round(mb, 1) as "MB", {FECHA.format('modificado_en')} as "Modificado", enlace as "Abrir"
          from {A} order by mb desc limit 20""", texto=("Archivo",), **ENL)


def banner(n):
    return texto(f"![ML DATA]({ig.BRAND_URL}/dm{n:02d}.png)", 5)


FUENTE = ("**Fuente y criterio.** Metadatos de Google Drive (carpeta Clientes_Proyectos) → MotherDuck → dbt. Cada sincronización es una foto; mirá su fecha en el tablero 01. "
          "Drive informa solo la última persona que modificó. El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n"
          "**ML DATA** · Transformamos datos en decisiones.")
AVISO = ("**Atención con las fechas.** Los archivos se cargaron a Drive en bloque el 12/11/2026 (hora de Paraguay), así que las fechas de "
         "creación y modificación reflejan esa carga y no cuándo se hizo el trabajo.")


def tablero(n, nombre, desc, para, cuando, pasos, filas):
    return {"name": f"Drive {n:02d} · {nombre}", "description": desc,
            "rows": [[banner(n)], [texto(guia(para, cuando, pasos), 5)], *filas, [texto(FUENTE, 3)]]}


mb.DASHBOARDS = [
    tablero(1, "Resumen de la carpeta", "Qué hay en Clientes_Proyectos.", "tener la foto general de la carpeta.", "después de cada actualización.",
            ["Mirá la fecha de la foto.", "Ubicá los proyectos más cargados.", "Revisá la ficha de cada uno."],
            [[texto(AVISO, 2)],
             [c("r_arch", 5, 4), c("r_carp", 4, 4), c("r_mb", 4, 4), c("r_ult", 6, 4), c("r_foto", 5, 4)],
             [c("r_proy", 24, 8)], [c("r_tabla", 24, 9)]]),
    tablero(2, "Quién modificó y cuándo", "Personas, momentos y últimos cambios.", "saber quién tocó qué.", "cada semana.",
            ["Mirá quién concentra los cambios.", "Revisá las últimas modificaciones.", "Con dos fotos o más, leé «Cambios entre fotos»."],
            [[texto(AVISO, 2)],
             [c("a_pers", 8, 4), c("a_edit", 8, 4), c("a_dias", 8, 4)],
             [c("a_quien", 24, 5)], [c("a_cuando", 24, 6)], [c("a_ultimas", 24, 10)], [c("a_cambios", 24, 7)]]),
    tablero(3, "Archivos sin tocar", "Antigüedad y proyectos quietos.", "encontrar lo abandonado.", "una vez por mes.",
            ["Compará la antigüedad según Drive y según el nombre.", "Identificá el proyecto más quieto.", "Decidí qué archivar."],
            [[texto(AVISO, 2)],
             [c("s_90", 8, 4), c("s_nom", 8, 4), c("s_ano", 8, 4)],
             [c("s_drive", 12, 6), c("s_nombre", 12, 6)], [c("s_proy", 24, 8)], [c("s_tabla", 24, 11)]]),
    tablero(4, "Duplicados y versiones", "Archivos repetidos, variantes y temporales.", "ordenar antes de que haya versiones en conflicto.",
            "antes de entregar o reorganizar un proyecto.", ["Revisá primero el proyecto en amarillo.", "Confirmá cada grupo abriendo los archivos.", "Elegí la versión vigente."],
            [[c("d_grupos", 5, 4), c("d_arch", 5, 4), c("d_mb", 4, 4), c("d_copia", 5, 4), c("d_temp", 5, 4)],
             [c("d_proy", 24, 6)], [c("d_tabla", 24, 9)], [c("d_vers", 24, 8)]]),
    tablero(5, "Tipos de archivo y peso", "Qué formatos hay y qué ocupa espacio.", "saber de qué está hecha la carpeta.", "cuando pese demasiado o antes de migrar.",
            ["Mirá el tipo en amarillo.", "Revisá los 20 más pesados.", "Archivá lo que no se use."],
            [[c("t_mb", 12, 7), c("t_n", 12, 7)], [c("t_matriz", 24, 8)], [c("t_ext", 10, 9), c("t_peso", 14, 9)]]),
]


def archivar_anterior():
    for col in mb.api("GET", "/api/collection"):
        if col.get("name") == "ML DATA — Demo Drive" and not col.get("archived"):
            mb.api("PUT", f"/api/collection/{col['id']}", {"archived": True})
            print("colección anterior (contenido) archivada")


if __name__ == "__main__":
    mb.DB = conexion()
    mb.main()
    archivar_anterior()
