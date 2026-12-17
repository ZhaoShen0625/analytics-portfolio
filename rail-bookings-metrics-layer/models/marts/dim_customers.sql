-- Segments use the first 12 months after sign-up, so a customer's segment does not drift.
with first_year as (
    select c.customer_id,
           count(f.booking_id)                                   as bookings_12m,
           count(distinct f.booked_month)                        as active_months_12m,
           coalesce(sum(f.net_gtv_gbp), 0)                       as net_gtv_12m
    from {{ ref('stg_customers') }} c
    left join {{ ref('fct_bookings') }} f
      on f.customer_id = c.customer_id
     and f.booked_date < date(c.signup_date, '+12 months')
    group by c.customer_id
)
select c.*, y.bookings_12m, y.active_months_12m, y.net_gtv_12m,
       case when y.active_months_12m >= 6 and y.bookings_12m >= 24 then 'Frequent'
            when y.bookings_12m >= 3                                   then 'Repeat leisure'
            when y.bookings_12m >= 1                                   then 'One-off'
            else 'No booking' end as segment
from {{ ref('stg_customers') }} c
join first_year y on y.customer_id = c.customer_id
