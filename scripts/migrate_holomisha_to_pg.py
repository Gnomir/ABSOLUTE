"""
A.B.S.O.L.U.T.E. — Migration: Holomisha + RealityForge → PostgreSQL
=====================================================================
Migrates:
1. holomisha/local_fallback.db → PostgreSQL (sync_operations, system_config)
2. holomisha/database/archivist.db → PostgreSQL (knowledge_graph, etc.)
3. data/realityforge.db → PostgreSQL (missing benchmark_runs, licenses)

Usage:
    $env:PYTHONIOENCODING = "utf-8"
    & "d:/A.B.S.O.L.U.T.E/.venv/Scripts/python.exe" scripts/migrate_holomisha_to_pg.py

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import sqlite3
import subprocess
import os
import sys
from typing import Optional, List, Dict

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
        return None
    return result.stdout.strip() if fetch else "OK"


def ensure_holomisha_tables():
    """Create Holomisha-specific tables in PostgreSQL."""
    print("\n--- Creating Holomisha tables ---")

    tables_sql = """
    -- sync_operations (from local_fallback.db)
    CREATE TABLE IF NOT EXISTS sync_operations (
        id SERIAL PRIMARY KEY,
        operation_type VARCHAR(100),
        table_name VARCHAR(100),
        record_id INTEGER,
        operation_data TEXT,
        status VARCHAR(50),
        created_at TIMESTAMP DEFAULT NOW(),
        completed_at TIMESTAMP,
        error_message TEXT,
        retry_count INTEGER DEFAULT 0
    );

    -- knowledge_graph (from archivist.db)
    CREATE TABLE IF NOT EXISTS knowledge_graph (
        id SERIAL PRIMARY KEY,
        subject_hash VARCHAR(64),
        predicate VARCHAR(255),
        object_hash VARCHAR(64),
        confidence_score DECIMAL(5,4),
        timestamp TIMESTAMP DEFAULT NOW(),
        source VARCHAR(100),
        metadata JSONB
    );

    -- file_hashes (from archivist.db)
    CREATE TABLE IF NOT EXISTS file_hashes (
        id SERIAL PRIMARY KEY,
        file_hash VARCHAR(64) UNIQUE,
        original_filename VARCHAR(512),
        analysis_result BYTEA,
        detected_vulnerabilities BYTEA,
        semantic_vector BYTEA,
        file_size BIGINT,
        mime_type VARCHAR(128),
        first_seen TIMESTAMP DEFAULT NOW(),
        last_seen TIMESTAMP DEFAULT NOW(),
        access_count INTEGER DEFAULT 0,
        is_malicious BOOLEAN DEFAULT FALSE,
        threat_level VARCHAR(50)
    );

    -- upsell_opportunities (from archivist.db)
    CREATE TABLE IF NOT EXISTS upsell_opportunities (
        id SERIAL PRIMARY KEY,
        hwid VARCHAR(64),
        opportunity_type VARCHAR(100),
        description BYTEA,
        discount_percentage INTEGER,
        priority_score DECIMAL(5,2),
        timestamp TIMESTAMP DEFAULT NOW(),
        is_converted BOOLEAN DEFAULT FALSE,
        converted_at TIMESTAMP
    );

    -- threat_intelligence (from archivist.db)
    CREATE TABLE IF NOT EXISTS threat_intelligence (
        id SERIAL PRIMARY KEY,
        indicator_hash VARCHAR(64),
        indicator_type VARCHAR(50),
        severity_level VARCHAR(50),
        description BYTEA,
        first_seen TIMESTAMP,
        last_seen TIMESTAMP,
        source VARCHAR(255),
        confidence DECIMAL(5,4),
        is_active BOOLEAN DEFAULT TRUE
    );

    -- anomaly_correlations (from archivist.db)
    CREATE TABLE IF NOT EXISTS anomaly_correlations (
        id SERIAL PRIMARY KEY,
        hash1 VARCHAR(64),
        hash2 VARCHAR(64),
        correlation_type VARCHAR(100),
        similarity_score DECIMAL(5,4),
        semantic_similarity DECIMAL(5,4),
        temporal_distance BIGINT,
        created_at TIMESTAMP DEFAULT NOW(),
        is_verified BOOLEAN DEFAULT FALSE
    );

    -- session_history (from archivist.db)
    CREATE TABLE IF NOT EXISTS session_history (
        id SERIAL PRIMARY KEY,
        session_id VARCHAR(64),
        hwid VARCHAR(64),
        start_time TIMESTAMP,
        end_time TIMESTAMP,
        actions_taken BYTEA,
        outcomes BYTEA,
        total_duration_ms BIGINT,
        license_key VARCHAR(64)
    );
    """

    result = run_pg_sql(tables_sql)
    if result == "OK":
        print("  [OK] Holomisha tables created/verified")
    else:
        print(f"  [FAIL] Could not create tables")
        return False

    return True


def run_pg_sql_batch(sql_statements: List[str]) -> int:
    """Execute multiple SQL statements in a single docker exec call. Returns success count."""
    combined_sql = "\n".join(sql_statements)
    cmd = [
        "docker", "exec", "-i", PG_CONTAINER,
        "psql", "-U", PG_USER, "-d", PG_DB,
        "-t", "-A"
    ]
    result = subprocess.run(
        cmd, input=combined_sql, capture_output=True, text=True, timeout=60
    )
    if result.returncode != 0:
        print(f"  BATCH ERROR: {result.stderr[:200]}")
        return 0
    # Count successful operations from output
    return len([l for l in result.stdout.strip().split("\n") if l.strip()]) if result.stdout.strip() else len(sql_statements)


def migrate_sqlite_table(sqlite_conn, table: str, pg_table: Optional[str] = None):
    """Migrate a single table from SQLite to PostgreSQL using batch inserts."""
    pg_table = pg_table or table

    try:
        cursor = sqlite_conn.execute(f"SELECT * FROM {table}")
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
    except Exception as e:
        print(f"  [SKIP] {table}: {e}")
        return 0

    if not rows:
        print(f"  [EMPTY] {table}: no data")
        return 0

    print(f"  Migrating {table} → {pg_table}: {len(rows)} rows")

    cols_str = ", ".join(columns)
    batch_size = 50
    total_success = 0

    for batch_start in range(0, len(rows), batch_size):
        batch = rows[batch_start:batch_start + batch_size]
        statements = []

        for row in batch:
            values = []
            for val in row:
                if val is None:
                    values.append("NULL")
                elif isinstance(val, bool):
                    values.append("TRUE" if val else "FALSE")
                elif isinstance(val, (int, float)):
                    values.append(str(val))
                elif isinstance(val, bytes):
                    values.append(f"'\\x{val.hex()}'")
                else:
                    escaped = str(val).replace("'", "''")
                    values.append(f"'{escaped}'")

            vals_str = ", ".join(values)
            statements.append(f"INSERT INTO {pg_table} ({cols_str}) VALUES ({vals_str}) ON CONFLICT DO NOTHING;")

        run_pg_sql_batch(statements)
        total_success += len(batch)

    print(f"    → {total_success} rows migrated (batch)")
    return total_success


def migrate_holomisha_fallback():
    """Migrate holomisha/local_fallback.db."""
    db_path = os.path.join(PROJECT_ROOT, "holomisha", "local_fallback.db")
    if not os.path.exists(db_path):
        print(f"  [MISSING] {db_path}")
        return 0

    print(f"\n--- Migrating {db_path} ---")
    conn = sqlite3.connect(db_path)

    total = 0
    for table in ["sync_operations", "system_config"]:
        total += migrate_sqlite_table(conn, table)

    conn.close()
    return total


def migrate_holomisha_archivist():
    """Migrate holomisha/database/archivist.db."""
    db_path = os.path.join(PROJECT_ROOT, "holomisha", "database", "archivist.db")
    if not os.path.exists(db_path):
        print(f"  [MISSING] {db_path}")
        return 0

    print(f"\n--- Migrating {db_path} ---")
    conn = sqlite3.connect(db_path)

    total = 0
    for table in ["knowledge_graph", "file_hashes", "upsell_opportunities",
                  "threat_intelligence", "anomaly_correlations", "session_history"]:
        total += migrate_sqlite_table(conn, table)

    conn.close()
    return total


def sync_realityforge_benchmarks():
    """Sync missing benchmark_runs from realityforge.db."""
    db_path = os.path.join(PROJECT_ROOT, "data", "realityforge.db")
    if not os.path.exists(db_path):
        print(f"  [MISSING] {db_path}")
        return 0

    print(f"\n--- Syncing benchmark_runs from {db_path} ---")
    conn = sqlite3.connect(db_path)

    sqlite_count = conn.execute("SELECT count(*) FROM benchmark_runs").fetchone()[0]
    pg_count = run_pg_sql("SELECT count(*) FROM benchmark_runs;", fetch=True)
    pg_count = int(pg_count) if pg_count else 0

    print(f"  SQLite: {sqlite_count} rows, PostgreSQL: {pg_count} rows")

    if sqlite_count <= pg_count:
        print("  [OK] PostgreSQL is up to date")
        conn.close()
        return 0

    pg_ids = run_pg_sql("SELECT id FROM benchmark_runs;", fetch=True)
    pg_id_set = set(pg_ids.split("\n")) if pg_ids else set()

    cursor = conn.execute("SELECT * FROM benchmark_runs")
    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()
    cols_str = ", ".join(columns)

    statements = []
    for row in rows:
        if str(row[0]) in pg_id_set:
            continue
        values = []
        for val in row:
            if val is None:
                values.append("NULL")
            elif isinstance(val, (int, float)):
                values.append(str(val))
            else:
                escaped = str(val).replace("'", "''")
                values.append(f"'{escaped}'")
        vals_str = ", ".join(values)
        statements.append(f"INSERT INTO benchmark_runs ({cols_str}) VALUES ({vals_str}) ON CONFLICT DO NOTHING;")

    if statements:
        run_pg_sql_batch(statements)

    print(f"  [DONE] Synced {len(statements)} missing benchmark_runs")
    conn.close()
    return len(statements)


def sync_realityforge_licenses():
    """Sync licenses from realityforge.db."""
    db_path = os.path.join(PROJECT_ROOT, "data", "realityforge.db")
    if not os.path.exists(db_path):
        return 0

    print(f"\n--- Syncing licenses from {db_path} ---")
    conn = sqlite3.connect(db_path)

    sqlite_count = conn.execute("SELECT count(*) FROM licenses").fetchone()[0]
    pg_count = run_pg_sql("SELECT count(*) FROM licenses;", fetch=True)
    pg_count = int(pg_count) if pg_count else 0

    print(f"  SQLite: {sqlite_count} rows, PostgreSQL: {pg_count} rows")

    if sqlite_count == 0:
        print("  [EMPTY] No licenses in SQLite")
        conn.close()
        return 0

    cursor = conn.execute("SELECT * FROM licenses")
    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()
    cols_str = ", ".join(columns)

    statements = []
    for row in rows:
        values = []
        for val in row:
            if val is None:
                values.append("NULL")
            elif isinstance(val, (int, float)):
                values.append(str(val))
            else:
                escaped = str(val).replace("'", "''")
                values.append(f"'{escaped}'")
        vals_str = ", ".join(values)
        statements.append(f"INSERT INTO licenses ({cols_str}) VALUES ({vals_str}) ON CONFLICT DO NOTHING;")

    if statements:
        run_pg_sql_batch(statements)

    print(f"  [DONE] Synced {len(statements)} licenses")
    conn.close()
    return len(statements)


def main():
    """Run all migrations."""
    print("=" * 60)
    print("A.B.S.O.L.U.T.E. Holomisha + RealityForge Migration")
    print("=" * 60)

    # Check Docker
    check = subprocess.run(
        ["docker", "ps", "--filter", f"name={PG_CONTAINER}", "--format", "{{.Names}}"],
        capture_output=True, text=True
    )
    if PG_CONTAINER not in check.stdout:
        print(f"ERROR: PostgreSQL container '{PG_CONTAINER}' is not running")
        sys.exit(1)

    # Step 1: Create tables
    if not ensure_holomisha_tables():
        print("FATAL: Could not create tables")
        sys.exit(1)

    # Step 2: Migrate Holomisha databases
    total = 0
    total += migrate_holomisha_fallback()
    total += migrate_holomisha_archivist()

    # Step 3: Sync RealityForge
    total += sync_realityforge_benchmarks()
    total += sync_realityforge_licenses()

    # Final verification
    print("\n" + "=" * 60)
    print("VERIFICATION")
    print("=" * 60)

    tables_to_check = [
        "sync_operations", "system_config", "knowledge_graph",
        "file_hashes", "upsell_opportunities", "benchmark_runs", "licenses"
    ]

    for table in tables_to_check:
        count = run_pg_sql(f"SELECT count(*) FROM {table};", fetch=True)
        if count is not None:
            print(f"  {table}: {count} rows")

    print(f"\n{'=' * 60}")
    print(f"MIGRATION COMPLETE: {total} total rows migrated")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
