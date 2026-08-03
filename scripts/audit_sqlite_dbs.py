"""Audit all SQLite databases and compare with PostgreSQL schema."""
import sqlite3
import os

DB_ROOT = r"d:\A.B.S.O.L.U.T.E"

# All working SQLite databases (excluding test backups)
SQLITE_DBS = [
    "data/realityforge.db",
    "data/absolute.db",
    "data/license_server.db",
    "data/users.db",
    "holomisha/database/archivist.db",
    "holomisha/database/ironclad.db",
    "holomisha/local_fallback.db",
    "holomisha/local_fallback_ha_test.db",
]

def get_tables(db_path):
    """Get all tables from SQLite database."""
    try:
        conn = sqlite3.connect(db_path)
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        result = [t[0] for t in tables]
        conn.close()
        return result
    except Exception as e:
        return [f"ERROR: {e}"]

def get_table_schema(db_path, table_name):
    """Get column info for a table."""
    try:
        conn = sqlite3.connect(db_path)
        columns = conn.execute(f"PRAGMA table_info('{table_name}')").fetchall()
        conn.close()
        return [(c[1], c[2]) for c in columns]  # (name, type)
    except Exception as e:
        return []

def get_row_count(db_path, table_name):
    """Get row count for a table."""
    try:
        conn = sqlite3.connect(db_path)
        count = conn.execute(f"SELECT count(*) FROM '{table_name}'").fetchone()[0]
        conn.close()
        return count
    except Exception as e:
        return -1

print("=" * 80)
print("A.B.S.O.L.U.T.E. DATABASE AUDIT")
print("=" * 80)

for db_rel in SQLITE_DBS:
    db_path = os.path.join(DB_ROOT, db_rel)
    if not os.path.exists(db_path):
        print(f"\n[MISSING] {db_rel}")
        continue
    
    size_mb = os.path.getsize(db_path) / (1024 * 1024)
    print(f"\n{'=' * 60}")
    print(f"DATABASE: {db_rel} ({size_mb:.2f} MB)")
    print(f"{'=' * 60}")
    
    tables = get_tables(db_path)
    if not tables or (isinstance(tables[0], str) and tables[0].startswith("ERROR")):
        print(f"  (empty or error: {tables})")
        continue
    
    print(f"  Tables: {len(tables)}")
    for tbl in tables:
        schema = get_table_schema(db_path, tbl)
        count = get_row_count(db_path, tbl)
        cols_str = ", ".join([f"{c[0]}:{c[1]}" for c in schema])
        print(f"  [{count:>6} rows] {tbl}")
        print(f"           cols: {cols_str[:120]}")

print("\n" + "=" * 80)
print("POSTGRESQL TABLES (from Docker container)")
print("=" * 80)
print("(See separate query result)")
