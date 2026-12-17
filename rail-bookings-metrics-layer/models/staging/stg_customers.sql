select customer_id,
       date(signed_up_at)                 as signup_date,
       strftime('%Y-%m', signed_up_at)    as signup_month,
       home_market,
       acquisition_channel,
       platform
from raw_customers
where email not like '%@test.%'
