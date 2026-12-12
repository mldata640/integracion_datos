"""Genera datos SINTÉTICOS con la misma forma que el conector source-instagram, en un DuckDB LOCAL.
Sirve para probar los modelos sin token de Meta. Nunca escribe en MotherDuck.

    docker compose run --rm --entrypoint python dbt scripts/gen_demo_instagram.py
"""
import json, os, random
from datetime import datetime, timedelta, timezone

import duckdb

random.seed(7)
os.makedirs("target/ig_local", exist_ok=True)
for f in ("mldata_instagram", "web_analytics"):
    if os.path.exists(f"target/ig_local/{f}.duckdb"):
        os.remove(f"target/ig_local/{f}.duckdb")
con = duckdb.connect("target/ig_local/mldata_instagram.duckdb")
con.execute("create schema instagram_demo")

HOY = datetime.now(timezone.utc).replace(tzinfo=None,hour=12, minute=0, second=0, microsecond=0)
FOTOS = [HOY - timedelta(days=d) for d in range(9, -1, -1)]
CUENTAS = [("111", "ml.data", 2400), ("222", "otra.pagina", 90)]  # la segunda prueba el filtro


def tabla(nombre, cols, filas):
    cols = cols + ", _airbyte_extracted_at timestamp"
    con.execute(f"create table instagram_demo.{nombre} ({cols})")
    if filas:
        con.executemany(f"insert into instagram_demo.{nombre} values ({','.join('?' * len(filas[0]))})", filas)


users, media, insights, diario, vida, stories, story_ins = [], [], [], [], [], [], []
TAGS = ["#data", "#machinelearning", "#python", "#sql", "#dbt", "#analytics", "#paraguay", "#ia"]
for cid, usuario, seg in CUENTAS:
    pubs = []
    for n in range(120 if cid == "111" else 5):
        t = HOY - timedelta(days=n * 2 + random.random(), hours=random.randint(0, 20))
        tipo, producto = random.choice([("VIDEO", "REELS"), ("CAROUSEL_ALBUM", "FEED"), ("IMAGE", "FEED"), ("VIDEO", "FEED")])
        base = int(random.lognormvariate(6, .6)) * (2 if producto == "REELS" else 1)
        pubs.append((f"{cid}{n:04d}", t, tipo, producto, base, " ".join(random.sample(TAGS, 3))))
    for i, foto in enumerate(FOTOS):
        ext = foto + timedelta(minutes=5)
        users.append((cid, usuario, "Demo", "bio", "https://example.com", seg + i * 7, 150, len(pubs), ext))
        for pid, t, tipo, producto, base, tags in pubs:
            if t > foto:
                continue
            edad = (foto - t).days
            alcance = int(base * min(1.0, .55 + edad * .08))
            likes, com, sav, sh = int(alcance * .06), int(alcance * .006), int(alcance * .012), int(alcance * .008)
            media.append((pid, cid, t, tipo, producto, f"Publicación demo\n{tags}",
                          "https://example.com/p", "https://example.com/i.jpg", None, likes, com, ext))
            if int(pid[-4:]) > 100:  # antiguas sin insights, como en la API real
                continue
            reel = producto == "REELS"
            feed_video = tipo == "VIDEO" and producto == "FEED"
            carr = tipo == "CAROUSEL_ALBUM"
            seguimientos = None if reel or feed_video else int(alcance * .002)
            insights.append((pid, cid, alcance, int(alcance * 1.4) if reel else None,
                             None if carr or feed_video else likes, None if carr or feed_video else com, sav,
                             None if feed_video else sh, seguimientos, seguimientos,
                             random.randint(3000, 14000) if reel else None, alcance * 6000 if reel else None, ext))
    for d in range(30, 0, -1):
        fin = (HOY - timedelta(days=d - 1)).replace(hour=8)
        online = json.dumps({str(h): int(seg * (.1 + .3 * max(0, 1 - abs(h - 16) / 10))) for h in range(24)})
        r = random.randint(150, 900)
        diario.append((cid, fin, r, r * 4, r * 11, random.randint(0, 15), online, HOY))
    for desglose, val in [("country", {"PY": 1700, "AR": 260, "BR": 140, "ES": 70}),
                          ("city", {"Asunción, Central": 900, "San Lorenzo, Central": 300, "Encarnación, Itapúa": 120}),
                          ("age,gender", {"18-24,F": 220, "25-34,F": 560, "25-34,M": 800, "35-44,M": 330, "35-44,U": 60})]:
        for ext in (HOY - timedelta(days=1), HOY):
            vida.append((cid, desglose, "follower_demographics", json.dumps(val), ext))
    for k in range(8):
        sid = f"s{cid}{k}"
        t = HOY - timedelta(days=k, hours=5)
        stories.append((sid, cid, t, "IMAGE", "https://example.com/s", t + timedelta(hours=3)))
        story_ins.append((sid, cid, random.randint(100, 500), random.randint(120, 650), random.randint(0, 6), 2, 1, 5, 12, t + timedelta(hours=3)))

tabla("users", "id varchar, username varchar, name varchar, biography varchar, website varchar, followers_count bigint, follows_count bigint, media_count bigint", users)
tabla("media", 'id varchar, business_account_id varchar, "timestamp" timestamp, media_type varchar, media_product_type varchar, caption varchar, permalink varchar, media_url varchar, thumbnail_url varchar, like_count bigint, comments_count bigint', media)
tabla("media_insights", "id varchar, business_account_id varchar, reach bigint, views bigint, likes bigint, comments bigint, saved bigint, shares bigint, follows bigint, profile_visits bigint, ig_reels_avg_watch_time double, ig_reels_video_view_total_time double", insights)
tabla("user_insights", 'business_account_id varchar, "date" timestamp, reach bigint, reach_week bigint, reach_days_28 bigint, follower_count bigint, online_followers json', diario)
tabla("user_lifetime_insights", 'business_account_id varchar, breakdown varchar, metric varchar, "value" json', vida)
tabla("stories", 'id varchar, business_account_id varchar, "timestamp" timestamp, media_type varchar, permalink varchar', stories)
tabla("story_insights", "id varchar, business_account_id varchar, reach bigint, views bigint, replies bigint, shares bigint, follows bigint, profile_visits bigint, total_interactions bigint", story_ins)
print("demo listo: target/ig_local/mldata_instagram.duckdb")
