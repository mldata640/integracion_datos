#!/usr/bin/env python3
"""Crea (o actualiza) en Airbyte local el flujo Instagram -> MotherDuck. Idempotente.

    python3 setup_instagram.py              # destino siempre; fuente y conexión si hay token
    python3 setup_instagram.py --sync       # además lanza una sincronización
    python3 setup_instagram.py --larga      # canjea el token corto por uno de ~60 días y lo guarda en .env

Lee de ../dbt/.env: MOTHERDUCK_TOKEN, INSTAGRAM_ACCESS_TOKEN y, solo para --larga, META_APP_ID y META_APP_SECRET.
Ningún secreto se imprime.
"""
import json, os, re, subprocess, sys, urllib.error, urllib.parse, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(AQUI, "..", "dbt", ".env")
AIRBYTE = os.environ.get("AIRBYTE_URL", "http://localhost:8000") + "/api/public/v1"
GRAPH = "https://graph.facebook.com/v23.0"
PERFIL = "ml.data"
BASE, ESQUEMA = "mldata_instagram", "instagram"
DEF_FUENTE = "6acf6b55-4f1e-4fca-944e-1a3caef8aba8"   # airbyte/source-instagram
DEF_DESTINO = "042ee9b5-eb98-4e99-a4e5-3f0d573bee66"  # airbyte/destination-motherduck
N_DESTINO = "MotherDuck - Instagram MLDATA"
N_FUENTE = "Instagram - MLDATA"
N_CONEXION = f"{N_FUENTE} → {N_DESTINO}"
# append = cada sincronización agrega una foto: así se acumula la historia que Instagram no guarda
FOTOS = ["users", "media", "media_insights", "user_lifetime_insights", "stories", "story_insights"]


def leer_env():
    with open(ENV) as f:
        pares = (l.strip().split("=", 1) for l in f if "=" in l and not l.lstrip().startswith("#"))
        return {k.strip(): v.strip().strip("\"'") for k, v in pares}


def guardar_env(clave, valor):
    with open(ENV) as f:
        texto = f.read()
    linea = f"{clave}={valor}"
    if re.search(rf"^{clave}=.*$", texto, re.M):
        texto = re.sub(rf"^{clave}=.*$", lambda _: linea, texto, flags=re.M)
    else:
        texto = texto.rstrip("\n") + "\n" + linea + "\n"
    with open(ENV, "w") as f:
        f.write(texto)


