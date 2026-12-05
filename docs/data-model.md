# Data Model: Star Schema

_Last updated: 5 December 2026_

The marts layer turns the cleaned staging tables into a **star schema**: one central **fact** table that records events, surrounded by **dimension** tables that describe the things involved.

![Star schema](data-model.png)

## Entity relationship diagram

GitHub draws this automatically.

```mermaid
erDiagram
    DIM_DRIVER ||--o{ FCT_RACE_RESULTS : "driver_id"
    DIM_CONSTRUCTOR ||--o{ FCT_RACE_RESULTS : "constructor_id"
    DIM_RACE ||--o{ FCT_RACE_RESULTS : "race_id"
    DIM_CIRCUIT ||--o{ FCT_RACE_RESULTS : "circuit_id"
    DIM_DRIVER ||--o{ FCT_QUALIFYING : "driver_id"
    DIM_CONSTRUCTOR ||--o{ FCT_QUALIFYING : "constructor_id"
    DIM_RACE ||--o{ FCT_QUALIFYING : "race_id"
    DIM_CIRCUIT ||--o{ FCT_QUALIFYING : "circuit_id"
    DIM_DRIVER ||--o{ FCT_PIT_STOPS : "driver_id"
    DIM_CONSTRUCTOR ||--o{ FCT_PIT_STOPS : "constructor_id"
    DIM_RACE ||--o{ FCT_PIT_STOPS : "race_id"
    DIM_CIRCUIT ||--o{ FCT_PIT_STOPS : "circuit_id"
    DIM_DRIVER ||--o{ FCT_DRIVER_STANDINGS : "driver_id"
    DIM_RACE ||--o{ FCT_DRIVER_STANDINGS : "race_id"
    DIM_CONSTRUCTOR ||--o{ FCT_CONSTRUCTOR_STANDINGS : "constructor_id"
    DIM_DRIVER ||--o{ FCT_LAPS : "driver_id"
    DIM_CONSTRUCTOR ||--o{ FCT_LAPS : "constructor_id"
    DIM_RACE ||--o{ FCT_LAPS : "race_id"
    DIM_CIRCUIT ||--o{ FCT_LAPS : "circuit_id"
    DIM_DRIVER ||--o{ FCT_STINTS : "driver_id"
    DIM_CONSTRUCTOR ||--o{ FCT_STINTS : "constructor_id"
    DIM_RACE ||--o{ FCT_STINTS : "race_id"
    DIM_CIRCUIT ||--o{ FCT_STINTS : "circuit_id"
    DIM_RACE ||--o{ FCT_WEATHER : "race_id"
    DIM_CIRCUIT ||--o{ FCT_WEATHER : "circuit_id"
    DIM_RACE ||--o{ FCT_RACE_CONTROL_EVENTS : "race_id"
    DIM_CIRCUIT ||--o{ FCT_RACE_CONTROL_EVENTS : "circuit_id"
    DIM_RACE ||--o{ FCT_TRACK_STATUS : "race_id"
    DIM_CIRCUIT ||--o{ FCT_TRACK_STATUS : "circuit_id"
    DIM_RACE ||--o{ FCT_CONSTRUCTOR_STANDINGS : "race_id"

    DIM_DRIVER {
        string driver_id PK
        string driver_code
        string full_name
        string given_name
        string family_name
        string nationality
        date date_of_birth
    }
    DIM_CONSTRUCTOR {
        string constructor_id PK
        string constructor_name
        string nationality
    }
    DIM_RACE {
        int race_id PK
        int season
        int round
        string race_name
        date race_date
    }
    DIM_CIRCUIT {
        string circuit_id PK
        string circuit_name
        string locality
        string country
    }
    FCT_RACE_RESULTS {
        string result_id PK
        int race_id FK
        string driver_id FK
        string constructor_id FK
        string circuit_id FK
        int grid_position
        int finish_position
        double points
        int laps_completed
        bigint race_time_ms
        int fastest_lap_rank
        int positions_gained
        boolean is_win
        boolean is_podium
        boolean is_points_finish
        boolean is_dnf
    }
    FCT_QUALIFYING {
        string qualifying_id PK
        int qualifying_position
        double q1_seconds
        double q2_seconds
        double q3_seconds
        boolean reached_q3
        double gap_to_pole_seconds
    }
    FCT_PIT_STOPS {
        string pit_stop_id PK
        int stop_number
        int lap_number
        double duration_seconds
    }
    FCT_DRIVER_STANDINGS {
        string standing_id PK
        int championship_position
        double points
        int wins
        double points_scored_in_round
    }
    FCT_CONSTRUCTOR_STANDINGS {
        string standing_id PK
        int championship_position
        double points
        int wins
        double points_scored_in_round
    }
```

## Dimensions

