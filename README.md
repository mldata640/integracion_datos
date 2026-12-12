# ML DATA · Instagram + web analytics en un solo lugar

Un pipeline de datos de punta a punta que junta lo que pasa en **Instagram** y en la **web** (Google Analytics 4),
lo limpia, lo prueba y lo convierte en tableros que cualquier persona del equipo puede leer sin saber SQL.

## Para qué sirve

Las métricas de una marca suelen vivir en lugares separados: Instagram muestra alcance y seguidores, Google Analytics
muestra visitas, y nadie sabe con certeza si una publicación llevó gente a la web. Este proyecto resuelve eso:

- **Una sola fuente de verdad.** Instagram y la web se cargan todos los días en el mismo data warehouse, con los mismos
  nombres, la misma zona horaria y una fecha común para compararlos.
- **Responder preguntas de negocio, no mirar números sueltos.** ¿Qué formato rinde más? ¿Qué días y horas conviene
  publicar? ¿De dónde llegan las visitas que se quedan? ¿Cada publicación movió tráfico a la web?
- **Datos en los que se puede confiar.** Cada actualización corre 169 tests automáticos: si algo no cuadra, el tablero
  conserva los datos anteriores y el problema queda a la vista.
- **Sin trabajo manual.** La carga, la transformación y los tests se ejecutan solos, dos veces por día para Instagram y una
  para la web.
- **Historia que las plataformas no guardan.** Instagram no conserva la evolución de seguidores ni de cada publicación; el
  pipeline guarda una foto en cada carga y la reconstruye.

## Cómo funciona

```
Instagram (@ml.data) ─┐                                     ┌─▶ staging (vistas)
                      ├─ Airbyte ─▶ MotherDuck (crudo) ─▶ dbt ─▶ marts (tablas) ─▶ Metabase
GA4 (web ML DATA) ────┘                                     └─▶ cruce (dim_fecha)
                Prefect orquesta: 1) sync de Airbyte  2) dbt build (modelos + tests)
```

| Pieza | Herramienta | Qué hace |
|---|---|---|
| Ingesta | [Airbyte](airbyte/) | Trae los datos de la Graph API de Meta y de la Data API de GA4 (incluye 9 reportes personalizados) |
| Data warehouse | MotherDuck (DuckDB) | Guarda el crudo de cada fuente por separado y las tablas analíticas en otra base |
| Transformación y calidad | [dbt](dbt/project/) | Modela en capas, documenta y testea con `dbt_utils` y `dbt_expectations` |
| Orquestación | [Prefect](prefect/) | Lanza cada sync, espera que termine y recién entonces corre dbt |
| Visualización | Metabase | Tableros escritos para no expertos, creados por código con la API ([`dbt/metabase/`](dbt/metabase/)) |

### Modelo de datos

Modelo dimensional en tres capas:

- **Staging** (vistas): renombra al español, tipa, pasa a hora local y se queda con la última versión de cada registro.
  Una carpeta por fuente: [`ga4/staging`](dbt/project/models/ga4/staging), [`instagram/staging`](dbt/project/models/instagram/staging).
- **Intermediate** (vistas): calendario y fecha de referencia compartidos por los marts.
- **Marts** (tablas): una tabla por pregunta de negocio, lista para Metabase. El hecho base de la web
  (`fct_trafico_diario`) es incremental y relee 3 días, porque GA4 reprocesa datos recientes.
- **Cruce**: la dimensión común `dim_fecha` y tres hechos que ponen Instagram y la web lado a lado, con una columna
  `plataforma` para saber siempre de dónde viene cada dato.

Las fuentes se declaran en un `_sources.yml` por carpeta, con alertas de frescura (aviso a las 36 h, error a las 72 h).

![DAG de dbt: sources de Airbyte → staging → intermediate → marts](docs/dag_dbt_capas.png)

Versión completa del DAG, con los 56 modelos: [`docs/dag_dbt_completo.png`](docs/dag_dbt_completo.png).

### Calidad

- **Grano**: cada mart declara qué hace única a una fila; un join que duplique filas rompe la corrida.
- **Rangos y sumas** con `dbt_expectations`: tasas entre 0 y 1, participaciones que suman 100 %, métricas sin negativos.
- **Cuadre contra el origen**: las sesiones y publicaciones totales tienen que coincidir entre el hecho base y los resúmenes.
- **Salud visible**: cada corrida guarda el resultado de sus tests y la última carga de cada tabla, y un tablero de
  Metabase lo muestra a quien no abre la terminal.

## Puesta en marcha

Todo corre en Docker, con versiones fijadas (dbt 1.9, DuckDB 1.5.6, Prefect 3.9.6).

1. Copiar `dbt/.env.example` → `dbt/.env` y `prefect/.env.example` → `prefect/.env`, y completar las claves.
2. `cd dbt && docker compose run --rm dbt deps`
3. `docker compose run --rm dbt build --target ga4 --select ga4 cruce`
4. `docker compose run --rm dbt build --target instagram --select instagram`
5. `cd ../prefect && docker compose up -d && docker compose exec -w /opt/prefect/flows worker prefect --no-prompt deploy --all`

Documentación de dbt con las dos fuentes juntas:

    cd dbt
    docker compose run --rm dbt docs generate --target ga4 --vars '{docs_completo: true}'
    docker compose up -d docs        # http://localhost:8081

¿Sin credenciales? Instagram tiene un modo local con datos sintéticos que no toca MotherDuck: ver
[`dbt/INSTAGRAM.md`](dbt/INSTAGRAM.md), «Probar sin token».

Más detalle: [`dbt/GA4.md`](dbt/GA4.md), [`dbt/INSTAGRAM.md`](dbt/INSTAGRAM.md), [`prefect/README.md`](prefect/README.md).

## Seguridad

Ninguna clave se versiona: tokens, contraseñas e identificadores privados viven solo en los `.env` (ignorados por git).
Los `.env.example` muestran qué variables hacen falta.

## Licencia

[MIT](LICENSE) © ML DATA
