# Warehouse Migration & Parity Lab: dbt Core (T-SQL → PostgreSQL)

A **$0-cost, fully reproducible local lab** simulating a real warehouse migration from a **T-SQL warehouse (Microsoft Fabric Warehouse / SQL Server)** to **PostgreSQL (Azure Database for PostgreSQL)** using **dbt Core**.

Built specifically to practice the core craft of Analytics Engineering:
- **4-layer dbt Core architecture**: `source → staging → intermediate → mart`
- **Strict layer standards**: *one path in per source*, *collation normalised in one layer (`staging`)*, no `SELECT DISTINCT` band-aids in marts
- **Tests that fail when data breaks**: grain tests, reconciliation tests, source freshness, and mutation testing (`scripts/break_data_test.py`)
- **End-to-end Parity Comparison**: proving value parity between a legacy T-SQL reporting procedure and the new PostgreSQL dbt mart before consumer cutover
- **Automated PR quality gates**: layer standards linter + SQLFluff + GitHub Actions CI

---

## Architecture Overview

```text
                ┌────────────────────────────────────────────────────┐
                │   Legacy Engine (T-SQL / Fabric Warehouse sim)     │
                │   legacy/tsql_legacy_mart_arr.sql                  │
                │   • Case-insensitive CI_AS join (hides bad keys)   │
                │   • Unnoticed duplicate subscription (+$50k bug)   │
                │   • T-SQL ISNULL / DATEDIFF / rounding quirks      │
                └─────────────────────────┬──────────────────────────┘
                                          │ snapshot to legacy.mart_account_arr
                                          ▼
┌────────────────────────────────────────────────────────────────────────────┐
│            Target Engine (PostgreSQL 16 / Azure Postgres sim)              │
│                                                                            │
│  raw.* (sources)                                                           │
│    └─► staging (stg_*)      : 1 path per source, collation normalised      │
│          └─► intermediate   : window-function dedup, billing rollup        │
│                └─► marts    : dim_accounts, fct_subscriptions,             │
│                               mart_account_arr (documented & tested)       │
│                                         │                                  │
│                                         ▼                                  │
│           Parity Comparison (dbt-audit-helper + run_parity_comparison.py)  │
│           ──► docs/parity_evidence_latest.md + Product Analyst Sign-off    │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Quickstart ($0 Local Setup)

### Prerequisites
- Docker Desktop (or OrbStack) running
- Python 3.11+

### 1. Create a virtual environment & install tools
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Start PostgreSQL (+ optional T-SQL container)
```bash
# Start PostgreSQL 16 only (fastest, zero ODBC setup):
make up

# Optional: start both PostgreSQL 16 AND Azure SQL Edge (T-SQL, ARM64-compatible):
make up-dual
```

### 3. Configure dbt profile & seed raw + legacy data
```bash
cp dbt_project/profiles.yml.example dbt_project/profiles.yml
make seed
```

### 4. Enforce layer standards, build dbt models, and run tests
```bash
make check-standards
make dbt-deps
make dbt-build
```

### 5. Run end-to-end parity comparison (Legacy T-SQL vs. New Postgres Mart)
```bash
make parity
```
Inspect the generated evidence report at `docs/parity_evidence_latest.md`.

### 6. Prove your tests actually fail when data breaks (Mutation Test)
```bash
make break-test-duplicate   # Injects a real duplicate into raw -> watch dbt test FAIL
make break-test-restore     # Restores clean raw data
```

### 7. Explore interactive lineage & column documentation
```bash
make dbt-docs
```

---

## Intentional T-SQL → PostgreSQL Traps Baked Into This Lab

| # | Trap in Raw / Legacy Data | Behavior on T-SQL (Fabric) | Behavior on PostgreSQL | How This Repo Fixes It |
|---|---|---|---|---|
| 1 | Account codes `'ACME-US '` vs `'acme-us'` | Joins silently (`CI_AS` ignores case & trailing spaces) | **Drops rows on join!** | Normalised once in `stg_*` via `{{ normalize_code(...) }}` |
| 2 | Duplicate active subscription row (`SUB-1003`) | Double-counted (+$50,000 ARR error) | Caught by grain test | Deduplicated transparently with `ROW_NUMBER()` in `int_subscriptions_deduplicated` (not `DISTINCT` in mart!) |
| 3 | Unmatched currency casing (`'usd'`, `'USD '`) | Grouped together | Split into 2 groups | Normalised in `stg_billing__invoices` |
| 4 | Mixed invoice timestamps & decimal division | T-SQL `DATETIME2` / `ROUND` quirks | Strict `TIMESTAMPTZ` & `NUMERIC(18,2)` | Explicit casts in `staging` + documented tolerance in parity report |

---

## Study Guides Included
- [`docs/STUDY_GUIDE_10_DAYS.md`](docs/STUDY_GUIDE_10_DAYS.md) — 10-day sprint checklist, mutation drills, AI review log, and 10-minute interview story template
- [`docs/TSQL_VS_POSTGRES_CHEATSHEET.md`](docs/TSQL_VS_POSTGRES_CHEATSHEET.md) — Practical Fabric Warehouse (T-SQL) vs. Azure PostgreSQL reference
- [`docs/parity_signoff_template.md`](docs/parity_signoff_template.md) — What **"proven"** means before repointing a BI consumer
