FROM apache/superset:latest
USER root
RUN uv pip install --python /app/.venv/bin/python duckdb duckdb-engine
USER superset
