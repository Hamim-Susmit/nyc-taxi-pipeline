select service_date, sum(trips)::bigint as trips,
       sum(charges)::decimal(20,2) as charges,
       isodow(service_date) as weekday,
       lag(sum(trips)::bigint,7) over(order by service_date) as prior_week
from {{ ref('trips') }} group by service_date
