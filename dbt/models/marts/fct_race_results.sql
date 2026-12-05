with results as (
    select * from {{ ref('stg_results') }}
),

races as (
    select race_id, circuit_id from {{ ref('stg_races') }}
)

select
    res.result_id,
    res.race_id,
    res.driver_id,
    res.constructor_id,
    races.circuit_id,
    res.grid_position,
    res.finish_position,
    res.points,
    res.laps_completed,
    res.race_time_ms,
    res.fastest_lap_rank,
    case
        when res.grid_position > 0 and res.finish_position is not null
        then res.grid_position - res.finish_position
    end as positions_gained,
    coalesce(res.finish_position = 1, false) as is_win,
    coalesce(res.finish_position <= 3, false) as is_podium,
    coalesce(res.points > 0, false) as is_points_finish,
    coalesce(not (
        res.finish_status = 'Finished'
        or res.finish_status like '+%'
        or res.finish_status = 'Lapped'
    ), false) as is_dnf
from results as res
inner join races on res.race_id = races.race_id
