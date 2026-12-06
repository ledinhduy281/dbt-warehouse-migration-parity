-- Dimension table: 1 row per enterprise customer account.

select
    account_id,
    account_code,
    account_name,
    sector,
    region_code,
    created_at
from {{ ref('stg_crm__accounts') }}
