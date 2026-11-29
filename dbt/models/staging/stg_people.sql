with base_people as (
    select * from {{ source('crash_raw', 'people') }}
)

select
    -- ids
    person_id,
    crash_record_id,
    vehicle_id,

    -- person
    person_type,
    case
        when cast(age as int64) between 1 and 100 then cast(age as int64)
    end as age,
    sex,
    seat_no,

    -- condition and behaviour
    nullif(physical_condition, 'UNKNOWN') as physical_condition,
    nullif(driver_action, 'UNKNOWN') as driver_action,
    nullif(safety_equipment, 'USAGE UNKNOWN') as safety_equipment,
    nullif(airbag_deployed, 'DEPLOYMENT UNKNOWN') as airbag_deployed,
    nullif(ejection, 'UNKNOWN') as ejection,

    -- outcome 
    injury_classification,

    -- partition
    dt

from base_people
