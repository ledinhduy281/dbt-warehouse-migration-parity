# Parity Sign-Off Template — What "Proven" Means Before Consumer Cutover

> *"Run parity comparisons between a dbt model and the legacy procedure it replaces: execute the comparison, record the numbers, and learn what 'proven' means before a consumer is repointed."*

A migrated model is **NOT "proven"** simply because `dbt run` succeeded or because total sums look "close enough". A model is **proven** only when all 5 gates below are recorded and signed off:

## 1. Migration Scope
- **Legacy Source / Procedure:** `legacy/tsql_legacy_mart_arr.sql` (Fabric Warehouse / T-SQL)
- **Target dbt Model:** `public_marts.mart_account_arr` (Azure Database for PostgreSQL)
- **Downstream Consumers to Repoint:** Executive ARR Dashboard, Finance Renewal Tracker
- **Analytics Engineer Owner:** Dinh-Duy Le
- **Product Analyst Partner:** `<Name>`

## 2. Recorded Parity Evidence
- Attach generated output from `make parity` (`docs/parity_evidence_latest.md`) and `dbt-audit-helper` (`analyses/parity_audit_helper.sql`).
- **Row Count:** `5` (Legacy) vs `5` (New) — **0 missing/extra keys**.
- **Exact Row Match:** `4 / 5` accounts (`80.0%`) match to the exact cent across all columns.

## 3. Root-Cause Accounting for Every Discrepancy
Every non-zero delta MUST be classified as either **(A) Bug in New Model (BLOCK CUTOVER)** or **(B) Confirmed Bug in Legacy (REQUIRE WRITTEN ANALYST SIGN-OFF)**:

| Primary Key | Column | Legacy | New dbt Mart | Delta | Classification | Root Cause & Source Proof |
|---|---|---:|---:|---:|---|---|
| `ACME-US` | `active_subscription_count` | `3` | `2` | `-1` | Confirmed Legacy Bug | `raw.erp_subscriptions` has 2 snapshots of `SUB-1003` (`updated_at` Jun 1 & Jun 5). Legacy lacked deduplication. |
| `ACME-US` | `total_arr_usd` | `$220,000.00` | `$170,000.00` | `-$50,000.00` | Confirmed Legacy Bug | Same root cause (`SUB-1003` $50k double-counted in legacy). Verified against signed ERP contract. |

## 4. Automated Guardrails Verified
- [ ] `make check-standards` passes (one path in per source, no `SELECT DISTINCT` in marts, full column docs)
- [ ] `dbt build` passes all generic & singular reconciliation tests
- [ ] Mutation test run (`make break-test-duplicate` / `make break-test-collation`) confirmed tests **fail** when data breaks
- [ ] `dbt source freshness` green

## 5. Cutover Decision
- **Status:** `READY FOR CUTOVER` (pending Product Analyst confirmation of `$170,000.00` ARR for `ACME-US`)
- **Rollback Plan:** Keep legacy view/table frozen for 14 days post-cutover while monitoring BI queries.
