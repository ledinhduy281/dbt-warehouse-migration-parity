-- Consumption-ready Mart: 1 row per customer account.
-- Replaces legacy T-SQL procedure `legacy/tsql_legacy_mart_arr.sql`.
-- All joins use collation-normalized account_code from staging; pre-aggregated CTEs prevent fan-out.

with accounts as (

    select * from {{ ref('dim_accounts') }}

),

active_subscriptions as (

    select
        account_code,
        count(*)::integer as active_subscription_count,
        sum(annual_contract_value_usd)::numeric(18, 2) as total_arr_usd
    from {{ ref('int_subscriptions_deduplicated') }}
    where subscription_status = 'active'
    group by account_code

),

billing_and_support as (

    select * from {{ ref('int_account_billing_summary') }}

)

select
    a.account_code,
    a.account_name,
    a.sector,
    coalesce(s.active_subscription_count, 0)::integer as active_subscription_count,
    coalesce(s.total_arr_usd, 0.00)::numeric(18, 2) as total_arr_usd,
    coalesce(b.total_net_invoiced_usd, 0.00)::numeric(18, 2) as total_net_invoiced_usd,
    coalesce(b.open_ticket_count, 0)::integer as open_ticket_count
from accounts as a
left join active_subscriptions as s
    on a.account_code = s.account_code
left join billing_and_support as b
    on a.account_code = b.account_code
