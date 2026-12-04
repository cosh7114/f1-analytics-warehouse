import duckdb

con = duckdb.connect("f1.duckdb")
con.execute("CREATE SCHEMA IF NOT EXISTS raw")
con.execute("""
    CREATE OR REPLACE TABLE raw.race_results AS
    SELECT * FROM read_json_auto('data/raw/results/*.json', union_by_name = true)
""")

print(con.execute("""
    SELECT season, COUNT(*) AS races, SUM(len(Results)) AS driver_results
    FROM raw.race_results
    GROUP BY season ORDER BY season
""").fetchall())
