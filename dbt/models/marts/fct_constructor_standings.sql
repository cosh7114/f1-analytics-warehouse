select
    standing_id,
    race_id,
    constructor_id,
    season,
    round,
    championship_position,
    points,
    wins,
    points - coalesce(
        lag(points) over (partition by constructor_id, season order by round),
        0
    ) as points_scored_in_round,
    championship_position = 1 as is_championship_leader
from {{ ref('stg_constructor_standings') }}
