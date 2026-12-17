with directions as (
  select month(service_date) as m, pu as zone_id, sum(trips) as pickups,
         0 as dropoffs, sum(charges) as charges
  from {{ ref('trips') }} group by 1,2
  union all
  select month(service_date), dest, 0, sum(trips), 0
  from {{ ref('trips') }} group by 1,2
)
select m, zone_id, sum(pickups)::bigint as pickups,
       sum(dropoffs)::bigint as dropoffs, sum(charges)::decimal(20,2) as charges
from directions group by m, zone_id
