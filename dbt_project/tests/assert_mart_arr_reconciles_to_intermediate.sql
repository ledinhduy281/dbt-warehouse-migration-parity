-- Singular test: Reconciliation guard!
-- Fails immediately if total active ARR in mart_account_arr diverges from int_subscriptions_deduplicated
-- (e.g., due to a silent join fan-out or dropped account from collation mismatch).

with expected as (
    select coalesce(sum(annual_contract_value_usd), 0.00)::numeric(18, 2) as expected_arr
    from {{ ref('int_subscriptions_deduplicated') }}
    where subscription_status = 'active'
),

actual as (
    select coalesce(sum(total_arr_usd), 0.00)::numeric(18, 2) as actual_arr
    from {{ ref('mart_account_arr') }}
)

select
    e.expected_arr,
    a.actual_arr,
    (a.actual_arr - e.expected_arr) as delta_usd
from expected as e
cross join actual as a
where abs(a.actual_arr - e.expected_arr) > 0.00
