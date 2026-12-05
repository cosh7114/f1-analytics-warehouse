select
    race_id,
    sum(case when is_win then 1 else 0 end) as wins
from {{ ref('fct_race_results') }}
group by race_id
having sum(case when is_win then 1 else 0 end) <> 1
