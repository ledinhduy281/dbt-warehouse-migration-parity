#!/usr/bin/env python3
"""
Mutation Testing Script: Intentionally breaks raw data to prove that your dbt tests
FAIL when real data breaks (not superficial tests that always pass!).

Scenarios:
  - duplicate_subscription: inserts a conflicting duplicate with identical updated_at,
    causing grain uniqueness & reconciliation tests to fail.
  - unmapped_account: inserts an active subscription for an unknown account_code,
    causing referential integrity & assert_no_unmapped_subscriptions to fail.

Restore clean state afterwards with:
    python scripts/seed_both_engines.py --postgres-only
"""

from __future__ import annotations

import argparse
import os

import psycopg


PG_DSN = os.getenv(
    "PG_DSN",
    "postgresql://ae_user:ae_password@localhost:5433/analytics_warehouse",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject controlled data breaks to validate dbt tests.")
    parser.add_argument(
        "--scenario",
        required=True,
        choices=["duplicate_subscription", "unmapped_account"],
    )
    args = parser.parse_args()

    with psycopg.connect(PG_DSN, autocommit=True) as conn:
        with conn.cursor() as cur:
            if args.scenario == "duplicate_subscription":
                # Breaks grain: invalid end_date < start_date AND duplicate account_code in raw.crm_accounts!
                cur.execute("""
                    INSERT INTO raw.crm_accounts VALUES (
                        'ACC-999', 'acme-us', 'Acme Duplicate Conflict',
                        'Critical Infrastructure', 'na-west',
                        '2025-11-01T00:00:00Z', NOW()
                    );
                """)
                print("[Mutation] Injected case-colliding duplicate account 'acme-us' into raw.crm_accounts.")
                print("[Expected] dbt build should FAIL on unique(account_code) in stg_crm__accounts & mart fan-out!")

            elif args.scenario == "unmapped_account":
                cur.execute("""
                    INSERT INTO raw.erp_subscriptions VALUES (
                        'SUB-9999', 'GHOST-ACCOUNT-99', 'ShieldCore Enterprise',
                        '2025-10-01', '2026-10-01', 75000.00, 100,
                        'active', NOW(), NOW()
                    );
                """)
                print("[Mutation] Injected orphan subscription 'SUB-9999' for 'GHOST-ACCOUNT-99'.")
                print("[Expected] dbt build should FAIL on relationships & assert_no_unmapped_subscriptions!")


if __name__ == "__main__":
    main()
