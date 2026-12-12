#!/usr/bin/env python3
"""Obtiene el refresh token de Google con permiso SOLO de metadatos y lo guarda en ../dbt/.env.

    python3 drive_oauth.py ruta/al/client_secret_xxx.json     # JSON del cliente OAuth descargado de Google Cloud
    python3 drive_oauth.py                                    # si GDRIVE_CLIENT_ID y GDRIVE_CLIENT_SECRET ya están en .env

Abre un servidor temporal en http://localhost:8765/ para recibir la autorización. Ningún secreto se imprime.
Cliente OAuth de tipo «Aplicación de escritorio»; si es «Aplicación web», registrá esa dirección como URI de redirección.
"""
import base64, hashlib, http.server, json, secrets, sys, urllib.parse, webbrowser

import setup_instagram as s

PUERTO = 8765
VUELTA = f"http://localhost:{PUERTO}/"
ALCANCE = "https://www.googleapis.com/auth/drive.metadata.readonly"


def formulario(url, datos):
    import urllib.error, urllib.request
    try:
        with urllib.request.urlopen(url, urllib.parse.urlencode(datos).encode(), timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Google rechazó el pedido: {e.code} {e.read().decode()[:400]}")


def cliente():
    if len(sys.argv) > 1:
        with open(sys.argv[1]) as f:
            j = json.load(f)
        c = j.get("installed") or j.get("web")
        s.guardar_env("GDRIVE_CLIENT_ID", c["client_id"])
        s.guardar_env("GDRIVE_CLIENT_SECRET", c["client_secret"])
    env = s.leer_env()
    if not env.get("GDRIVE_CLIENT_ID") or not env.get("GDRIVE_CLIENT_SECRET"):
        sys.exit("Pasá el JSON del cliente OAuth como argumento, o completá GDRIVE_CLIENT_ID y GDRIVE_CLIENT_SECRET en dbt/.env")
    return env["GDRIVE_CLIENT_ID"], env["GDRIVE_CLIENT_SECRET"]


def main():
    cid, secreto = cliente()
    estado, verificador = secrets.token_urlsafe(24), secrets.token_urlsafe(64)
    reto = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": VUELTA, "response_type": "code", "scope": ALCANCE, "state": estado,
        "access_type": "offline", "prompt": "consent", "code_challenge": reto, "code_challenge_method": "S256"})
    recibido = {}

    class Vuelta(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if q.get("state") == estado:
                recibido.update(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Listo, podés cerrar esta pestaña y volver a la terminal.".encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", PUERTO), Vuelta)
    print("Autorizá con la cuenta dueña de Clientes_Proyectos. Si no se abre el navegador, entrá a:\n" + url, flush=True)
    webbrowser.open(url)
    while not recibido:
        srv.handle_request()
    if "code" not in recibido:
        sys.exit("No se autorizó: " + recibido.get("error", "sin código"))
    r = formulario("https://oauth2.googleapis.com/token", {
        "code": recibido["code"], "client_id": cid, "client_secret": secreto, "redirect_uri": VUELTA,
        "grant_type": "authorization_code", "code_verifier": verificador})
    if "refresh_token" not in r:
        sys.exit("Google no devolvió refresh token; volvé a ejecutar y aceptá todos los permisos.")
    s.guardar_env("GDRIVE_REFRESH_TOKEN", r["refresh_token"])
    raiz = s.leer_env().get("DRIVE_RAIZ_ID") or sys.exit("Falta DRIVE_RAIZ_ID en dbt/.env")
    carpeta = s.http(f"https://www.googleapis.com/drive/v3/files/{raiz}?fields=name&supportsAllDrives=true", token=r["access_token"])
    print(f"Refresh token guardado en dbt/.env. La cuenta ve la carpeta «{carpeta['name']}».")
    if r.get("refresh_token_expires_in"):
        print(f"AVISO: este token vence en {r['refresh_token_expires_in'] // 86400} días. "
              "Publicá la app OAuth (estado «En producción») y volvé a generarlo.")


if __name__ == "__main__":
    main()