def http(url, body=None, method=None, token=None):
    cab = {"Content-Type": "application/json", "User-Agent": "setup-script"}
    if token:
        cab["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=cab, method=method,
                                 data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        sys.exit(f"ERROR {url.split('?')[0]}: {e.code} {e.read().decode()[:600]}")


def token_airbyte():
    salida = subprocess.run([os.path.join(AQUI, "bin", "abctl"), "local", "credentials"], capture_output=True,
                            text=True, env={**os.environ, "DO_NOT_TRACK": "1"})
    txt = re.sub(r"\x1b\[[0-9;]*m", "", salida.stdout + salida.stderr)
    datos = {k.lower(): v for k, v in re.findall(r"(Client-Id|Client-Secret):\s*(\S+)", txt, re.I)}
    return http(AIRBYTE + "/applications/token",
                {"client_id": datos["client-id"], "client_secret": datos["client-secret"]})["access_token"]


def revisar_meta(token):
    """Confirma que el token ve la cuenta correcta antes de configurar nada."""
    r = http(f"{GRAPH}/me/accounts?fields=name,instagram_business_account{{username,followers_count,media_count}}&limit=100",
             token=token)
    cuentas = [(p["name"], p["instagram_business_account"]) for p in r.get("data", []) if "instagram_business_account" in p]
    for pagina, ig in cuentas:
        print(f"  página '{pagina}' -> @{ig.get('username')} ({ig.get('followers_count')} seguidores, {ig.get('media_count')} publicaciones)")
    if not any(ig.get("username", "").lower() == PERFIL for _, ig in cuentas):
        sys.exit(f"El token no ve la cuenta @{PERFIL}. Revisa permisos y que la cuenta sea profesional y esté unida a una página. "
                 "Si el usuario real es otro, cambia PERFIL aquí y la var ig_usuario en dbt_project.yml.")


def alargar_token(env):
    faltan = [k for k in ("META_APP_ID", "META_APP_SECRET", "INSTAGRAM_ACCESS_TOKEN") if not env.get(k)]
    if faltan:
        sys.exit("Faltan en dbt/.env: " + ", ".join(faltan))
    q = urllib.parse.urlencode({"grant_type": "fb_exchange_token", "client_id": env["META_APP_ID"],
                                "client_secret": env["META_APP_SECRET"], "fb_exchange_token": env["INSTAGRAM_ACCESS_TOKEN"]})
    r = http(f"{GRAPH}/oauth/access_token?{q}")
    guardar_env("INSTAGRAM_ACCESS_TOKEN", r["access_token"])
    dias = f"~{r['expires_in'] // 86400} días" if r.get("expires_in") else "sin vencimiento informado"
    print(f"token de larga duración guardado en dbt/.env ({dias})")
    return r["access_token"]


def crear_base():
    codigo = f"import duckdb; duckdb.connect('md:').execute('create database if not exists {BASE}'); print('base {BASE} lista')"
    subprocess.run(["docker", "compose", "run", "--rm", "-T", "--entrypoint", "python", "dbt", "-c", codigo],
                   cwd=os.path.join(AQUI, "..", "dbt"), check=True)


def main():
    env = leer_env()
    token = env.get("INSTAGRAM_ACCESS_TOKEN")
    if "--larga" in sys.argv:
        token = alargar_token(env)
    if token:
        print("cuentas visibles con el token:")
        revisar_meta(token)

    crear_base()
    ab = token_airbyte()
    api = lambda ruta, body=None, method=None: http(AIRBYTE + ruta, body, method, ab)
    ws = api("/workspaces")["data"][0]["workspaceId"]
    buscar = lambda tipo, nombre: next((x for x in api(f"/{tipo}?limit=100")["data"] if x["name"] == nombre), None)

    destino = buscar("destinations", N_DESTINO)
    if not destino:
        destino = api("/destinations", {"name": N_DESTINO, "workspaceId": ws, "definitionId": DEF_DESTINO,
            "configuration": {"motherduck_api_key": env["MOTHERDUCK_TOKEN"],
            "destination_path": f"md:{BASE}", "schema": ESQUEMA}})
        print("destino creado")
    else:
        print("destino ya existía")

    if not token:
        print("\nFalta INSTAGRAM_ACCESS_TOKEN en dbt/.env: agrégalo y vuelve a ejecutar este script.")
        return

    config = {"access_token": token}
    fuente = buscar("sources", N_FUENTE)
    if fuente:
        api(f"/sources/{fuente['sourceId']}", {"configuration": config}, "PATCH")
        print("fuente actualizada con el token actual")
    else:
        fuente = api("/sources", {"name": N_FUENTE, "workspaceId": ws, "definitionId": DEF_FUENTE, "configuration": config})
        print("fuente creada")

    conexion = buscar("connections", N_CONEXION)
    if not conexion:
        streams = [{"name": s, "syncMode": "full_refresh_append"} for s in FOTOS]
        streams.append({"name": "user_insights", "syncMode": "incremental_deduped_history",
                        "cursorField": ["date"], "primaryKey": [["business_account_id"], ["date"]]})
        conexion = api("/connections", {
            "name": N_CONEXION, "sourceId": fuente["sourceId"], "destinationId": destino["destinationId"],
            "configurations": {"streams": streams}, "namespaceDefinition": "destination", "status": "active",
            # dos veces al día: las historias desaparecen a las 24 h
            "schedule": {"scheduleType": "cron", "cronExpression": "0 0 11,23 * * ?"}})
        print("conexión creada (sincroniza 11:00 y 23:00 UTC)")
    else:
        print("conexión ya existía")

    if "--sync" in sys.argv:
        job = api("/jobs", {"connectionId": conexion["connectionId"], "jobType": "sync"})
        print(f"sincronización lanzada (job {job.get('jobId')}): síguela en http://localhost:8000")


if __name__ == "__main__":
    main()
