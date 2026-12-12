"""Carga en MotherDuck las fotos de metadatos de Drive (JSON con {"files": [...]}).

    docker compose run --rm -v "$PWD/drive_snapshots:/snap:ro" --entrypoint python dbt scripts/cargar_metadatos_drive.py /snap

El nombre de cada archivo termina en la fecha y hora UTC de la foto: ..._AAAAMMDDTHHMM.json
Volver a cargar la misma foto la reemplaza; fotos nuevas se acumulan y permiten detectar cambios.
"""
import datetime as dt, glob, json, os, re, sys

import duckdb

CAMPOS = ["id", "title", "parentId", "mimeType", "fileSize", "createdTime", "modifiedTime", "owner", "ownerName",
          "lastModifyingUserEmail", "lastModifyingUserName", "visibility", "viewUrl", "md5Checksum"]
RAIZ = os.environ.get("DRIVE_RAIZ_ID") or sys.exit("Falta DRIVE_RAIZ_ID (dbt/.env)")
T = "mldata_demo.raw_gdrive_meta.elementos"

con = duckdb.connect("md:mldata_demo")
con.execute("create schema if not exists mldata_demo.raw_gdrive_meta")
con.execute(f"create table if not exists {T} (extraido_en timestamp, raiz_id varchar, "
            + ", ".join(f'"{c}" varchar' for c in CAMPOS) + ")")
con.execute(f'alter table {T} add column if not exists "md5Checksum" varchar')
for ruta in sorted(glob.glob(os.path.join(sys.argv[1], "*.json"))):
    momento = dt.datetime.strptime(re.search(r"(\d{8}T\d{4})\.json$", ruta).group(1), "%Y%m%dT%H%M")
    with open(ruta) as f:
        datos = json.load(f)
    if datos.get("nextPageToken"):
        sys.exit(f"{ruta}: listado incompleto (quedan páginas); no se carga")
    filas = [[momento, RAIZ] + [x.get(c) for c in CAMPOS] for x in datos["files"]]
    con.execute("begin")
    con.execute(f"delete from {T} where extraido_en = ? and raiz_id = ?", [momento, RAIZ])
    con.executemany(f"insert into {T} (extraido_en, raiz_id, " + ", ".join(f'"{c}"' for c in CAMPOS)
                    + f") values ({','.join('?' * (len(CAMPOS) + 2))})", filas)
    con.execute("commit")
    print(f"{os.path.basename(ruta)}: {len(filas)} elementos")
