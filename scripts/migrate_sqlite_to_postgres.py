"""
A.B.S.O.L.U.T.E. - SQLite to PostgreSQL Migration Script

Migrates compute_jobs, subscriptions, and invoices tables from SQLite
to PostgreSQL with full data integrity validation.

Uses psycopg2 sync driver for Windows compatibility.
(asyncpg + SQLAlchemy has known DNS resolution issues on Windows)

Usage:
    python scripts/migrate_sqlite_to_postgres.py

Environment Variables:
    SQLITE_DB_PATH: Path to SQLite database
        (default: data/realityforge.db)
    DATABASE_URL: PostgreSQL connection string
        (default: postgresql+psycopg2://...)

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
"""

from api.db.models import (
    ComputeJob,
    Subscription,
    Invoice,
    JobStatus,
    PlanType,
    SubscriptionStatus,
)
from sqlalchemy import text, create_engine
from sqlalchemy.orm import Session
import json
import uuid
import logging
import sqlite3
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import os
import sys

# Add project root to path BEFORE local imports
sys.path.insert(
    0,
    os.path.dirname(os.path.dirname(__file__))
)


# Type ignore for SQLAlchemy ORM pattern (linter false positives)
# SQLAlchemy Column types work differently at runtime
# vs static analysis


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# Configuration
# ============================================================================

SQLITE_DB_PATH = os.getenv(
    "SQLITE_DB_PATH",
    "data/realityforge.db"
)

# PostgreSQL connection via psycopg2 (Windows-compatible)
# NOTE: Do NOT construct URL with password containing @ or #
# Use sqlalchemy.engine.URL.create() instead to avoid
# URL parsing issues with special characters in passwords

# Read individual env vars for safe URL construction
# IMPORTANT: DB_PASSWORD in .env may differ from Docker's
# POSTGRES_PASSWORD. The migration script must use the
# password that the running PostgreSQL container accepts.
PG_DB_USER = os.getenv("DB_USER", "absolute_user")
PG_DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
PG_DB_PORT = os.getenv("DB_PORT", "5432")
PG_DB_NAME = os.getenv(
    "DB_NAME", "absolute_production"
)

# Password resolution: Try to read from Docker container
# first, then fall back to env vars. This ensures we use
# the ACTUAL password the running container accepts.


def _get_pg_password() -> str:
    """Get PostgreSQL password from Docker or env vars."""
    import subprocess

    # Try reading from Docker container environment
    try:
        result = subprocess.run(
            [
                "docker", "exec", "absolute-postgres",
                "printenv", "POSTGRES_PASSWORD"
            ],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            pwd = result.stdout.strip()
            logger.info(
                "Using password from Docker container "
                "environment"
            )
            return pwd
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    # Fall back to env vars
    pwd = os.getenv("POSTGRES_PASSWORD")
    if pwd:
        return pwd

    pwd = os.getenv("DB_PASSWORD")
    if pwd:
        return pwd

    raise EnvironmentError(
        "PostgreSQL password not found. Set DB_PASSWORD or POSTGRES_PASSWORD "
        "environment variable. Run: python scripts/rotate_secrets.py"
    )


PG_DB_PASSWORD = _get_pg_password()

BATCH_SIZE = 100  # Records per batch for progress reporting


# ============================================================================
# PostgreSQL Sync Engine Setup
# ============================================================================

def create_pg_engine():
    """
    Create sync SQLAlchemy engine for PostgreSQL.

    Uses psycopg2 driver for Windows compatibility.
    Uses URL.create() to properly handle special
    characters in passwords (like @, #, !).

    Returns:
        sqlalchemy.engine.Engine
    """
    from sqlalchemy.engine import URL

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=PG_DB_USER,
        password=PG_DB_PASSWORD,
        host=PG_DB_HOST,
        port=int(PG_DB_PORT),
        database=PG_DB_NAME,
    )

    engine = create_engine(
        url,
        echo=False,  # Set True for SQL debugging
        pool_size=10,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=3600,
    )
    logger.info(
        f"PostgreSQL engine created: "
        f"{PG_DB_HOST}:{PG_DB_PORT}/{PG_DB_NAME}"
    )
    return engine


