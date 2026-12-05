select
    race_id,
    season,
    round,
    race_name,
    race_date
from {{ ref('stg_races') }}
