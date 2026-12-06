-- Fact table: 1 row per deduplicated subscription enriched with account attributes.

with subs as (

    select * from {{ ref('int_subscriptions_deduplicated') }}

),

accounts as (

    select * from {{ ref('dim_accounts') }}

)

select
    s.subscription_id,
    s.account_code,
    a.account_id,
    a.account_name,
    a.sector,
    s.product_line,
    s.start_date,
    s.end_date,
    (s.end_date - s.start_date) as contract_duration_days,
    s.annual_contract_value_usd,
    s.seat_count,
    s.subscription_status,
    s.updated_at
from subs as s
inner join accounts as a
    on s.account_code = a.account_code
