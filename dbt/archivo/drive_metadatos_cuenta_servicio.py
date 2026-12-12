#!/usr/bin/env python3
"""Toma una foto de los METADATOS de una carpeta de Drive (nunca descarga contenido).

    python3 drive_metadatos.py            # guarda drive_snapshots/clientes_proyectos_AAAAMMDDTHHMM.json

Credencial: clave JSON de una cuenta de servicio en secrets/drive_sa.json (o GOOGLE_SA_KEY_FILE),
con la carpeta compartida con su client_email como Lector. Permiso pedido: drive.metadata.readonly,
que no permite leer el contenido de los archivos. Requiere openssl.
"""
import base64, datetime as dt, json, os, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
CLAVE = os.environ.get("GOOGLE_SA_KEY_FILE", os.path.join(AQUI, "secrets", "drive_sa.json"))
RAIZ = os.environ.get("DRIVE_RAIZ_ID") or sys.exit("Falta DRIVE_RAIZ_ID (dbt/.env)")
SALIDA = os.path.join(AQUI, "drive_snapshots")
ALCANCE = "https://www.googleapis.com/auth/drive.metadata.readonly"
API = "https://www.googleapis.com/drive/v3/files"
CARPETA = "application/vnd.google-apps.folder"
CAMPOS = ("id,name,parents,mimeType,size,md5Checksum,createdTime,modifiedTime,shared,webViewLink,"
          "owners(displayName,emailAddress),lastModifyingUser(displayName,emailAddress)")


def http(url, datos=None, token=None):
    cab = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=datos, headers=cab), timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"ERROR {url.split('?')[0]}: {e.code} {e.read().decode()[:500]}")


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=")


def firmar(mensaje, clave_pem):
    with tempfile.NamedTemporaryFile("w") as f:   # se crea con permisos 600 y se borra al salir
        f.write(clave_pem)
        f.flush()
        return subprocess.run(["openssl", "dgst", "-sha256", "-sign", f.name], input=mensaje,
                              capture_output=True, check=True).stdout


def pedir_token():
    if not os.path.exists(CLAVE):
        sys.exit(f"Falta la clave de la cuenta de servicio en {CLAVE} (ver DEMO.md)")
    with open(CLAVE) as f:
        sa = json.load(f)
    ahora = int(time.time())
    cuerpo = b64(b'{"alg":"RS256","typ":"JWT"}') + b"." + b64(json.dumps(
        {"iss": sa["client_email"], "scope": ALCANCE, "aud": sa["token_uri"], "iat": ahora, "exp": ahora + 3600}).encode())
    jwt = cuerpo + b"." + b64(firmar(cuerpo, sa["private_key"]))
    datos = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": jwt.decode()})
    return http(sa["token_uri"], datos.encode())["access_token"]


def hijos(carpeta, token):
    pagina = None
    while True:
        q = {"q": f"'{carpeta}' in parents and trashed = false", "pageSize": 1000,
             "fields": f"nextPageToken,incompleteSearch,files({CAMPOS})",
             "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
        if pagina:
            q["pageToken"] = pagina
        r = http(API + "?" + urllib.parse.urlencode(q), token=token)
        if r.get("incompleteSearch"):
            sys.exit("Drive devolvió un listado incompleto; no se guarda la foto")
        yield from r.get("files", [])
        pagina = r.get("nextPageToken")
        if not pagina:
            return


def ficha(a):
    """Mismo formato que lee scripts/cargar_metadatos_drive.py."""
    dueno = (a.get("owners") or [{}])[0]
    ultimo = a.get("lastModifyingUser") or {}
    return {"id": a["id"], "title": a["name"], "parentId": (a.get("parents") or [None])[0], "mimeType": a["mimeType"],
            "fileSize": a.get("size"), "md5Checksum": a.get("md5Checksum"),
            "createdTime": a.get("createdTime"), "modifiedTime": a.get("modifiedTime"),
            "owner": dueno.get("emailAddress"), "ownerName": dueno.get("displayName"),
            "lastModifyingUserEmail": ultimo.get("emailAddress"), "lastModifyingUserName": ultimo.get("displayName"),
            "visibility": "SHARED" if a.get("shared") else "PRIVATE", "viewUrl": a.get("webViewLink")}


def main():
    token = pedir_token()
    pendientes, vistos, fichas = [RAIZ], {RAIZ}, []
    while pendientes:
        carpeta = pendientes.pop()
        for a in hijos(carpeta, token):
            if a["id"] in vistos:
                continue
            vistos.add(a["id"])
            fichas.append({**ficha(a), "parentId": carpeta})
            if a["mimeType"] == CARPETA:
                pendientes.append(a["id"])
    if not fichas:
        sys.exit("La carpeta llegó vacía: ¿está compartida con la cuenta de servicio?")
    os.makedirs(SALIDA, exist_ok=True)
    ruta = os.path.join(SALIDA, f"clientes_proyectos_{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M}.json")
    with open(os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump({"files": fichas}, f, ensure_ascii=False)
    print(f"{len(fichas)} elementos -> {ruta}")


if __name__ == "__main__":
    main()
