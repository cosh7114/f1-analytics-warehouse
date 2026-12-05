# F1 Analytics Warehouse

End-to-end data engineering project: F1 data from public APIs, loaded into a warehouse, modelled with dbt, visualised in dashboards, with predictive models on top.

## Stack
Python, DuckDB (local) / Snowflake, dbt Core, Superset, GitHub Actions

## Status
- [x] Jolpica API extractor (race results 2018-2025)
- [x] Raw load into DuckDB
- [ ] dbt staging and marts
- [ ] Snowflake migration
- [ ] Dashboards
- [ ] Prediction models

## Known data gaps
- **2021 Belgian Grand Prix:** no pit stop data. The race was run behind the safety car in heavy rain and had no real racing.
- **2018 Italian Grand Prix:** no FastF1 lap, weather or race control data. The source fails to load timing data for this session. Results, qualifying and standings are present from Jolpica.
