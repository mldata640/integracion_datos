"""Ejecuta el SQL de todas las tarjetas de Instagram contra el DuckDB local de prueba."""
import os, sys
import duckdb

os.environ.setdefault("METABASE_API_KEY", "sin-uso")
sys.path.insert(0, "/metabase")  # montado en el contenedor
import build_dashboards_instagram as ig

con = duckdb.connect("target/ig_local/web_analytics.duckdb")
con.execute("attach 'target/ig_local/mldata_instagram.duckdb' as mldata_instagram")
malas = 0
for key, _, _, _, sql, _ in ig.mb.CARDS:
    try:
        filas = con.execute(sql).fetchall()
        print(f"ok {key:12s} {len(filas):3d} filas  {str(filas[0])[:90] if filas else 'VACÍA'}")
    except Exception as e:
        malas += 1
        print("FALLA", key, str(e)[:300])
usadas = {x for d in ig.mb.DASHBOARDS for f in d["rows"] for t, _, _, x in f if t == "c"}
claves = {c[0] for c in ig.mb.CARDS}
print("tarjetas:", len(claves), "| errores:", malas, "| sin tablero:", claves - usadas, "| inexistentes:", usadas - claves)
for q in ["select * from analytics_instagram_marts.mart_ig_kpis_30d",
          "select diagnostico, count(*) from analytics_instagram_marts.mart_ig_publicaciones group by 1",
          "select dimension, round(sum(participacion),3) from analytics_instagram_marts.mart_ig_audiencia group by 1"]:
    print(con.execute(q).fetchall())
sys.exit(1 if malas else 0)
