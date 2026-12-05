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

## Planned facts

| Table | Grain | Columns |
|---|---|---|
| `fct_pit_stops` | One row per pit stop | race_id, driver_id, stop_number, lap, duration_seconds |
| `fct_lap_times` | One row per driver per lap | race_id, driver_id, lap, position, lap_time_ms |

## Design decisions

- Grain first. Every table starts with a one-sentence grain. If you cannot say 'one row per ...', the table is not designed yet.
- Natural keys for now. We use the API's ids (driver_id, race_id) as keys. Simple and readable. Surrogate keys can come later if needed.
- circuit_id sits on the fact as well as being reachable through the race. This keeps the star schema flat: every dimension joins straight to the fact.
- Conformed dimensions. Pit stops and lap times will reuse dim_driver and dim_race, so numbers from different facts can be compared.
- Derived columns live in the fact, calculated in SQL, so every dashboard and model uses the same definition of 'win', 'podium' and 'DNF'.
