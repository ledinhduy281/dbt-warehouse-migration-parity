# T-SQL (Microsoft Fabric Warehouse) vs. PostgreSQL (Azure Database for PostgreSQL) Cheat Sheet

Practical differences that break queries silently when migrating dbt models from **Microsoft Fabric Warehouse (T-SQL)** to **PostgreSQL**.

| # | Area | T-SQL / Fabric Warehouse | PostgreSQL | How to Prevent Bugs in dbt |
|---|---|---|---|---|
| 1 | **Collation & Case Sensitivity** | Default `CI_AS` is **case-insensitive**: `'acme'` = `'ACME'`. | Default `en_US.utf8` / `C` is **case-sensitive**: `'acme' != 'ACME'`! | **Normalise once in `staging`** using `UPPER(TRIM(...))` for keys/codes and `LOWER(TRIM(...))` for enums. |
| 2 | **Trailing Spaces** | `'US-01' = 'US-01 '` evaluates to **TRUE**! | `'US-01' = 'US-01 '` evaluates to **FALSE**! | Always apply `TRIM(...)` in `staging` on string keys and filter columns. |
| 3 | **NULL Handling in Joins & Coalesce** | `ISNULL(a, b)` takes type of `a` (can truncate `b`!). | `ISNULL` does not exist; use ANSI `COALESCE(a, b)`. | Use ANSI `COALESCE()` everywhere. |
| 4 | **NULL Sorting Order** | `ORDER BY col ASC` puts `NULL`s **FIRST**. | `ORDER BY col ASC` puts `NULL`s **LAST** (and `DESC` puts `NULL`s **FIRST**!). | **CRITICAL for `ROW_NUMBER()`!** Always write explicit `NULLS LAST` in window functions! |
| 5 | **Row Limiting** | `SELECT TOP 10 ...` | `SELECT ... LIMIT 10` | Always use `LIMIT` in Postgres. |
| 6 | **String Concatenation** | `'a' + 'b'` (returns `NULL` if either side is `NULL`). | `'a' || 'b'` or `CONCAT('a', 'b')` (`CONCAT` treats `NULL` as `''`). | Prefer `CONCAT()` or explicit `COALESCE`. |
| 7 | **Date Arithmetic** | `DATEADD(day, 7, dt)`, `DATEDIFF(day, d1, d2)` | `dt + INTERVAL '7 days'`, `(d2 - d1)` for `DATE` or `EXTRACT(EPOCH FROM ...)` for `TIMESTAMP` | Encapsulate date math in dbt macros or `dbt_utils` (`dbt.dateadd`, `dbt.datediff`). |
| 8 | **Timestamps & Timezones** | `DATETIME2` (no timezone) / `DATETIMEOFFSET` | `TIMESTAMPTZ` (stored in UTC, displayed in session TZ) | Cast all event timestamps to `TIMESTAMPTZ` (UTC) in `staging`. |
| 9 | **Booleans** | `BIT` (`0` / `1`), cannot write `WHERE flag` without `= 1`. | Native `BOOLEAN` (`true` / `false`). | Cast to `BOOLEAN` in `staging` and use `is true` / `is false`. |
| 10 | **Integer Division & Rounding** | `1 / 2 = 0`; `ROUND(2.5, 0) = 3` (half away from zero). | `1 / 2 = 0`; `NUMERIC` `ROUND(2.5) = 3`, but `DOUBLE PRECISION` uses **banker's rounding** (`ROUND(2.5::float8) = 2`)! | Always cast financial metrics to `NUMERIC(18, 2)` — never `FLOAT`/`DOUBLE`! |
| 11 | **Type Casting & Safe Cast** | `TRY_CAST(x AS INT)` returns `NULL` on error. | No native `TRY_CAST`! Invalid cast raises an exception. | Validate patterns with regex (`CASE WHEN x ~ '^[0-9]+$' THEN x::int END`) in `staging`. |
| 12 | **Storage & Performance** | Columnar Delta/Parquet distributed engine; no B-tree indexes. | Row-store MVCC; needs **B-tree indexes**, `ANALYZE`, `VACUUM`, and `EXPLAIN ANALYZE` checks on large marts. | Add `post-hook` indexes on mart PK/FK columns in Postgres when tables grow large. |

---

## Quick Debugging Checklist When Fabric vs. Postgres Numbers Differ

When the same SQL logic produces different numbers across both engines, check in this exact order:
1. **Row count diff** → Check **collation/trailing spaces** on `JOIN` keys and `WHERE` string filters first (most common cause!).
2. **`ROW_NUMBER()` picking a different row** → Check **`NULLS FIRST` vs `NULLS LAST`** and tie-breaking columns in `ORDER BY`.
3. **Slight cent-level metric drift (`0.01`)** → Check `FLOAT` vs `NUMERIC`, division truncation, and `ROUND()` semantics.
4. **Date boundary off by 1 day** → Check `DATETIME2` vs `TIMESTAMPTZ` timezone conversion when casting timestamps to dates (`::date`).
5. **True legacy bug** → Check whether the legacy query lacked deduplication (like `SUB-1003` in this lab!) or silently dropped NULLs.