# ============================================================================
# SQLite Source Reader
# ============================================================================

class SQLiteSourceReader:
    """Reads data from SQLite database with proper type handling."""

    def __init__(self, db_path: str):
        """
        Initialize SQLite connection.

        Args:
            db_path: Path to SQLite database file
        """
        if not os.path.exists(db_path):
            raise FileNotFoundError(
                f"SQLite database not found: {db_path}"
            )

        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        logger.info(f"SQLite connected: {db_path}")

    # Allowed table names for get_table_row_count
    # (prevents SQL injection via table_name)
    _VALID_TABLES = frozenset({
        'compute_jobs', 'subscriptions',
        'invoices', 'users', 'licenses',
    })

    def get_table_row_count(self, table_name: str) -> int:
        """Get row count for a table."""
        if table_name not in self._VALID_TABLES:
            raise ValueError(
                f"Invalid table name: {table_name}. "
                f"Must be one of {self._VALID_TABLES}"
            )
        cursor = self.conn.execute(
            f"SELECT COUNT(*) as count FROM {table_name}"
        )
        row = cursor.fetchone()
        return row['count'] if row else 0

    def read_compute_jobs(
        self, batch_size: int = BATCH_SIZE
    ) -> List[Dict]:
        """
        Read all compute jobs from SQLite.

        Returns:
            list: List of job dictionaries
        """
        logger.info("Reading compute_jobs from SQLite...")

        cursor = self.conn.execute(
            "SELECT * FROM compute_jobs ORDER BY created_at"
        )

        jobs = []
        for row in cursor.fetchall():
            job_dict = dict(row)

            # Parse JSON fields
            if job_dict.get('algorithm_params'):
                try:
                    job_dict['algorithm_params'] = json.loads(
                        job_dict['algorithm_params']
                    )
                except json.JSONDecodeError:
                    job_dict['algorithm_params'] = {}

            if job_dict.get('results'):
                try:
                    job_dict['results'] = json.loads(
                        job_dict['results']
                    )
                except json.JSONDecodeError:
                    job_dict['results'] = None

            # Convert TEXT primary key to UUID
            try:
                job_dict['id_uuid'] = uuid.UUID(job_dict['id'])
            except (ValueError, TypeError):
                # Generate new UUID if invalid
                job_dict['id_uuid'] = uuid.uuid4()
                logger.warning(
                    f"Invalid job ID '{job_dict['id']}', "
                    f"generated new UUID"
                )

            jobs.append(job_dict)

            if len(jobs) % batch_size == 0:
                logger.info(f"  Read {len(jobs)} jobs...")

        logger.info(f"Total compute_jobs read: {len(jobs)}")
        return jobs

    def read_subscriptions(
        self, batch_size: int = BATCH_SIZE
    ) -> List[Dict]:
        """
        Read all subscriptions from SQLite.

        Returns:
            list: List of subscription dictionaries
        """
        logger.info("Reading subscriptions from SQLite...")

        cursor = self.conn.execute(
            "SELECT * FROM subscriptions ORDER BY created_at"
        )

        subscriptions = []
        for row in cursor.fetchall():
            sub_dict = dict(row)
            subscriptions.append(sub_dict)

            if len(subscriptions) % batch_size == 0:
                logger.info(
                    f"  Read {len(subscriptions)} subscriptions..."
                )

        logger.info(
            f"Total subscriptions read: {len(subscriptions)}"
        )
        return subscriptions

    def read_invoices(
        self, batch_size: int = BATCH_SIZE
    ) -> List[Dict]:
        """
        Read all invoices from SQLite.

        Returns:
            list: List of invoice dictionaries
        """
        logger.info("Reading invoices from SQLite...")

        cursor = self.conn.execute(
            "SELECT * FROM invoices ORDER BY created_at"
        )

        invoices = []
        for row in cursor.fetchall():
            invoice_dict = dict(row)
            invoices.append(invoice_dict)

            if len(invoices) % batch_size == 0:
                logger.info(
                    f"  Read {len(invoices)} invoices..."
                )

        logger.info(f"Total invoices read: {len(invoices)}")
        return invoices

    def close(self):
        """Close SQLite connection."""
        if self.conn:
            self.conn.close()
            logger.info("SQLite connection closed")


