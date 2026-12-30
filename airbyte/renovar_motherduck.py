#!/usr/bin/env python3
"""Renueva el token de MotherDuck en todos los lugares que lo usan. Se puede repetir sin problema.

    python3 renovar_motherduck.py               # pide el token (no se ve al pegarlo), lo prueba y lo aplica
    python3 renovar_motherduck.py --desde-env   # aplica el que ya está en ../dbt/.env
    python3 renovar_motherduck.py --estado      # solo muestra vencimiento y destinos; no cambia nada

Lugares: ../dbt/.env, ../maven/.env, destinos MotherDuck de Airbyte y el contenedor de Metabase.
Prueba el token ANTES de guardar nada. Ningún secreto se imprime.
"""
import base64, getpass, json, os, re, subprocess, sys, time

import setup_instagram as si

DBT = os.path.join(si.AQUI, "..", "dbt")
ENVS = [si.ENV, os.path.join(si.AQUI, "..", "maven", ".env")]
BASES = {"mldata_ga4", "web_analytics", "mldata_instagram", "mldata_demo", "maven_fuzzy_factory"}


def revisar(token):
    """Lee la fecha y el tipo escritos dentro del token (no valida la firma)."""
    try:
        p = token.split(".")[1]
        c = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    except Exception:
        sys.exit("Eso no parece un token de MotherDuck (¿se copió completo?). No se cambió nada.")
    exp = c.get("exp")
    print("vence:", time.strftime("%d/%m/%Y %H:%M", time.localtime(exp)) if exp else "sin vencimiento")
    if c.get("readOnly") or c.get("tokenType") not in (None, "read_write"):
        sys.exit("El token es de solo lectura; hace falta uno de lectura y escritura. No se cambió nada.")
    return not exp or exp > time.time()


def probar(token):
    """Conecta de verdad y confirma que es la cuenta donde están las bases."""
    codigo = ("import duckdb;"
              "print('BASES='+','.join(r[0] for r in duckdb.connect('md:').execute("
              "'select database_name from duckdb_databases()').fetchall()))")
    r = subprocess.run(["docker", "compose", "run", "--rm", "-T", "--no-deps", "-e", "MOTHERDUCK_TOKEN",
                        "--entrypoint", "python", "dbt", "-c", codigo],
                       cwd=DBT, env={**os.environ, "MOTHERDUCK_TOKEN": token}, capture_output=True, text=True, timeout=120)
    m = re.search(r"BASES=(.*)", r.stdout)
    if r.returncode or not m:
        sys.exit("MotherDuck no aceptó la conexión. No se cambió nada.\n" + r.stderr.replace(token, "***")[-500:])
    faltan = BASES - set(m[1].split(","))
    if faltan:
        sys.exit(f"El token funciona, pero no ve estas bases: {', '.join(sorted(faltan))}. ¿Es otra cuenta? No se cambió nada.")
    print("conexión probada: están las", len(BASES), "bases esperadas")


def main():
    if "--desde-env" in sys.argv or "--estado" in sys.argv:
        token = si.leer_env()["MOTHERDUCK_TOKEN"]
    else:
        token = getpass.getpass("Pegá el token nuevo de MotherDuck y Enter (no se ve): ").strip()
    vigente = revisar(token)
    if "--estado" not in sys.argv:
        if not vigente:
            sys.exit("El token está vencido. No se cambió nada.")
        probar(token)

    ab = si.token_airbyte()
    destinos = [d for d in si.http(si.AIRBYTE + "/destinations?limit=100", token=ab)["data"]
                if d.get("destinationType") == "motherduck" or d.get("definitionId") == si.DEF_DESTINO]
    if not destinos:
        sys.exit("No encontré destinos MotherDuck en Airbyte. No se cambió nada.")
    if "--estado" in sys.argv:
        print("vigente" if vigente else "VENCIDO")
        for d in destinos:
            print("  destino:", d["name"], "->", d["configuration"].get("destination_path"))
        return

    for ruta in ENVS:
        si.ENV = ruta
        si.guardar_env("MOTHERDUCK_TOKEN", token)
        print("guardado en", os.path.relpath(ruta, os.path.join(si.AQUI, "..")))
    for d in destinos:
        # se reenvía la configuración completa: así no depende de cómo combine Airbyte los cambios parciales
        si.http(f"{si.AIRBYTE}/destinations/{d['destinationId']}",
                {"configuration": {**d["configuration"], "motherduck_api_key": token}}, "PATCH", ab)
        print("Airbyte actualizado:", d["name"])
    entorno = {k: v for k, v in os.environ.items() if k.upper() != "MOTHERDUCK_TOKEN"}
    subprocess.run(["docker", "compose", "up", "-d", "--no-deps", "metabase"], cwd=DBT, env=entorno, check=True)
    # nginx guarda la dirección del contenedor anterior: hay que reiniciarlo
    subprocess.run(["docker", "compose", "restart", "web"], cwd=DBT, env=entorno, check=True)
    print("Metabase reiniciado con el token nuevo (tarda 1 o 2 minutos en responder).\nListo.")


if __name__ == "__main__":
    main()
