"""
A.B.S.O.L.U.T.E. - Compute & Billing Database Handler

Extends the existing business database with:
- compute_jobs table for job persistence
- subscriptions table for billing persistence
- invoices table for invoice tracking

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: 18 квітня 2026
"""

import sqlite3
import logging
from typing import Dict, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class ComputeDatabaseHandler:
    """
    Database handler for compute jobs and billing.

    Uses SQLite for development, can be migrated to PostgreSQL for production.
    """

    def __init__(self, db_path: str = None):
        """
        Initialize database connection with compute & billing tables.

        Args:
            db_path: Path to SQLite database file (defaults to DATA_DIR/realityforge.db)
        """
        import os
        if db_path is None:
            data_dir = os.environ.get("DATA_DIR", "data")
            db_path = f"{data_dir}/realityforge.db"
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

        # WAL mode gives better concurrency; falls back silently on read-only volumes
        try:
            self.conn.execute("PRAGMA journal_mode=WAL")
        except Exception:
            pass
        self.conn.execute("PRAGMA foreign_keys=ON")

        self._initialize_compute_schema()
        logger.info(f"ComputeDatabaseHandler initialized: {db_path}")

    def _initialize_compute_schema(self):
        """Create compute & billing tables if not exist"""
        schema_sql = """
        -- Compute Jobs Table
        CREATE TABLE IF NOT EXISTS compute_jobs (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            license_key TEXT,
            
            -- Job parameters
            problem_type TEXT NOT NULL,
            qubit_count INTEGER NOT NULL,
            algorithm_params TEXT DEFAULT '{}',
            engine_used TEXT,
            performance_priority TEXT DEFAULT 'balanced',
            
            -- Job status
            status TEXT NOT NULL DEFAULT 'queued',
            -- queued, running, completed, failed, cancelled
            
            -- Results
            results TEXT,
            execution_time_ms REAL,
            ops_per_sec REAL,
            progress INTEGER DEFAULT 0,
            
            -- Metadata
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            started_at TIMESTAMP,
            completed_at TIMESTAMP,
            error_message TEXT
        );
        
        -- Subscriptions Table
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            
            -- Stripe integration
            stripe_subscription_id TEXT UNIQUE,
            stripe_customer_id TEXT,
            
            -- Plan details
            plan TEXT NOT NULL,
            billing_cycle TEXT DEFAULT 'monthly',
            status TEXT DEFAULT 'active',
            -- active, cancelled, past_due, trialing
            
            -- Pricing
            amount_cents INTEGER,
            current_period_start TIMESTAMP,
            current_period_end TIMESTAMP,
            
            -- Metadata
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            cancelled_at TIMESTAMP
        );
        
        -- Invoices Table
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            subscription_id INTEGER,
            
            -- Stripe integration
            stripe_invoice_id TEXT UNIQUE,
            
            -- Invoice details
            amount_cents INTEGER NOT NULL,
            currency TEXT DEFAULT 'USD',
            status TEXT DEFAULT 'pending',
            -- pending, paid, open, void, uncollectible
            
            -- URLs
            invoice_pdf_url TEXT,
            hosted_invoice_url TEXT,
            
            -- Metadata
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            paid_at TIMESTAMP,
            due_date TIMESTAMP,
            
            FOREIGN KEY (subscription_id) REFERENCES subscriptions(id)
        );
        
        -- Indexes for performance
        CREATE INDEX IF NOT EXISTS idx_jobs_user_id ON compute_jobs(user_id);
        CREATE INDEX IF NOT EXISTS idx_jobs_status ON compute_jobs(status);
        CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON compute_jobs(created_at);
        
        CREATE INDEX IF NOT EXISTS idx_subscriptions_user_id ON subscriptions(user_id);
        CREATE INDEX IF NOT EXISTS idx_subscriptions_status ON subscriptions(status);
        CREATE INDEX IF NOT EXISTS idx_subscriptions_stripe_id ON subscriptions(stripe_subscription_id);
        
        CREATE INDEX IF NOT EXISTS idx_invoices_user_id ON invoices(user_id);
        CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices(status);
        CREATE INDEX IF NOT EXISTS idx_invoices_stripe_id ON invoices(stripe_invoice_id);
        """

        self.conn.executescript(schema_sql)
        self.conn.commit()
        logger.info("Compute & billing schema initialized")

    # ========================================================================
    # COMPUTE JOBS
    # ========================================================================

    def create_job(self, job_id: str, user_id: str, problem_type: str,
                   qubit_count: int, algorithm_params: dict = None,
                   license_key: str = None, engine_used: str = None,
                   performance_priority: str = "balanced") -> bool:
        """
        Create a new compute job.

        Args:
            job_id: Unique job identifier (UUID)
            user_id: User identifier
            problem_type: Type of problem
            qubit_count: Number of qubits
            algorithm_params: Algorithm-specific parameters
            license_key: User's license key
            engine_used: Engine selected for computation
            performance_priority: speed/accuracy/balanced

        Returns:
            bool: True if created successfully
        """
        import json

        try:
            self.conn.execute(
                """INSERT INTO compute_jobs 
                   (id, user_id, license_key, problem_type, qubit_count, 
                    algorithm_params, engine_used, performance_priority)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (job_id, user_id, license_key, problem_type, qubit_count,
                 json.dumps(algorithm_params or {}), engine_used, performance_priority)
            )
            self.conn.commit()
            logger.info(f"Job created: {job_id} for user {user_id}")
            return True
        except sqlite3.IntegrityError as e:
            logger.error(f"Job creation failed (duplicate ID): {e}")
            return False
        except sqlite3.Error as e:
            logger.error(f"Job creation failed: {e}")
            return False

    def get_job(self, job_id: str, user_id: str = None) -> Optional[Dict]:
        """
        Get job by ID with RLS enforcement.

        Args:
            job_id: Job identifier
            user_id: Requesting user ID (for RLS enforcement)

        Returns:
            dict: Job details or None

        Note:
            If user_id is provided, only returns job if owned by user
            (RLS enforcement). Admin can pass user_id=None to access all.
        """
        import json

        # RLS enforcement: filter by user_id if provided
        if user_id:
            cursor = self.conn.execute(
                "SELECT * FROM compute_jobs WHERE id = ? AND user_id = ?",
                (job_id, user_id)
            )
        else:
            cursor = self.conn.execute(
                "SELECT * FROM compute_jobs WHERE id = ?",
                (job_id,)
            )
        row = cursor.fetchone()

        if row:
            job_dict = dict(row)
            # Parse JSON fields
            if job_dict.get('algorithm_params'):
                job_dict['algorithm_params'] = json.loads(
                    job_dict['algorithm_params'])
            if job_dict.get('results'):
                job_dict['results'] = json.loads(job_dict['results'])
            return job_dict
        return None

    def list_jobs(self, user_id: str, limit: int = 50,
                  offset: int = 0, status_filter: str = None) -> List[Dict]:
        """
        List jobs for a user.

        Args:
            user_id: User identifier
            limit: Number of jobs to return
            offset: Pagination offset
            status_filter: Filter by status (optional)

        Returns:
            list: List of job dictionaries
        """
        import json

        if status_filter:
            cursor = self.conn.execute(
                """SELECT * FROM compute_jobs 
                   WHERE user_id = ? AND status = ?
                   ORDER BY created_at DESC
                   LIMIT ? OFFSET ?""",
                (user_id, status_filter, limit, offset)
            )
        else:
            cursor = self.conn.execute(
                """SELECT * FROM compute_jobs 
                   WHERE user_id = ?
                   ORDER BY created_at DESC
                   LIMIT ? OFFSET ?""",
                (user_id, limit, offset)
            )

        jobs = []
        for row in cursor.fetchall():
            job_dict = dict(row)
            # Parse JSON fields
            if job_dict.get('algorithm_params'):
                job_dict['algorithm_params'] = json.loads(
                    job_dict['algorithm_params'])
            if job_dict.get('results'):
                job_dict['results'] = json.loads(job_dict['results'])
            jobs.append(job_dict)

        return jobs

    def update_job_status(
        self, job_id: str, status: str,
        results: dict = None, execution_time_ms: float = None,
        ops_per_sec: float = None, error_message: str = None,
        progress: int = None, user_id: str = None
    ) -> bool:
        """
        Update job status and results with optional RLS enforcement.

        Args:
            job_id: Job identifier
            status: New status
            results: Computation results (optional)
            execution_time_ms: Execution time in milliseconds
            ops_per_sec: Operations per second
            error_message: Error message if failed
            progress: Progress percentage (0-100)
            user_id: Requesting user ID (for RLS enforcement)

        Returns:
            bool: True if updated successfully
        """
        import json

        try:
            # RLS enforcement: verify ownership if user_id provided
            if user_id:
                job = self.get_job(job_id, user_id=user_id)
                if not job:
                    logger.warning(
                        f"RLS: user {user_id} attempted to update "
                        f"non-owned job {job_id}"
                    )
                    return False

            updates = []
            params = []

            updates.append("status = ?")
            params.append(status)

            if results is not None:
                updates.append("results = ?")
                params.append(json.dumps(results))

            if execution_time_ms is not None:
                updates.append("execution_time_ms = ?")
                params.append(execution_time_ms)

            if ops_per_sec is not None:
                updates.append("ops_per_sec = ?")
                params.append(ops_per_sec)

            if error_message is not None:
                updates.append("error_message = ?")
                params.append(error_message)

            if progress is not None:
                updates.append("progress = ?")
                params.append(progress)

            if status in ['completed', 'failed', 'cancelled']:
                updates.append("completed_at = ?")
                params.append(datetime.now().isoformat())

            if status == 'running' and not any('started_at' in u for u in updates):
                updates.append("started_at = ?")
                params.append(datetime.now().isoformat())

            params.append(job_id)

            sql = f"UPDATE compute_jobs SET {', '.join(updates)} WHERE id = ?"
            self.conn.execute(sql, params)
            self.conn.commit()

            logger.info(f"Job {job_id} updated: status={status}")
            return True
        except sqlite3.Error as e:
            logger.error(f"Job update failed: {e}")
            return False

    def cancel_job(self, job_id: str, user_id: str = None) -> bool:
        """
        Cancel a job with RLS enforcement.

        Args:
            job_id: Job identifier
            user_id: Requesting user ID (for RLS enforcement)

        Returns:
            bool: True if cancelled successfully

        Note:
            If user_id is provided, only cancels if job is owned by user
        """
        # RLS: verify ownership before cancelling
        if user_id:
            job = self.get_job(job_id, user_id=user_id)
            if not job:
                logger.warning(
                    f"RLS: user {user_id} attempted to cancel "
                    f"non-owned job {job_id}"
                )
                return False
        return self.update_job_status(job_id, 'cancelled')

    def get_job_count(self, user_id: str, status_filter: str = None) -> int:
        """
        Get job count for a user.

        Args:
            user_id: User identifier
            status_filter: Filter by status (optional)

        Returns:
            int: Job count
        """
        if status_filter:
            cursor = self.conn.execute(
                "SELECT COUNT(*) as count "
                "FROM compute_jobs "
                "WHERE user_id = ? AND status = ?",
                (user_id, status_filter)
            )
        else:
            cursor = self.conn.execute(
                "SELECT COUNT(*) as count FROM compute_jobs WHERE user_id = ?",
                (user_id,)
            )

        row = cursor.fetchone()
        return row['count'] if row else 0

    # ========================================================================
    # SUBSCRIPTIONS
    # ========================================================================

    def create_subscription(self, user_id: str, plan: str,
                            stripe_subscription_id: str = None,
                            stripe_customer_id: str = None,
                            billing_cycle: str = "monthly",
                            amount_cents: int = 0,
                            current_period_start: str = None,
                            current_period_end: str = None) -> Optional[int]:
        """
        Create a new subscription.

        Args:
            user_id: User identifier
            plan: Plan type (starter, professional, enterprise, unlimited)
            stripe_subscription_id: Stripe subscription ID
            stripe_customer_id: Stripe customer ID
            billing_cycle: monthly or annual
            amount_cents: Amount in cents

        Returns:
            int: Subscription ID or None if failed
        """
        try:
            cursor = self.conn.execute(
                """INSERT INTO subscriptions
                   (user_id, stripe_subscription_id, stripe_customer_id,
                    plan, billing_cycle, amount_cents,
                    current_period_start, current_period_end)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   RETURNING id""",
                (user_id, stripe_subscription_id, stripe_customer_id,
                 plan, billing_cycle, amount_cents,
                 current_period_start, current_period_end)
            )
            row = cursor.fetchone()  # must read RETURNING before commit
            self.conn.commit()
            subscription_id = row['id'] if row else None

            logger.info(
                f"Subscription created: {subscription_id} for user {user_id}")
            return subscription_id
        except sqlite3.IntegrityError as e:
            logger.error(f"Subscription creation failed (duplicate): {e}")
            return None
        except sqlite3.Error as e:
            logger.error(f"Subscription creation failed: {e}")
            return None

    def get_subscription(self, user_id: str) -> Optional[Dict]:
        """
        Get active subscription for a user.

        Args:
            user_id: User identifier

        Returns:
            dict: Subscription details or None
        """
        cursor = self.conn.execute(
            """SELECT * FROM subscriptions 
               WHERE user_id = ? AND status = 'active'
               ORDER BY created_at DESC
               LIMIT 1""",
            (user_id,)
        )
        row = cursor.fetchone()
        return dict(row) if row else None

    def update_subscription(self, subscription_id: int,
                            status: str = None,
                            stripe_subscription_id: str = None,
                            current_period_start: str = None,
                            current_period_end: str = None) -> bool:
        """
        Update subscription details.

        Args:
            subscription_id: Subscription ID
            status: New status
            stripe_subscription_id: New Stripe subscription ID
            current_period_start: Period start date
            current_period_end: Period end date

        Returns:
            bool: True if updated successfully
        """
        try:
            updates = []
            params = []

            if status is not None:
                updates.append("status = ?")
                params.append(status)

                if status == 'cancelled':
                    updates.append("cancelled_at = ?")
                    params.append(datetime.now().isoformat())

            if stripe_subscription_id is not None:
                updates.append("stripe_subscription_id = ?")
                params.append(stripe_subscription_id)

            if current_period_start is not None:
                updates.append("current_period_start = ?")
                params.append(current_period_start)

            if current_period_end is not None:
                updates.append("current_period_end = ?")
                params.append(current_period_end)

            if not updates:
                return True

            updates.append("updated_at = ?")
            params.append(datetime.now().isoformat())

            params.append(subscription_id)

            sql = f"UPDATE subscriptions SET {', '.join(updates)} WHERE id = ?"
            self.conn.execute(sql, params)
            self.conn.commit()

            logger.info(f"Subscription {subscription_id} updated")
            return True
        except sqlite3.Error as e:
            logger.error(f"Subscription update failed: {e}")
            return False

    # ========================================================================
    # INVOICES
    # ========================================================================

    def create_invoice(self, user_id: str, amount_cents: int,
                       subscription_id: int = None,
                       stripe_invoice_id: str = None,
                       currency: str = "USD",
                       invoice_pdf_url: str = None,
                       hosted_invoice_url: str = None,
                       due_date: str = None) -> Optional[int]:
        """
        Create a new invoice.

        Args:
            user_id: User identifier
            amount_cents: Amount in cents
            subscription_id: Associated subscription ID
            stripe_invoice_id: Stripe invoice ID
            currency: Currency code
            invoice_pdf_url: PDF download URL
            hosted_invoice_url: Hosted invoice URL
            due_date: Due date

        Returns:
            int: Invoice ID or None if failed
        """
        try:
            cursor = self.conn.execute(
                """INSERT INTO invoices 
                   (user_id, subscription_id, stripe_invoice_id, amount_cents,
                    currency, invoice_pdf_url, hosted_invoice_url, due_date)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   RETURNING id""",
                (user_id, subscription_id, stripe_invoice_id, amount_cents,
                 currency, invoice_pdf_url, hosted_invoice_url, due_date)
            )
            row = cursor.fetchone()  # read RETURNING before commit
            self.conn.commit()
            invoice_id = row['id'] if row else None

            logger.info(f"Invoice created: {invoice_id} for user {user_id}")
            return invoice_id
        except sqlite3.IntegrityError as e:
            logger.error(f"Invoice creation failed (duplicate): {e}")
            return None
        except sqlite3.Error as e:
            logger.error(f"Invoice creation failed: {e}")
            return None

    def list_invoices(self, user_id: str, limit: int = 50,
                      offset: int = 0) -> List[Dict]:
        """
        List invoices for a user.

        Args:
            user_id: User identifier
            limit: Number of invoices to return
            offset: Pagination offset

        Returns:
            list: List of invoice dictionaries
        """
        cursor = self.conn.execute(
            """SELECT * FROM invoices 
               WHERE user_id = ?
               ORDER BY created_at DESC
               LIMIT ? OFFSET ?""",
            (user_id, limit, offset)
        )

        return [dict(row) for row in cursor.fetchall()]

    def update_invoice_status(self, invoice_id: int, status: str,
                              paid_at: str = None) -> bool:
        """
        Update invoice status.

        Args:
            invoice_id: Invoice ID
            status: New status
            paid_at: Payment timestamp

        Returns:
            bool: True if updated successfully
        """
        try:
            if paid_at:
                self.conn.execute(
                    "UPDATE invoices SET status = ?, paid_at = ? WHERE id = ?",
                    (status, paid_at, invoice_id)
                )
            else:
                self.conn.execute(
                    "UPDATE invoices SET status = ? WHERE id = ?",
                    (status, invoice_id)
                )
            self.conn.commit()

            logger.info(f"Invoice {invoice_id} status updated: {status}")
            return True
        except sqlite3.Error as e:
            logger.error(f"Invoice update failed: {e}")
            return False

    # ========================================================================
    # ANALYTICS
    # ========================================================================

    def get_compute_analytics(self, user_id: str = None,
                              days: int = 30) -> Dict:
        """
        Get compute analytics.

        Args:
            user_id: User identifier (optional, None for all users)
            days: Number of days to look back

        Returns:
            dict: Analytics data
        """
        if user_id:
            cursor = self.conn.execute(
                """SELECT 
                       COUNT(*) as total_jobs,
                       COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_jobs,
                       COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_jobs,
                       AVG(execution_time_ms) as avg_execution_time,
                       AVG(ops_per_sec) as avg_ops_per_sec,
                       SUM(execution_time_ms) as total_execution_time
                   FROM compute_jobs
                   WHERE user_id = ?
                   AND created_at >= datetime('now', ?)""",
                (user_id, f"-{days} days")
            )
        else:
            cursor = self.conn.execute(
                """SELECT 
                       COUNT(*) as total_jobs,
                       COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed_jobs,
                       COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_jobs,
                       AVG(execution_time_ms) as avg_execution_time,
                       AVG(ops_per_sec) as avg_ops_per_sec
                   FROM compute_jobs
                   WHERE created_at >= datetime('now', ?)""",
                (f"-{days} days",)
            )

        row = cursor.fetchone()
        return dict(row) if row else {}

    def get_revenue_analytics(self, days: int = 30) -> Dict:
        """
        Get revenue analytics.

        Args:
            days: Number of days to look back

        Returns:
            dict: Revenue analytics
        """
        cursor = self.conn.execute(
            """SELECT 
                   COUNT(*) as total_invoices,
                   COUNT(CASE WHEN status = 'paid' THEN 1 END) as paid_invoices,
                   SUM(CASE WHEN status = 'paid' THEN amount_cents ELSE 0 END) as total_revenue_cents,
                   AVG(CASE WHEN status = 'paid' THEN amount_cents ELSE NULL END) as avg_invoice_cents
               FROM invoices
               WHERE created_at >= datetime('now', ?)""",
            (f"-{days} days",)
        )

        row = cursor.fetchone()
        return dict(row) if row else {}

    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")

    def __del__(self):
        """Ensure connection is closed on deletion"""
        self.close()
