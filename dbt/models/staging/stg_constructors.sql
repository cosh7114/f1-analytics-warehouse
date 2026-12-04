with exploded as (
    select unnest(Results) as r
    from {{ source('raw', 'race_results') }}
)

select
    r.Constructor.constructorId   as constructor_id,
    max(r.Constructor.name)       as constructor_name,
    max(r.Constructor.nationality) as nationality
from exploded
group by r.Constructor.constructorId
