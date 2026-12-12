"""Genera datos SINTÉTICOS de GA4 en MotherDuck (esquema ga4_demo) con la misma forma que Airbyte.
Uso: docker compose run --rm --entrypoint python dbt scripts/gen_demo_ga4.py
"""
import os, random, math
from datetime import date, datetime, timedelta
import duckdb

random.seed(7)
DB = os.environ.get('MOTHERDUCK_DB_GA4', 'web_analytics')
con = duckdb.connect()                      # local, en memoria (rápido)
con.execute("create schema ga4_demo")
DIAS = 150
fin = date.today() - timedelta(days=1)
fechas = [fin - timedelta(days=i) for i in range(DIAS - 1, -1, -1)]
ahora = datetime.now()

def ruido(x, s=0.12): return max(0, x * random.gauss(1, s))
def f8(d): return d.strftime("%Y%m%d")
def estacion(d):  # fin de semana baja, tendencia sube, un pico y una caída
    t = 1 + 0.5 * (fechas.index(d) / DIAS)
    w = 0.65 if d.weekday() >= 5 else 1.0
    i = fechas.index(d)
    ev = 2.4 if i == DIAS - 40 else (0.35 if i == DIAS - 12 else 1)
    return t * w * ev

canales = {  # canal: (fuente, medio, peso, engagement, conv)
    "Organic Search": [("google", "organic", 40, .62, .030), ("bing", "organic", 4, .58, .025)],
    "Direct": [("(direct)", "(none)", 22, .55, .020)],
    "Paid Search": [("google", "cpc", 14, .48, .045)],
    "Organic Social": [("instagram", "social", 8, .38, .008), ("linkedin", "social", 5, .66, .040)],
    "Referral": [("blog-amigo.com", "referral", 6, .70, .050)],
    "Email": [("newsletter", "email", 5, .74, .070)],
}
campanas = ["(not set)", "black-friday", "lanzamiento-curso", "retargeting"]
paginas = [("/", "Inicio", 30, 40), ("/blog/guia-datos", "Guía de datos", 18, 150), ("/blog/dbt-vs-sql", "dbt vs SQL", 12, 170),
           ("/cursos", "Cursos", 14, 70), ("/cursos/analitica", "Curso de analítica", 8, 120), ("/precios", "Precios", 9, 35),
           ("/contacto", "Contacto", 4, 25), ("/blog/airbyte-intro", "Intro a Airbyte", 7, 190), ("/carrito", "Carrito", 3, 20),
           ("/sobre-mi", "Sobre mí", 3, 60), ("/recursos/plantillas", "Plantillas gratis", 6, 45)]
paises = [("Paraguay", 35, 1.2), ("Argentina", 18, 1), ("Spain", 14, 1.1), ("Mexico", 12, .9), ("Brazil", 8, .7), ("United States", 8, .8), ("Colombia", 5, .9)]
ciudades = {"Paraguay": ["Asunción", "Ciudad del Este"], "Argentina": ["Buenos Aires", "Córdoba"], "Spain": ["Madrid", "Barcelona"],
            "Mexico": ["CDMX", "Guadalajara"], "Brazil": ["São Paulo"], "United States": ["Miami"], "Colombia": ["Bogotá"]}
techs = [("mobile", "Android", "Chrome", 38, .85), ("mobile", "iOS", "Safari", 17, .95), ("desktop", "Windows", "Chrome", 24, 1.25),
         ("desktop", "macOS", "Safari", 7, 1.2), ("desktop", "Windows", "Edge", 6, 1.1), ("tablet", "iOS", "Safari", 4, .9), ("desktop", "Linux", "Firefox", 4, 1.0)]
eventos = [("page_view", 1.0), ("scroll", .45), ("click", .5), ("session_start", .6), ("view_item", .22), ("add_to_cart", .05), ("form_submit", .03), ("purchase", .012)]
perfil_hora = [.2,.1,.07,.05,.06,.1,.25,.5,.8,1,1.1,1.05,1.0,.95,.95,1,1.05,1.0,.9,.95,1.1,1.0,.7,.4]