# ============================================================================
# PostgreSQL Target Writer (SYNC - psycopg2)
# ============================================================================

class PostgreSQLTargetWriter:
    """Writes data to PostgreSQL using sync psycopg2 driver.

    Uses sync SQLAlchemy because:
    1. asyncpg has DNS resolution issues on Windows
    2. Migration is a one-time operation
    3. Sync code is simpler and more reliable
    """

    # Class-level constants for enum validation
    # (performance optimization: O(1) lookup instead of per-iteration)
    VALID_JOB_STATUSES = {s.value for s in JobStatus}
    VALID_PLAN_TYPES = {p.value for p in PlanType}
    VALID_SUBSCRIPTION_STATUSES = {
        s.value for s in SubscriptionStatus
    }

    def __init__(self, session: Session):
        """
        Initialize PostgreSQL writer.

        Args:
            session: SQLAlchemy sync session
        """
        self.session = session

    def write_compute_jobs(
        self,
        jobs: List[Dict],
        batch_size: int = BATCH_SIZE
    ) -> Tuple[int, int]:
        """
        Write compute jobs to PostgreSQL.

        Args:
            jobs: List of job dictionaries
            batch_size: Records per batch

        Returns:
            tuple: (success_count, error_count)
        """
        logger.info(
            f"Writing {len(jobs)} compute_jobs to PostgreSQL..."
        )

        success_count = 0
        error_count = 0

        for i in range(0, len(jobs), batch_size):
            batch = jobs[i:i + batch_size]

            for job in batch:
                try:
                    # Safe enum validation with fallback (O(1) lookup)
                    status_value = job.get('status', 'queued')
                    if status_value not in self.VALID_JOB_STATUSES:
                        logger.warning(
                            f"Invalid job status "
                            f"'{status_value}' for job "
                            f"{job.get('id')}, "
                            f"defaulting to 'queued'"
                        )
                        status_value = 'queued'

                    pg_job = ComputeJob(
                        id=job['id_uuid'],
                        user_id=job['user_id'],
                        license_key=job.get('license_key'),
                        problem_type=job['problem_type'],
                        qubit_count=self._safe_int(
                            job['qubit_count'], 'qubit_count'
                        ),
                        algorithm_params=job.get(
                            'algorithm_params', {}
                        ),
                        engine_used=job.get('engine_used'),
                        performance_priority=job.get(
                            'performance_priority', 'balanced'
                        ),
                        status=JobStatus(status_value),
                        results=job.get('results'),
                        execution_time_ms=job.get(
                            'execution_time_ms'
                        ),
                        ops_per_sec=job.get('ops_per_sec'),
                        progress=self._safe_int(
                            job.get('progress', 0), 'progress'
                        ),
                        error_message=job.get('error_message'),
                    )

                    # Handle timestamps
                    if job.get('created_at'):
                        pg_job.created_at = (  # type: ignore
                            self._parse_timestamp(job['created_at'])
                        )
                    if job.get('started_at'):
                        pg_job.started_at = (  # type: ignore
                            self._parse_timestamp(job['started_at'])
                        )
                    if job.get('completed_at'):
                        pg_job.completed_at = (  # type: ignore
                            self._parse_timestamp(
                                job['completed_at']
                            )
                        )

                    self.session.add(pg_job)
                    success_count += 1

                except Exception as e:
                    logger.error(
                        f"Failed to write job "
                        f"{job.get('id')}: {e}"
                    )
                    error_count += 1

            # Commit batch
            try:
                self.session.commit()
                logger.info(
                    f"  Committed batch "
                    f"{i // batch_size + 1} "
                    f"({success_count} jobs so far)"
                )
            except Exception as e:
                logger.error(f"Failed to commit batch: {e}")
                self.session.rollback()
                # Rollback undid all inserts in this batch.
                # success_count was incremented for records
                # that are now rolled back, so move them to
                # error_count.
                error_count += success_count
                success_count = 0
                logger.warning(
                    f"  Batch rolled back: "
                    f"{len(batch)} records affected"
                )

        logger.info(
            f"Compute jobs migration complete: "
            f"{success_count} success, {error_count} errors"
        )
        return success_count, error_count

    def write_subscriptions(
        self,
        subscriptions: List[Dict],
        batch_size: int = BATCH_SIZE
    ) -> Tuple[int, int]:
        """
        Write subscriptions to PostgreSQL.

        Args:
            subscriptions: List of subscription dictionaries
            batch_size: Records per batch

        Returns:
            tuple: (success_count, error_count)
        """
        logger.info(
            f"Writing {len(subscriptions)} subscriptions "
            f"to PostgreSQL..."
        )

        success_count = 0
        error_count = 0

        for i in range(0, len(subscriptions), batch_size):
            batch = subscriptions[i:i + batch_size]

            for sub in batch:
                try:
                    # Safe enum validation with fallback (O(1))
                    plan_value = sub.get('plan', 'free')
                    if plan_value not in self.VALID_PLAN_TYPES:
                        logger.warning(
                            f"Invalid plan '{plan_value}' "
                            f"for sub {sub.get('id')}, "
                            f"defaulting to 'free'"
                        )
                        plan_value = 'free'

                    status_value = sub.get('status', 'active')
                    if status_value not in (
                        self.VALID_SUBSCRIPTION_STATUSES
                    ):
                        logger.warning(
                            f"Invalid status "
                            f"'{status_value}' for sub "
                            f"{sub.get('id')}, "
                            f"defaulting to 'active'"
                        )
                        status_value = 'active'

                    pg_sub = Subscription(
                        user_id=sub['user_id'],
                        stripe_subscription_id=sub.get(
                            'stripe_subscription_id'
                        ),
                        stripe_customer_id=sub.get(
                            'stripe_customer_id'
                        ),
                        plan=PlanType(plan_value),
                        billing_cycle=sub.get(
                            'billing_cycle', 'monthly'
                        ),
                        status=SubscriptionStatus(status_value),
                        cancel_at_period_end=False,
                    )

                    # Handle timestamps
                    if sub.get('current_period_start'):
                        pg_sub.current_period_start = (  # type: ignore
                            self._parse_timestamp(
                                sub['current_period_start']
                            )
                        )
                    if sub.get('current_period_end'):
                        pg_sub.current_period_end = (  # type: ignore
                            self._parse_timestamp(
                                sub['current_period_end']
                            )
                        )
                    if sub.get('created_at'):
                        pg_sub.created_at = (  # type: ignore
                            self._parse_timestamp(
                                sub['created_at']
                            )
                        )
                    if sub.get('updated_at'):
                        pg_sub.updated_at = (  # type: ignore
                            self._parse_timestamp(
                                sub['updated_at']
                            )
                        )

                    self.session.add(pg_sub)
                    success_count += 1

                except Exception as e:
                    logger.error(
                        f"Failed to write subscription "
                        f"{sub.get('id')}: {e}"
                    )
                    error_count += 1

            # Commit batch
            try:
                self.session.commit()
                logger.info(
                    f"  Committed batch "
                    f"{i // batch_size + 1} "
                    f"({success_count} subs so far)"
                )
            except Exception as e:
                logger.error(f"Failed to commit batch: {e}")
                self.session.rollback()
                error_count += success_count
                success_count = 0
                logger.warning(
                    f"  Batch rolled back: "
                    f"{len(batch)} records affected"
                )

        logger.info(
            f"Subscriptions migration complete: "
            f"{success_count} success, {error_count} errors"
        )
        return success_count, error_count

    def write_invoices(
        self,
        invoices: List[Dict],
        sqlite_subscriptions: List[Dict],
        batch_size: int = BATCH_SIZE
    ) -> Tuple[int, int]:
        """
        Write invoices to PostgreSQL.

        Args:
            invoices: List of invoice dictionaries
            sqlite_subscriptions: SQLite subscriptions
                (for FK mapping)
            batch_size: Records per batch

        Returns:
            tuple: (success_count, error_count)
        """
        logger.info(
            f"Writing {len(invoices)} invoices to PostgreSQL..."
        )

        success_count = 0
        error_count = 0

        # Build subscription_id mapping (SQLite ID → PG ID)
        subscription_map = self._build_subscription_id_map(
            sqlite_subscriptions
        )

        for i in range(0, len(invoices), batch_size):
            batch = invoices[i:i + batch_size]

            for invoice in batch:
                try:
                    # Map subscription_id SQLite → PostgreSQL
                    sqlite_sub_id = invoice.get(
                        'subscription_id'
                    )

                    # Handle NULL subscription_id explicitly
                    if sqlite_sub_id is None:
                        logger.warning(
                            f"SKIPPING invoice "
                            f"{invoice.get('id')}: "
                            f"NULL subscription_id"
                        )
                        error_count += 1
                        continue

                    pg_sub_id = subscription_map.get(
                        sqlite_sub_id
                    )

                    # Handle unmapped subscription_id
                    # (skip to avoid FK violation)
                    if pg_sub_id is None:
                        logger.error(
                            f"SKIPPING invoice "
                            f"{invoice.get('id')}: "
                            f"subscription {sqlite_sub_id} "
                            f"not mapped. "
                            f"Manual intervention required."
                        )
                        error_count += 1
                        continue

                    pg_invoice = Invoice(
                        user_id=invoice['user_id'],
                        subscription_id=pg_sub_id,
                        stripe_invoice_id=invoice.get(
                            'stripe_invoice_id'
                        ),
                        # SQLite: amount_cents → PG: amount
                        amount=self._safe_int(
                            invoice.get(
                                'amount_cents', 0
                            ),
                            'amount_cents'
                        ),
                        # SQLite: 'USD' → PG: 'usd'
                        currency=invoice.get(
                            'currency', 'usd'
                        ).lower(),
                        status=invoice.get(
                            'status', 'pending'
                        ),
                        invoice_url=invoice.get(
                            'hosted_invoice_url'
                        ),
                    )

                    # Handle timestamps
                    if invoice.get('created_at'):
                        pg_invoice.created_at = (  # type: ignore
                            self._parse_timestamp(
                                invoice['created_at']
                            )
                        )
                    if invoice.get('paid_at'):
                        pg_invoice.paid_at = (  # type: ignore
                            self._parse_timestamp(
                                invoice['paid_at']
                            )
                        )

                    self.session.add(pg_invoice)
                    success_count += 1

                except Exception as e:
                    logger.error(
                        f"Failed to write invoice "
                        f"{invoice.get('id')}: {e}"
                    )
                    error_count += 1

            # Commit batch
            try:
                self.session.commit()
                logger.info(
                    f"  Committed batch "
                    f"{i // batch_size + 1} "
                    f"({success_count} invoices so far)"
                )
            except Exception as e:
                logger.error(f"Failed to commit batch: {e}")
                self.session.rollback()
                error_count += success_count
                success_count = 0
                logger.warning(
                    f"  Batch rolled back: "
                    f"{len(batch)} records affected"
                )

        logger.info(
            f"Invoices migration complete: "
            f"{success_count} success, {error_count} errors"
        )
        return success_count, error_count

    def _build_subscription_id_map(
        self,
        sqlite_subscriptions: List[Dict]
    ) -> Dict[int, int]:
        """
        Build mapping: SQLite subscription ID → PostgreSQL ID.

        Uses stripe_subscription_id as bridge between SQLite
        and PostgreSQL since auto-increment IDs differ.

        Args:
            sqlite_subscriptions: List of subscription dicts

        Returns:
            dict: {sqlite_id: postgresql_id}
        """
        logger.info("Building subscription ID mapping...")

        # Step 1: Get all PG subscriptions with stripe IDs
        result = self.session.execute(
            text(
                "SELECT id, stripe_subscription_id "
                "FROM subscriptions "
                "WHERE stripe_subscription_id IS NOT NULL"
            )
        )

        # Build: stripe_subscription_id -> postgresql_id
        stripe_to_pg_id: Dict[str, int] = {}
        for row in result.fetchall():
            pg_id, row_stripe_id = row
            if row_stripe_id:
                # Detect duplicate stripe_subscription_ids
                if row_stripe_id in stripe_to_pg_id:
                    logger.error(
                        f"DUPLICATE stripe_subscription_id: "
                        f"{row_stripe_id} "
                        f"(PG IDs: "
                        f"{stripe_to_pg_id[row_stripe_id]} "
                        f"and {pg_id}). Using latest."
                    )
                stripe_to_pg_id[row_stripe_id] = pg_id

        logger.info(
            f"Found {len(stripe_to_pg_id)} PostgreSQL "
            f"subscriptions with stripe IDs"
        )

        # Step 2: Map SQLite IDs to PG IDs via stripe
        mapping: Dict[int, int] = {}
        for sqlite_sub in sqlite_subscriptions:
            sqlite_id_val = sqlite_sub.get('id')
            sub_stripe_id: Optional[str] = sqlite_sub.get(
                'stripe_subscription_id'
            )

            # Skip entries with None id (defensive)
            if sqlite_id_val is None:
                logger.warning(
                    "SQLite subscription has no id, "
                    "skipping mapping"
                )
                continue

            if sub_stripe_id and sub_stripe_id in stripe_to_pg_id:
                mapping[sqlite_id_val] = (
                    stripe_to_pg_id[sub_stripe_id]
                )
                logger.debug(
                    f"Mapped SQLite sub {sqlite_id_val} -> "
                    f"PG sub {stripe_to_pg_id[sub_stripe_id]} "
                    f"(via stripe: {sub_stripe_id})"
                )
            else:
                logger.warning(
                    f"SQLite sub {sqlite_id_val} "
                    f"no PG sub "
                    f"(stripe: {sub_stripe_id})"
                )

        logger.info(
            f"Subscription ID map built: "
            f"{len(mapping)} mappings, "
            f"{len(sqlite_subscriptions) - len(mapping)} unmapped"
        )
        return mapping

    @staticmethod
    def _safe_int(
        value: Optional[any],  # noqa: F821
        field_name: str,
        default: int = 0
    ) -> int:
        """
        Safely convert value to int with logging.

        Args:
            value: Value to convert
            field_name: Field name for error logging
            default: Default value if conversion fails

        Returns:
            int: Converted value or default
        """
        if value is None:
            return default

        try:
            return int(value)
        except (ValueError, TypeError):
            logger.warning(
                f"Invalid integer for {field_name}: "
                f"{value}, using default {default}"
            )
            return default

    @staticmethod
    def _parse_timestamp(
        timestamp_str: str
    ) -> Optional[datetime]:
        """
        Parse timestamp string to datetime object.

        Args:
            timestamp_str: Timestamp string (various formats)

        Returns:
            datetime or None
        """
        if not timestamp_str:
            return None

        # Try multiple formats
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S.%fZ",
            "%Y-%m-%dT%H:%M:%S+00:00",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue

        logger.warning(
            f"Could not parse timestamp: {timestamp_str}"
        )
        return None


