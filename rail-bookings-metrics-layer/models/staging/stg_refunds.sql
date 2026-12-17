-- Refunds arrive as separate negative rows that point back to the original booking.
select distinct booking_id,
       strftime('%Y-%m', booked_at) as refund_month,
       -gross_amount_local          as refund_amount_local
from raw_bookings
where record_type = 'refund'
