with base_crashes as (
    select * from {{ source('crash_raw', 'crashes') }}
)

select
    -- id
    crash_record_id,

    -- time
    cast(crash_date as datetime) as crash_ts_local,
    timestamp(cast(crash_date as datetime), 'America/Chicago') as crash_ts_utc,
    cast(date_police_notified as datetime) as police_notified_ts_local,

    -- road and location
    nullif(cast(posted_speed_limit as int64), 0) as posted_speed_limit,
    nullif(cast(latitude as float64), 0) as latitude,
    nullif(cast(longitude as float64), 0) as longitude,
    beat_of_occurrence,
    street_name,

    -- conditions
    nullif(weather_condition, 'UNKNOWN') as weather_condition,
    nullif(lighting_condition, 'UNKNOWN') as lighting_condition,
    nullif(roadway_surface_cond, 'UNKNOWN') as roadway_surface_cond,
    nullif(trafficway_type, 'UNKNOWN') as trafficway_type,
    nullif(traffic_control_device, 'UNKNOWN') as traffic_control_device,

    -- crash
    first_crash_type,
    case
        when prim_contributory_cause in ('UNABLE TO DETERMINE', 'NOT APPLICABLE') then null
        else prim_contributory_cause
    end as prim_contributory_cause,
    -- source sometimes sends whole numbers as '2.0'
    cast(cast(num_units as numeric) as int64) as num_units,
    {{ yn_to_bool('hit_and_run_i') }} as is_hit_and_run,
    {{ yn_to_bool('intersection_related_i') }} as is_intersection_related,

    -- outcome 
    crash_type,
    damage,
    most_severe_injury,
    cast(cast(injuries_total as numeric) as int64) as injuries_total,
    cast(injuries_fatal as int64) as injuries_fatal,
    cast(injuries_incapacitating as int64) as injuries_incapacitating,
    cast(injuries_non_incapacitating as int64) as injuries_non_incapacitating,
    cast(injuries_reported_not_evident as int64) as injuries_reported_not_evident,
    cast(injuries_no_indication as int64) as injuries_no_indication,

    -- partition
    dt

from base_crashes
