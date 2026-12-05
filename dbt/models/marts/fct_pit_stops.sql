with pit_stops as (
    select * from {{ ref('stg_pit_stops') }}
),

results as (
    select race_id, driver_id, constructor_id from {{ ref('stg_results') }}
),

races as (
    select race_id, circuit_id from {{ ref('stg_races') }}
)

select
    p.pit_stop_id,
    p.race_id,
    p.driver_id,
    results.constructor_id,
    races.circuit_id,
    p.stop_number,
    p.lap_number,
    p.duration_seconds,
    p.local_time
from pit_stops as p
inner join results
    on p.race_id = results.race_id
    and p.driver_id = results.driver_id
inner join races on p.race_id = races.race_id
