#!/usr/bin/env python3
"""
License v2.0 SQLite Migration (INT-04)
=======================================

Adds Layer 2 (VERIFY) and Layer 3 (HARDWARE) columns to the licenses table.
Backfills existing records with tier-based defaults.

Usage:
    python scripts/migrate_license_v2.py
    python scripts/migrate_license_v2.py --dry-run
    python scripts/migrate_license_v2.py --db-path /custom/path/license_server.db

Safety:
    - Idempotent: safe to run multiple times (skips columns that already exist)
    - Dry run mode: prints SQL without executing
    - Does NOT remove or alter existing columns

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import argparse
import os
import sqlite3
import sys
from pathlib import Path

# Tier defaults: same as api/utils/license_v2.py
_TIER_DEFAULTS = {
    "starter":      {"verify_credits": 100,    "max_n_elements": 1_000_000,   "coalition_tier": "none",     "chip_slots": 0,   "tier_allowed": "[]",          "sovereign_mode": 0},
    "professional": {"verify_credits": 1_000,  "max_n_elements": 100_000_000, "coalition_tier": "basic",    "chip_slots": 5,   "tier_allowed": '["A"]',       "sovereign_mode": 0},
    "enterprise":   {"verify_credits": 10_000, "max_n_elements": 1_000_000_000,"coalition_tier": "specnaz", "chip_slots": 50,  "tier_allowed": '["A","B"]',   "sovereign_mode": 0},
    "unlimited":    {"verify_credits": -1,     "max_n_elements": -1,          "coalition_tier": "specnaz",  "chip_slots": -1,  "tier_allowed": '["A","B","C"]',"sovereign_mode": 1},
}
_DEFAULT_TIER = "starter"

# New columns: (name, sql_type, default_expression)
_NEW_COLUMNS = [
    ("verify_credits", "INTEGER", "100"),
    ("max_n_elements", "INTEGER", "1000000"),
    ("coalition_tier", "TEXT",    "'none'"),
    ("chip_slots",     "INTEGER", "0"),
    ("tier_allowed",   "TEXT",    "'[]'"),
    ("sovereign_mode", "INTEGER", "0"),
]


def _get_existing_columns(conn: sqlite3.Connection) -> set:
    rows = conn.execute("PRAGMA table_info(licenses)").fetchall()
    return {row[1] for row in rows}


def _add_columns(conn: sqlite3.Connection, dry_run: bool) -> list:
    existing = _get_existing_columns(conn)
    added = []
    for col_name, col_type, default in _NEW_COLUMNS:
        if col_name in existing:
            print(f"  SKIP   {col_name} (already exists)")
            continue
        sql = f"ALTER TABLE licenses ADD COLUMN {col_name} {col_type} DEFAULT {default}"
        print(f"  ADD    {sql}")
        if not dry_run:
            conn.execute(sql)
        added.append(col_name)
    return added


def _backfill_defaults(conn: sqlite3.Connection, dry_run: bool) -> int:
    rows = conn.execute("SELECT id, tier FROM licenses").fetchall()
    updated = 0
    for row in rows:
        license_id = row[0]
        tier = row[1] if row[1] in _TIER_DEFAULTS else _DEFAULT_TIER
        d = _TIER_DEFAULTS[tier]

        sql = """
            UPDATE licenses SET
                verify_credits = COALESCE(verify_credits, ?),
                max_n_elements = COALESCE(max_n_elements, ?),
                coalition_tier = COALESCE(coalition_tier, ?),
                chip_slots     = COALESCE(chip_slots, ?),
                tier_allowed   = COALESCE(tier_allowed, ?),
                sovereign_mode = COALESCE(sovereign_mode, ?)
            WHERE id = ?
        """
        params = (
            d["verify_credits"], d["max_n_elements"], d["coalition_tier"],
            d["chip_slots"], d["tier_allowed"], d["sovereign_mode"],
            license_id,
        )
        if not dry_run:
            conn.execute(sql, params)
        updated += 1
    return updated


def run_migration(db_path: str, dry_run: bool = False):
    path = Path(db_path)
    if not path.exists():
        print(f"ERROR: Database not found: {db_path}")
        sys.exit(1)

    print(f"\n{'[DRY RUN] ' if dry_run else ''}License v2.0 Migration")
    print(f"Database: {db_path}")
    print("=" * 60)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        print("\n1. Adding columns:")
        added = _add_columns(conn, dry_run)

        print(f"\n2. Backfilling defaults:")
        count = _backfill_defaults(conn, dry_run)
        print(f"   Updated {count} license records with tier-based defaults")

        if not dry_run:
            conn.commit()
            print(f"\n✅ Migration complete. {len(added)} columns added.")
        else:
            print(f"\n[DRY RUN] No changes committed.")

    except Exception as e:
        conn.rollback()
        print(f"\nERROR: Migration failed: {e}")
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="License v2.0 SQLite migration")
    parser.add_argument(
        "--db-path",
        default=os.path.join(os.getenv("DATA_DIR", "data"), "license_server.db"),
        help="Path to license_server.db",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    args = parser.parse_args()
    run_migration(args.db_path, args.dry_run)


if __name__ == "__main__":
    main()
