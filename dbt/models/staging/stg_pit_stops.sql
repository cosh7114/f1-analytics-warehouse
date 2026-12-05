with exploded as (
    select
        cast(season as integer) * 100 + cast("round" as integer) as race_id,
        unnest(PitStops) as p
    from {{ source('raw', 'pit_stops') }}
)

select
    race_id || '-' || p.driverId || '-' || p.stop as pit_stop_id,
    race_id,
    p.driverId                                    as driver_id,
    try_cast(p.stop as integer)                   as stop_number,
    try_cast(p.lap as integer)                    as lap_number,
    p."time"                                      as local_time,
    p.duration                                    as duration_text,
    {{ lap_time_to_seconds('p.duration') }}       as duration_seconds
from exploded
