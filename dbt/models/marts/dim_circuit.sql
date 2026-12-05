select
    circuit_id,
    max(circuit_name) as circuit_name,
    max(locality)     as locality,
    max(country)      as country
from {{ ref('stg_races') }}
group by circuit_id
