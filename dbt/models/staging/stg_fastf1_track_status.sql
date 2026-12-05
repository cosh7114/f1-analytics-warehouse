select
    race_id || '-' || row_number() over (
        partition by race_id order by session_seconds, status_code
    ) as status_id,
    race_id,
    session_seconds,
    status_code,
    status_message
from {{ source('raw', 'fastf1_track_status') }}
