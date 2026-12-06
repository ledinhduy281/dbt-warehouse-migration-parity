-- Singular test: Catches orphan subscriptions whose account_code does not match dim_accounts
-- (for instance, if collation normalization was skipped or a new CRM account has not synced yet).

select
    s.subscription_id,
    s.account_code,
    s.annual_contract_value_usd
from {{ ref('int_subscriptions_deduplicated') }} as s
left join {{ ref('dim_accounts') }} as a
    on s.account_code = a.account_code
where a.account_code is null
