#!/usr/bin/env python3
"""Tablero «Instagram + web · El día y una semana antes», sobre la fecha común de dbt (analytics_cruce).

    python3 metabase/tablero_cruce.py             # crea el tablero si no existe
    python3 metabase/tablero_cruce.py --rehacer   # lo vuelve a armar en el lugar (misma dirección)

Todas las tarjetas comparten el filtro «Día» (vacío = ayer, o el último día con datos de la web). Cada tarjeta compara
ese día con el mismo día de la semana anterior. Instagram va en índigo, la web en azul señal y el paso de uno a otro
(visitas a la web que llegan desde Instagram) en amarillo. Idempotente: si el tablero existe, no lo repite.
Después de crearlo, correr `python3 metabase/tableros_recientes.py --solo-nav` para las barras de navegación.
"""
import sys
import uuid

import ampliar_tableros as at
from ampliar_tableros import AZUL, INDIGO, AMARILLO, ayuda, t, guia, seccion, mb, colecciones, tableros
from build_dashboards import pct

X = "analytics_cruce"
IG = "analytics_instagram_marts"
HOY = "cast(timezone('America/Asuncion', now()) as date)"
TAG = "{{dia}}"
# p.d = día elegido; si el filtro está vacío, ayer (o el último día con datos de la web, si ayer todavía no llegó)
P = ("p as (select coalesce([[cast(" + TAG + " as date),]] null, "
     f"(select least({HOY} - 1, max(case when web_visitas is not null then fecha end), "
     f"max(case when ig_alcance is not null then fecha end)) from {X}.fct_cruce_diario)) as d)")
DIAS = f"(select d from p), (select d from p) - 7"
COLECCION = "ML DATA — Instagram + web"
NOMBRE = "01 - Instagram + web · El día y una semana antes"
IG_COL, WEB_COL = "Instagram", "Web"
# En tablas Metabase pinta el fondo de la celda: se usan tintes claros del índigo y del azul para que el texto se lea
TINTE_IG, TINTE_WEB = "#bdbcec", "#c9d6f7"

CARDS = {}


def card(key, name, desc, display, sql, **settings):
    CARDS[key] = dict(name=name, desc=desc, display=display, sql=" ".join(sql.split()), settings=settings)


def comparado(key, name, mide, expr):
    card(key, name, ayuda(mide, "la flecha compara con el mismo día de la semana anterior. Sin flecha = falta el dato de alguno de los dos días.",
                          "con números chicos, una diferencia de 1 o 2 no es una tendencia."),
         "smartscalar", f"""with {P} select fecha as "Día", {expr} as "{name}" from {X}.fct_cruce_diario
                            where fecha in ({DIAS}) order by 1""",
         **{"scalar.field": name, "scalar.comparisons": [{"id": "anterior", "type": "previousValue"}]})


def nombre_dia(col):
    return (f"(select dia_nombre || ' ' || strftime(fecha, '%d/%m') from {X}.dim_fecha where fecha = {col})")


# ---------------------------------------------------------------- tarjetas
card("c_estado", "Qué día estás viendo",
     ayuda("el día elegido con el filtro «Día» y el día con el que se compara (una semana antes).",
           "con el filtro vacío se muestra ayer.", "cambiá el filtro para mirar cualquier otro día."),
     "scalar", f"""with {P}
        select 'Estás viendo el ' || {nombre_dia('p.d')} || ' y lo comparás con el ' || {nombre_dia('p.d - 7')}
               || case when p.d > (select max(fecha) from {X}.fct_cruce_diario where web_visitas is not null)
                       then ' · todavía no llegaron los datos de la web de ese día'
                       when p.d > (select max(fecha) from {X}.fct_cruce_diario where ig_alcance is not null)
                       then ' · Instagram todavía no informó el alcance de ese día'
                       when p.d < {HOY} - 1 and [[{TAG} is null and]] true then ' · ayer todavía no tiene datos completos: se muestra el último día con datos'
                       else '' end as valor from p""")

comparado("c_ig_alcance", "Instagram · Cuentas alcanzadas", "cuántas cuentas vieron algo del perfil ese día.", "ig_alcance")
comparado("c_ig_piezas", "Instagram · Publicaciones e historias", "cuántas piezas subiste ese día (publicaciones, reels e historias).",
          "ig_publicaciones + ig_historias")
