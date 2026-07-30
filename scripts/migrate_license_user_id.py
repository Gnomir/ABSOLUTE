#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. — Migration: licenses.user_id INTEGER → VARCHAR(255)

Problem fixed:
    License.user_id was Integer FK("users.id"), but the auth layer uses
    SQLite with email strings as user_id — there is no Integer user ID.
    admin.py tried `int(email)` → always returned None → all licenses
    had user_id=NULL, breaking the license→user association.

This migration:
    1. Drops the FK constraint on licenses.user_id (if it exists)
    2. ALTERs the column from INTEGER to VARCHAR(255)
    3. Verifies the change

Safe to run multiple times (idempotent — checks column type first).

Usage:
    python scripts/migrate_license_user_id.py

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)


def _get_pg_url() -> str:
    """Build PostgreSQL connection URL from environment."""
    from sqlalchemy.engine import URL

    return URL.create(
        drivername="postgresql+psycopg2",
        username=os.getenv("DB_USER", "absolute_user"),
        password=os.getenv("DB_PASSWORD") or os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "absolute_production"),
    )


def run_migration() -> None:
    try:
        import psycopg2  # noqa: F401
    except ImportError:
        logger.error("psycopg2 not installed. Run: pip install psycopg2-binary")
        sys.exit(1)

    from sqlalchemy import create_engine, text

    url = _get_pg_url()
    if not (os.getenv("DB_PASSWORD") or os.getenv("POSTGRES_PASSWORD")):
        logger.error(
            "DB_PASSWORD / POSTGRES_PASSWORD not set. "
            "Run: python scripts/rotate_secrets.py"
        )
        sys.exit(1)

    engine = create_engine(url, echo=False)

    with engine.begin() as conn:
        # ── Step 1: Check current column type ─────────────────────────────
        result = conn.execute(text("""
            SELECT data_type, character_maximum_length
            FROM information_schema.columns
            WHERE table_name = 'licenses'
              AND column_name = 'user_id'
        """))
        row = result.fetchone()

        if row is None:
            logger.error("Column licenses.user_id not found — table may not exist yet.")
            logger.info("Run the app once to create tables, then re-run this migration.")
            sys.exit(1)

        current_type = row[0]
        logger.info(f"Current licenses.user_id type: {current_type}")

        if current_type in ("character varying", "text"):
            logger.info("Column is already VARCHAR/TEXT — no migration needed.")
            return

        if current_type != "integer":
            logger.warning(
                f"Unexpected column type '{current_type}'. "
                "Review manually before proceeding."
            )
            sys.exit(1)

        # ── Step 2: Drop FK constraint if it exists ────────────────────────
        fk_result = conn.execute(text("""
            SELECT tc.constraint_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
            WHERE tc.table_name = 'licenses'
              AND kcu.column_name = 'user_id'
              AND tc.constraint_type = 'FOREIGN KEY'
        """))
        fk_row = fk_result.fetchone()

        if fk_row:
            fk_name = fk_row[0]
            logger.info(f"Dropping FK constraint: {fk_name}")
            conn.execute(text(
                f"ALTER TABLE licenses DROP CONSTRAINT {fk_name}"
            ))
        else:
            logger.info("No FK constraint on licenses.user_id — skipping drop.")

        # ── Step 3: ALTER COLUMN type ──────────────────────────────────────
        # Since user_id was always NULL (int conversion always failed for
        # emails), USING clause casts NULL→NULL safely.
        logger.info("Altering licenses.user_id: INTEGER → VARCHAR(255)")
        conn.execute(text("""
            ALTER TABLE licenses
            ALTER COLUMN user_id TYPE VARCHAR(255)
            USING CAST(user_id AS VARCHAR(255))
        """))

        # ── Step 4: Verify ─────────────────────────────────────────────────
        verify = conn.execute(text("""
            SELECT data_type FROM information_schema.columns
            WHERE table_name = 'licenses' AND column_name = 'user_id'
        """))
        new_type = verify.scalar()
        logger.info(f"Migration complete. New type: {new_type}")

        if new_type != "character varying":
            logger.error(f"Unexpected post-migration type: {new_type}")
            sys.exit(1)

    logger.info("licenses.user_id migration: SUCCESS")


if __name__ == "__main__":
    run_migration()
