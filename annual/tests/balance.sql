with d as (
  select month(service_date) m, sum(trips) n, sum(charges) amount
  from {{ ref('daily') }} group by 1
), z as (
  select m, sum(pickups) p, sum(dropoffs) dest, sum(charges) amount
  from {{ ref('zones') }} group by 1
)
select 1 from d full join z using (m)
where d.n is distinct from z.p or d.n is distinct from z.dest
   or d.amount is distinct from z.amount
union all select 1 where (select count(*) from {{ ref('daily') }}) <> 366
   or (select count(distinct source_hash) from {{ ref('trips') }}) <> 12
   or (select n from d where m=1) <> 2869979
