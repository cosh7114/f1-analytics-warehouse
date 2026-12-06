with results as (
    select
        f.race_id,
        f.driver_id,
        f.constructor_id,
        f.finish_position,
        f.is_dnf,
        races.season,
        races.round
    from {{ ref('fct_race_results') }} as f
    inner join {{ ref('dim_race') }} as races on f.race_id = races.race_id
),

quali as (
    select race_id, driver_id, qualifying_position, q3_seconds
    from {{ ref('fct_qualifying') }}
),

joined as (
    select
        results.*,
        quali.qualifying_position,
        quali.q3_seconds
    from results
    left join quali
        on results.race_id = quali.race_id
        and results.driver_id = quali.driver_id
)

select
    a.race_id || '-' || a.driver_id || '-' || b.driver_id             as battle_id,
    a.race_id,
    a.season,
    a.round,
    a.constructor_id,
    a.driver_id,
    b.driver_id                                                       as teammate_id,
    a.qualifying_position,
    b.qualifying_position                                             as teammate_qualifying_position,
    a.finish_position,
    b.finish_position                                                 as teammate_finish_position,
    a.q3_seconds - b.q3_seconds                                       as qualifying_gap_seconds,
    a.qualifying_position < b.qualifying_position                     as beat_teammate_in_qualifying,
    a.finish_position < b.finish_position                             as beat_teammate_in_race,
    a.is_dnf,
    b.is_dnf                                                          as teammate_is_dnf
from joined as a
inner join joined as b
    on a.race_id = b.race_id
    and a.constructor_id = b.constructor_id
    and a.driver_id <> b.driver_id