comparado("c_ig_seg", "Instagram · Nuevos seguidores", "cuántas cuentas empezaron a seguirte ese día.", "ig_nuevos_seguidores")
comparado("c_web_visitas", "Web · Visitas", "cuántas visitas tuvo mldata.com.py ese día, vengan de donde vengan.", "web_visitas")
comparado("c_web_ig", "Web · Visitas desde Instagram", "cuántas visitas a la web llegaron desde Instagram ese día.",
          "web_visitas_desde_ig")
comparado("c_web_forms", "Web · Formularios enviados", "cuántas veces alguien envió un formulario de la web ese día.", "web_formularios")

PUENTE = [   # (plataforma, indicador, expresión sobre la suma del período)
    ("Instagram", "Cuentas alcanzadas", "sum(c.ig_alcance)"),
    ("Instagram", "Publicaciones", "sum(c.ig_publicaciones)"),
    ("Instagram", "Historias", "sum(c.ig_historias)"),
    ("Instagram → web", "Visitas a la web desde Instagram", "sum(c.web_visitas_desde_ig)"),
    ("Instagram → web", "De esas, las que se quedaron", "sum(c.web_visitas_desde_ig_se_quedaron)"),
    ("Instagram → web", "Visitas desde Instagram cada 1.000 alcanzados", "round(1000.0 * sum(c.web_visitas_desde_ig) / nullif(sum(c.ig_alcance), 0), 1)"),
    ("Web", "Visitas en total", "sum(c.web_visitas)"),
    ("Web", "% de las visitas que vino de Instagram", "round(100.0 * sum(c.web_visitas_desde_ig) / nullif(sum(c.web_visitas), 0))"),
    ("Web", "Formularios enviados", "sum(c.web_formularios)"),
]
PERIODOS = ["Día elegido", "Semana antes", "7 días al día elegido", "7 días previos"]
_agg = ", ".join(f"{e} as m{i}" for i, (_, _, e) in enumerate(PUENTE))
_filas = "\n        union all ".join(
    f"select {i} as n, '{pl}' as \"Plataforma\", '{q}' as \"Indicador\", "
    + ", ".join(f"max(case when orden = {o} then m{i} end) as \"{per}\"" for o, per in enumerate(PERIODOS, 1))
    + " from a" for i, (pl, q, _) in enumerate(PUENTE))