# ============================================================================
# Data Validation
# ============================================================================

class DataValidator:
    """Validates data integrity after migration."""

    def __init__(
        self,
        sqlite_reader: SQLiteSourceReader,
        pg_session: Session
    ):
        """
        Initialize validator.

        Args:
            sqlite_reader: SQLite source reader
            pg_session: PostgreSQL session for queries
        """
        self.sqlite_reader = sqlite_reader
        self.pg_session = pg_session

    def validate_compute_jobs(self) -> bool:
        """Validate compute_jobs migration."""
        logger.info("Validating compute_jobs...")

        sqlite_count = self.sqlite_reader.get_table_row_count(
            'compute_jobs'
        )

        result = self.pg_session.execute(
            text("SELECT COUNT(*) FROM compute_jobs")
        )
        pg_count = result.scalar()

        if sqlite_count != pg_count:
            logger.error(
                f"VALIDATION FAILED: compute_jobs "
                f"count mismatch "
                f"(SQLite: {sqlite_count}, "
                f"PostgreSQL: {pg_count})"
            )
            return False

        logger.info(
            f"compute_jobs validated: "
            f"{pg_count} records match"
        )
        return True

    def validate_subscriptions(self) -> bool:
        """Validate subscriptions migration."""
        logger.info("Validating subscriptions...")

        sqlite_count = self.sqlite_reader.get_table_row_count(
            'subscriptions'
        )

        result = self.pg_session.execute(
            text("SELECT COUNT(*) FROM subscriptions")
        )
        pg_count = result.scalar()

        if sqlite_count != pg_count:
            logger.error(
                f"VALIDATION FAILED: subscriptions "
                f"count mismatch "
                f"(SQLite: {sqlite_count}, "
                f"PostgreSQL: {pg_count})"
            )
            return False

        logger.info(
            f"subscriptions validated: "
            f"{pg_count} records match"
        )
        return True

    def validate_invoices(self) -> bool:
        """Validate invoices migration."""
        logger.info("Validating invoices...")

        sqlite_count = self.sqlite_reader.get_table_row_count(
            'invoices'
        )

        result = self.pg_session.execute(
            text("SELECT COUNT(*) FROM invoices")
        )
        pg_count = result.scalar()

        if sqlite_count != pg_count:
            logger.error(
                f"VALIDATION FAILED: invoices "
                f"count mismatch "
                f"(SQLite: {sqlite_count}, "
                f"PostgreSQL: {pg_count})"
            )
            return False

        logger.info(
            f"invoices validated: "
            f"{pg_count} records match"
        )
        return True


