"""Compare SQLite databases with PostgreSQL and find differences."""
import sqlite3
import subprocess
import json
import os

DB_ROOT = r"d:\A.B.S.O.L.U.T.E"

# Main SQLite databases to compare
SQLITE_DBS = {
    "realityforge": "data/realityforge.db",
    "license_server": "data/license_server.db",
    "users": "data/users.db",
    "holomisha_fallback": "holomisha/local_fallback.db",
    "holomisha_archivist": "holomisha/database/archivist.db",
    "holomisha_ironclad": "holomisha/database/ironclad.db",
}

def get_sqlite_schema(db_path):
    """Get full schema from SQLite database."""
    result = {}
    try:
        conn = sqlite3.connect(db_path)
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        for (tbl_name,) in tables:
            columns = conn.execute(f"PRAGMA table_info('{tbl_name}')").fetchall()
            result[tbl_name] = [(c[1], c[2]) for c in columns]  # (name, type)
        conn.close()
    except Exception as e:
        print(f"ERROR reading {db_path}: {e}")
    return result

def get_pg_schema():
    """Get schema from PostgreSQL via docker exec."""
    cmd = [
        "docker", "exec", "absolute-postgres",
        "psql", "-U", "absolute", "-d", "absolute",
        "-t", "-A", "-c",
        "SELECT table_name || '|' || column_name || '|' || data_type FROM information_schema.columns WHERE table_schema='public' ORDER BY table_name, ordinal_position;"
    ]
    result = {}
    try:
        output = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        for line in output.stdout.strip().split("\n"):
            if "|" in line:
                parts = line.split("|")
                tbl, col, dtype = parts[0], parts[1], parts[2]
                if tbl not in result:
                    result[tbl] = []
                result[tbl].append((col, dtype))
    except Exception as e:
        print(f"ERROR reading PostgreSQL: {e}")
    return result

def get_sqlite_data(db_path, table):
    """Get row count from SQLite table."""
    try:
        conn = sqlite3.connect(db_path)
        count = conn.execute(f"SELECT count(*) FROM '{table}'").fetchone()[0]
        conn.close()
        return count
    except:
        return 0

def get_pg_data(table):
    """Get row count from PostgreSQL table."""
    cmd = [
        "docker", "exec", "absolute-postgres",
        "psql", "-U", "absolute", "-d", "absolute",
        "-t", "-A", "-c",
        f"SELECT count(*) FROM {table};"
    ]
    try:
        output = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return int(output.stdout.strip())
    except:
        return -1

# Get PostgreSQL schema
print("Reading PostgreSQL schema...")
pg_schema = get_pg_schema()
pg_tables = set(pg_schema.keys())
print(f"PostgreSQL: {len(pg_tables)} tables\n")

# Compare each SQLite database
all_sqlite_tables = {}
unique_to_sqlite = []
schema_diffs = []
data_diffs = []

for db_name, db_rel in SQLITE_DBS.items():
    db_path = os.path.join(DB_ROOT, db_rel)
    if not os.path.exists(db_path):
        continue
    
    print(f"{'=' * 70}")
    print(f"SQLite: {db_rel}")
    print(f"{'=' * 70}")
    
    sqlite_schema = get_sqlite_schema(db_path)
    sqlite_tables = set(sqlite_schema.keys())
    
    # Tables unique to SQLite
    only_in_sqlite = sqlite_tables - pg_tables
    if only_in_sqlite:
        print(f"\n  TABLES ONLY IN SQLite ({db_name}):")
        for tbl in sorted(only_in_sqlite):
            count = get_sqlite_data(db_path, tbl)
            cols = sqlite_schema[tbl]
            print(f"    [{count:>5} rows] {tbl} ({len(cols)} cols)")
            unique_to_sqlite.append((db_name, tbl, count, cols))
    
    # Tables unique to PostgreSQL (not in this SQLite DB)
    only_in_pg = pg_tables - sqlite_tables
    # (This is expected since PG has all tables from all sources)
    
    # Common tables - check schema differences
    common_tables = sqlite_tables & pg_tables
    if common_tables:
        print(f"\n  COMMON TABLES ({len(common_tables)}):")
        for tbl in sorted(common_tables):
            sqlite_cols = set(c[0] for c in sqlite_schema[tbl])
            pg_cols = set(c[0] for c in pg_schema[tbl])
            
            only_in_sqlite_cols = sqlite_cols - pg_cols
            only_in_pg_cols = pg_cols - sqlite_cols
            
            sqlite_count = get_sqlite_data(db_path, tbl)
            pg_count = get_pg_data(tbl)
            
            status = "OK" if not only_in_sqlite_cols and not only_in_pg_cols else "DIFF"
            
            if status == "DIFF" or sqlite_count != pg_count:
                print(f"    [{status}] {tbl}")
                print(f"           SQLite: {sqlite_count} rows, PG: {pg_count} rows")
                if only_in_sqlite_cols:
                    print(f"           Cols ONLY in SQLite: {only_in_sqlite_cols}")
                if only_in_pg_cols:
                    print(f"           Cols ONLY in PG:     {only_in_pg_cols}")
                schema_diffs.append((db_name, tbl, only_in_sqlite_cols, only_in_pg_cols))
                data_diffs.append((db_name, tbl, sqlite_count, pg_count))

print(f"\n{'=' * 70}")
print("SUMMARY")
print(f"{'=' * 70}")
print(f"PostgreSQL tables: {len(pg_tables)}")
print(f"Tables unique to SQLite: {len(unique_to_sqlite)}")
print(f"Schema differences found: {len(schema_diffs)}")
print(f"Data count differences: {len(data_diffs)}")

if unique_to_sqlite:
    print(f"\n--- TABLES ONLY IN SQLite (need migration to PG) ---")
    for db_name, tbl, count, cols in unique_to_sqlite:
        if count > 0:
            print(f"  [{db_name}] {tbl}: {count} rows, {len(cols)} cols")

if data_diffs:
    print(f"\n--- DATA COUNT DIFFERENCES ---")
    for db_name, tbl, sqlite_count, pg_count in data_diffs:
        if sqlite_count > 0 or pg_count > 0:
            print(f"  [{db_name}] {tbl}: SQLite={sqlite_count}, PG={pg_count}")
