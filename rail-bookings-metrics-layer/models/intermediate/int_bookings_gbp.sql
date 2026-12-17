-- Converts every booking to GBP at the booking month's average rate and attaches any refund.
select b.*,
       b.gross_amount_local * fx.rate_to_gbp                         as gtv_gbp,
       coalesce(r.refund_amount_local, 0) * fx.rate_to_gbp           as refund_gbp,
       fx.rate_to_gbp
from {{ ref('stg_bookings') }} b
join {{ ref('stg_fx_rates') }} fx on fx.month = b.booked_month and fx.currency = b.currency
left join {{ ref('stg_refunds') }} r on r.booking_id = b.booking_id
