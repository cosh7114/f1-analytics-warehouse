with laps as (
    select * from {{ ref('stg_fastf1_laps') }}
),

drivers as (
    select driver_id, driver_code from {{ ref('stg_drivers') }}
),

results as (
    select race_id, driver_id, constructor_id from {{ ref('stg_results') }}
),

races as (
    select race_id, circuit_id from {{ ref('stg_races') }}
)

select
    laps.lap_id,
    laps.race_id,
    drivers.driver_id,
    results.constructor_id,
    races.circuit_id,
    laps.lap_number,
    laps.stint_number,
    laps.compound,
    laps.tyre_age_laps,
    laps.is_fresh_tyre,
    laps.running_position,
    laps.track_status,
    laps.lap_time_seconds,
    laps.sector1_seconds,
    laps.sector2_seconds,
    laps.sector3_seconds,
    laps.speed_i1_kmh,
    laps.speed_i2_kmh,
    laps.speed_finish_kmh,
    laps.speed_trap_kmh,
    laps.pit_in_session_seconds is not null  as is_pit_in_lap,
    laps.pit_out_session_seconds is not null as is_pit_out_lap,
    coalesce(
        laps.is_accurate
        and not coalesce(laps.is_deleted, false)
        and laps.track_status = '1'
        and laps.pit_in_session_seconds is null
        and laps.pit_out_session_seconds is null
        and laps.lap_time_seconds is not null,
        false
    ) as is_clean_lap
from laps
left join drivers on laps.driver_code = drivers.driver_code
left join results
    on laps.race_id = results.race_id
    and drivers.driver_id = results.driver_id
inner join races on laps.race_id = races.race_id
