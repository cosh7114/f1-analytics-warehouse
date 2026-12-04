with exploded as (
    select unnest(Results) as r
    from {{ source('raw', 'race_results') }}
)

select
    r.Driver.driverId                  as driver_id,
    max(r.Driver.code)                 as driver_code,
    max(r.Driver.givenName)            as given_name,
    max(r.Driver.familyName)           as family_name,
    max(r.Driver.givenName) || ' ' || max(r.Driver.familyName) as full_name,
    max(r.Driver.nationality)          as nationality,
    cast(max(r.Driver.dateOfBirth) as date) as date_of_birth
from exploded
group by r.Driver.driverId
