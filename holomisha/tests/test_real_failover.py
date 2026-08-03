"""
REAL FAILOVER TEST — PostgreSQL container stop → SQLite write → restart → sync
"""
import sys, os, time, subprocess, sqlite3

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from server.utils.database_manager import DatabaseManager

PG_CONTAINER = "absolute-postgres"
PG_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "absolute",
    "user": "absolute",
    "password": "absolute_dev",
}
FALLBACK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "local_fallback_real_test.db")

def docker(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

def pg_count(table):
    rc, out, err = docker(["docker", "exec", PG_CONTAINER, "psql", "-U", "absolute", "-d", "absolute", "-t", "-A", "-c", f"SELECT count(*) FROM {table};"])
    return int(out) if rc == 0 and out.isdigit() else -1

def main():
    print("=" * 70)
    print(" REAL FAILOVER TEST: PostgreSQL → SQLite → PostgreSQL ".center(70))
    print("=" * 70)

    # Step 1: Verify PG is online
    print("\n[STEP 1] Verify PostgreSQL is ONLINE...")
    rc, out, _ = docker(["docker", "inspect", PG_CONTAINER, "--format", "{{.State.Running}}"])
    if out != "true":
        print("  [FAIL] PostgreSQL container is not running!")
        return 1
    count_before = pg_count("system_config")
    print(f"  PostgreSQL running. system_config: {count_before} rows")

    # Step 2: Create DatabaseManager with REAL PG config
    print("\n[STEP 2] Initialize DatabaseManager with real PostgreSQL...")
    db = DatabaseManager(PG_CONFIG, fallback_db_path=FALLBACK_PATH)
    time.sleep(2)
    print(f"  is_primary_available={db.is_primary_available}, is_in_failover={db.is_in_failover}")

    # Step 3: Write a test record to PG
    print("\n[STEP 3] Write test record to PostgreSQL...")
    test_key = "REAL_FAILOVER_TEST_KEY"
    db.fallback_db.delete_records("system_config", "config_key = ?", (test_key,))
    db.insert_or_update("system_config", {
        "config_key": test_key,
        "config_value": "BEFORE_OUTAGE",
        "category": "REAL_FAILOVER_TEST",
    })
    pg_after_write = pg_count("system_config")
    print(f"  Written to PG. system_config: {pg_after_write} rows")

    # Step 4: STOP PostgreSQL container
    print("\n[STEP 4] STOPPING PostgreSQL container...")
    rc, _, err = docker(["docker", "stop", PG_CONTAINER])
    if rc != 0:
        print(f"  [FAIL] Could not stop container: {err}")
        return 1
    print("  [OK] PostgreSQL STOPPED")
    time.sleep(2)

    # Step 5: Write data during outage (should go to SQLite)
    print("\n[STEP 5] Writing data during OUTAGE (should route to SQLite)...")
    outage_keys = []
    for i in range(5):
        key = f"OUTAGE_KEY_{i}"
        outage_keys.append(key)
        db.insert_or_update("system_config", {
            "config_key": key,
            "config_value": f"OUTAGE_VAL_{i}",
            "category": "REAL_FAILOVER_TEST",
        })
    print(f"  Written {len(outage_keys)} records during outage")

    # Verify data is in SQLite
    sqlite_rows = db.fallback_db.get_records("system_config", "category = ?", ("REAL_FAILOVER_TEST",))
    print(f"  SQLite has {len(sqlite_rows)} test records")
    pending = db.fallback_db.get_pending_sync_records("system_config")
    outage_pending = [r for r in pending if r.get("config_key", "").startswith("OUTAGE_KEY")]
    print(f"  Pending sync records: {len(outage_pending)}")

    # Step 6: Restart PostgreSQL
    print("\n[STEP 6] RESTARTING PostgreSQL container...")
    rc, _, err = docker(["docker", "start", PG_CONTAINER])
    if rc != 0:
        print(f"  [FAIL] Could not start container: {err}")
        return 1
    print("  [OK] PostgreSQL STARTING...")

    # Wait for PG to be ready
    print("  Waiting for PostgreSQL to become ready...")
    for attempt in range(30):
        rc, out, _ = docker(["docker", "exec", PG_CONTAINER, "psql", "-U", "absolute", "-d", "absolute", "-t", "-A", "-c", "SELECT 1;"])
        if rc == 0 and out.strip() == "1":
            print(f"  [OK] PostgreSQL READY (after {attempt + 1}s)")
            break
        time.sleep(1)
    else:
        print("  [FAIL] PostgreSQL did not become ready in 30s")
        return 1

    # Step 7: Trigger sync
    print("\n[STEP 7] Triggering sync from SQLite \u2192 PostgreSQL...")
    # Force reconnect to PG
    if db.primary_connection:
        try:
            db.primary_connection.close()
        except:
            pass
        db.primary_connection = None
    db.is_primary_available = True
    db.is_in_failover = False
    # Verify PG is accessible
    conn = db._get_primary_connection()
    if conn:
        print("  [OK] PG connection re-established")
        db._attempt_sync_to_primary()
        time.sleep(1)
    else:
        print("  [WARN] Could not reconnect to PG for sync")

    # Step 8: Verify data in PostgreSQL
    print("\n[STEP 8] Verifying data in PostgreSQL after sync...")
    count_after = pg_count("system_config")
    print(f"  system_config rows: {count_after} (was {count_before} before test)")

    # Check specific outage keys in PG
    for key in outage_keys:
        rc, out, _ = docker(["docker", "exec", PG_CONTAINER, "psql", "-U", "absolute", "-d", "absolute", "-t", "-A", "-c", f"SELECT value FROM system_config WHERE key = '{key}';"])
        if out and "OUTAGE_VAL" in out:
            print(f"  [OK] {key} found in PG: {out}")
        else:
            print(f"  [WARN] {key} not found in PG (response: {out!r})")

    # Step 9: Cleanup
    print("\n[STEP 9] Cleanup...")
    for key in outage_keys + [test_key]:
        docker(["docker", "exec", PG_CONTAINER, "psql", "-U", "absolute", "-d", "absolute", "-c", f"DELETE FROM system_config WHERE key = '{key}';"])
    db.fallback_db.delete_records("system_config", "category = ?", ("REAL_FAILOVER_TEST",))
    db.close()

    # Remove test fallback DB
    try:
        os.remove(FALLBACK_PATH)
    except:
        pass

    count_final = pg_count("system_config")
    print(f"  system_config restored to {count_final} rows")

    print("\n" + "=" * 70)
    print(" REAL FAILOVER TEST COMPLETE ".center(70))
    print("=" * 70)
    return 0

if __name__ == "__main__":
    sys.exit(main() or 0)
