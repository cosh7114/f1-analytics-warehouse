with weather as (
    select * from {{ ref('stg_fastf1_weather') }}
),

races as (
    select race_id, circuit_id from {{ ref('stg_races') }}
)

select
    w.weather_id,
    w.race_id,
    races.circuit_id,
    w.session_seconds,
    w.air_temp_c,
    w.track_temp_c,
    w.humidity_pct,
    w.pressure_mbar,
    w.is_raining,
    w.wind_speed_ms,
    w.wind_direction_deg
from weather as w
inner join races on w.race_id = races.race_id
