-- Singular test: Business invariant — every subscription must have end_date >= start_date
-- and a non-negative annual contract value.

select
    subscription_id,
    start_date,
    end_date,
    annual_contract_value_usd
from {{ ref('fct_subscriptions') }}
where end_date < start_date
   or annual_contract_value_usd < 0