# ============================================================================
# Migration Orchestrator
# ============================================================================

def run_migration():
    """
    Main migration function (SYNC - psycopg2).

    Orchestrates the complete SQLite -> PostgreSQL migration:
    1. Source validation
    2. Data extraction
    3. Schema creation
    4. Data transformation & loading
    5. Data validation
    """
    logger.info("=" * 80)
    logger.info("A.B.S.O.L.U.T.E. SQLite -> PostgreSQL Migration")
    logger.info("(psycopg2 sync driver - Windows compatible)")
    logger.info("=" * 80)

    # Initialize SQLite reader
    sqlite_reader = SQLiteSourceReader(SQLITE_DB_PATH)

    # Create PostgreSQL engine
    engine = create_pg_engine()

    try:
        # ----------------------------------------------------------- #
        # Step 1: Test PostgreSQL connectivity
        # ----------------------------------------------------------- #
        logger.info("\n[Step 1/6] Testing PostgreSQL connectivity...")

        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            if result.scalar() != 1:
                logger.error("PostgreSQL connection test failed")
                sys.exit(1)

        logger.info("PostgreSQL connection successful")

        # ----------------------------------------------------------- #
        # Step 2: Create PostgreSQL schema
        # ----------------------------------------------------------- #
        logger.info("\n[Step 2/6] Creating PostgreSQL schema...")

        from api.db.database import Base  # noqa: F811

        # Import all models to register with Base.metadata
        Base.metadata.create_all(engine)

        logger.info("PostgreSQL schema created/verified")

        # ----------------------------------------------------------- #
        # Step 3: Read from SQLite
        # ----------------------------------------------------------- #
        logger.info("\n[Step 3/6] Reading data from SQLite...")

        jobs = sqlite_reader.read_compute_jobs()
        subscriptions = sqlite_reader.read_subscriptions()
        invoices = sqlite_reader.read_invoices()

        total_records = (
            len(jobs) + len(subscriptions) + len(invoices)
        )
        logger.info(f"Total records to migrate: {total_records}")

        if total_records == 0:
            logger.warning(
                "No data found in SQLite. Migration skipped."
            )
            return

        # ----------------------------------------------------------- #
        # Step 4: Write to PostgreSQL
        # ----------------------------------------------------------- #
        logger.info("\n[Step 4/6] Writing data to PostgreSQL...")

        with Session(engine) as session:
            writer = PostgreSQLTargetWriter(session)

            # Write subscriptions first (referenced by invoices)
            sub_success, sub_errors = (
                writer.write_subscriptions(subscriptions)
            )

            # Write compute jobs
            job_success, job_errors = (
                writer.write_compute_jobs(jobs)
            )

            # Write invoices (depends on subscriptions)
            inv_success, inv_errors = writer.write_invoices(
                invoices,
                subscriptions  # Pass for FK mapping
            )

        # ----------------------------------------------------------- #
        # Step 5: Validate migration
        # ----------------------------------------------------------- #
        logger.info("\n[Step 5/6] Validating data integrity...")

        with Session(engine) as session:
            validator = DataValidator(sqlite_reader, session)

            jobs_valid = validator.validate_compute_jobs()
            subs_valid = validator.validate_subscriptions()
            invs_valid = validator.validate_invoices()

        # ----------------------------------------------------------- #
        # Step 6: Summary
        # ----------------------------------------------------------- #
        logger.info("\n[Step 6/6] Migration Summary")
        logger.info("=" * 80)

        total_success = job_success + sub_success + inv_success
        total_errors = job_errors + sub_errors + inv_errors

        logger.info(
            f"Compute Jobs:      {job_success} success, "
            f"{job_errors} errors"
        )
        logger.info(
            f"Subscriptions:     {sub_success} success, "
            f"{sub_errors} errors"
        )
        logger.info(
            f"Invoices:          {inv_success} success, "
            f"{inv_errors} errors"
        )
        logger.info("-" * 80)
        logger.info(
            f"TOTAL:             {total_success} success, "
            f"{total_errors} errors"
        )
        logger.info("=" * 80)

        if total_errors > 0:
            logger.warning(
                f"Migration completed with {total_errors} "
                f"errors. Review logs for details."
            )
        else:
            logger.info(
                "Migration completed successfully "
                "with 0 errors!"
            )

        # Validation results
        all_valid = jobs_valid and subs_valid and invs_valid
        if all_valid:
            logger.info("All validation checks PASSED")
        else:
            logger.error("Some validation checks FAILED")

    except Exception as e:
        logger.error(
            f"Migration failed with error: {e}",
            exc_info=True
        )
        sys.exit(1)
    finally:
        # Cleanup
        sqlite_reader.close()
        engine.dispose()
        logger.info("Cleanup complete")

    logger.info("\nMigration process complete.")


# ============================================================================
# Entry Point
# ============================================================================

if __name__ == "__main__":
    # Check if SQLite database exists
    if not os.path.exists(SQLITE_DB_PATH):
        logger.error(
            f"SQLite database not found: {SQLITE_DB_PATH}"
        )
        logger.info(
            "Set SQLITE_DB_PATH environment variable "
            "to the correct path"
        )
        sys.exit(1)

    # Check psycopg2 is available
    try:
        import psycopg2  # noqa: F401
    except ImportError:
        logger.error(
            "psycopg2 not installed. "
            "Install with: pip install psycopg2-binary"
        )
        sys.exit(1)

    # Run migration (SYNC - no asyncio.run needed)
    run_migration()
