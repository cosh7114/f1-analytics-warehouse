select
    result_id,
    finish_status,
    case
        when finish_status = 'Finished'
            or finish_status like '+%'
            or finish_status = 'Lapped' then 'finished'
        when finish_status = 'Disqualified' then 'disqualified'
        when finish_status in ('Did not start', 'Withdrew', 'Did not qualify', 'Excluded') then 'did_not_start'
        when finish_status in (
            'Accident', 'Collision', 'Collision damage', 'Spun off',
            'Damage', 'Debris', 'Puncture', 'Front wing', 'Rear wing'
        ) then 'incident'
        when finish_status in ('Retired', 'Illness', 'Driver unwell', 'Safety', 'Safety concerns') then 'other'
        else 'mechanical'
    end as finish_class
from {{ ref('stg_results') }}
