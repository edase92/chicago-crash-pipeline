{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    partition_by={'field': 'crash_date', 'data_type': 'date'}
) }}

with people as (
    select
        *
    from
        {{ ref('stg_people') }}
    {% if is_incremental() %}
        where dt >= date_sub(current_date('America/Chicago'), interval 10 day)
    {% endif %}
),
-- crash context, already in fct_crashes
crashes as (
    select
        *
    from
        {{ ref('fct_crashes') }}
    {% if is_incremental() %}
        where crash_date >= date_sub(current_date('America/Chicago'), interval 10 day)
    {% endif %}
),
-- vehicle of the person (NULL for pedestrians and cyclists)
vehicles as (
    select
        vehicle_id,
        vehicle_type,
        unit_type
    from
        {{ ref('fct_vehicles') }}
    where
        vehicle_id is not null
    {% if is_incremental() %}
        and crash_date >= date_sub(current_date('America/Chicago'), interval 10 day)
    {% endif %}
)

select
    people.*,

    -- crash context
    crashes.crash_date,
    crashes.crash_hour,
    crashes.crash_day_of_week,
    crashes.posted_speed_limit,
    crashes.weather_condition,
    crashes.lighting_condition,
    crashes.roadway_surface_cond,
    crashes.first_crash_type,

    -- vehicle context
    vehicles.vehicle_type,
    vehicles.unit_type

from
    people
left join
    crashes using (crash_record_id)
left join
    vehicles using (vehicle_id)
