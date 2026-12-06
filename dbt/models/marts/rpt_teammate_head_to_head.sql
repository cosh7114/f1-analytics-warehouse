select
    b.season || '-' || b.constructor_id || '-' || b.driver_id || '-' || b.teammate_id as pairing_id,
    b.season,
    b.constructor_id,
    b.driver_id,
    drivers.full_name                                                       as driver_name,
    b.teammate_id,
    mates.full_name                                                         as teammate_name,
    count(*)                                                                as races_together,
    count(*) filter (where b.beat_teammate_in_qualifying)                   as qualifying_wins,
    count(*) filter (where b.beat_teammate_in_race)                         as race_wins_vs_teammate,
    round(avg(b.qualifying_gap_seconds), 3)                                 as avg_qualifying_gap_seconds,
    round(avg(b.teammate_finish_position - b.finish_position), 2)           as avg_finish_advantage
from {{ ref('int_teammate_battles') }} as b
inner join {{ ref('dim_driver') }} as drivers on b.driver_id = drivers.driver_id
inner join {{ ref('dim_driver') }} as mates on b.teammate_id = mates.driver_id
group by
    b.season,
    b.constructor_id,
    b.driver_id,
    drivers.full_name,
    b.teammate_id,
    mates.full_name
