# Airbyte OSS local (Docker, vía abctl)

Instalación: `abctl` v0.30.4 (binario en `./bin/abctl`), clúster kind dentro de Docker.
UI: http://localhost:8000

## Comandos útiles

```bash
export DO_NOT_TRACK=1                 # sin telemetría
./bin/abctl local status              # estado
./bin/abctl local credentials         # usuario/contraseña de la UI
./bin/abctl local install --port 8000 # (re)instalar / actualizar
./bin/abctl local uninstall           # quitar Airbyte (conserva datos)
./bin/abctl local uninstall --persisted  # quitar también los datos
```

## Fuentes de prueba SIN registro ni API key

| Conector | Qué es | Notas |
|---|---|---|
| **Sample Data (Faker)** | Datos sintéticos (users, products, purchases) | Sin red, ideal para la primera prueba |
| **PokeAPI** | https://pokeapi.co | Solo pide el nombre de un pokémon |
| **Connector Builder** (UI) | Construir un conector sobre cualquier API REST pública | Ej.: https://api.open-meteo.com, https://restcountries.com, https://jsonplaceholder.typicode.com |

## Destino de prueba

- **Local JSON** o **Local CSV** (escribe en `/local` dentro del clúster).
- **DuckDB** / **SQLite** si aparecen en el catálogo.
- O un Postgres en Docker (ver abajo) para ver las tablas con SQL.

## Instagram
`python3 setup_instagram.py` crea el flujo Instagram → MotherDuck. Ver `../dbt/INSTAGRAM.md`.
