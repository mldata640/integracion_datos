"""Control de cuadre de Instagram: crudo (mldata_instagram) contra marts (web_analytics)."""
import duckdb

c = duckdb.connect("md:")


def q(titulo, sql):
    r = c.execute(sql)
    cols = [d[0] for d in r.description]
    print(f"== {titulo}")
    print(cols)
    for fila in r.fetchall():
        print(fila)


R, M = "mldata_instagram.instagram", "web_analytics.analytics_instagram_marts"
for t in ["users", "media", "media_insights", "user_insights", "user_lifetime_insights", "stories", "story_insights"]:
    col = "id" if t == "users" else "business_account_id"
    q(t, f"select u.username, count(*) filas from {R}.{t} x join {R}.users u on u.id = x.{col} group by 1 order by 1")
cta = f"(select id from {R}.users where username='ml.data' limit 1)"
q("cuadre publicaciones", f"""select (select count(distinct id) from {R}.media where business_account_id={cta}) crudo,
    (select count(*) from {M}.mart_ig_publicaciones) mart,
    (select count(alcance) from {M}.mart_ig_publicaciones) con_alcance""")
q("kpis", f"select * from {M}.mart_ig_kpis_30d")
q("perfil diario", f"select min(fecha), max(fecha), count(*), count(alcance), sum(alcance), sum(nuevos_seguidores) from {M}.mart_ig_perfil_diario where alcance is not null")
q("rango pubs", f"select min(fecha), max(fecha) from {M}.mart_ig_publicaciones")
q("formatos 180d", f"select formato, publicaciones, con_metricas, round(alcance_tipico), round(tasa_interaccion,4), round(tasa_guardado,4), round(reel_seg_promedio,1) from {M}.mart_ig_formatos order by alcance_tipico desc nulls last")
q("formatos historico", f"select formato, count(*), count(alcance), median(alcance), round(median(tasa_interaccion),4) from {M}.mart_ig_publicaciones group by 1 order by 4 desc")
q("top5", f"select fecha, formato, alcance, interacciones, diagnostico, left(titulo,60) from {M}.mart_ig_publicaciones order by alcance desc nulls last limit 5")
q("audiencia", f"select dimension, categoria, seguidores, round(participacion,3) from {M}.mart_ig_audiencia where dimension<>'edad y género' qualify row_number() over (partition by dimension order by seguidores desc)<=3 order by 1, 3 desc")
q("online", f"select count(*), count(distinct dias_observados), max(dias_observados), round(max(seguidores_promedio)) from {M}.mart_ig_seguidores_online")
q("horario/hashtags/historias", f"select (select count(*) from {M}.mart_ig_horario where muestra_suficiente) franjas, (select count(*) from {M}.mart_ig_hashtags where muestra_suficiente) tags, (select count(*) from {M}.mart_ig_historias) historias")
