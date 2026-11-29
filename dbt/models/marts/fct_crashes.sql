{{ config(
    materialized='incremental', 
    incremental_strategy='insert_overwrite',
    partition_by={'field': 'crash_date', 'data_type': 'date'}
) }}

with crashes as (
    select 
        * 
    from 
        {{ ref('stg_crashes') }}
    {% if is_incremental() %}
        where dt >= date_sub(current_date('America/Chicago'), interval 10 day)
    {% endif %}
),
-- one row per crash: counts from units
vehicles as (
    select
        crash_record_id,
        countif(unit_type not in ('PEDESTRIAN', 'BICYCLE', 'NON-MOTOR VEHICLE')) as num_vehicles,
        countif(unit_type = 'PEDESTRIAN') as num_pedestrians,
        countif(unit_type = 'BICYCLE') as num_cyclists
    from 
        {{ ref('stg_vehicles') }}
    {% if is_incremental() %}
        where dt >= date_sub(current_date('America/Chicago'), interval 10 day)
    {% endif %}
    group by 
        crash_record_id
),
-- one row per crash: counts from people
persons as (
    select
        crash_record_id,
        count(*) as num_persons
    from 
        {{ ref('stg_people') }}
    {% if is_incremental() %}
        where dt >= date_sub(current_date('America/Chicago'), interval 10 day)
    {% endif %}
    group by 
        crash_record_id
)

select
    crashes.*,

    -- derived from local time
    date(crashes.crash_ts_local) as crash_date,
    extract(hour from crashes.crash_ts_local) as crash_hour,
    extract(dayofweek from crashes.crash_ts_local) as crash_day_of_week,

    -- outcome
    crashes.injuries_total > 0 as has_injury,

    -- counts
    coalesce(vehicles.num_vehicles, 0) as num_vehicles,
    coalesce(vehicles.num_pedestrians, 0) as num_pedestrians,
    coalesce(vehicles.num_cyclists, 0) as num_cyclists,
    coalesce(persons.num_persons, 0) as num_persons

from
    crashes
left join
    vehicles using (crash_record_id)
left join
    persons using (crash_record_id)
