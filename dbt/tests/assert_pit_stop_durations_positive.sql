select *
from {{ ref('fct_pit_stops') }}
where duration_seconds <= 0
