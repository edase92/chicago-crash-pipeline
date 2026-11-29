with crashes as (
    select * from {{ ref('fct_crashes') }}
)

select
    crash_date,

    -- ui tiles
    count(*) as num_crashes,
    sum(injuries_total) as num_injured,
    sum(injuries_fatal) as num_fatalities,

    -- additional counts
    countif(has_injury) as num_crashes_with_injury,
    countif(is_hit_and_run) as num_hit_and_run,
    sum(num_pedestrians) as num_pedestrians,
    sum(num_cyclists) as num_cyclists

from
    crashes
group by
    crash_date
