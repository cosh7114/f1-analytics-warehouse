select
    race_id || '-' || driver_id || '-' || stint_number as stint_id,
    race_id,
    driver_id,
    constructor_id,
    circuit_id,
    stint_number,
    max(compound)                                      as compound,
    min(lap_number)                                    as first_lap,
    max(lap_number)                                    as last_lap,
    count(*)                                           as laps_in_stint,
    min(tyre_age_laps)                                 as tyre_age_at_start,
    max(tyre_age_laps)                                 as tyre_age_at_end,
    arg_min(is_fresh_tyre, lap_number)                 as started_on_new_tyres,
    count(*) filter (where is_clean_lap)               as clean_laps,
    avg(lap_time_seconds) filter (where is_clean_lap)  as avg_clean_lap_seconds,
    min(lap_time_seconds) filter (where is_clean_lap)  as fastest_clean_lap_seconds
from {{ ref('fct_laps') }}
where stint_number is not null
group by race_id, driver_id, constructor_id, circuit_id, stint_number
