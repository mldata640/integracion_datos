FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir \
    "dbt-core~=1.9.0" "dbt-postgres~=1.9.0" "dbt-duckdb~=1.9.0" "duckdb==1.5.6"
RUN useradd -m -u 1000 dbt
USER 1000:1000
WORKDIR /usr/app/dbt
ENTRYPOINT ["dbt"]
