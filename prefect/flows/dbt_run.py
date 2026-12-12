"""Ejecutar dbt (proyecto mi_proyecto, montado en /opt/dbt) desde un flujo de Prefect."""

from dbt.cli.main import dbtRunner
from dotenv import load_dotenv
from prefect import get_run_logger, task

DBT_DIR = "/opt/dbt"
PROJECT_DIR = f"{DBT_DIR}/project"
PROFILES_DIR = f"{DBT_DIR}/profiles"


@task(name="dbt build")
def dbt_build(target: str, select: list[str]) -> dict:
    """`dbt build --target <target> --select ...`; falla si algún modelo o test falla."""
    logger = get_run_logger()
    load_dotenv(f"{DBT_DIR}/.env")  # MOTHERDUCK_TOKEN y las bases de cada target
    args = ["build", "--project-dir", PROJECT_DIR, "--profiles-dir", PROFILES_DIR,
            "--target", target, "--select", *select]
    logger.info("dbt " + " ".join(args))
    res = dbtRunner().invoke(args)
    if res.exception:
        raise RuntimeError(f"dbt no pudo ejecutarse: {res.exception}")

    conteo, fallas = {}, []
    for r in res.result or []:
        estado = str(r.status)
        conteo[estado] = conteo.get(estado, 0) + 1
        if estado in ("error", "fail", "runtime error"):
            fallas.append(f"{r.node.name}: {r.message}")
        elif estado == "warn":
            logger.warning(f"{r.node.name}: {r.message}")
    logger.info(f"dbt {target}: {conteo}")
    if fallas or not res.success:
        raise RuntimeError("dbt con fallas:\n" + "\n".join(fallas))
    return conteo
