select
    driver_id,
    driver_code,
    full_name,
    given_name,
    family_name,
    nationality,
    date_of_birth
from {{ ref('stg_drivers') }}
