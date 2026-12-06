with races as (
    select
        race_id,
        season,
        round,
        race_name,
        race_date,
        circuit_id,
        circuit_name,
        country
    from {{ ref('stg_races') }}
),

winners as (
    select
        res.race_id,
        drivers.full_name          as winner_name,
        teams.constructor_name     as winner_team,
        res.grid_position          as winner_grid_position
    from {{ ref('fct_race_results') }} as res
    inner join {{ ref('dim_driver') }} as drivers on res.driver_id = drivers.driver_id
    inner join {{ ref('dim_constructor') }} as teams on res.constructor_id = teams.constructor_id
    where res.is_win
),

poles as (
    select
        q.race_id,
        drivers.full_name          as pole_sitter_name
    from {{ ref('fct_qualifying') }} as q
    inner join {{ ref('dim_driver') }} as drivers on q.driver_id = drivers.driver_id
    where q.qualifying_position = 1
),

outcomes as (
    select
        race_id,
        count(*)                                   as entries,
        count(*) filter (where is_dnf)             as dnf_count
    from {{ ref('fct_race_results') }}
    group by race_id
),

track as (
    select
        race_id,
        count(*) filter (where is_safety_car)                            as safety_car_periods,
        coalesce(sum(duration_seconds) filter (where is_safety_car), 0)  as safety_car_seconds,
        count(*) filter (where status_code = '6')                        as virtual_safety_car_periods,
        count(*) filter (where is_red_flag)                              as red_flag_periods
    from {{ ref('fct_track_status') }}
    group by race_id
),

weather as (
    select
        race_id,
        bool_or(is_raining)                as had_rain,
        round(avg(air_temp_c), 1)          as avg_air_temp_c,
        round(avg(track_temp_c), 1)        as avg_track_temp_c,
        round(avg(wind_speed_ms), 1)       as avg_wind_speed_ms
    from {{ ref('fct_weather') }}
    group by race_id
),

pits as (
    select
        race_id,
        count(*)                                                                  as pit_stops,
        round(median(duration_seconds) filter (where duration_seconds < 60), 2)   as median_pit_stop_seconds
    from {{ ref('fct_pit_stops') }}
    group by race_id
),

laps as (
    select
        race_id,
        max(lap_number)                    as race_laps
    from {{ ref('fct_laps') }}
    group by race_id
)

select
    races.race_id,
    races.season,
    races.round,
    races.race_name,
    races.race_date,
    races.circuit_id,
    races.circuit_name,
    races.country,
    winners.winner_name,
    winners.winner_team,
    winners.winner_grid_position,
    poles.pole_sitter_name,
    winners.winner_name = poles.pole_sitter_name    as pole_won_race,
    outcomes.entries,
    outcomes.dnf_count,
    laps.race_laps,
    track.safety_car_periods,
    track.safety_car_seconds,
    track.virtual_safety_car_periods,
    track.red_flag_periods,
    weather.had_rain,
    weather.avg_air_temp_c,
    weather.avg_track_temp_c,
    weather.avg_wind_speed_ms,
    pits.pit_stops,
    pits.median_pit_stop_seconds
from races
left join winners on races.race_id = winners.race_id
left join poles on races.race_id = poles.race_id
left join outcomes on races.race_id = outcomes.race_id
left join laps on races.race_id = laps.race_id
left join track on races.race_id = track.race_id
left join weather on races.race_id = weather.race_id
left join pits on races.race_id = pits.race_id