T = {k: [] for k in ["trafico", "paginas", "landing", "geo", "tec", "ev", "hor", "nr", "act"]}
sesiones_dia = {}
for d in fechas:
    base = 220 * estacion(d)
    tot = 0
    for canal, fl in canales.items():
        for fuente, medio, peso, eng, conv in fl:
            for camp in (campanas if medio == "cpc" or medio == "email" else ["(not set)"]):
                ses = ruido(base * peso / 100 / (1 if camp == "(not set)" else 3))
                if camp == "black-friday" and not (DIAS - 45 < fechas.index(d) < DIAS - 30): ses = 0
                s = int(ses)
                if s <= 0: continue
                e = int(s * min(.95, ruido(eng, .05))); k = int(s * ruido(conv, .2))
                T["trafico"].append((f8(d), canal, fuente, medio, camp, s, int(s * .8), int(s * .45), e, int(s * ruido(2.4)), int(e * ruido(70)), k, int(s * ruido(5))))
                tot += s
    sesiones_dia[d] = tot
    for ruta, tit, peso, seg in paginas:
        v = int(ruido(tot * 2.4 * peso / 100)); 
        T["paginas"].append((f8(d), "mimarca.com", ruta, tit, v, int(v * .7), int(v * ruido(seg)), int(v * 2)))
        s = int(ruido(tot * peso / 100 * .8))
        eng = {"/carrito": .35, "/precios": .5, "/contacto": .4}.get(ruta, .6)
        T["landing"].append((f8(d), ruta, random.choice(list(canales)), s, int(s * ruido(eng, .08)), int(s * .4), int(s * ruido(.04 if ruta in ("/precios", "/cursos") else .01)), int(s * ruido(seg * .6))))
    for p, peso, mult in paises:
        for c in ciudades[p]:
            s = int(ruido(tot * peso / 100 / len(ciudades[p])))
            T["geo"].append((f8(d), p, c, s, int(s * .8), int(s * .4), int(s * .6), int(s * ruido(.02 * mult))))
    for dev, so, nav, peso, m in techs:
        s = int(ruido(tot * peso / 100)); T["tec"].append((f8(d), dev, so, nav, s, int(s * .8), int(s * min(.9, .55 * m)), int(s * ruido(.022 * m * m)), int(s * ruido(60 * m))))
    for ev, r in eventos:
        c = int(ruido(tot * 6 * r)); T["ev"].append((f8(d), ev, c, int(c * .6) if r < 1 else int(tot * .8)))
    boost = 1.35 if d.weekday() >= 5 else 1
    for h in range(24):
        s = int(ruido(tot * perfil_hora[h] / sum(perfil_hora) * (1.1 if d.weekday() >= 5 and 10 <= h <= 22 else 1)))
        T["hor"].append((f8(d), str(h), s, int(s * .8), int(s * ruido(.02 + (.02 if 20 <= h <= 22 else 0)))))
    rec = random.uniform(.30, .38)
    for tipo, sh, eng, cv in (("new", 1 - rec, .55, .015), ("returning", rec, .72, .05)):
        s = int(tot * sh); T["nr"].append((f8(d), tipo, s, int(s * .85), int(s * eng), int(s * ruido(cv)), int(s * eng * 70)))
    dau = int(tot * .8)
    T["act"].append((f8(d), dau, int(dau * 3.1), int(dau * 8.5)))

defs = {
 "r_trafico_diario": ("trafico", "date varchar, sessionDefaultChannelGroup varchar, sessionSource varchar, sessionMedium varchar, sessionCampaignName varchar, sessions bigint, totalUsers bigint, newUsers bigint, engagedSessions bigint, screenPageViews bigint, userEngagementDuration bigint, keyEvents bigint, eventCount bigint"),
 "r_paginas": ("paginas", "date varchar, hostName varchar, pagePath varchar, pageTitle varchar, screenPageViews bigint, activeUsers bigint, userEngagementDuration bigint, eventCount bigint"),
 "r_landing": ("landing", "date varchar, landingPage varchar, sessionDefaultChannelGroup varchar, sessions bigint, engagedSessions bigint, newUsers bigint, keyEvents bigint, userEngagementDuration bigint"),
 "r_geo": ("geo", "date varchar, country varchar, city varchar, sessions bigint, totalUsers bigint, newUsers bigint, engagedSessions bigint, keyEvents bigint"),
 "r_tecnologia": ("tec", "date varchar, deviceCategory varchar, operatingSystem varchar, browser varchar, sessions bigint, totalUsers bigint, engagedSessions bigint, keyEvents bigint, userEngagementDuration bigint"),
 "r_eventos": ("ev", "date varchar, eventName varchar, eventCount bigint, totalUsers bigint"),
 "r_horario": ("hor", "date varchar, hour varchar, sessions bigint, totalUsers bigint, keyEvents bigint"),
 "r_nuevos_recurrentes": ("nr", "date varchar, newVsReturning varchar, sessions bigint, totalUsers bigint, engagedSessions bigint, keyEvents bigint, userEngagementDuration bigint"),
 "r_usuarios_activos": ("act", "date varchar, active1DayUsers bigint, active7DayUsers bigint, active28DayUsers bigint"),
}
for tabla, (k, cols) in defs.items():
    con.execute(f"drop table if exists ga4_demo.{tabla}")
    con.execute(f"create table ga4_demo.{tabla} ({cols}, _airbyte_extracted_at timestamp)")
    n = len(T[k][0])
    con.executemany(f"insert into ga4_demo.{tabla} values ({','.join(['?'] * (n + 1))})", [r + (ahora,) for r in T[k]])
    print(tabla, len(T[k]), "filas (local)")

# subida a MotherDuck: una sentencia por tabla
con.execute(f"attach 'md:{DB}' as md")
con.execute(f"create schema if not exists md.ga4_demo")
for tabla in defs:
    con.execute(f"create or replace table md.ga4_demo.{tabla} as select * from ga4_demo.{tabla}")
    print(tabla, "-> MotherDuck OK")
