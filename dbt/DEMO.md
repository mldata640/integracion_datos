# Metadatos de la carpeta Clientes_Proyectos (Drive) → MotherDuck (`mldata_demo`) → dbt → Metabase

    API de Drive (files.list) ──Airbyte «Drive Metadatos - MLDATA»──▶ mldata_demo.raw_gdrive_meta.drive_metadatos
      ──dbt──▶ analytics_drive_stg ──▶ analytics_drive_marts ──▶ Metabase («ML DATA — Drive: Proyectos», 5 tableros)

## Puesta en marcha (una vez)
1. https://console.cloud.google.com → proyecto → activar **Google Drive API**.
2. *Google Auth Platform*: configurar la pantalla de consentimiento. Con cuenta de Workspace elegir **Interno**;
   si es *Externo*, pasarla a «En producción» (en «Prueba» el token vence a los 7 días).
3. *Clientes* → crear cliente OAuth **Aplicación de escritorio** → descargar el JSON.
4. En `../airbyte`:

       python3 drive_oauth.py /ruta/client_secret_xxx.json      # autorizar con la cuenta dueña de la carpeta
       python3 setup_drive_metadatos.py --sync --esperar
5. En esta carpeta: `./actualizar_drive.sh --solo-dbt`. Guardar el JSON del cliente fuera del proyecto o borrarlo.

## Día a día (Prefect, http://localhost:4200)
- Despliegue `Drive metadatos ML DATA/drive-diario` (código en `../prefect/flows/drive.py`), **11:00 UTC**
  (08:00 en Buenos Aires), si la máquina está encendida: lanza la conexión de Airbyte, espera que termine y corre
  `dbt build --target demo --select drive` (modelos + tests `drive_*`).
  El sync no se reintenta solo (cada sync agrega una foto); si falla, la ejecución queda en rojo en Prefect.
- Desde el 2026-12-05 la conexión de Airbyte está en **manual**: no sincroniza sola.
- A pedido (desde `../prefect`):

      docker compose exec worker prefect deployment run 'Drive metadatos ML DATA/drive-diario'                    # foto + dbt
      docker compose exec worker prefect deployment run 'Drive metadatos ML DATA/drive-diario' -p run_sync=false  # solo dbt
- `./actualizar_drive.sh` sigue funcionando sin Prefect (mismo resultado).

## Piezas
- `../airbyte/drive_metadatos_manifest.py`: el conector. Prueba sin Google: `python3 probar_drive_conector.py`.
- Permiso `drive.metadata.readonly`: no puede leer contenidos.
- Airbyte lista **todo lo que ve la cuenta**; la tabla cruda incluye fichas de archivos de otras carpetas.
  De `stg_drive__elementos` en adelante solo queda `var drive_raiz_id` (Clientes_Proyectos).
- Cada sincronización agrega una foto (se distinguen por saltos de más de 5 minutos).
  La foto inicial del 2026-12-04 está en `raw_gdrive_meta.elementos` y no tiene huella.
- La conexión antigua «GDrive - Clientes_Proyectos» (contenido) sigue inactiva.
- La versión con cuenta de servicio quedó en `archivo/`.

## Límites de los datos
- Los archivos se cargaron en bloque el 2026-11-12 (hora de Paraguay): las fechas de Drive reflejan esa carga.
- Como antigüedad alternativa se usa la fecha escrita en el nombre (solo parte de los archivos).
- Drive informa solo el último modificador. No se consultó el historial de revisiones archivo por archivo.
- Duplicados: exactos solo con huella (fotos por la API; los documentos nativos de Google no la tienen). El resto, confirmar.
- «Cambios entre fotos» (`mart_drive_cambios`) necesita al menos dos fotos.

## Análisis anterior por contenido
Código en `archivo/`. El 2026-12-04 se eliminaron de `mldata_demo` los esquemas `raw_gdrive`,
`analytics_demo_stg` y `analytics_demo_marts`.
