with laps as (
    select
        race_id,
        driver_id,
        constructor_id,
        circuit_id,
        stint_number,
        compound,
        lap_number,
        tyre_age_laps,
        lap_time_seconds,
        lap_time_seconds
            + {{ var('fuel_effect_seconds_per_lap', 0.035) }} * lap_number as fuel_corrected_seconds
    from {{ ref('fct_laps') }}
    where is_clean_lap
      and tyre_age_laps is not null
      and stint_number is not null
)

select
    race_id || '-' || driver_id || '-' || stint_number     as stint_id,
    race_id,
    driver_id,
    constructor_id,
    circuit_id,
    stint_number,
    max(compound)                                          as compound,
    count(*)                                               as clean_laps,
    min(tyre_age_laps)                                     as first_tyre_age,
    max(tyre_age_laps)                                     as last_tyre_age,
    regr_slope(lap_time_seconds, tyre_age_laps)            as raw_slope_seconds_per_lap,
    regr_slope(fuel_corrected_seconds, tyre_age_laps)      as degradation_seconds_per_lap,
    regr_r2(fuel_corrected_seconds, tyre_age_laps)         as r_squared
from laps
group by race_id, driver_id, constructor_id, circuit_id, stint_number
having count(*) >= 8
