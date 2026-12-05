with exploded as (
    select
        cast(season as integer) * 100 + cast("round" as integer) as race_id,
        cast(season as integer)                                  as season,
        cast("round" as integer)                                 as round,
        unnest(DriverStandings) as s
    from {{ source('raw', 'driver_standings') }}
)

select
    race_id || '-' || s.Driver.driverId          as standing_id,
    race_id,
    season,
    round,
    s.Driver.driverId                            as driver_id,
    try_cast(s.position as integer)              as championship_position,
    try_cast(s.points as double)                 as points,
    try_cast(s.wins as integer)                  as wins
from exploded
