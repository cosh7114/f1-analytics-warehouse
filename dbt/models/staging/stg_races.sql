select
    cast(season as integer) * 100 + cast("round" as integer) as race_id,
    cast(season as integer)                                  as season,
    cast("round" as integer)                                 as round,
    raceName                                                 as race_name,
    Circuit.circuitId                                        as circuit_id,
    Circuit.circuitName                                      as circuit_name,
    Circuit.Location.locality                                as locality,
    Circuit.Location.country                                 as country,
    cast(date as date)                                       as race_date
from {{ source('raw', 'race_results') }}
