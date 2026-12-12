#!/usr/bin/env python3
"""Pone en los tableros de Google Analytics la cabecera de marca ML DATA, SIN recrearlos.

    python3 metabase/cabeceras_web.py

Edita en el lugar (se conservan direcciones y ajustes hechos a mano) y guarda antes una copia en metabase/backup/.
Reemplaza la cabecera anterior (logo + eslogan), quita el título repetido del primer texto y agrega un pie.
Es idempotente. Las imágenes salen de brand/make_banners.py y las sirve el servicio `brand`.
"""
import json, os, time, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
URL = os.environ.get("METABASE_URL", "http://localhost:3000")
BRAND_URL = os.environ.get("BRAND_URL", "/brand")
COLECCION = "Mi web — Google Analytics"
ALTO = 6
PIE = ("**Fuente y criterio.** Google Analytics 4 → Airbyte → MotherDuck → dbt. El ícono ⓘ de cada tarjeta explica qué mide.\n\n"
       "**ML DATA** · Transformamos datos en decisiones.")


def clave():
    if os.environ.get("METABASE_API_KEY"):
        return os.environ["METABASE_API_KEY"]
    with open(os.path.join(AQUI, "..", ".env")) as f:
        return next(l.split("=", 1)[1].strip().strip("\"'") for l in f if l.startswith("METABASE_API_KEY="))


def api(metodo, ruta, cuerpo=None):
    req = urllib.request.Request(URL + ruta, method=metodo, data=None if cuerpo is None else json.dumps(cuerpo).encode(),
                                 headers={"x-api-key": clave(), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read() or b"{}")


def texto_de(d):
    return d.get("visualization_settings", {}).get("text") if d.get("card_id") is None else None


def nuevo_texto(ident, fila, alto, texto, marco):
    return {"id": ident, "card_id": None, "row": fila, "col": 0, "size_x": 24, "size_y": alto, "parameter_mappings": [],
            "visualization_settings": {"virtual_card": {"name": None, "display": "text", "visualization_settings": {},
                                                        "dataset_query": {}, "archived": False},
                                       "text": texto, "dashcard.background": marco}}


def aplicar():
    col = next(c["id"] for c in api("GET", "/api/collection") if c.get("name") == COLECCION and not c.get("archived"))
    tableros = sorted(api("GET", f"/api/collection/{col}/items?models=dashboard")["data"], key=lambda x: x["name"])
    os.makedirs(os.path.join(AQUI, "backup"), exist_ok=True)
    for t in tableros:
        n = int(t["name"].split(".")[0])
        d = api("GET", f"/api/dashboard/{t['id']}")
        if any(f"/ga0{n}.png" in (texto_de(x) or "") for x in d["dashcards"]):
            print("ya tenía cabecera:", d["name"])
            continue
        with open(os.path.join(AQUI, "backup", f"dashboard_{d['id']}_{time.strftime('%Y%m%d_%H%M%S')}.json"), "w") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)

        def es_cabecera_vieja(x):
            s = texto_de(x) or ""
            return x["row"] < 2 and ("assets/brand/logo-" in s or s.strip() == "Transformamos datos en decisiones")

        resto = [x for x in d["dashcards"] if not es_cabecera_vieja(x)]
        base = min(x["row"] for x in resto)
        for x in resto:
            x["row"] += ALTO - base
            s = texto_de(x)
            if x["row"] == ALTO and s and s.startswith("# "):   # el título ya está en la cabecera
                x["visualization_settings"]["text"] = s.split("\n", 1)[1].lstrip("\n")
        fin = max(x["row"] + x["size_y"] for x in resto)
        cartas = [nuevo_texto(-1, 0, ALTO, f"![ML DATA · {d['name']}]({BRAND_URL}/ga0{n}.png)", False), *resto,
                  nuevo_texto(-2, fin, 3, PIE, True)]
        campos = ("id", "card_id", "row", "col", "size_x", "size_y", "parameter_mappings", "visualization_settings",
                  "series", "dashboard_tab_id", "inline_parameters", "action_id")
        api("PUT", f"/api/dashboard/{d['id']}", {"dashcards": [{k: x[k] for k in campos if k in x} for x in cartas]})
        despues = api("GET", f"/api/dashboard/{d['id']}")["dashcards"]
        antes_t = sorted(x["card_id"] for x in d["dashcards"] if x["card_id"])
        assert sorted(x["card_id"] for x in despues if x["card_id"]) == antes_t, "cambió el conjunto de tarjetas"
        print(f"cabecera aplicada: {d['name']} ({len(antes_t)} tarjetas intactas)  {URL}/dashboard/{d['id']}")


if __name__ == "__main__":
    aplicar()
