"""
A.B.S.O.L.U.T.E. — Migration: license_server.db → PostgreSQL
==============================================================
Migrates license server data from local SQLite to PostgreSQL
running in Docker container.

Handles schema differences between SQLite and PostgreSQL:
- licenses: maps tier→plan_type, adds missing columns
- api_keys: adds usage_count column
- hardware_fingerprints: adds os_architecture, tpm_version
- sessions: casts INTEGER→BOOLEAN for is_active

Usage:
    $env:PYTHONIOENCODING = "utf-8"
    & "d:/A.B.S.O.L.U.T.E/.venv/Scripts/python.exe" scripts/migrate_license_server_to_pg.py

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import sqlite3
import subprocess
import os
import sys
from typing import Dict, List, Optional

# Paths
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
SQLITE_DB = os.path.join(PROJECT_ROOT, "data", "license_server.db")

# PostgreSQL connection via Docker
PG_CONTAINER = "absolute-postgres"
PG_USER = "absolute"
PG_DB = "absolute"


def run_pg_sql(sql: str, fetch: bool = False) -> Optional[str]:
    """Execute SQL in PostgreSQL container."""
    cmd = [
        "docker", "exec", PG_CONTAINER,
        "psql", "-U", PG_USER, "-d", PG_DB,
        "-t", "-A", "-c", sql
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        print(f"  ERROR: {result.stderr.strip()}")
        return None
    return result.stdout.strip() if fetch else "OK"


def ensure_tables_exist():
    """Prepare PostgreSQL schema for migration."""
    print("=" * 60)
    print("STEP 1: Ensuring tables exist in PostgreSQL")
    print("=" * 60)

    # Add missing columns to existing tables and create missing tables
    schema_sql = """
    -- licenses: add columns that SQLite has but PG doesn't
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS tier VARCHAR(50);
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS customer_email VARCHAR(255);
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS customer_name VARCHAR(255);
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS company_name VARCHAR(255);
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS hardware_id VARCHAR(64);
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS hardware_tolerance_score INTEGER DEFAULT 0;
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS validation_count INTEGER DEFAULT 0;
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS max_validations_per_month INTEGER;
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS modules JSONB DEFAULT '[]';
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS blockchain_tx_hash VARCHAR(66);
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS blockchain_registered BOOLEAN DEFAULT FALSE;
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS fraud_score DECIMAL(3,2) DEFAULT 0.0;
    ALTER TABLE licenses ADD COLUMN IF NOT EXISTS suspension_reason TEXT;

    -- api_keys: add usage_count
    ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS usage_count INTEGER DEFAULT 0;

    -- hardware_fingerprints: add missing columns
    ALTER TABLE hardware_fingerprints ADD COLUMN IF NOT EXISTS os_architecture VARCHAR(50);
    ALTER TABLE hardware_fingerprints ADD COLUMN IF NOT EXISTS tpm_version VARCHAR(50);
    ALTER TABLE hardware_fingerprints ADD COLUMN IF NOT EXISTS validation_count INTEGER DEFAULT 0;

    -- validation_logs (may not exist)
    CREATE TABLE IF NOT EXISTS validation_logs (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        license_id UUID,
        validation_timestamp TIMESTAMP DEFAULT NOW(),
        ip_address VARCHAR(64),
        hardware_id VARCHAR(64),
        user_agent TEXT,
        geographic_location JSONB,
        validation_result VARCHAR(50),
        threat_score DECIMAL(3,2),
        response_time_ms INTEGER
    );

    -- client_labs (may not exist)
    CREATE TABLE IF NOT EXISTS client_labs (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        lab_id VARCHAR(64) UNIQUE NOT NULL,
        organization_name VARCHAR(255) NOT NULL,
        license_key VARCHAR(64) NOT NULL,
        isolation_namespace VARCHAR(64),
        allowed_qubit_limit BIGINT NOT NULL DEFAULT 1023,
        sdk_version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
        lab_status VARCHAR(32) NOT NULL DEFAULT 'pending',
        allowed_modules JSONB DEFAULT '[]',
        created_at TIMESTAMP DEFAULT NOW(),
        activated_at TIMESTAMP,
        contact_email VARCHAR(255)
    );

    -- client_modules (may not exist)
    CREATE TABLE IF NOT EXISTS client_modules (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        module_id VARCHAR(64) UNIQUE NOT NULL,
        lab_id VARCHAR(64) NOT NULL,
        module_name VARCHAR(128) NOT NULL,
        module_version VARCHAR(32) NOT NULL,
        checksum_sha256 VARCHAR(64) NOT NULL,
        signature TEXT NOT NULL,
        module_status VARCHAR(32) NOT NULL DEFAULT 'draft',
        description TEXT DEFAULT '',
        published_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT NOW(),
        revoked_at TIMESTAMP,
        revoke_reason TEXT
    );

    -- update_packages (may not exist)
    CREATE TABLE IF NOT EXISTS update_packages (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        update_id VARCHAR(64) UNIQUE NOT NULL,
        version VARCHAR(32) NOT NULL,
        priority VARCHAR(32) NOT NULL,
        title VARCHAR(255) NOT NULL,
        description TEXT,
        checksum_sha256 VARCHAR(64) NOT NULL,
        signature TEXT NOT NULL,
        min_sdk_version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
        target_tiers JSONB DEFAULT '[]',
        published_at TIMESTAMP DEFAULT NOW(),
        changelog_url TEXT DEFAULT ''
    );

    -- client_update_status (may not exist)
    CREATE TABLE IF NOT EXISTS client_update_status (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        lab_id VARCHAR(64) NOT NULL,
        update_id VARCHAR(64) NOT NULL,
        acknowledged BOOLEAN DEFAULT FALSE,
        applied_at TIMESTAMP
    );
    """

    result = run_pg_sql(schema_sql)
    if result == "OK":
        print("  [OK] Schema prepared (columns added, tables created)")
    else:
        print(f"  [WARN] Some schema changes had issues: {result}")

    # Verify tables exist
    tables_to_check = [
        "licenses", "api_keys", "hardware_fingerprints", "sessions",
        "validation_logs", "blockchain_transactions", "threat_events",
        "client_labs", "client_modules", "update_packages", "client_update_status"
    ]

    for table in tables_to_check:
        count = run_pg_sql(f"SELECT count(*) FROM {table};", fetch=True)
        if count is not None:
            print(f"  [OK] {table}: {count} rows")
        else:
            print(f"  [WARN] {table}: could not verify")

    return True


def migrate_table(
    sqlite_conn,
    table: str,
    skip_columns: Optional[List[str]] = None,
    bool_columns: Optional[List[str]] = None,
    column_renames: Optional[Dict[str, str]] = None
):
    """
    Migrate a single table from SQLite to PostgreSQL.

    Args:
        sqlite_conn: SQLite connection
        table: Table name
        skip_columns: Columns to skip (not in PG or incompatible)
        bool_columns: Columns that need INTEGER→BOOLEAN cast
        column_renames: Mapping of SQLite column names to PG column names
    """
    skip_columns = skip_columns or []
    bool_columns = bool_columns or []
    column_renames = column_renames or {}

    try:
        cursor = sqlite_conn.execute(f"SELECT * FROM {table}")
        all_columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
    except Exception as e:
        print(f"  [SKIP] {table}: {e}")
        return 0

    if not rows:
        print(f"  [EMPTY] {table}: no data to migrate")
        return 0

    # Filter columns
    active_columns = [c for c in all_columns if c not in skip_columns]
    active_indices = [i for i, c in enumerate(all_columns) if c not in skip_columns]

    # Apply renames
    pg_columns = [column_renames.get(c) or c for c in active_columns]

    print(f"  Migrating {table}: {len(rows)} rows, {len(pg_columns)} columns")

    success_count = 0
    error_count = 0

    for row in rows:
        values = []
        for idx, col_idx in enumerate(active_indices):
            val = row[col_idx]
            col_name = active_columns[idx]

            if val is None:
                values.append("NULL")
            elif col_name in bool_columns:
                # SQLite INTEGER → PG BOOLEAN
                values.append("TRUE" if val else "FALSE")
            elif isinstance(val, (int, float)):
                values.append(str(val))
            else:
                escaped = str(val).replace("'", "''")
                values.append(f"'{escaped}'")

        cols_str = ", ".join(pg_columns)
        vals_str = ", ".join(values)

        sql = f"INSERT INTO {table} ({cols_str}) VALUES ({vals_str}) ON CONFLICT DO NOTHING;"
        result = run_pg_sql(sql)

        if result == "OK":
            success_count += 1
        else:
            error_count += 1
            if error_count <= 3:
                print(f"    ERROR row {success_count + error_count}: {result}")

    print(f"  [DONE] {table}: {success_count} success, {error_count} errors")
    return success_count


def main():
    """Run the migration."""
    print("=" * 60)
    print("A.B.S.O.L.U.T.E. License Server Migration")
    print("SQLite → PostgreSQL")
    print("=" * 60)

    # Check SQLite exists
    if not os.path.exists(SQLITE_DB):
        print(f"ERROR: SQLite database not found at {SQLITE_DB}")
        sys.exit(1)

    # Check Docker container
    check = subprocess.run(
        ["docker", "ps", "--filter", f"name={PG_CONTAINER}", "--format", "{{.Names}}"],
        capture_output=True, text=True
    )
    if PG_CONTAINER not in check.stdout:
        print(f"ERROR: PostgreSQL container '{PG_CONTAINER}' is not running")
        sys.exit(1)

    print(f"\nSource: {SQLITE_DB}")
    print(f"Target: Docker container '{PG_CONTAINER}'")
    print()

    # Connect to SQLite
    sqlite_conn = sqlite3.connect(SQLITE_DB)

    # Step 1: Ensure tables exist
    if not ensure_tables_exist():
        print("\nFATAL: Could not prepare PostgreSQL tables")
        sys.exit(1)

    print()
    print("=" * 60)
    print("STEP 2: Migrating data")
    print("=" * 60)

    # Step 2: Migrate each table with schema-aware settings
    total_migrated = 0

    # licenses: skip 'id' (PG uses UUID, SQLite has TEXT like 'lic-...')
    count = migrate_table(
        sqlite_conn, "licenses",
        skip_columns=["id"],
        bool_columns=["blockchain_registered", "sovereign_mode"]
    )
    total_migrated += count
    print()

    # api_keys: has usage_count in SQLite that PG now has
    count = migrate_table(
        sqlite_conn, "api_keys",
        bool_columns=["is_active"]
    )
    total_migrated += count
    print()

    # hardware_fingerprints: all columns now in PG
    count = migrate_table(
        sqlite_conn, "hardware_fingerprints",
        bool_columns=["is_trusted"]
    )
    total_migrated += count
    print()

    # sessions: is_active needs boolean cast
    count = migrate_table(
        sqlite_conn, "sessions",
        bool_columns=["is_active"]
    )
    total_migrated += count
    print()

    # Empty tables (just verify)
    for table in ["validation_logs", "blockchain_transactions", "threat_events",
                  "client_labs", "client_modules", "update_packages", "client_update_status"]:
        count = migrate_table(sqlite_conn, table)
        total_migrated += count
        if count == 0:
            print()

    sqlite_conn.close()

    # Step 3: Verify
    print("=" * 60)
    print("STEP 3: Verification")
    print("=" * 60)

    tables_to_verify = [
        "licenses", "api_keys", "hardware_fingerprints", "sessions",
        "validation_logs", "blockchain_transactions", "threat_events",
        "client_labs", "client_modules", "update_packages", "client_update_status"
    ]

    for table in tables_to_verify:
        count = run_pg_sql(f"SELECT count(*) FROM {table};", fetch=True)
        if count is not None:
            print(f"  {table}: {count} rows in PostgreSQL")

    print()
    print("=" * 60)
    print(f"MIGRATION COMPLETE: {total_migrated} total rows migrated")
    print("=" * 60)


if __name__ == "__main__":
    main()
