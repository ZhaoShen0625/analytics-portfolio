-- Bookings whose market cannot be inferred safely (EUR booking, no market, UK home customer).
-- Held back for review rather than guessed.
select b.booking_id, b.customer_id, b.booked_at, b.currency, b.gross_amount_local
from raw_bookings b
join raw_customers c on c.customer_id = b.customer_id
where b.record_type = 'booking' and b.market is null
  and upper(trim(b.currency)) = 'EUR' and c.home_market = 'UK'
  and c.email not like '%@test.%'
