with qualifying as (
    select * from {{ ref('stg_qualifying') }}
),

races as (
    select race_id, circuit_id from {{ ref('stg_races') }}
)

select
    q.qualifying_id,
    q.race_id,
    q.driver_id,
    q.constructor_id,
    races.circuit_id,
    q.qualifying_position,
    q.q1_seconds,
    q.q2_seconds,
    q.q3_seconds,
    q.q3_seconds is not null as reached_q3,
    q.q3_seconds - min(q.q3_seconds) over (partition by q.race_id) as gap_to_pole_seconds
from qualifying as q
inner join races on q.race_id = races.race_id
