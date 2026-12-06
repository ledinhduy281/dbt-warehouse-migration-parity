-- One path in per source: ONLY staging model reading raw.crm_accounts.
-- Collation & casing normalization happens HERE so downstream models never worry about T-SQL CI_AS vs PostgreSQL case sensitivity.

with source as (

    select * from {{ source('raw_business_systems', 'crm_accounts') }}

),

cleaned as (

    select
        trim(cast(account_id as text)) as account_id,
        {{ normalize_code('account_code') }} as account_code,
        trim(cast(account_name as text)) as account_name,
        trim(cast(sector as text)) as sector,
        {{ normalize_code('region') }} as region_code,
        cast(created_at as timestamptz) as created_at,
        cast(_loaded_at as timestamptz) as _loaded_at
    from source

)

select * from cleaned
