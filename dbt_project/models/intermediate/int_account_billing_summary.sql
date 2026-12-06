-- Intermediate model: pre-aggregates paid invoice totals and open support tickets at the account_code grain
-- to prevent many-to-many join fan-out when building mart_account_arr.

with paid_invoices as (

    select
        account_code,
        sum(net_amount_usd)::numeric(18, 2) as total_net_invoiced_usd,
        count(*) as paid_invoice_count
    from {{ ref('stg_billing__invoices') }}
    where invoice_status = 'paid'
    group by account_code

),

open_tickets as (

    select
        account_code,
        count(*) as open_ticket_count
    from {{ ref('stg_support__tickets') }}
    where ticket_status = 'open'
    group by account_code

),

accounts as (

    select account_code from {{ ref('stg_crm__accounts') }}

)

select
    a.account_code,
    coalesce(i.total_net_invoiced_usd, 0.00)::numeric(18, 2) as total_net_invoiced_usd,
    coalesce(i.paid_invoice_count, 0)::integer as paid_invoice_count,
    coalesce(t.open_ticket_count, 0)::integer as open_ticket_count
from accounts as a
left join paid_invoices as i
    on a.account_code = i.account_code
left join open_tickets as t
    on a.account_code = t.account_code
