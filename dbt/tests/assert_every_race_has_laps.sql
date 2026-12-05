{{ config(severity='warn') }}

select
    races.race_id,
    races.race_name
from {{ ref('dim_race') }} as races
left join (
    select distinct race_id from {{ ref('fct_laps') }}
) as laps
    on races.race_id = laps.race_id
where laps.race_id is null
