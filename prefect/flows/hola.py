from prefect import flow, task


@task
def saludar(nombre: str) -> str:
    return f"Hola, {nombre}"


@flow(log_prints=True)
def hola(nombre: str = "ML DATA"):
    print(saludar(nombre))


if __name__ == "__main__":
    hola()
