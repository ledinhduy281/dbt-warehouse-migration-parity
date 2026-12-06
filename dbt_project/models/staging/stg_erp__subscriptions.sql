-- One path in per source: ONLY staging model reading raw.erp_subscriptions.
-- Note: Staging does NOT deduplicate business events; it standardizes types, names, and collation.
-- Deduplication belongs explicitly in intermediate (int_subscriptions_deduplicated) for full lineage transparency.

with source as (

    select * from {{ source('raw_business_systems', 'erp_subscriptions') }}

),

cleaned as (

    select
        {{ normalize_code('subscription_id') }} as subscription_id,
        {{ normalize_code('account_code') }} as account_code,
        trim(cast(product_line as text)) as product_line,
        cast(start_date as date) as start_date,
        cast(end_date as date) as end_date,
        cast(annual_contract_value as numeric(18, 2)) as annual_contract_value_usd,
        cast(seat_count as integer) as seat_count,
        {{ normalize_enum('status') }} as subscription_status,
        cast(updated_at as timestamptz) as updated_at,
        cast(_loaded_at as timestamptz) as _loaded_at
    from source

)

select * from cleaned
