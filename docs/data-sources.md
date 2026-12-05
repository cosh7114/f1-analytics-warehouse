# F1 Data Sources, Ingestion Plan and "Ask the Warehouse" Design

_Last updated: 5 December 2026. Coverage years and limits come from each project's own documentation and change over time, so confirm them before you build._

## 1. What data exists

There are three free sources. Together they cover almost everything you listed.

| Source | Coverage | Strength |
|---|---|---|
| **Jolpica-F1 API** (Ergast-compatible) | 1950 to today | Results, qualifying, sprints, standings, circuits, pit stops, lap times |
| **FastF1** (Python library) | 2018 to today | Lap-by-lap timing, tyre compound and age, weather, track status (flags), race control messages, car telemetry |
| **OpenF1 API** | 2023 to today (historical data is free) | Stints, pit stops, weather, race control, positions, intervals, overtakes, team radio, high-frequency telemetry and GPS |

| What you asked about | Where to get it | Notes |
|---|---|---|
| Points, race results | Jolpica | Already loaded |
| Championship standings (driver and team) | Jolpica standings endpoints | One request per round gives you championship progression |
| Driver, team, circuit data | Jolpica | Circuit has latitude, longitude, town, country. Things like circuit length can go in a hand-made CSV loaded as a dbt **seed** |
| Qualifying and sprint results | Jolpica | Small, cheap to load |
| Pit stops | Jolpica (stop number, lap, duration) and OpenF1 or FastF1 (pit in and out laps) | Cheap to load |
| Lap data (every lap time, sector times, position) | FastF1 (2018+) or OpenF1 (2023+) | Do **not** pull laps from Jolpica, see the rate-limit note below |
| Tyre compounds and stints | FastF1 laps (compound, tyre age) and OpenF1 stints | |
| Tyre degradation | **Derived**, not a column | Model lap time against tyre age (and fuel burn). This is a great analysis piece |
| Weather (air temp, track temp, rain, wind) | FastF1 and OpenF1 | OpenF1 samples roughly every minute |
| Flags, yellow, red, safety car, penalties | OpenF1 `race_control` and FastF1 `track_status` and race control messages | Event log, not a clean table: it needs modelling |
| Driver speeds | Speed trap columns on FastF1 laps, plus telemetry | |
| Telemetry (speed, throttle, brake, gear, DRS) | FastF1 (2018+) and OpenF1 `car_data` (2023+) | Very large, see volume below |
| Team radio | OpenF1 (links to audio) | Audio only, no transcript |

**Not available:** tyre pressures, fuel loads, car set-up, the teams' planned strategies, or any field that says *why* something happened. The "reasoning behind outcomes" in your dashboards will be inference: pace, strategy, events and conditions put side by side.

## 2. Limits you must plan around

- **Jolpica rate limit:** about 4 requests per second and 500 per hour for unauthenticated use, and it may get stricter. That is why you hit 429 errors. A full lap-time backfill from Jolpica would take thousands of requests, so use FastF1 and OpenF1 for laps. Use Jolpica for the small tables: qualifying, sprints, standings, circuits, pit stops (well under 1,000 requests in total).
- **Telemetry volume:** OpenF1 `car_data` is roughly 2 million rows per race. Never put raw telemetry in the repo. Store it as **Parquet** files on your Mac, sample it (for example fastest laps only), and keep it out of Snowflake. Load only aggregated tables to Snowflake to protect your trial credits.
- **FastF1** caches downloads locally and can be blocked from cloud servers, so run it on your Mac.
- **Terms of use:** these are unofficial, community-run sources. Treat this as a personal, non-commercial learning project, check each source's terms, do not republish raw telemetry, and do not use F1 logos or trademarks on your site.

## 3. Build order (each phase ends with dbt tests passing)

| Phase | Add | Source | New marts |
|---|---|---|---|
| 1 (done / now) | Race results | Jolpica | `dim_driver`, `dim_constructor`, `dim_race`, `dim_circuit`, `fct_race_results` |
| 2 | Qualifying, sprints, standings, pit stops, race status | Jolpica | `fct_qualifying`, `fct_sprint_results`, `fct_driver_standings`, `fct_constructor_standings`, `fct_pit_stops` |
| 3 | Laps, tyre compound and age, weather, track status | FastF1 (2018+) | `fct_laps`, `fct_stints`, `fct_weather`, `fct_race_control_events` |
| 4 | Positions, intervals, overtakes (2023+) | OpenF1 | `fct_position_by_lap`, `fct_overtakes` |
| 5 | Sampled telemetry | FastF1 or OpenF1 | `fct_telemetry_sample` (fastest laps only) |
| 6 | Derived analytics | dbt models | `int_tyre_degradation`, `int_teammate_gap`, `int_pace_vs_field` |
| 7 | Predictions | Python model | `pred_race_outcomes` |

New dimensions as you go: `dim_session` (race, qualifying, sprint), `dim_tyre_compound`, `dim_status`.

## 4. Dashboards (the "why did it happen" set)

1. **Season hub:** championship points progression for drivers and teams, wins and podiums, reliability (DNFs).
2. **Race report:** grid versus finish, positions gained, lap-by-lap position chart, gap to leader, pit stop timeline, tyre strategy bars per driver, safety-car and flag periods marked on the pace chart, weather overlay. This is the page that explains the outcome.
3. **Driver profile:** career and season form, qualifying versus race, teammate comparison, best and worst circuits.
4. **Team profile:** points per race, pit stop speed, reliability, strategy choices.
5. **Circuit profile:** winners, pole-to-win rate, overtaking, safety-car rate, typical tyre strategy and weather.
6. **Predictions:** model probabilities against actual results.

## 5. "Ask the Warehouse": an LLM that answers questions from the data

The reliable design is **text-to-SQL**, not "the LLM remembers F1":

1. **Semantic layer.** The column descriptions in your dbt `schema.yml` files (already written for the marts) tell the model what each table and column means. Add a short list of example question-and-SQL pairs.
2. **Question to SQL.** Send the question plus the table descriptions to the model and ask for one DuckDB SQL query.
3. **Guardrails.** Open the database **read-only**, accept only a single `SELECT`, add a row limit and a timeout, and only allow the `marts` schema.
4. **Run and explain.** Execute the SQL, then have the model summarise the result in plain language and show the SQL and the numbers so the answer can be checked.
5. **Test it.** Keep 30 to 50 questions with known answers and run them after every change. This evaluation set is a strong portfolio feature.
6. **Optional extras.** Retrieval over text such as race control messages for questions about incidents and penalties.

**Cost and hosting:** a hosted model such as Claude is pay-per-use through the API (check current pricing; it is not guaranteed to be free). A free alternative is a small local model with Ollama, at lower quality. A free-to-host demo can run on Streamlit Community Cloud over a small exported DuckDB or Parquet file. As a quick prototype before building an app, community DuckDB MCP servers exist that let an AI assistant query a local DuckDB file; check that the one you pick is maintained.

## 6. Next actions

1. Build and test the marts (this step).
2. Phase 2: extend the Jolpica extractor to qualifying, standings and pit stops, paced under the hourly limit.
3. Phase 3: a FastF1 extractor for laps, tyres, weather and track status, saved as Parquet.
4. First dashboard: Season hub.