| Table | Grain | Primary key | Built from | Columns |
|---|---|---|---|---|
| `dim_driver` | One row per driver | `driver_id` | `stg_drivers` | driver_code, full_name, given_name, family_name, nationality, date_of_birth |
| `dim_constructor` | One row per team | `constructor_id` | `stg_constructors` | constructor_name, nationality |
| `dim_race` | One row per race | `race_id` | `stg_races` | season, round, race_name, race_date |
| `dim_circuit` | One row per circuit | `circuit_id` | `stg_races` | circuit_name, locality, country |

## Fact: `fct_race_results`

**Grain:** One row per driver per race. **Primary key:** `result_id`. **Built from:** `stg_results (+ circuit_id from stg_races)`.

| Column | Meaning |
|---|---|
| `result_id` | Primary key: race plus driver, e.g. 201801-vettel |
| `race_id, driver_id, constructor_id, circuit_id` | Foreign keys to the four dimensions |
| `grid_position` | Where the driver started. 0 usually means a pit-lane start |
| `finish_position` | Where the driver finished (empty if not classified) |
| `points` | Championship points scored |
| `laps_completed` | Number of laps completed |
| `race_time_ms` | Race time in milliseconds (only for drivers on the lead lap) |
| `fastest_lap_rank` | Rank of the driver's fastest lap in the race |
| `positions_gained (derived)` | grid_position minus finish_position. Treat pit-lane starts (grid 0) carefully |
| `is_win, is_podium (derived)` | finish_position = 1, and finish_position <= 3 |
| `is_points_finish (derived)` | points > 0 |
| `is_dnf (derived)` | Did not finish: finish_status is not 'Finished' and does not start with '+' (lapped cars are classified finishers) |

## Other built facts

| Table | Grain | Key | Main columns |
|---|---|---|---|
| `fct_qualifying` | One row per driver per qualifying session | `qualifying_id` | qualifying_position, q1_seconds, q2_seconds, q3_seconds, reached_q3, gap_to_pole_seconds |
| `fct_pit_stops` | One row per pit stop | `pit_stop_id` | stop_number, lap_number, duration_seconds, local_time |
| `fct_driver_standings` | One row per driver per round | `standing_id` | season, round, championship_position, points, wins, points_scored_in_round, is_championship_leader |
| `fct_constructor_standings` | One row per team per round | `standing_id` | season, round, championship_position, points, wins, points_scored_in_round, is_championship_leader |
| `fct_laps` | One row per driver per lap | `lap_id` | lap_number, stint_number, compound, tyre_age_laps, running_position, lap_time_seconds, sectors, speeds, is_clean_lap |
| `fct_stints` | One row per driver per tyre stint | `stint_id` | compound, first_lap, last_lap, laps_in_stint, tyre_age_at_start, avg_clean_lap_seconds |
| `fct_weather` | One row per weather reading | `weather_id` | air_temp_c, track_temp_c, humidity_pct, is_raining, wind_speed_ms |
| `fct_race_control_events` | One row per race control message | `message_id` | category, flag, message, lap_number, is_safety_car_message, is_red_flag |
| `fct_track_status` | One row per track status period | `status_id` | status_code, duration_seconds, is_safety_car, is_virtual_safety_car, is_red_flag |

## Bus matrix

Which fact uses which dimension. Facts that share dimensions can be compared and combined.

| Fact | dim_driver | dim_constructor | dim_race | dim_circuit |
|---|---|---|---|---|
| `fct_race_results` | Yes | Yes | Yes | Yes |
| `fct_qualifying` | Yes | Yes | Yes | Yes |
| `fct_pit_stops` | Yes | Yes | Yes | Yes |
| `fct_driver_standings` | Yes | - | Yes | - |
| `fct_constructor_standings` | - | Yes | Yes | - |
| `fct_laps` | Yes | Yes | Yes | Yes |
| `fct_stints` | Yes | Yes | Yes | Yes |
| `fct_weather` | - | - | Yes | Yes |
| `fct_race_control_events` | - | - | Yes | Yes |
| `fct_track_status` | - | - | Yes | Yes |

## Planned facts

| Table | Grain | Columns |
|---|---|---|
| `fct_telemetry_sample` | One row per sampled telemetry reading | race_id, driver_id, lap_number, time, speed, throttle, brake, gear |
| `fct_sprint_results` | One row per driver per sprint | race_id, driver_id, grid_position, finish_position, points |

## Design decisions

- Grain first. Every table starts with a one-sentence grain. If you cannot say 'one row per ...', the table is not designed yet.
- Natural keys for now. We use the API's ids (driver_id, race_id) as keys. Simple and readable. Surrogate keys can come later if needed.
- circuit_id sits on the fact as well as being reachable through the race. This keeps the star schema flat: every dimension joins straight to the fact.
- Conformed dimensions. Pit stops and lap times will reuse dim_driver and dim_race, so numbers from different facts can be compared.
- Derived columns live in the fact, calculated in SQL, so every dashboard and model uses the same definition of 'win', 'podium' and 'DNF'.