COLOR_PLAT = [
    {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": "Instagram", "color": "#bdbcec", "highlight_row": False},
    {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": "Web", "color": "#c9d6f7", "highlight_row": False},
    {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": "Instagram → web", "color": AMARILLO, "highlight_row": True}]
card("c_puente", "Del perfil a la web: el día y la semana",
     ayuda("lo que pasó en Instagram al lado de las visitas a la web que llegaron desde Instagram: el día elegido, una semana antes y los 7 días que terminan en cada uno.",
           "las filas amarillas son el paso de Instagram a la web. «cada 1.000 alcanzados» = cuántas visitas llevó Instagram a la web por cada 1.000 cuentas que te vieron. Las columnas de 7 días muestran el efecto de publicaciones de días anteriores.",
           "si publicaste y la web no se movió, sumá un llamado claro a la web (enlace en la bio, sticker de enlace en historias)."),
     "table", f"""with {P},
        v(orden, desde, hasta) as (
            select 1, p.d, p.d from p union all select 2, p.d - 7, p.d - 7 from p
            union all select 3, p.d - 6, p.d from p union all select 4, p.d - 13, p.d - 7 from p),
        a as (select v.orden, {_agg} from v join {X}.fct_cruce_diario c on c.fecha between v.desde and v.hasta group by v.orden)
        select * exclude (n) from ({_filas}) order by n""",
     **{"table.column_widths": [150, 320, 125, 135, 175, 140], "table.column_formatting": COLOR_PLAT,
        "column_settings": {'["name","Indicador"]': {"text_wrapping": True}}})


def horas(key, desplazamiento, titulo):
    card(key, titulo,
         ayuda("a qué hora subiste piezas a Instagram (línea índigo, eje derecho) y a qué hora llegaron visitas a la web (azul, eje izquierdo).",
               "si las barras azules suben en las horas siguientes a un pico de la línea índigo, la publicación movió gente hacia la web. GA4 no dice de dónde vino cada visita por hora: son todas las visitas.",
               "si después de publicar no pasa nada en la web, probá con un enlace o un llamado más directo."),
         "combo", f"""with {P}
            select h.hora_etiqueta as "Hora", h.web_visitas as "Web · visitas", h.ig_piezas as "Instagram · piezas subidas"
            from {X}.fct_cruce_horario h, p where h.fecha = p.d - {desplazamiento} order by h.hora""",
         **{"graph.dimensions": ["Hora"], "graph.metrics": ["Web · visitas", "Instagram · piezas subidas"],
            "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
            "series_settings": {"Web · visitas": {"display": "bar", "color": AZUL, "axis": "left"},
                                "Instagram · piezas subidas": {"display": "line", "color": INDIGO, "axis": "right",
                                                               "line.marker_enabled": True, "line.size": "L"}}})


horas("c_horas_d", 0, "Hora por hora · día elegido")
horas("c_horas_s", 7, "Hora por hora · una semana antes")

card("c_14", "Las dos semanas, día por día",
     ayuda("los 14 días que terminan en el día elegido: cuentas alcanzadas en Instagram (línea índigo, eje derecho), visitas a la web (azul) y visitas que llegaron desde Instagram (amarillo).",
           "el día elegido es el último de la derecha; el de una semana antes, el séptimo empezando por la derecha. Cuando la línea índigo sube y la barra amarilla acompaña, Instagram está llevando gente a la web.",
           "mirá qué publicaste los días en que suben juntas y repetilo."),
     "combo", f"""with {P}
        select c.fecha as "Día", c.web_visitas as "Web · visitas", c.web_visitas_desde_ig as "Web · visitas desde Instagram",
               c.ig_alcance as "Instagram · cuentas alcanzadas"
        from {X}.fct_cruce_diario c, p where c.fecha between p.d - 13 and p.d order by 1""",
     **{"graph.dimensions": ["Día"], "graph.metrics": ["Web · visitas", "Web · visitas desde Instagram", "Instagram · cuentas alcanzadas"],
        "graph.x_axis.title_text": "", "graph.y_axis.title_text": "",
        "series_settings": {"Web · visitas": {"display": "bar", "color": AZUL, "axis": "left"},
                            "Web · visitas desde Instagram": {"display": "bar", "color": AMARILLO, "axis": "left"},
                            "Instagram · cuentas alcanzadas": {"display": "line", "color": INDIGO, "axis": "right",
                                                               "line.marker_enabled": True}}})

card("c_posts", "¿Cada publicación llevó gente a la web?",
     ayuda("cada publicación de los 14 días hasta el día elegido, con las visitas a la web desde Instagram ese día y los 2 siguientes.",
           "«Web» = visitas a la web que llegaron desde Instagram. Es una pista, no una prueba: las visitas desde Instagram de esos días pueden venir de otra pieza o de la bio.",
           "las que traen visitas son las que conviene repetir cuando quieras mover gente a la web."),
     "table", f"""with {P}
        select strftime(pu.publicado_en, '%d/%m %H:%M') as "Publicada", pu.formato as "Formato", pu.titulo as "Texto",
               pu.alcance as "Alcance IG",
               (select sum(web_visitas_desde_ig) from {X}.fct_cruce_diario c where c.fecha = pu.fecha) as "Web ese día",
               (select sum(web_visitas_desde_ig) from {X}.fct_cruce_diario c where c.fecha between pu.fecha + 1 and pu.fecha + 2)
                   as "Web 2 días después",
               pu.enlace as "Ver"
        from {IG}.mart_ig_publicaciones pu, p where pu.fecha between p.d - 13 and p.d order by pu.publicado_en desc""",
     **{"column_settings": {'["name","Ver"]': {"view_as": "link", "link_text": "Abrir"},
                            '["name","Texto"]': {"text_wrapping": True}},
        "table.column_widths": [105, 100, 340, 115, 130, 170, 60],
        "table.column_formatting": [
            {"columns": ["Web ese día", "Web 2 días después"], "type": "single",
             "operator": ">", "value": 0, "color": AMARILLO, "highlight_row": False}]})

card("c_linea", "Qué pasó, en orden",
     ayuda("todo lo que pasó el día elegido y una semana antes, en las dos plataformas, ordenado por hora.",
           "la columna «Plataforma» dice de dónde viene cada fila: Instagram (fondo lila) o Web (fondo celeste). Las filas «en el día» no tienen hora (GA4 y el alcance diario de Instagram no la dan).",
           "leé de arriba hacia abajo: qué publicaste, qué siguió sumando y si después llegaron visitas desde Instagram."),
     "table", f"""with {P}
        select case when e.fecha = p.d then 'Día elegido · ' else 'Una semana antes · ' end || {nombre_dia('e.fecha')} as "Día",
               e.momento as "Hora", e.plataforma as "Plataforma", e.que_paso as "Qué pasó", e.detalle as "Detalle",
               cast(cast(e.valor as integer) as varchar) || ' ' || e.unidad as "Cuánto", e.enlace as "Ver"
        from {X}.fct_cruce_eventos e, p where e.fecha in (p.d, p.d - 7)
        order by e.fecha desc, e.hora nulls last, e.plataforma, e.que_paso, e.valor desc""",
     **{"column_settings": {'["name","Ver"]': {"view_as": "link", "link_text": "Abrir"},
                            '["name","Detalle"]': {"text_wrapping": True}, '["name","Día"]': {"text_wrapping": True},
                            '["name","Cuánto"]': {"text_wrapping": True}},
        "table.column_widths": [150, 80, 125, 190, 270, 165, 60],
        "table.column_formatting": [
            {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": IG_COL, "color": TINTE_IG, "highlight_row": False},
            {"columns": ["Plataforma"], "type": "single", "operator": "=", "value": WEB_COL, "color": TINTE_WEB, "highlight_row": False},
            {"columns": ["Qué pasó"], "type": "single", "operator": "=", "value": "Llegaron visitas desde Instagram",
             "color": AMARILLO, "highlight_row": False}]})

PIE = ("**Fuente y criterio.** Instagram Graph API y Google Analytics 4 → Airbyte → MotherDuck → dbt. Las dos fuentes se unen por la "
       "fecha común `analytics_cruce.dim_fecha` (hora de Paraguay). Visitas desde Instagram = fuentes «ig», «l.instagram.com» e «instagram.com» "
       "de GA4. Instagram completa el alcance de un día durante las 24-48 h siguientes y GA4 puede ajustar sus números al día siguiente. "
       "Colores: índigo = Instagram, azul = web, amarillo = el paso de Instagram a la web. El ícono ⓘ de cada tarjeta explica cómo leerla.\n\n"
       "**ML DATA** · Transformamos datos en decisiones.")


def img(archivo, alt, alto=1, ancho=24):
    return ("t", ancho, alto, f"![{alt}](/brand/{archivo})")


def c(key, ancho, alto):
    return ("c", ancho, alto, key)


FILAS = [
    [img("cx01.png", "ML DATA · Instagram + web", 6)],
    [t(guia("ver juntos Instagram y la web sobre el mismo día, y saber si lo que publicás lleva gente a tu sitio.",
            "todas las mañanas (muestra ayer) o cuando quieras revisar un día puntual.",
            ["Elegí el día con el filtro «Día» de arriba. Si lo dejás vacío, muestra ayer.",
             "Compará los números de cada plataforma con el mismo día de la semana anterior (la flecha).",
             "Mirá la fila amarilla: cuánta gente pasó de Instagram a la web.",
             "Recorré «Qué pasó, en orden» para ver qué vino antes de qué."]), 6)],
    [c("c_estado", 24, 2)],
    [img("tag-ig.svg", "Instagram")],
    [c("c_ig_alcance", 8, 4), c("c_ig_piezas", 8, 4), c("c_ig_seg", 8, 4)],
    [img("tag-web.svg", "Web")],
    [c("c_web_visitas", 8, 4), c("c_web_ig", 8, 4), c("c_web_forms", 8, 4)],
    [img("tag-puente.svg", "Instagram → web")],
    [c("c_puente", 24, 10)],
    [seccion("Hora por hora", "si las barras azules suben después de un pico de la línea índigo.",
             "publicá con un llamado a la web una o dos horas antes de tu mejor hora de visitas.")],
    [c("c_horas_d", 12, 7), c("c_horas_s", 12, 7)],
    [seccion("Las dos semanas", "si la línea índigo (Instagram) y la barra amarilla (visitas desde Instagram) suben juntas.",
             "anotá qué publicaste esos días para repetirlo.")],
    [c("c_14", 24, 7)],
    [seccion("Publicación por publicación", "las filas con amarillo: publicaciones que coincidieron con visitas desde Instagram.",
             "repetí el formato y el llamado de esas piezas.")],
    [c("c_posts", 24, 13)],
    [seccion("Qué pasó, en orden", "la columna «Plataforma» y la fila amarilla de visitas desde Instagram.",
             "buscá qué pieza de Instagram vino justo antes de las visitas.")],
    [c("c_linea", 24, 12)],
    [t(PIE, 3)],
]

PARAM = {"id": "dia_cruce", "name": "Día", "slug": "dia", "type": "date/single", "sectionId": "date"}


def crear_tarjeta(key, col_id, db_id):
    k = CARDS[key]
    tags = {}
    if "{{dia}}" in k["sql"]:
        tags = {"dia": {"id": str(uuid.uuid4()), "name": "dia", "display-name": "Día", "type": "date"}}
    body = {"name": k["name"], "description": k["desc"], "display": k["display"], "collection_id": col_id, "type": "question",
            "dataset_query": {"database": db_id, "type": "native", "native": {"query": k["sql"], "template-tags": tags}},
            "visualization_settings": k["settings"]}
    return mb.api("POST", "/api/card", body)["id"]


def main():
    db_id = at.bases()["web"]
    col = next((c_ for c_ in colecciones() if c_["name"] == COLECCION), None)
    if col is None:
        col = mb.api("POST", "/api/collection", {"name": COLECCION, "description":
                     "Instagram y la web juntos, sobre la fecha común de dbt (analytics_cruce). Se crea con metabase/tablero_cruce.py"})
    existente = next((d for d in tableros(col["id"]) if d["name"] == NOMBRE), None)
    if existente and "--rehacer" not in sys.argv:
        print("ya existe:", NOMBRE)
        return
    if existente:   # misma dirección; las tarjetas viejas van al archivo de Metabase
        dash_id = existente["id"]
        viejo = mb.api("GET", f"/api/dashboard/{dash_id}")
        at.respaldar(viejo)
        for x in viejo["dashcards"]:
            if x.get("card_id"):
                mb.api("PUT", f"/api/card/{x['card_id']}", {"archived": True}, fatal=False)
    else:
        dash_id = mb.api("POST", "/api/dashboard", {"name": NOMBRE, "collection_id": col["id"],
                                                    "description": "Un día (ayer, o el que elijas) y el mismo día una semana antes, en Instagram y en la web."})["id"]
    creadas, dashcards, fila, ident = {}, [], 0, -1
    for f in FILAS:
        x, alto = 0, max(i[2] for i in f)
        for tipo, ancho, h, valor in f:
            base = {"id": ident, "row": fila, "col": x, "size_x": ancho, "size_y": h, "parameter_mappings": []}
            ident -= 1
            if tipo == "c":
                creadas[valor] = crear_tarjeta(valor, col["id"], db_id)
                base.update(card_id=creadas[valor], visualization_settings={},
                            parameter_mappings=[{"parameter_id": PARAM["id"], "card_id": creadas[valor],
                                                 "target": ["variable", ["template-tag", "dia"]]}])
            else:
                base.update(card_id=None, visualization_settings={
                    "virtual_card": {"name": None, "display": "text", "visualization_settings": {}, "dataset_query": {}, "archived": False},
                    "text": valor, **({"dashcard.background": False} if valor.startswith("![") else {})})
            dashcards.append(base)
            x += ancho
        fila += alto
    mb.api("PUT", f"/api/dashboard/{dash_id}", {"parameters": [PARAM], "dashcards": dashcards})
    print(f"tablero nuevo: {NOMBRE}  /dashboard/{dash_id}")
    malas = 0
    for key, cid in creadas.items():
        for valor in (None, "2026-11-30"):   # sin filtro (ayer) y con un día elegido
            params = [] if valor is None else [{"id": PARAM["id"], "type": "date/single", "value": valor,
                                                "target": ["variable", ["template-tag", "dia"]]}]
            r = mb.api("POST", f"/api/card/{cid}/query", {"parameters": params}, fatal=False)
            if r.get("status") != "completed" or r.get("error"):
                malas += 1
                print(f"  FALLA {key} ({valor or 'ayer'}): {str(r.get('error'))[:300]}")
            else:
                filas = r["data"]["rows"]
                muestra = filas[-1] if CARDS[key]["display"] in ("scalar", "smartscalar") and filas else f"{len(filas)} filas"
                print(f"  ok {key:14s} {valor or 'ayer':10s} {muestra}")
    print("TARJETAS:", len(creadas), "· CON ERROR:", malas)


if __name__ == "__main__":
    main()
