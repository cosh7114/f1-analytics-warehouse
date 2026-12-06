with results as (
    select
        res.result_id,
        res.race_id,
        res.driver_id,
        res.constructor_id,
        res.circuit_id,
        res.grid_position,
        res.finish_position,
        res.points,
        res.positions_gained,
        res.is_win,
        res.is_podium,
        res.is_points_finish,
        res.is_dnf,
        races.season,
        races.round,
        races.race_date
    from {{ ref('fct_race_results') }} as res
    inner join {{ ref('dim_race') }} as races on res.race_id = races.race_id
),

quali as (
    select race_id, driver_id, qualifying_position, gap_to_pole_seconds, reached_q3
    from {{ ref('fct_qualifying') }}
),

status_class as (
    select result_id, finish_class
    from {{ ref('int_finish_status_class') }}
),

race_weather as (
    select
        race_id,
        bool_or(is_raining)       as race_had_rain,
        avg(track_temp_c)         as race_avg_track_temp_c,
        avg(air_temp_c)           as race_avg_air_temp_c,
        avg(wind_speed_ms)        as race_avg_wind_speed_ms,
        avg(humidity_pct)         as race_avg_humidity_pct
    from {{ ref('fct_weather') }}
    group by race_id
),

start_tyres as (
    select
        race_id,
        driver_id,
        max(compound)             as start_compound,
        max(tyre_age_laps)        as start_tyre_age_laps
    from {{ ref('fct_laps') }}
    where lap_number = 1
    group by race_id, driver_id
),

standings as (
    select
        race_id,
        driver_id,
        coalesce(lag(points) over (
            partition by driver_id, season order by round
        ), 0)                                                       as championship_points_before_race,
        lag(championship_position) over (
            partition by driver_id, season order by round
        )                                                           as championship_position_before_race
    from {{ ref('fct_driver_standings') }}
),

driver_form as (
    select
        result_id,
        avg(finish_position) over (
            partition by driver_id order by race_id
            rows between 5 preceding and 1 preceding
        ) as driver_avg_finish_last5,
        avg(points) over (
            partition by driver_id order by race_id
            rows between 5 preceding and 1 preceding
        ) as driver_avg_points_last5,
        avg(case when is_dnf then 1.0 else 0.0 end) over (
            partition by driver_id order by race_id
            rows between 10 preceding and 1 preceding
        ) as driver_dnf_rate_last10,
        avg(finish_position) over (
            partition by driver_id, circuit_id order by race_id
            rows between unbounded preceding and 1 preceding
        ) as driver_avg_finish_at_circuit_history
    from results
),

team_race as (
    select
        race_id,
        constructor_id,
        avg(points)                                   as team_avg_points,
        avg(case when is_dnf then 1.0 else 0.0 end)   as team_dnf_rate
    from results
    group by race_id, constructor_id
),

team_form as (
    select
        race_id,
        constructor_id,
        avg(team_avg_points) over (
            partition by constructor_id order by race_id
            rows between 5 preceding and 1 preceding
        ) as team_avg_points_last5,
        avg(team_dnf_rate) over (
            partition by constructor_id order by race_id
            rows between 10 preceding and 1 preceding
        ) as team_dnf_rate_last10
    from team_race
),

circuit_race as (
    select
        race_id,
        circuit_id,
        avg(case when is_dnf then 1.0 else 0.0 end)   as circuit_dnf_rate,
        avg(positions_gained)                         as circuit_avg_positions_gained
    from results
    group by race_id, circuit_id
),

circuit_history as (
    select
        race_id,
        circuit_id,
        avg(circuit_dnf_rate) over (
            partition by circuit_id order by race_id
            rows between unbounded preceding and 1 preceding
        ) as circuit_dnf_rate_history,
        avg(circuit_avg_positions_gained) over (
            partition by circuit_id order by race_id
            rows between unbounded preceding and 1 preceding
        ) as circuit_positions_gained_history
    from circuit_race
)

select
    r.result_id,
    r.race_id,
    r.driver_id,
    r.constructor_id,
    r.circuit_id,
    r.season,
    r.round,
    r.race_date,
    r.finish_position,
    r.points,
    r.is_win,
    r.is_podium,
    r.is_points_finish,
    r.is_dnf,
    coalesce(sc.finish_class, 'unknown')                  as finish_class,
    coalesce(sc.finish_class = 'mechanical', false)       as is_dnf_mechanical,
    coalesce(sc.finish_class = 'incident', false)         as is_dnf_incident,
    r.grid_position,
    r.grid_position = 0                                   as is_pit_lane_start,
    q.qualifying_position,
    q.gap_to_pole_seconds,
    q.reached_q3,
    st.start_compound,
    st.start_tyre_age_laps,
    s.championship_points_before_race,
    s.championship_position_before_race,
    df.driver_avg_finish_last5,
    df.driver_avg_points_last5,
    df.driver_dnf_rate_last10,
    df.driver_avg_finish_at_circuit_history,
    tf.team_avg_points_last5,
    tf.team_dnf_rate_last10,
    ch.circuit_dnf_rate_history,
    ch.circuit_positions_gained_history,
    w.race_had_rain,
    w.race_avg_track_temp_c,
    w.race_avg_air_temp_c,
    w.race_avg_wind_speed_ms,
    w.race_avg_humidity_pct,
    r.season >= 2022                                      as is_ground_effect_era
from results as r
left join quali as q
    on r.race_id = q.race_id and r.driver_id = q.driver_id
left join status_class as sc
    on r.result_id = sc.result_id
left join race_weather as w
    on r.race_id = w.race_id
left join start_tyres as st
    on r.race_id = st.race_id and r.driver_id = st.driver_id
left join standings as s
    on r.race_id = s.race_id and r.driver_id = s.driver_id
left join driver_form as df
    on r.result_id = df.result_id
left join team_form as tf
    on r.race_id = tf.race_id and r.constructor_id = tf.constructor_id
left join circuit_history as ch
    on r.race_id = ch.race_id and r.circuit_id = ch.circuit_id
