-- One path in per source: ONLY staging model reading raw.support_tickets.

with source as (

    select * from {{ source('raw_business_systems', 'support_tickets') }}

),

cleaned as (

    select
        {{ normalize_code('ticket_id') }} as ticket_id,
        {{ normalize_code('account_code') }} as account_code,
        {{ normalize_code('severity') }} as severity_level,
        {{ normalize_enum('ticket_status') }} as ticket_status,
        cast(opened_at as timestamptz) as opened_at,
        cast(resolved_at as timestamptz) as resolved_at,
        cast(_loaded_at as timestamptz) as _loaded_at
    from source

)

select * from cleaned
