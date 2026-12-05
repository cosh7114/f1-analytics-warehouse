with status as (
    select * from {{ ref('stg_fastf1_track_status') }}
),

races as (
    select race_id, circuit_id from {{ ref('stg_races') }}
)

select
    s.status_id,
    s.race_id,
    races.circuit_id,
    s.session_seconds,
    s.status_code,
    s.status_message,
    lead(s.session_seconds) over (
        partition by s.race_id order by s.session_seconds, s.status_code
    ) - s.session_seconds                  as duration_seconds,
    s.status_code = '4'                    as is_safety_car,
    s.status_code in ('6', '7')            as is_virtual_safety_car,
    s.status_code = '5'                    as is_red_flag,
    s.status_code = '2'                    as is_yellow_flag
from status as s
inner join races on s.race_id = races.race_id
