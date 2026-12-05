with messages as (
    select * from {{ ref('stg_fastf1_race_control') }}
),

races as (
    select race_id, circuit_id from {{ ref('stg_races') }}
)

select
    m.message_id,
    m.race_id,
    races.circuit_id,
    m.message_time,
    m.lap_number,
    m.category,
    m.flag,
    m.scope,
    m.sector,
    m.driver_number,
    m.message,
    m.category = 'Flag'                                       as is_flag_message,
    m.category = 'SafetyCar'                                  as is_safety_car_message,
    coalesce(m.flag = 'RED', false)                           as is_red_flag,
    coalesce(m.flag in ('YELLOW', 'DOUBLE YELLOW'), false)    as is_yellow_flag
from messages as m
inner join races on m.race_id = races.race_id
