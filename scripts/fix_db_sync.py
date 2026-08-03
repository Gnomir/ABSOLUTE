"""
A.B.S.O.L.U.T.E. — Targeted DB Sync Fix
=========================================
Fixes schema mismatches between SQLite and PostgreSQL.

Handles:
1. benchmark_runs: 49 missing rows (ID-based diff)
2. system_config: 5 missing rows (config_key → key mapping)
3. file_hashes: 2 rows (content_type → mime_type, timestamp → first_seen)
4. upsell_opportunities: 5 rows (direct mapping)
5. licenses: merge from realityforge.db + license_server.db

Usage (PowerShell):
    $env:PYTHONIOENCODING = "utf-8"
    python scripts/fix_db_sync.py
"""

import sqlite3
import subprocess
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PG_CONTAINER = "absolute-postgres"
PG_USER = "absolute"
PG_DB = "absolute"


def pg_exec(sql: str, fetch: bool = False):
    """Execute SQL in PostgreSQL container."""
    cmd = [
        "docker", "exec", "-i", PG_CONTAINER,
        "psql", "-U", PG_USER, "-d", PG_DB,
        "-t", "-A", "-c", sql
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        print(f"  [PG ERROR] {result.stderr.strip()[:200]}")
        return None
    return result.stdout.strip() if fetch else "OK"


def pg_batch(sql_statements: list) -> int:
    """Execute batch SQL via stdin pipe, fallback to row-by-row via -c."""
    combined = "\n".join(sql_statements)
    cmd = [
        "docker", "exec", "-i", PG_CONTAINER,
        "psql", "-U", PG_USER, "-d", PG_DB,
        "-t", "-A"
    ]
    result = subprocess.run(cmd, input=combined, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        print(f"  [BATCH ERROR] {result.stderr[:300]}")
        print(f"  Falling back to row-by-row insert...")
        success = 0
        for stmt in sql_statements:
            r = pg_exec(stmt)
            if r == "OK":
                success += 1
        return success
    # Check stderr for individual statement errors
    if result.stderr and "ERROR" in result.stderr:
        print(f"  [BATCH PARTIAL] Some statements failed: {result.stderr[:200]}")
        print(f"  Falling back to row-by-row insert...")
        success = 0
        for stmt in sql_statements:
            r = pg_exec(stmt)
            if r == "OK":
                success += 1
        return success
    return len(sql_statements)


def escape(val, bool_cols=None):
    """Escape a value for SQL. bool_cols is a set of column names that are boolean."""
    if val is None:
        return "NULL"
    elif isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    elif isinstance(val, (int, float)):
        return str(val)
    elif isinstance(val, bytes):
        return f"'\\x{val.hex()}'"
    else:
        return f"'{str(val).replace(chr(39), chr(39)+chr(39))}'"


# ── 1. BENCHMARK_RUNS ────────────────────────────────────────────────────────

def hex_to_uuid(hex_str: str) -> str:
    """Convert 32-char hex to UUID format: 8-4-4-4-12."""
    h = hex_str.replace("-", "")
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def sync_benchmark_runs():
    """Sync 49 missing benchmark_runs from realityforge.db."""
    print("\n" + "=" * 60)
    print("1. SYNC benchmark_runs (realityforge.db -> PostgreSQL)")
    print("=" * 60)

    db_path = os.path.join(PROJECT_ROOT, "data", "realityforge.db")
    conn = sqlite3.connect(db_path)

    # Get PG IDs (UUID format)
    pg_ids_raw = pg_exec("SELECT id::text FROM benchmark_runs;", fetch=True)
    pg_ids = set(l.strip() for l in pg_ids_raw.split("\n") if l.strip()) if pg_ids_raw else set()
    print(f"  PostgreSQL IDs: {len(pg_ids)}")

    # Get SQLite rows and convert hex IDs to UUID
    cursor = conn.execute("SELECT * FROM benchmark_runs")
    columns = [d[0] for d in cursor.description]
    id_idx = columns.index("id")
    cols_str = ", ".join(columns)

    # Boolean columns in PG that are integer in SQLite
    bool_cols = {"unitarity_rust_pass", "unitarity_wasm_pass"}
    bool_idx = [columns.index(c) for c in bool_cols if c in columns]

    statements = []
    for row in cursor.fetchall():
        # Convert hex ID to UUID format
        row_list = list(row)
        row_list[id_idx] = hex_to_uuid(str(row_list[id_idx]))
        if row_list[id_idx] in pg_ids:
            continue
        # Convert integer booleans
        for bi in bool_idx:
            if row_list[bi] is not None:
                row_list[bi] = bool(row_list[bi])
        vals = ", ".join(escape(v) for v in row_list)
        statements.append(f"INSERT INTO benchmark_runs ({cols_str}) VALUES ({vals}) ON CONFLICT DO NOTHING;")

    if statements:
        pg_batch(statements)
        print(f"  [DONE] Inserted {len(statements)} benchmark_runs")
    else:
        print("  [OK] Already in sync")

    conn.close()
    return len(statements)


# ── 2. SYSTEM_CONFIG ─────────────────────────────────────────────────────────

def sync_system_config():
    """Sync 5 missing system_config rows with column mapping."""
    print("\n" + "=" * 60)
    print("2. SYNC system_config (local_fallback.db → PostgreSQL)")
    print("=" * 60)

    db_path = os.path.join(PROJECT_ROOT, "holomisha", "local_fallback.db")
    conn = sqlite3.connect(db_path)

    # Get PG keys
    pg_keys_raw = pg_exec("SELECT key FROM system_config;", fetch=True)
    pg_keys = set(l.strip() for l in pg_keys_raw.split("\n") if l.strip()) if pg_keys_raw else set()
    print(f"  PostgreSQL keys: {len(pg_keys)}")

    # Get SQLite rows
    cursor = conn.execute("SELECT config_key, config_value, category, description, is_dynamic, updated_at FROM system_config")
    rows = cursor.fetchall()
    print(f"  SQLite rows: {len(rows)}")

    # Column mapping: config_key→key, config_value→value (JSONB!), is_dynamic→is_editable
    statements = []
    inserted = 0
    for row in rows:
        config_key, config_value, category, description, is_dynamic, updated_at = row
        if config_key in pg_keys:
            continue
        # PG value column is JSONB - must be valid JSON
        if config_value is None or config_value == '':
            json_value = "'null'"
        elif config_value.lower() == 'true':
            json_value = "'true'"
        elif config_value.lower() == 'false':
            json_value = "'false'"
        elif config_value.startswith('{') or config_value.startswith('['):
            # Already JSON
            json_value = f"'{config_value.replace(chr(39), chr(39)+chr(39))}'"
        else:
            # Try number
            try:
                float(config_value)
                json_value = f"'{config_value}'"
            except ValueError:
                # Plain string - quote as JSON string
                json_value = f"'\"{config_value.replace(chr(39), chr(39)+chr(39))}\"'"
        vals = ", ".join([
            escape(config_key),
            json_value,
            escape(category),
            escape(description),
            "TRUE" if is_dynamic else "FALSE",
            escape(updated_at)
        ])
        statements.append(
            f"INSERT INTO system_config (key, value, category, description, is_editable, updated_at) VALUES ({vals}) ON CONFLICT DO NOTHING;"
        )
        inserted += 1

    if statements:
        pg_batch(statements)
        print(f"  [DONE] Inserted {inserted} system_config rows")
    else:
        print("  [OK] Already in sync")

    conn.close()
    return inserted


# ── 3. FILE_HASHES ───────────────────────────────────────────────────────────

def sync_file_hashes():
    """Sync file_hashes with schema mapping."""
    print("\n" + "=" * 60)
    print("3. SYNC file_hashes (archivist.db → PostgreSQL)")
    print("=" * 60)

    db_path = os.path.join(PROJECT_ROOT, "holomisha", "database", "archivist.db")
    conn = sqlite3.connect(db_path)

    # PG columns: id, file_hash, original_filename, analysis_result, detected_vulnerabilities,
    #             semantic_vector, file_size, mime_type, first_seen, last_seen, access_count,
    #             is_malicious, threat_level
    # SQLite columns: id, file_hash, original_filename, analysis_result, detected_vulnerabilities,
    #                 semantic_vector, timestamp, hwid, session_id, file_size, content_type,
    #                 risk_score, last_accessed

    # Mapping: content_type→mime_type, timestamp→first_seen, last_accessed→last_seen,
    #          risk_score→threat_level (cast to text)

    pg_hashes = set()
    raw = pg_exec("SELECT file_hash FROM file_hashes;", fetch=True)
    if raw:
        pg_hashes = set(l.strip() for l in raw.split("\n") if l.strip())

    cursor = conn.execute("SELECT id, file_hash, original_filename, analysis_result, "
                          "detected_vulnerabilities, semantic_vector, file_size, "
                          "content_type, timestamp, last_accessed, risk_score FROM file_hashes")
    rows = cursor.fetchall()
    print(f"  SQLite rows: {len(rows)}, PG existing: {len(pg_hashes)}")

    statements = []
    for row in rows:
        rid, fhash, fname, analysis, vulns, semantic, fsize, content_type, ts, last_acc, risk = row
        if fhash in pg_hashes:
            continue

        # Convert risk_score to threat_level text
        if risk is not None:
            if risk >= 7.0:
                threat_level = "critical"
            elif risk >= 5.0:
                threat_level = "high"
            elif risk >= 3.0:
                threat_level = "medium"
            else:
                threat_level = "low"
        else:
            threat_level = "unknown"

        cols = "id, file_hash, original_filename, analysis_result, detected_vulnerabilities, semantic_vector, file_size, mime_type, first_seen, last_seen, access_count, is_malicious, threat_level"
        vals = ", ".join([
            escape(rid), escape(fhash), escape(fname), escape(analysis),
            escape(vulns), escape(semantic), escape(fsize),
            escape(content_type), escape(ts), escape(last_acc),
            "0", "FALSE", escape(threat_level)
        ])
        statements.append(f"INSERT INTO file_hashes ({cols}) VALUES ({vals}) ON CONFLICT DO NOTHING;")

    if statements:
        pg_batch(statements)
        print(f"  [DONE] Inserted {len(statements)} file_hashes")
    else:
        print("  [OK] Already in sync")

    conn.close()
    return len(statements)


# ── 4. UPSELL_OPPORTUNITIES ──────────────────────────────────────────────────

def sync_upsell():
    """Sync upsell_opportunities with column mapping."""
    print("\n" + "=" * 60)
    print("4. SYNC upsell_opportunities (archivist.db -> PostgreSQL)")
    print("=" * 60)

    db_path = os.path.join(PROJECT_ROOT, "holomisha", "database", "archivist.db")
    conn = sqlite3.connect(db_path)

    # SQLite: id, hwid, opportunity_type, description, discount_percentage,
    #         priority_score, timestamp, redeemed, expiry_date
    # PG:     id(SERIAL), hwid, opportunity_type, description, discount_percentage,
    #         priority_score, timestamp, is_converted, converted_at
    # Mapping: skip id (SERIAL), redeemed->is_converted, expiry_date->converted_at

    cursor = conn.execute(
        "SELECT hwid, opportunity_type, description, discount_percentage, "
        "priority_score, timestamp, redeemed, expiry_date FROM upsell_opportunities"
    )
    rows = cursor.fetchall()
    print(f"  SQLite rows: {len(rows)}")

    pg_cols = "hwid, opportunity_type, description, discount_percentage, priority_score, timestamp, is_converted, converted_at"
    statements = []
    for row in rows:
        hwid, opp_type, desc, discount, priority, ts, redeemed, expiry = row
        # Convert redeemed (int 0/1) to boolean
        is_converted = bool(redeemed) if redeemed is not None else False
        vals_parts = [
            escape(hwid), escape(opp_type), escape(desc),
            escape(discount), escape(priority), escape(ts),
            "TRUE" if is_converted else "FALSE", escape(expiry)
        ]
        vals = ", ".join(vals_parts)
        statements.append(f"INSERT INTO upsell_opportunities ({pg_cols}) VALUES ({vals});")

    if statements:
        pg_batch(statements)
        print(f"  [DONE] Inserted {len(statements)} upsell_opportunities")
    else:
        print("  [OK] No data to sync")

    conn.close()
    return len(statements)


# ── 5. LICENSES MERGE ────────────────────────────────────────────────────────

def merge_licenses():
    """Merge licenses from realityforge.db and license_server.db."""
    print("\n" + "=" * 60)
    print("5. MERGE licenses (realityforge.db + license_server.db → PostgreSQL)")
    print("=" * 60)

    pg_count = pg_exec("SELECT count(*) FROM licenses;", fetch=True)
    print(f"  PostgreSQL current: {pg_count} rows")

    # Check realityforge licenses
    rf_path = os.path.join(PROJECT_ROOT, "data", "realityforge.db")
    rf_conn = sqlite3.connect(rf_path)
    rf_count = rf_conn.execute("SELECT count(*) FROM licenses").fetchone()[0]
    print(f"  realityforge.db: {rf_count} licenses")

    # Check license_server licenses
    ls_path = os.path.join(PROJECT_ROOT, "data", "license_server.db")
    ls_conn = sqlite3.connect(ls_path)
    ls_count = ls_conn.execute("SELECT count(*) FROM licenses").fetchone()[0]
    print(f"  license_server.db: {ls_count} licenses")

    # Get existing PG license keys
    pg_keys_raw = pg_exec("SELECT license_key FROM licenses;", fetch=True)
    pg_keys = set(l.strip() for l in pg_keys_raw.split("\n") if l.strip()) if pg_keys_raw else set()
    print(f"  PG existing keys: {len(pg_keys)}")

    total_new = 0

    # Merge from realityforge.db
    cursor = rf_conn.execute("SELECT * FROM licenses")
    columns = [d[0] for d in cursor.description]
    cols_str = ", ".join(columns)
    stmts = []
    for row in cursor.fetchall():
        # Find license_key column
        key_idx = columns.index("license_key") if "license_key" in columns else None
        if key_idx is not None and row[key_idx] in pg_keys:
            continue
        vals = ", ".join(escape(v) for v in row)
        stmts.append(f"INSERT INTO licenses ({cols_str}) VALUES ({vals}) ON CONFLICT DO NOTHING;")
        total_new += 1

    if stmts:
        pg_batch(stmts)
        print(f"  [DONE] Added {len(stmts)} from realityforge.db")

    # Merge from license_server.db
    cursor = ls_conn.execute("SELECT * FROM licenses")
    columns = [d[0] for d in cursor.description]
    cols_str = ", ".join(columns)
    stmts = []
    for row in cursor.fetchall():
        key_idx = columns.index("license_key") if "license_key" in columns else None
        if key_idx is not None and row[key_idx] in pg_keys:
            continue
        vals = ", ".join(escape(v) for v in row)
        stmts.append(f"INSERT INTO licenses ({cols_str}) VALUES ({vals}) ON CONFLICT DO NOTHING;")
        total_new += 1

    if stmts:
        pg_batch(stmts)
        print(f"  [DONE] Added {len(stmts)} from license_server.db")

    rf_conn.close()
    ls_conn.close()

    if total_new == 0:
        print("  [OK] Already in sync")

    return total_new


# ── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("A.B.S.O.L.U.T.E. Targeted DB Sync Fix")
    print("=" * 60)

    # Check Docker
    check = subprocess.run(
        ["docker", "ps", "--filter", f"name={PG_CONTAINER}", "--format", "{{.Names}}"],
        capture_output=True, text=True
    )
    if PG_CONTAINER not in check.stdout:
        print(f"ERROR: PostgreSQL container '{PG_CONTAINER}' not running")
        sys.exit(1)

    total = 0
    total += sync_benchmark_runs()
    total += sync_system_config()
    total += sync_file_hashes()
    total += sync_upsell()
    total += merge_licenses()

    # Final verification
    print("\n" + "=" * 60)
    print("FINAL VERIFICATION")
    print("=" * 60)

    tables = [
        "benchmark_runs", "system_config", "file_hashes",
        "upsell_opportunities", "licenses", "sync_operations",
        "knowledge_graph", "api_keys", "hardware_fingerprints", "sessions"
    ]
    for t in tables:
        count = pg_exec(f"SELECT count(*) FROM {t};", fetch=True)
        print(f"  {t}: {count} rows")

    print(f"\n{'=' * 60}")
    print(f"SYNC COMPLETE: {total} new rows inserted")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
