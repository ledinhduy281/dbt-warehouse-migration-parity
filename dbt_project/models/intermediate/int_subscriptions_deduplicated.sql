-- Intermediate model: resolves the ERP duplicate subscription amendment issue cleanly
-- using a deterministic window function (latest updated_at, then _loaded_at).
-- Why here? Never mask duplicates with SELECT DISTINCT in a mart!

with staged_subscriptions as (

    select * from {{ ref('stg_erp__subscriptions') }}

),

ranked as (

    select
        *,
        row_number() over (
            partition by subscription_id
            order by updated_at desc, _loaded_at desc
        ) as rn
    from staged_subscriptions

),

deduplicated as (

    select
        subscription_id,
        account_code,
        product_line,
        start_date,
        end_date,
        annual_contract_value_usd,
        seat_count,
        subscription_status,
        updated_at,
        _loaded_at
    from ranked
    where rn = 1

)

select * from deduplicated
