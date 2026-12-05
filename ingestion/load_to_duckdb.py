import duckdb

RAW = "data/raw"
TABLES = {
    "race_results": "results",
    "qualifying": "qualifying",
    "sprint": "sprint",
    "pit_stops": "pitstops",
    "driver_standings": "driver_standings",
    "constructor_standings": "constructor_standings",
}

con = duckdb.connect("f1.duckdb")
con.execute("CREATE SCHEMA IF NOT EXISTS raw")

for table, folder in TABLES.items():
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.{table} AS
        SELECT * FROM read_json_auto('{RAW}/{folder}/*.json', union_by_name = true)
    """)
    n = con.execute(f"SELECT COUNT(*) FROM raw.{table}").fetchone()[0]
    print(f"raw.{table}: {n} rows")
