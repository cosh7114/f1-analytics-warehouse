select
    race_id || '-' || row_number() over (
        partition by race_id order by message_time, category, message
    ) as message_id,
    race_id,
    message_time,
    category,
    message,
    flag,
    scope,
    cast(sector as integer) as sector,
    driver_number,
    lap_number
from {{ source('raw', 'fastf1_race_control') }}
