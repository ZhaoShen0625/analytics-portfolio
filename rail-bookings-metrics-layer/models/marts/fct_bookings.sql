select booking_id, customer_id, booked_date, booked_month, market, carrier_type, fare_type, currency,
       gross_amount_local, rate_to_gbp, gtv_gbp, refund_gbp, gtv_gbp - refund_gbp as net_gtv_gbp
from {{ ref('int_bookings_gbp') }}
