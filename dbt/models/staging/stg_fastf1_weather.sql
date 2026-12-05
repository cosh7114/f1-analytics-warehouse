select
    race_id || '-' || cast(session_seconds as bigint) as weather_id,
    race_id,
    session_seconds,
    air_temp_c,
    track_temp_c,
    humidity_pct,
    pressure_mbar,
    is_raining,
    wind_speed_ms,
    wind_direction_deg
from {{ source('raw', 'fastf1_weather') }}
