#!/usr/bin/env python3
"""Prueba el manifiesto con la imagen oficial de Airbyte contra una API de Drive simulada (sin Google).

    python3 probar_drive_conector.py
"""
import http.server, json, os, subprocess, sys, tempfile, threading, urllib.parse

import drive_metadatos_manifest as m

IMAGEN = "airbyte/source-declarative-manifest:4.3.0"
RAROS = ["2024", "True", "[1, 2]", "{{ x }}", "Informe 'final' ñ.docx"]
PAGINAS = {
    "": {"nextPageToken": "p2", "files": [{"id": "c1", "name": "Carpeta", "mimeType": "application/vnd.google-apps.folder"}]},
    "p2": {"files": [{"id": f"a{i}", "name": n, "parents": ["c1"], "mimeType": "text/csv", "size": "007", "md5Checksum": "0e12",
                      "createdTime": "2026-01-01T10:00:00.000Z", "modifiedTime": "2026-02-01T10:00:00.000Z", "shared": False,
                      "owners": [{"displayName": "Dueña", "emailAddress": "d@x.test"}],
                      "lastModifyingUser": {"displayName": "Editor"}} for i, n in enumerate(RAROS)]},
}


class Falsa(http.server.BaseHTTPRequestHandler):
    def responder(self, cuerpo):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(cuerpo).encode())

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.responder({"access_token": "t", "expires_in": 3600})

    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        assert self.headers["Authorization"] == "Bearer t" and q["q"] == ["trashed = false"]
        self.responder(PAGINAS[q.get("pageToken", [""])[0]])

    def log_message(self, *a):
        pass


def correr(tmp, *args):
    r = subprocess.run(["docker", "run", "--rm", "--network", "host", "--user", f"{os.getuid()}", "-v", f"{tmp}:/t:ro",
                        IMAGEN, *args], capture_output=True, text=True, timeout=300)
    msgs = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    if r.returncode:
        sys.exit("FALLA " + args[0] + "\n" + r.stdout[-3000:] + r.stderr[-2000:])
    return msgs


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Falsa)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    with tempfile.TemporaryDirectory() as tmp:
        os.chmod(tmp, 0o755)
        config = {"client_id": "i", "client_secret": "s", "refresh_token": "r",
                  "__injected_declarative_manifest": m.manifiesto(base, base + "/token")}
        catalogo = {"streams": [{"stream": {"name": m.STREAM, "json_schema": {}, "supported_sync_modes": ["full_refresh"]},
                                 "sync_mode": "full_refresh", "destination_sync_mode": "append"}]}
        for nombre, dato in (("config.json", config), ("catalog.json", catalogo)):
            with open(os.path.join(tmp, nombre), "w") as f:
                json.dump(dato, f)
        estado = [x["connectionStatus"] for x in correr(tmp, "check", "--config", "/t/config.json") if x["type"] == "CONNECTION_STATUS"]
        assert estado and estado[0]["status"] == "SUCCEEDED", estado
        filas = [x["record"]["data"] for x in correr(tmp, "read", "--config", "/t/config.json", "--catalog", "/t/catalog.json")
                 if x["type"] == "RECORD"]
    srv.shutdown()
    assert len(filas) == 1 + len(RAROS), filas
    assert [f["nombre"] for f in filas[1:]] == RAROS, [f["nombre"] for f in filas]
    f = filas[1]
    assert set(f) == set(m.CAMPOS), set(f) ^ set(m.CAMPOS)
    assert (f["tamano_bytes"], f["huella"], f["carpeta_id"], f["propietario_email"]) == ("007", "0e12", "c1", "d@x.test"), f
    print(f"OK: check correcto, {len(filas)} registros en 2 páginas, nombres difíciles intactos")
    print("carpeta sin padre/tamaño:", {k: filas[0].get(k) for k in ("carpeta_id", "tamano_bytes", "modificador_nombre")})


if __name__ == "__main__":
    main()
