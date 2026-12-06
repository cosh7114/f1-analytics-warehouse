select
    c.circuit_id || '-' || r.season || '-' || d.compound            as degradation_id,
    c.circuit_id,
    c.circuit_name,
    r.season,
    d.compound,
    count(*)                                                        as stints,
    round(median(d.degradation_seconds_per_lap), 3)                 as median_degradation_s_per_lap,
    round(avg(d.degradation_seconds_per_lap), 3)                    as mean_degradation_s_per_lap,
    round(median(d.clean_laps), 0)                                  as median_clean_laps
from {{ ref('int_tyre_degradation_by_stint') }} as d
inner join {{ ref('dim_race') }} as r on d.race_id = r.race_id
inner join {{ ref('dim_circuit') }} as c on d.circuit_id = c.circuit_id
where d.compound in ('SOFT', 'MEDIUM', 'HARD')
group by c.circuit_id, c.circuit_name, r.season, d.compound
