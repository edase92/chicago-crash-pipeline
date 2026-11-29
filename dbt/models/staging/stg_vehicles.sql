with base_vehicles as (
    select * from {{ source('crash_raw', 'vehicles') }}
)

select
    -- ids
    crash_unit_id,
    crash_record_id,
    vehicle_id,

    -- unit
    cast(unit_no as int64) as unit_no,
    unit_type,

    -- vehicle
    nullif(vehicle_type, 'UNKNOWN/NA') as vehicle_type,
    nullif(vehicle_use, 'UNKNOWN/NA') as vehicle_use,
    nullif(make, 'UNKNOWN') as make,
    case 
        when make != 'UNKNOWN' then model 
    end as model,
    case
        when cast(vehicle_year as int64) between 1950 and 2027 then cast(vehicle_year as int64)
    end as vehicle_year,
    cast(occupant_cnt as int64) as occupant_cnt,
    {{ yn_to_bool('cmrc_veh_i') }} as is_commercial,

    -- movement and impact
    nullif(maneuver, 'UNKNOWN/NA') as maneuver,
    nullif(travel_direction, 'UNKNOWN') as travel_direction,
    nullif(first_contact_point, 'UNKNOWN') as first_contact_point,
    {{ yn_to_bool('towed_i') }} as is_towed,

    -- partition
    dt

from base_vehicles
