# 10-Day Sprint Study Guide — Analytics Engineering & Migration Parity Prep

Follow this checklist in order. Every day takes ~1.5–2 hours and costs **$0**.

---

## Phase 1: dbt Core & Layer Standards (Days 1–4)

### Day 1 — Local Docker Environment & First Run
- [ ] Start Docker Desktop, create `.venv`, run `pip install -r requirements.txt`.
- [ ] Run `make up`, copy `dbt_project/profiles.yml.example` → `dbt_project/profiles.yml`, run `make seed`.
- [ ] Inspect raw tables directly in `psql` (`docker exec -it migration_lab_postgres psql -U ae_user -d analytics_warehouse`) and notice the messy casing/spaces in `raw.crm_accounts` and duplicate `SUB-1003` in `raw.erp_subscriptions`.

### Day 2 — Deep Dive Into the 4-Layer Architecture
- [ ] Read every model in order: `staging/` → `intermediate/` → `marts/`.
- [ ] Answer out loud:
  1. Why is collation normalised ONLY in `staging` (`macros/normalize_collation.sql`)?
  2. Why is `SUB-1003` NOT deduplicated in `stg_erp__subscriptions`, and why do we use `ROW_NUMBER()` in `int_subscriptions_deduplicated` instead of `SELECT DISTINCT` in `mart_account_arr`?
  3. What does **"one path in per source"** prevent as a team scales?
- [ ] Run `make check-standards` and intentionally break one rule (e.g., call `source()` from an intermediate model) to see the checker catch it, then revert.

### Day 3 — Build & Extend Your Own Domain Model (Hands-On Practice!)
- [ ] Create a brand new mart model on a feature Git branch (`git checkout -b feat/support-sla-mart`):
  - `models/marts/mart_account_support_health.sql` calculating per-account: total tickets, open P1 tickets, average resolution hours (`EXTRACT(EPOCH FROM (resolved_at - opened_at)) / 3600.0`), and a `health_flag` (`at_risk` if open P1 > 0 else `healthy`).
- [ ] Document every column in `models/marts/_mart_models.yml` and add tests (`unique`, `not_null`, `accepted_values`).
- [ ] Run `make check-standards && make dbt-build && make dbt-docs` and inspect your new model in the DAG lineage graph!

### Day 4 — Mutation Testing (Proving Tests Fail When Data Breaks)
- [ ] Run `make break-test-duplicate` → run `make dbt-build` → read the exact test failure output.
- [ ] Trace the error from `mart_account_arr` back to `raw.crm_accounts` using SQL.
- [ ] Run `make break-test-restore`, then repeat with `make break-test-collation`.
- [ ] Run `make break-test-restore` and confirm `make dbt-build` is 100% green.

---

## Phase 2: T-SQL vs. Postgres Migration & Parity (Days 5–7)

### Day 5 — Study T-SQL (Fabric Warehouse) vs. PostgreSQL Differences
- [ ] Study `docs/TSQL_VS_POSTGRES_CHEATSHEET.md`.
- [ ] (Optional dual-engine drill): Run `make up-dual && make seed-dual` and execute `legacy/tsql_legacy_mart_arr.sql` on real T-SQL (`azure-sql-edge`), then try running the same unnormalized join on PostgreSQL to watch rows silently disappear!

### Day 6 — Execute End-to-End Parity Comparison
- [ ] Run `make parity` and read `docs/parity_evidence_latest.md`.
- [ ] Compile `dbt_project/analyses/parity_audit_helper.sql` (`cd dbt_project && dbt compile --profiles-dir . --select parity_audit_helper`) and run the compiled SQL in `psql` to experience `dbt-audit-helper` firsthand.
- [ ] Practice explaining `docs/parity_signoff_template.md` in 2 minutes without looking at notes: **what does "proven" mean?**

### Day 7 — GitHub PR Workflow + AI-Assisted Review Case Study
- [ ] Push this repo to your personal GitHub and open a real Pull Request for your Day 3 branch (`feat/support-sla-mart`) so **GitHub Actions CI** runs automatically!
- [ ] **AI-Assisted Engineering Log (Leverage your Claude Architect Professional cert!):**
  - Use Claude to draft 1 new test or intermediate model, then critically review its SQL.
  - Record at least 2 concrete catches you made during review (e.g., missing `NULLS LAST` in Postgres `ROW_NUMBER()`, missing `TRIM()`, or wrong grain) in a small section of your `README.md` so you can cite a real story for *"You set the task, review the output, and own what lands"*.

---

## Phase 3: Azure Basics, BI & Interview Storytelling (Days 8–10)

### Day 8 — Azure & BI Refresher (2–3 hours, $0)
- [ ] Review conceptual architecture (no paid resources needed):
  - **Microsoft Fabric Warehouse**: OneLake + Delta Parquet tables, T-SQL surface area, distributed columnar execution, no enforced PK/FK constraints.
  - **Azure Database for PostgreSQL (Flexible Server)**: row-store MVCC, B-tree indexes, `EXPLAIN ANALYZE`, SSL (`sslmode=require`), Microsoft Entra ID authentication.
  - **Azure Storage (ADLS Gen2)** & **Entra ID** RBAC basics.
- [ ] Optional $0 BI check: run `docker compose --profile bi up -d` (Metabase on `http://localhost:3000`), connect to `postgres:5432`, and build a 3-chart executive ARR view from `public_marts.mart_account_arr`.

### Day 9 — Prepare Your 10-Minute Project Deep-Dive Story
Prepare a crisp 10-minute walkthrough (using either your **Oracle → Azure Synapse Migration** from FPT OR **this dbt lab**) following the exact 3-part prompt in the JD:
1. **What it was for (2 min):** Business context, who relied on the numbers, why migration/modeling mattered.
2. **What you got wrong (4 min):** Be honest & concrete! (e.g., initially missed a cross-engine collation/type mismatch, or trusted a source PK that actually had renewal duplicates, or ran a row-count check without metric reconciliation).
3. **What you changed (4 min):** How you traced it back to the source (instead of patching symptoms in the mart), added automated tests that actually fail on bad data, and documented parity proof before cutover.

### Day 10 — Mock Interview (6 High-Probability Analytics Engineering Questions)
Practice answering each in 60–90 seconds with concrete examples:
1. *"Walk me through what belongs in staging vs. intermediate vs. mart, and why 'one path in per source' matters."*
2. *"We're moving from Microsoft Fabric Warehouse to Azure PostgreSQL. What breaks silently when you run the same model on both engines?"*
3. *"What does 'proven' mean in a parity comparison? What if the new model differs from the legacy procedure because the legacy query had a bug?"*
4. *"A `unique` test on your mart fails in CI. What are your exact next 5 steps?"*
5. *"A Product Analyst disagrees with your ARR number by 2%. How do you handle the conversation?"*
6. *"You have Claude Architect Professional — how do you use AI in analytics engineering without shipping subtle SQL bugs?"*
