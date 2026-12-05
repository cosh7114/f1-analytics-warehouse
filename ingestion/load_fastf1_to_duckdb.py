import duckdb

RAW = "data/raw/fastf1"
TABLES = {
    "fastf1_laps": "laps",
    "fastf1_weather": "weather",
    "fastf1_race_control": "race_control",
    "fastf1_track_status": "track_status",
}

con = duckdb.connect("f1.duckdb")
con.execute("CREATE SCHEMA IF NOT EXISTS raw")

for table, folder in TABLES.items():
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.{table} AS
        SELECT * FROM read_parquet('{RAW}/{folder}/*.parquet', union_by_name = true)
    """)
    n = con.execute(f"SELECT COUNT(*) FROM raw.{table}").fetchone()[0]
    print(f"raw.{table}: {n} rows")
