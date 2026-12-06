#!/usr/bin/env python3
"""
End-to-End Parity Comparison: Legacy T-SQL Report vs. New PostgreSQL dbt Mart.

Checks:
  1. Row count parity
  2. Primary key set diff (missing / extra account_code)
  3. Aggregate metric reconciliation (total ARR, net invoiced USD, active sub count, open tickets)
  4. Row-by-row, column-by-column value comparison
  5. Writes Markdown evidence report to docs/parity_evidence_latest.md
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


PG_DSN = os.getenv(
    "PG_DSN",
    "postgresql://ae_user:ae_password@localhost:5433/analytics_warehouse",
)
LEGACY_TABLE = "legacy.mart_account_arr"
NEW_TABLE = "public_marts.mart_account_arr"
COMPARE_COLUMNS = [
    "account_name",
    "sector",
    "active_subscription_count",
    "total_arr_usd",
    "total_net_invoiced_usd",
    "open_ticket_count",
]
NUMERIC_METRICS = [
    "active_subscription_count",
    "total_arr_usd",
    "total_net_invoiced_usd",
    "open_ticket_count",
]


def fetch_by_pk(conn: psycopg.Connection, table: str) -> dict[str, dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"SELECT * FROM {table} ORDER BY account_code;")
        return {row["account_code"]: row for row in cur.fetchall()}


def main() -> None:
    with psycopg.connect(PG_DSN) as conn:
        legacy_rows = fetch_by_pk(conn, LEGACY_TABLE)
        new_rows = fetch_by_pk(conn, NEW_TABLE)

    legacy_keys = set(legacy_rows.keys())
    new_keys = set(new_rows.keys())
    missing_in_new = sorted(legacy_keys - new_keys)
    extra_in_new = sorted(new_keys - legacy_keys)
    common_keys = sorted(legacy_keys & new_keys)

    # Metric-level totals
    metric_diffs = []
    for metric in NUMERIC_METRICS:
        leg_sum = sum(Decimal(str(r[metric])) for r in legacy_rows.values())
        new_sum = sum(Decimal(str(r[metric])) for r in new_rows.values())
        delta = new_sum - leg_sum
        metric_diffs.append((metric, leg_sum, new_sum, delta))

    # Row & column-level diffs
    cell_diffs = []
    exact_match_rows = 0
    for pk in common_keys:
        row_has_diff = False
        for col in COMPARE_COLUMNS:
            lv = legacy_rows[pk][col]
            nv = new_rows[pk][col]
            if lv != nv:
                row_has_diff = True
                cell_diffs.append((pk, col, lv, nv))
        if not row_has_diff:
            exact_match_rows += 1

    match_pct = (exact_match_rows / len(common_keys) * 100.0) if common_keys else 0.0
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines = [
        "# Parity Comparison Evidence Report",
        "",
        f"- **Generated:** {now_str}",
        f"- **Legacy Relation (T-SQL baseline):** `{LEGACY_TABLE}`",
        f"- **Target Relation (PostgreSQL dbt mart):** `{NEW_TABLE}`",
        "",
        "## 1. Row Count & Primary Key Parity",
        "",
        "| Check | Legacy | New dbt Mart | Status |",
        "|---|---:|---:|---|",
        f"| Row Count | {len(legacy_rows)} | {len(new_rows)} | {'PASS' if len(legacy_rows) == len(new_rows) else 'DIFF'} |",
        f"| Missing PKs in New | — | {len(missing_in_new)} | {'PASS' if not missing_in_new else 'FAIL'} |",
        f"| Extra PKs in New | — | {len(extra_in_new)} | {'PASS' if not extra_in_new else 'FAIL'} |",
        f"| Exact Row Match Rate | — | {exact_match_rows}/{len(common_keys)} ({match_pct:.1f}%) | {'EXACT' if exact_match_rows == len(common_keys) else 'INVESTIGATE'} |",
        "",
        "## 2. Aggregate Metric Reconciliation",
        "",
        "| Metric | Legacy Sum | New dbt Mart Sum | Delta (New - Legacy) |",
        "|---|---:|---:|---:|",
    ]
    for metric, leg_sum, new_sum, delta in metric_diffs:
        lines.append(f"| `{metric}` | {leg_sum} | {new_sum} | {delta:+} |")

    lines.extend([
        "",
        "## 3. Row-Level Value Discrepancies",
        "",
    ])
    if not cell_diffs:
        lines.append("No row-level discrepancies detected. 100% value parity achieved.")
    else:
        lines.extend([
            "| `account_code` | Column | Legacy Value | New dbt Mart Value |",
            "|---|---|---:|---:|",
        ])
        for pk, col, lv, nv in cell_diffs:
            lines.append(f"| `{pk}` | `{col}` | `{lv}` | `{nv}` |")

    lines.extend([
        "",
        "## 4. Analyst Investigation Notes (What 'Proven' Means)",
        "",
        "- **Expected Discrepancy Check:** Investigate `ACME-US` (`active_subscription_count`: 3 -> 2, `total_arr_usd`: 220000.00 -> 170000.00).",
        "  - **Root Cause:** `raw.erp_subscriptions` contains 2 ingested snapshots of `SUB-1003` ($50,000 ARR). The legacy T-SQL query lacked deduplication and double-counted `SUB-1003`.",
        "  - **Resolution:** `int_subscriptions_deduplicated` keeps the latest record per `subscription_id` ordered by `updated_at DESC`.",
        "  - **Cutover Gate:** This model is considered **PROVEN** only after the Product Analyst confirms in writing that `ACME-US` true ARR is `$170,000.00` (not `$220,000.00`), while all other accounts match 100%.",
        "",
    ])

    report = "\n".join(lines)
    out_path = Path(__file__).resolve().parent.parent / "docs" / "parity_evidence_latest.md"
    out_path.write_text(report, encoding="utf-8")

    print(report)
    print(f"\n[Parity] Report written to: {out_path}")


if __name__ == "__main__":
    main()
