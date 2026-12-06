-- One path in per source: ONLY staging model reading raw.billing_invoices.

with source as (

    select * from {{ source('raw_business_systems', 'billing_invoices') }}

),

cleaned as (

    select
        {{ normalize_code('invoice_id') }} as invoice_id,
        {{ normalize_code('account_code') }} as account_code,
        {{ normalize_code('subscription_id') }} as subscription_id,
        cast(amount_usd as numeric(18, 4)) as gross_amount_usd,
        coalesce(cast(discount_pct as numeric(5, 2)), 0.00) as discount_pct,
        round(
            cast(amount_usd as numeric(18, 4))
            * (1.0 - coalesce(cast(discount_pct as numeric(5, 2)), 0.00) / 100.0),
            2
        )::numeric(18, 2) as net_amount_usd,
        {{ normalize_code('currency_code') }} as currency_code,
        {{ normalize_enum('invoice_status') }} as invoice_status,
        cast(invoice_date as date) as invoice_date,
        cast(paid_at as timestamptz) as paid_at,
        cast(_loaded_at as timestamptz) as _loaded_at
    from source

)

select * from cleaned
