select booked_month, market, fare_type,
       count(*)                     as bookings,
       sum(gross_amount_local)      as gtv_local,
       sum(gtv_gbp)                 as gtv_gbp,
       sum(net_gtv_gbp)             as net_gtv_gbp,
       count(distinct customer_id)  as active_customers
from {{ ref('fct_bookings') }}
group by booked_month, market, fare_type
