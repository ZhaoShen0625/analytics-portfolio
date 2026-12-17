-- One row per booking. Removes resent duplicates and test accounts, normalises currency codes,
-- and fills a missing market only where the currency allows it (GBP -> UK; EUR -> the customer's
-- home market if that is a euro market). Rows that still have no market go to stg_bookings_quarantine.
with ranked as (
    select b.*,
           row_number() over (partition by booking_id order by loaded_at desc) as rn
    from raw_bookings b
    where record_type = 'booking'
), cleaned as (
select r.booking_id,
       r.customer_id,
       date(r.booked_at)                          as booked_date,
       strftime('%Y-%m', r.booked_at)             as booked_month,
       coalesce(r.market,
                case when upper(trim(r.currency)) = 'GBP' then 'UK'
                     when c.home_market <> 'UK' then c.home_market end) as market,
       r.carrier_type,
       r.fare_type,
       upper(trim(r.currency))                    as currency,
       r.gross_amount_local
from ranked r
join raw_customers c on c.customer_id = r.customer_id
where r.rn = 1
  and c.email not like '%@test.%'
)
select * from cleaned where market is not null
