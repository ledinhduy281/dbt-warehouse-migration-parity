#!/usr/bin/env python3
"""
Seed identical B2B Cybersecurity SaaS raw datasets into PostgreSQL (and optionally
Azure SQL Edge / T-SQL) plus populate `legacy.mart_account_arr` so you can run
end-to-end parity comparisons immediately.

Usage:
    python scripts/seed_both_engines.py --postgres-only
    python scripts/seed_both_engines.py --with-tsql
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import psycopg


PG_DSN = os.getenv(
    "PG_DSN",
    "postgresql://ae_user:ae_password@localhost:5433/analytics_warehouse",
)

NOW_UTC = datetime.now(timezone.utc).replace(microsecond=0)
RECENT_TS = (NOW_UTC - timedelta(hours=2)).isoformat()
OLDER_TS = (NOW_UTC - timedelta(hours=6)).isoformat()


# ---------------------------------------------------------------------------
# RAW SAMPLE DATA (with realistic T-SQL -> PostgreSQL traps baked in)
# ---------------------------------------------------------------------------
RAW_CRM_ACCOUNTS = [
    # (account_id, account_code, account_name, sector, region, created_at, _loaded_at)
    ("ACC-001", "ACME-US ", "Acme Critical Energy", "Critical Infrastructure", "na-west ", "2024-01-15T08:00:00Z", RECENT_TS),
    ("ACC-002", "gov-sec-02", "Federal Cyber Defense Agency", "Public Sector", "NA-EAST", "2024-03-20T09:30:00Z", RECENT_TS),
    ("ACC-003", "FINBANK-EU", "Nordic Reserve Bank", "Financial Services", "eu-north", "2024-06-01T11:00:00Z", RECENT_TS),
    ("ACC-004", "OT-GRID-04", "Pacific Power Grid Corp", "Critical Infrastructure", "APAC", "2024-09-10T04:15:00Z", RECENT_TS),
    ("ACC-005", "HEALTH-05", "Meridian Hospital Network", "Healthcare", "na-central", "2025-01-05T14:00:00Z", RECENT_TS),
]

RAW_ERP_SUBSCRIPTIONS = [
    # (subscription_id, account_code, product_line, start_date, end_date, annual_contract_value, seat_count, status, updated_at, _loaded_at)
    # Trap 1: 'acme-us' vs 'ACME-US ' in crm_accounts (case + trailing space!)
    ("SUB-1001", "acme-us", "ShieldCore Enterprise", "2025-01-01", "2026-01-01", "120000.00", 500, "Active", "2025-01-02T10:00:00Z", RECENT_TS),
    # Trap 2: DUPLICATE subscription row (same subscription_id ingested twice after renewal amendment).
    # Legacy T-SQL sums BOTH rows (+$50,000 inflation!). dbt intermediate deduplicates by updated_at!
    ("SUB-1003", "ACME-US", "Endpoint Kiosk Guard", "2025-06-01", "2026-06-01", "50000.00", 120, "ACTIVE ", "2025-06-01T08:00:00Z", OLDER_TS),
    ("SUB-1003", "ACME-US", "Endpoint Kiosk Guard", "2025-06-01", "2026-06-01", "50000.00", 150, "active", "2025-06-05T12:30:00Z", RECENT_TS),
    # Trap 1 again: 'GOV-SEC-02 ' vs 'gov-sec-02' in crm_accounts
    ("SUB-1004", "GOV-SEC-02 ", "OT Network Sentinel", "2025-02-01", "2027-02-01", "250000.00", 1000, "Active", "2025-02-01T09:00:00Z", RECENT_TS),
    ("SUB-1005", "finbank-eu", "ShieldCore Enterprise", "2025-04-01", "2026-04-01", "95000.00", 300, "ACTIVE", "2025-04-02T07:00:00Z", RECENT_TS),
    ("SUB-1006", "FINBANK-EU", "Mail Gateway Protect", "2024-04-01", "2025-03-31", "30000.00", 300, "churned", "2025-04-01T00:00:00Z", RECENT_TS),
    ("SUB-1007", "ot-grid-04", "OT Network Sentinel", "2025-07-01", "2026-07-01", "180000.00", 800, "active ", "2025-07-01T06:00:00Z", RECENT_TS),
    # Account HEALTH-05 intentionally has 0 active subscriptions (tests LEFT JOIN / COALESCE parity)
]

RAW_BILLING_INVOICES = [
    # (invoice_id, account_code, subscription_id, amount_usd, discount_pct, currency_code, invoice_status, invoice_date, paid_at, _loaded_at)
    ("INV-5001", "acme-us", "SUB-1001", "120000.0000", "10.00", "usd ", "PAID", "2025-01-05", "2025-01-20T16:45:00Z", RECENT_TS),
    ("INV-5002", "ACME-US ", "SUB-1003", "50000.0000", "0.00", "USD", "paid", "2025-06-05", "2025-06-15T11:20:00Z", RECENT_TS),
    ("INV-5003", "GOV-SEC-02", "SUB-1004", "250000.0000", "5.00", "USD", "Paid ", "2025-02-10", "2025-02-28T18:00:00Z", RECENT_TS),
    ("INV-5004", "finbank-eu", "SUB-1005", "95000.0000", "7.50", "Usd", "paid", "2025-04-03", "2025-04-18T09:10:00Z", RECENT_TS),
    ("INV-5005", "OT-GRID-04", "SUB-1007", "180000.0000", None, "USD", "open", "2025-07-02", None, RECENT_TS),
]

RAW_SUPPORT_TICKETS = [
    # (ticket_id, account_code, severity, ticket_status, opened_at, resolved_at, _loaded_at)
    ("TKT-9001", "acme-us ", "P1", "OPEN", "2025-11-01T10:00:00Z", None, RECENT_TS),
    ("TKT-9002", "ACME-US", "P2", "closed", "2025-10-12T08:00:00Z", "2025-10-13T14:00:00Z", RECENT_TS),
    ("TKT-9003", "gov-sec-02", "P1", "open ", "2025-11-10T15:30:00Z", None, RECENT_TS),
    ("TKT-9004", "GOV-SEC-02", "P3", "open", "2025-11-15T12:00:00Z", None, RECENT_TS),
    ("TKT-9005", "ot-grid-04", "P2", "Closed", "2025-09-01T07:00:00Z", "2025-09-02T09:00:00Z", RECENT_TS),
]


def seed_postgres() -> None:
    print(f"[Postgres] Connecting to {PG_DSN} ...")
    with psycopg.connect(PG_DSN, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS raw;")
            cur.execute("CREATE SCHEMA IF NOT EXISTS legacy;")

            # Drop and recreate raw tables cleanly
            cur.execute("""
                DROP TABLE IF EXISTS raw.crm_accounts CASCADE;
                DROP TABLE IF EXISTS raw.erp_subscriptions CASCADE;
                DROP TABLE IF EXISTS raw.billing_invoices CASCADE;
                DROP TABLE IF EXISTS raw.support_tickets CASCADE;
                DROP TABLE IF EXISTS legacy.mart_account_arr CASCADE;

                CREATE TABLE raw.crm_accounts (
                    account_id TEXT,
                    account_code TEXT,
                    account_name TEXT,
                    sector TEXT,
                    region TEXT,
                    created_at TIMESTAMPTZ,
                    _loaded_at TIMESTAMPTZ
                );

                CREATE TABLE raw.erp_subscriptions (
                    subscription_id TEXT,
                    account_code TEXT,
                    product_line TEXT,
                    start_date DATE,
                    end_date DATE,
                    annual_contract_value NUMERIC(18, 2),
                    seat_count INTEGER,
                    status TEXT,
                    updated_at TIMESTAMPTZ,
                    _loaded_at TIMESTAMPTZ
                );

                CREATE TABLE raw.billing_invoices (
                    invoice_id TEXT,
                    account_code TEXT,
                    subscription_id TEXT,
                    amount_usd NUMERIC(18, 4),
                    discount_pct NUMERIC(5, 2),
                    currency_code TEXT,
                    invoice_status TEXT,
                    invoice_date DATE,
                    paid_at TIMESTAMPTZ,
                    _loaded_at TIMESTAMPTZ
                );

                CREATE TABLE raw.support_tickets (
                    ticket_id TEXT,
                    account_code TEXT,
                    severity TEXT,
                    ticket_status TEXT,
                    opened_at TIMESTAMPTZ,
                    resolved_at TIMESTAMPTZ,
                    _loaded_at TIMESTAMPTZ
                );
            """)

            cur.executemany(
                "INSERT INTO raw.crm_accounts VALUES (%s, %s, %s, %s, %s, %s, %s);",
                RAW_CRM_ACCOUNTS,
            )
            cur.executemany(
                "INSERT INTO raw.erp_subscriptions VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);",
                RAW_ERP_SUBSCRIPTIONS,
            )
            cur.executemany(
                "INSERT INTO raw.billing_invoices VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);",
                RAW_BILLING_INVOICES,
            )
            cur.executemany(
                "INSERT INTO raw.support_tickets VALUES (%s, %s, %s, %s, %s, %s, %s);",
                RAW_SUPPORT_TICKETS,
            )

            # Populate legacy.mart_account_arr reproducing exact T-SQL CI_AS behavior
            # (case-insensitive + trailing-space-insensitive joins, AND keeping the legacy duplicate bug!)
            cur.execute("""
                CREATE TABLE legacy.mart_account_arr AS
                SELECT
                    UPPER(TRIM(a.account_code)) AS account_code,
                    a.account_name,
                    a.sector,
                    COALESCE(sub.active_subscription_count, 0)::INTEGER AS active_subscription_count,
                    COALESCE(sub.total_arr_usd, 0.00)::NUMERIC(18, 2) AS total_arr_usd,
                    COALESCE(inv.total_net_invoiced_usd, 0.00)::NUMERIC(18, 2) AS total_net_invoiced_usd,
                    COALESCE(tkt.open_ticket_count, 0)::INTEGER AS open_ticket_count
                FROM raw.crm_accounts AS a
                LEFT JOIN (
                    -- Legacy T-SQL bug: does NOT deduplicate SUB-1003!
                    SELECT
                        UPPER(TRIM(account_code)) AS norm_code,
                        COUNT(*) AS active_subscription_count,
                        SUM(annual_contract_value)::NUMERIC(18, 2) AS total_arr_usd
                    FROM raw.erp_subscriptions
                    WHERE LOWER(TRIM(status)) = 'active'
                    GROUP BY UPPER(TRIM(account_code))
                ) AS sub
                    ON UPPER(TRIM(a.account_code)) = sub.norm_code
                LEFT JOIN (
                    SELECT
                        UPPER(TRIM(account_code)) AS norm_code,
                        SUM(ROUND(amount_usd * (1.0 - COALESCE(discount_pct, 0) / 100.0), 2))::NUMERIC(18, 2) AS total_net_invoiced_usd
                    FROM raw.billing_invoices
                    WHERE LOWER(TRIM(invoice_status)) = 'paid'
                    GROUP BY UPPER(TRIM(account_code))
                ) AS inv
                    ON UPPER(TRIM(a.account_code)) = inv.norm_code
                LEFT JOIN (
                    SELECT
                        UPPER(TRIM(account_code)) AS norm_code,
                        COUNT(*) AS open_ticket_count
                    FROM raw.support_tickets
                    WHERE LOWER(TRIM(ticket_status)) = 'open'
                    GROUP BY UPPER(TRIM(account_code))
                ) AS tkt
                    ON UPPER(TRIM(a.account_code)) = tkt.norm_code;
            """)

    print("[Postgres] Seeded raw.* (4 tables) and legacy.mart_account_arr successfully.")


def seed_tsql_container() -> None:
    """Optional: seed the exact same raw tables into running Azure SQL Edge container."""
    print("[T-SQL] Checking running container migration_lab_tsql ...")
    check = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", "migration_lab_tsql"],
        capture_output=True,
        text=True,
    )
    if check.returncode != 0 or check.stdout.strip() != "true":
        print(
            "[T-SQL] Container 'migration_lab_tsql' is not running. "
            "Start it with `make up-dual`, or run with `--postgres-only`.",
            file=sys.stderr,
        )
        sys.exit(1)

    tsql_ddl = """
    IF OBJECT_ID('raw_crm_accounts', 'U') IS NOT NULL DROP TABLE raw_crm_accounts;
    IF OBJECT_ID('raw_erp_subscriptions', 'U') IS NOT NULL DROP TABLE raw_erp_subscriptions;
    IF OBJECT_ID('raw_billing_invoices', 'U') IS NOT NULL DROP TABLE raw_billing_invoices;
    IF OBJECT_ID('raw_support_tickets', 'U') IS NOT NULL DROP TABLE raw_support_tickets;

    CREATE TABLE raw_crm_accounts (
        account_id NVARCHAR(50), account_code NVARCHAR(50), account_name NVARCHAR(150),
        sector NVARCHAR(100), region NVARCHAR(50), created_at DATETIME2, _loaded_at DATETIME2
    );
    CREATE TABLE raw_erp_subscriptions (
        subscription_id NVARCHAR(50), account_code NVARCHAR(50), product_line NVARCHAR(100),
        start_date DATE, end_date DATE, annual_contract_value DECIMAL(18,2), seat_count INT,
        status NVARCHAR(30), updated_at DATETIME2, _loaded_at DATETIME2
    );
    CREATE TABLE raw_billing_invoices (
        invoice_id NVARCHAR(50), account_code NVARCHAR(50), subscription_id NVARCHAR(50),
        amount_usd DECIMAL(18,4), discount_pct DECIMAL(5,2), currency_code NVARCHAR(10),
        invoice_status NVARCHAR(30), invoice_date DATE, paid_at DATETIME2, _loaded_at DATETIME2
    );
    CREATE TABLE raw_support_tickets (
        ticket_id NVARCHAR(50), account_code NVARCHAR(50), severity NVARCHAR(10),
        ticket_status NVARCHAR(30), opened_at DATETIME2, resolved_at DATETIME2, _loaded_at DATETIME2
    );
    """

    def sql_val(v):
        if v is None:
            return "NULL"
        if isinstance(v, (int, float)):
            return str(v)
        escaped = str(v).replace("'", "''").replace("Z", "")
        return f"N'{escaped}'"

    inserts = []
    for row in RAW_CRM_ACCOUNTS:
        inserts.append(f"INSERT INTO raw_crm_accounts VALUES ({', '.join(sql_val(x) for x in row)});")
    for row in RAW_ERP_SUBSCRIPTIONS:
        inserts.append(f"INSERT INTO raw_erp_subscriptions VALUES ({', '.join(sql_val(x) for x in row)});")
    for row in RAW_BILLING_INVOICES:
        inserts.append(f"INSERT INTO raw_billing_invoices VALUES ({', '.join(sql_val(x) for x in row)});")
    for row in RAW_SUPPORT_TICKETS:
        inserts.append(f"INSERT INTO raw_support_tickets VALUES ({', '.join(sql_val(x) for x in row)});")

    full_script = tsql_ddl + "\n".join(inserts)
    result = subprocess.run(
        [
            "docker", "exec", "-i", "migration_lab_tsql",
            "/opt/mssql-tools/bin/sqlcmd", "-S", "localhost", "-U", "sa", "-P", "StrongPassword123!",
        ],
        input=full_script,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print("[T-SQL] Note: sqlcmd path may vary in azure-sql-edge; stderr:", result.stderr)
    else:
        print("[T-SQL] Seeded raw tables inside migration_lab_tsql. You can now run legacy/tsql_legacy_mart_arr.sql directly!")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed dbt warehouse migration lab datasets.")
    parser.add_argument("--postgres-only", action="store_true", help="Seed PostgreSQL only (default).")
    parser.add_argument("--with-tsql", action="store_true", help="Seed both PostgreSQL and Azure SQL Edge.")
    args = parser.parse_args()

    seed_postgres()
    if args.with_tsql:
        seed_tsql_container()


if __name__ == "__main__":
    main()
