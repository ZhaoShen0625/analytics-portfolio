-- Share of each sign-up cohort that books again in month k after sign-up.
with activity as (
    select distinct f.customer_id, c.signup_month, c.acquisition_channel,
           (cast(substr(f.booked_month,1,4) as int) - cast(substr(c.signup_month,1,4) as int)) * 12
         + (cast(substr(f.booked_month,6,2) as int) - cast(substr(c.signup_month,6,2) as int)) as months_since_signup
    from {{ ref('fct_bookings') }} f
    join {{ ref('dim_customers') }} c on c.customer_id = f.customer_id
),
cohort_size as (
    select signup_month, acquisition_channel, count(*) as customers
    from {{ ref('dim_customers') }} group by 1, 2
)
select a.signup_month, a.acquisition_channel, a.months_since_signup,
       count(*) as active, s.customers, 1.0 * count(*) / s.customers as retention
from activity a
join cohort_size s using (signup_month, acquisition_channel)
group by 1, 2, 3
