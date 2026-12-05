with exploded as (
    select
        cast(season as integer) * 100 + cast("round" as integer) as race_id,
        unnest(QualifyingResults) as r
    from {{ source('raw', 'qualifying') }}
)

select
    race_id || '-' || r.Driver.driverId          as qualifying_id,
    race_id,
    r.Driver.driverId                            as driver_id,
    r.Constructor.constructorId                  as constructor_id,
    try_cast(r.position as integer)              as qualifying_position,
    nullif(r.Q1, '')                             as q1_time,
    nullif(r.Q2, '')                             as q2_time,
    nullif(r.Q3, '')                             as q3_time,
    {{ lap_time_to_seconds('r.Q1') }}            as q1_seconds,
    {{ lap_time_to_seconds('r.Q2') }}            as q2_seconds,
    {{ lap_time_to_seconds('r.Q3') }}            as q3_seconds
from exploded
