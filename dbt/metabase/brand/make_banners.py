#!/usr/bin/env python3
"""Genera las cabeceras de los tableros (PNG) según el Manual de identidad ML DATA v1.2.

    python3 metabase/brand/make_banners.py [dm]   # requiere google-chrome, Pillow e internet (Google Fonts)

El amarillo queda reservado para el dato clave de los gráficos; en la cabecera solo aparece en el logo y el trazo.
"""
import os, subprocess, sys, tempfile

from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
LOGO = open(os.path.join(AQUI, "logo-oscuro.svg")).read().replace("<svg ", '<svg class="logo" ', 1)

BANNERS = {
    "ig01": ("01 / Resumen y plan", "cómo va tu <b>instagram</b>", "Los números del mes y qué hacer esta semana."),
    "ig02": ("02 / Contenido", "qué contenido <b>funciona</b>", "Formatos y publicaciones: qué repetir y qué cambiar."),
    "ig03": ("03 / Planificación", "cuándo y con qué <b>publicar</b>", "Horarios, seguidores conectados y hashtags."),
    "ig04": ("04 / Audiencia", "quién te <b>sigue</b>", "Para quién escribís: lugar, edad y género."),
    "ig05": ("05 / Historias y evolución", "lo que se <b>acumula</b>", "Historias y publicaciones a medida que pasan los días."),
    "ig06": ("06 / Instagram y web", "de instagram a tu <b>web</b>", "Si tus publicaciones llevan gente a mldata.com.py."),
    "ig07": ("07 / Ayer", "qué pasó <b>ayer</b>", "Alcance, seguidores, publicaciones e historias del último día."),
    "ig08": ("08 / Últimos 7 días", "cómo fue tu <b>semana</b>", "Los últimos 7 días comparados con los 7 anteriores."),
    "ga06": ("06 / Ayer", "qué pasó <b>ayer</b> en tu web", "Visitas, páginas, horarios y origen del último día."),
    "ga07": ("07 / Últimos 7 días", "cómo fue tu <b>semana</b>", "Los últimos 7 días comparados con los 7 anteriores."),
    "cx01": ("01 / Instagram + web", "de instagram a tu <b>web</b>", "El día o el período que elijas: qué pasó, qué está bien y qué mal."),
    "sd01": ("01 / Control", "salud de los <b>datos</b>", "Si las cargas llegan a tiempo y si los controles pasan."),
    "ga01": ("01 / Resumen", "cómo va tu <b>web</b>", "Cuánta gente llega, si crece y qué días fueron raros."),
    "ga02": ("02 / Adquisición", "de dónde llegan tus <b>visitas</b>", "Qué canales traen gente y cuáles traen gente que se queda."),
    "ga03": ("03 / Contenido", "qué contenido <b>funciona</b>", "Qué páginas atraen, cuáles retienen y cuáles mejorar."),
    "ga04": ("04 / Audiencia", "quién te <b>visita</b>", "País, ciudad y aparato desde donde entran."),
    "ga05": ("05 / Comportamiento y retención", "qué hacen y si <b>vuelven</b>", "Acciones, formularios enviados y personas por día."),
    "dm01": ("01 / Resumen", "tu carpeta de <b>proyectos</b>", "Cuántos archivos hay, cuánto pesan y en qué proyectos."),
    "dm02": ("02 / Actividad", "quién modificó <b>y cuándo</b>", "Personas, momentos y últimos cambios."),
    "dm03": ("03 / Antigüedad", "lo que hace rato <b>no se toca</b>", "Archivos viejos y proyectos quietos."),
    "dm04": ("04 / Orden", "duplicados y <b>versiones</b>", "Qué está repetido y cuál conviene conservar."),
    "dm05": ("05 / Formatos", "qué tipos y <b>cuánto pesan</b>", "Formatos por proyecto y archivos más grandes."),
    "mf01": ("01 / Ventas y canales", "cómo vende la <b>tienda</b>", "Ventas, conversión, canales y productos de 2012 a 2015."),
}

HTML = """<!doctype html><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=JetBrains+Mono:wght@500&family=Plus+Jakarta+Sans:wght@800&display=swap" rel="stylesheet">
<style>
html,body{margin:0;width:1200px;height:250px;overflow:hidden;background:transparent}
.c{position:relative;width:1200px;height:250px;border-radius:24px;overflow:hidden;
  background:radial-gradient(640px 320px at 92%% 0%%,rgba(61,107,255,.38),transparent 65%%),radial-gradient(420px 220px at 0%% 100%%,rgba(43,42,140,.75),transparent 70%%),#14141c}
.c::after{content:"";position:absolute;inset:0;background-image:radial-gradient(rgba(245,244,240,.09) 1px,transparent 1px);background-size:28px 28px;-webkit-mask-image:linear-gradient(180deg,#000,transparent 85%%)}
.logo{position:absolute;z-index:1;right:44px;bottom:40px;width:210px;height:auto}
.t{position:absolute;z-index:1;left:44px;top:34px}
.n{font:500 14px/1 'JetBrains Mono',monospace;letter-spacing:.16em;text-transform:uppercase;color:#c9d6f7}
h1{margin:18px 0 0;font:800 50px/1.05 'Plus Jakarta Sans',sans-serif;letter-spacing:-.02em;text-transform:uppercase;color:#f5f4f0}
h1 b{color:#c9d6f7}
.tr{width:96px;height:12px;margin-top:18px;background:radial-gradient(circle at 6px 6px,#ffb020 0 3.5px,transparent 4px) right center/12px 12px no-repeat,linear-gradient(#ffb020,#ffb020) left center/calc(100%% - 8px) 2px no-repeat}
p{margin:16px 0 0;font:400 18px/1.4 'Inter',sans-serif;color:#c9d6f7}
</style>
<div class="c"><div class="t"><div class="n">%s · %s</div><h1>%s</h1><div class="tr"></div><p>%s</p></div>%s</div>"""

os.makedirs(os.path.join(AQUI, "img"), exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    for nombre, (eti, titulo, bajada) in BANNERS.items():
        if sys.argv[1:] and not nombre.startswith(tuple(sys.argv[1:])):
            continue
        pagina = os.path.join(tmp, nombre + ".html")
        with open(pagina, "w") as f:
            f.write(HTML % (eti, {"ig": "@ml.data", "ga": "mldata.com.py", "dm": "clientes y proyectos", "sd": "web · instagram · drive", "mf": "maven fuzzy factory", "cx": "@ml.data · mldata.com.py"}[nombre[:2]], titulo, bajada, LOGO))
        salida = os.path.join(AQUI, "img", nombre + ".png")
        subprocess.run(["google-chrome", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/perfil",
                        "--window-size=1200,400", "--force-device-scale-factor=2", "--virtual-time-budget=8000",
                        "--default-background-color=00000000", f"--screenshot={salida}", "file://" + pagina],
                       check=True, capture_output=True, timeout=90)
        # la ventana de Chrome es más baja que --window-size: se captura de más y se recorta
        Image.open(salida).convert("RGBA").crop((0, 0, 2400, 500)).save(salida, optimize=True)
        print("ok", salida, os.path.getsize(salida))
