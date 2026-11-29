-- injuries_total must equal the sum of the injury types.
select
    crash_record_id,
    injuries_total,
    injuries_fatal,
    injuries_incapacitating,
    injuries_non_incapacitating,
    injuries_reported_not_evident
from 
    {{ ref('fct_crashes') }}
where injuries_total != injuries_fatal
    + injuries_incapacitating
    + injuries_non_incapacitating
    + injuries_reported_not_evident
