select
    f.result_id,
    f.driver_id,
    f.race_id
from {{ ref('ml_pre_race_features') }} as f
where f.driver_avg_finish_last5 is not null
  and not exists (
      select 1
      from {{ ref('ml_pre_race_features') }} as earlier
      where earlier.driver_id = f.driver_id
        and earlier.race_id < f.race_id
  )
