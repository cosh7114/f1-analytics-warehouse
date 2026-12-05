with exploded as (
    select
        cast(season as integer) * 100 + cast("round" as integer) as race_id,
        unnest(SprintResults) as r
    from {{ source('raw', 'sprint') }}
)

select
    race_id || '-' || r.Driver.driverId          as sprint_result_id,
    race_id,
    r.Driver.driverId                            as driver_id,
    r.Constructor.constructorId                  as constructor_id,
    try_cast(r.grid as integer)                  as grid_position,
    try_cast(r.position as integer)              as finish_position,
    r.positionText                               as position_text,
    try_cast(r.points as double)                 as points,
    try_cast(r.laps as integer)                  as laps_completed,
    r.status                                     as finish_status,
    try_cast(r.Time.millis as bigint)            as race_time_ms,
    try_cast(r.FastestLap.rank as integer)       as fastest_lap_rank
from exploded
