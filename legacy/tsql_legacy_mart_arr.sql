-- =============================================================================
-- LEGACY T-SQL PROCEDURE (Simulating Microsoft Fabric Warehouse / SQL Server)
-- =============================================================================
-- Purpose: Produces legacy account ARR & billing summary before dbt migration.
--
-- INTENTIONAL QUIRKS & BUGS TO INVESTIGATE DURING PARITY COMPARISON:
--   1. Collation trap: Joins raw_crm_accounts.account_code = raw_erp_subscriptions.account_code
--      WITHOUT normalizing case or trailing spaces. T-SQL default CI_AS hides this,
--      whereas PostgreSQL (case-sensitive) silently drops rows unless normalized in staging!
--   2. Duplicate source bug: raw_erp_subscriptions contains an ingested duplicate of SUB-1003
--      (loaded twice with an updated timestamp). This legacy query sums BOTH rows,
--      inflating ACME_CORP ARR by +$50,000!
--   3. Undocumented column names (AcctCd, TotArr, TotInv, OpenTktCnt) and T-SQL ISNULL().
--   4. Unnormalized currency/status filters ('Active' vs 'ACTIVE ' matched silently in T-SQL).
-- =============================================================================

SELECT
    a.account_code AS AcctCd,
    a.account_name AS AcctNm,
    a.sector AS Sector,
    ISNULL(sub.active_sub_cnt, 0) AS ActvSubCnt,
    ISNULL(sub.total_arr, 0.00) AS TotArr,
    ISNULL(inv.total_invoiced_usd, 0.00) AS TotInv,
    ISNULL(tkt.open_ticket_cnt, 0) AS OpenTktCnt
FROM raw_crm_accounts AS a
LEFT JOIN (
    SELECT
        account_code,
        COUNT(*) AS active_sub_cnt,
        SUM(CAST(annual_contract_value AS DECIMAL(18, 2))) AS total_arr
    FROM raw_erp_subscriptions
    WHERE status = 'active' -- In T-SQL CI_AS, matches 'Active', 'ACTIVE', 'active '
    GROUP BY account_code
) AS sub
    ON a.account_code = sub.account_code -- CI_AS case-insensitive & ignores trailing spaces!
LEFT JOIN (
    SELECT
        account_code,
        SUM(CAST(amount_usd * (1.0 - ISNULL(discount_pct, 0) / 100.0) AS DECIMAL(18, 2))) AS total_invoiced_usd
    FROM raw_billing_invoices
    WHERE invoice_status = 'paid'
    GROUP BY account_code
) AS inv
    ON a.account_code = inv.account_code
LEFT JOIN (
    SELECT
        account_code,
        COUNT(*) AS open_ticket_cnt
    FROM raw_support_tickets
    WHERE ticket_status = 'open'
    GROUP BY account_code
) AS tkt
    ON a.account_code = tkt.account_code;
