"""
Database Handler - Customer & Mission Tracking

Migrated from SQLite to PostgreSQL for production deployment.
Purpose: PostgreSQL database for customer management, usage tracking, billing
Production: Supports revenue tracking for 60% charity allocation

Migration Date: April 22, 2026
Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from api.db.database import AsyncSessionLocal, get_db_context

logger = logging.getLogger(__name__)


class DatabaseHandler:
    """
    Production database handler for RealityForge Ω-7 MAXIMA.

    Manages:
    - Customer accounts
    - Usage tracking
    - Billing records
    - Mission logs
    - Charity allocation tracking (60% to ZSU)

    Backend: PostgreSQL with async connection pooling
    """

    def __init__(self, db_session: Optional[AsyncSession] = None):
        """
        Initialize database handler with optional session.

        Args:
            db_session: AsyncSession for database operations.
                       If None, will create session from pool.
        """
        self._session = db_session
        self._owns_session = db_session is None

    async def _get_session(self) -> AsyncSession:
        """Get database session."""
        if self._session:
            return self._session
        # Create new session from pool
        session = AsyncSessionLocal()
        self._session = session
        self._owns_session = True
        return session

    async def _close_session(self):
        """Close session if we own it."""
        if self._owns_session and self._session:
            await self._session.close()
            self._session = None
            self._owns_session = False

    async def _initialize_schema(self):
        """
        Create database schema if not exists.

        ⚠️  PRODUCTION NOTICE:
        This method is for DEVELOPMENT/TESTING only.
        In production, use Alembic migrations instead:
            alembic upgrade head

        Migration file: alembic/versions/business_001_initial.py

        Each CREATE TABLE and CREATE INDEX statement is executed
        individually to ensure asyncpg compatibility (asyncpg does
        not support multi-statement SQL in prepared statements).
        """
        # Define individual table creation statements
        table_statements = [
            # Customer accounts
            (
                "customers",
                """
                CREATE TABLE IF NOT EXISTS customers (
                    id SERIAL PRIMARY KEY,
                    customer_id VARCHAR(255) UNIQUE NOT NULL,
                    company_name VARCHAR(255) NOT NULL,
                    contact_email VARCHAR(255) NOT NULL,
                    plan_type VARCHAR(50) DEFAULT 'beta',
                    monthly_revenue REAL DEFAULT 0.0,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    status VARCHAR(50) DEFAULT 'active'
                )
                """
            ),
            # Usage tracking
            (
                "usage_logs",
                """
                CREATE TABLE IF NOT EXISTS usage_logs (
                    id SERIAL PRIMARY KEY,
                    customer_id VARCHAR(255) NOT NULL,
                    endpoint VARCHAR(255) NOT NULL,
                    qubit_count INTEGER NOT NULL,
                    computation_time REAL NOT NULL,
                    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
                )
                """
            ),
            # Billing records
            (
                "billing",
                """
                CREATE TABLE IF NOT EXISTS billing (
                    id SERIAL PRIMARY KEY,
                    customer_id VARCHAR(255) NOT NULL,
                    amount REAL NOT NULL,
                    currency VARCHAR(10) DEFAULT 'USD',
                    billing_period VARCHAR(50) NOT NULL,
                    paid BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
                )
                """
            ),
            # Charity allocation tracking
            (
                "charity_allocations",
                """
                CREATE TABLE IF NOT EXISTS charity_allocations (
                    id SERIAL PRIMARY KEY,
                    total_revenue REAL NOT NULL,
                    charity_amount REAL NOT NULL,
                    charity_percent REAL DEFAULT 0.60,
                    charity_fund VARCHAR(255) DEFAULT 'Come Back Alive Foundation',
                    allocation_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                )
                """
            ),
            # Mission logs (original functionality)
            (
                "missions",
                """
                CREATE TABLE IF NOT EXISTS missions (
                    id SERIAL PRIMARY KEY,
                    mission_id VARCHAR(255) UNIQUE NOT NULL,
                    qubits INTEGER NOT NULL,
                    target_count INTEGER NOT NULL,
                    timestamp VARCHAR(50) NOT NULL,
                    status VARCHAR(50) DEFAULT 'running'
                )
                """
            ),
            # Verification logs (original functionality)
            (
                "verification_logs",
                """
                CREATE TABLE IF NOT EXISTS verification_logs (
                    id SERIAL PRIMARY KEY,
                    mission_id VARCHAR(255) NOT NULL,
                    agent_name VARCHAR(255) NOT NULL,
                    probability REAL,
                    shadow_amplitude REAL,
                    light_amplitude REAL,
                    unitarity_verified BOOLEAN,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (mission_id) REFERENCES missions(mission_id)
                )
                """
            ),
        ]

        # Define index creation statements
        index_statements = [
            (
                "idx_usage_customer",
                "CREATE INDEX IF NOT EXISTS idx_usage_customer ON usage_logs(customer_id)"
            ),
            (
                "idx_usage_timestamp",
                "CREATE INDEX IF NOT EXISTS idx_usage_timestamp ON usage_logs(timestamp)"
            ),
            (
                "idx_billing_customer",
                "CREATE INDEX IF NOT EXISTS idx_billing_customer ON billing(customer_id)"
            ),
            (
                "idx_mission",
                "CREATE INDEX IF NOT EXISTS idx_mission ON verification_logs(mission_id)"
            ),
            (
                "idx_verification_timestamp",
                "CREATE INDEX IF NOT EXISTS idx_verification_timestamp ON verification_logs(created_at)"
            ),
        ]

        # Execute table creation statements individually
        async with get_db_context() as session:
            # Create tables
            for table_name, create_sql in table_statements:
                try:
                    await session.execute(text(create_sql.strip()))
                    logger.info(
                        f"Table '{table_name}' created or already exists")
                except SQLAlchemyError as e:
                    logger.error(f"Failed to create table '{table_name}': {e}")
                    raise

            # Create indexes
            for index_name, create_sql in index_statements:
                try:
                    await session.execute(text(create_sql.strip()))
                    logger.info(
                        f"Index '{index_name}' created or already exists")
                except SQLAlchemyError as e:
                    logger.error(f"Failed to create index '{index_name}': {e}")
                    raise

            # Commit all changes
            await session.commit()

        logger.info(
            "Database schema initialized successfully (6 tables, 5 indexes)")

    # ========================================================================
    # CUSTOMER MANAGEMENT
    # ========================================================================

    async def create_customer(self, customer_id: str, company_name: str,
                              contact_email: str, plan_type: str = "beta") -> bool:
        """
        Register new customer

        Args:
            customer_id: Unique customer identifier
            company_name: Company name
            contact_email: Contact email
            plan_type: Subscription plan (beta, basic, pro, enterprise)

        Returns:
            bool: True if created successfully
        """
        session = await self._get_session()
        try:
            await session.execute(
                text("""
                    INSERT INTO customers (customer_id, company_name, 
                    contact_email, plan_type) VALUES (:customer_id, :company_name, 
                    :contact_email, :plan_type)
                """),
                {
                    "customer_id": customer_id,
                    "company_name": company_name,
                    "contact_email": contact_email,
                    "plan_type": plan_type
                }
            )
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to create customer {customer_id}: {e}")
            return False

    async def get_customer(self, customer_id: str) -> Optional[Dict]:
        """Get customer by ID"""
        session = await self._get_session()
        try:
            result = await session.execute(
                text("SELECT * FROM customers WHERE customer_id = :customer_id"),
                {"customer_id": customer_id}
            )
            row = result.fetchone()
            if row:
                return dict(row._mapping)
            return None
        except SQLAlchemyError as e:
            logger.error(f"Failed to get customer {customer_id}: {e}")
            return None

    async def update_customer_revenue(self, customer_id: str,
                                      monthly_revenue: float) -> bool:
        """Update customer monthly revenue"""
        session = await self._get_session()
        try:
            await session.execute(
                text("""
                    UPDATE customers SET monthly_revenue = :monthly_revenue 
                    WHERE customer_id = :customer_id
                """),
                {
                    "monthly_revenue": monthly_revenue,
                    "customer_id": customer_id
                }
            )
            await session.commit()
            return True
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to update revenue for {customer_id}: {e}")
            return False

    async def list_customers(self, status: str = "active") -> List[Dict]:
        """List all customers with given status"""
        session = await self._get_session()
        try:
            result = await session.execute(
                text("""
                    SELECT * FROM customers WHERE status = :status 
                    ORDER BY created_at DESC
                """),
                {"status": status}
            )
            return [dict(row._mapping) for row in result.fetchall()]
        except SQLAlchemyError as e:
            logger.error(f"Failed to list customers: {e}")
            return []

    # ========================================================================
    # USAGE TRACKING
    # ========================================================================

    async def log_usage(self, customer_id: str, endpoint: str,
                        qubit_count: int, computation_time: float):
        """
        Log API usage

        Args:
            customer_id: Customer identifier
            endpoint: API endpoint called
            qubit_count: Number of qubits used
            computation_time: Computation time in seconds
        """
        session = await self._get_session()
        try:
            await session.execute(
                text("""
                    INSERT INTO usage_logs (customer_id, endpoint, 
                    qubit_count, computation_time) VALUES (:customer_id, 
                    :endpoint, :qubit_count, :computation_time)
                """),
                {
                    "customer_id": customer_id,
                    "endpoint": endpoint,
                    "qubit_count": qubit_count,
                    "computation_time": computation_time
                }
            )
            await session.commit()
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to log usage: {e}")
            raise

    async def get_usage_stats(self, customer_id: str,
                              days: int = 30) -> Dict:
        """
        Get usage statistics for customer

        Args:
            customer_id: Customer identifier
            days: Number of days to look back (minimum 1)

        Returns:
            Dictionary with usage statistics
        """
        # Ensure minimum 1 day to avoid future timestamp filter
        days = max(1, days)

        session = await self._get_session()
        try:
            result = await session.execute(
                text("""
                    SELECT COUNT(*) as total_requests, 
                    AVG(computation_time) as avg_time, 
                    SUM(computation_time) as total_time, 
                    AVG(qubit_count) as avg_qubits 
                    FROM usage_logs 
                    WHERE customer_id = :customer_id 
                    AND timestamp >= NOW() - (INTERVAL '1 day' * :days)
                """),
                {
                    "customer_id": customer_id,
                    "days": days
                }
            )
            row = result.fetchone()
            if row:
                return dict(row._mapping)
            return {}
        except SQLAlchemyError as e:
            logger.error(f"Failed to get usage stats for {customer_id}: {e}")
            return {}

    # ========================================================================
    # BILLING
    # ========================================================================

    async def create_billing_record(self, customer_id: str, amount: float,
                                    billing_period: str) -> bool:
        """
        Create billing record

        Args:
            customer_id: Customer identifier
            amount: Billing amount
            billing_period: Billing period (e.g., "2026-04")

        Returns:
            bool: True if created successfully
        """
        session = await self._get_session()
        try:
            await session.execute(
                text("""
                    INSERT INTO billing (customer_id, amount, billing_period) 
                    VALUES (:customer_id, :amount, :billing_period)
                """),
                {
                    "customer_id": customer_id,
                    "amount": amount,
                    "billing_period": billing_period
                }
            )
            await session.commit()
            return True
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to create billing record: {e}")
            return False

    async def get_unpaid_bills(self, customer_id: str) -> List[Dict]:
        """Get all unpaid bills for customer"""
        session = await self._get_session()
        try:
            result = await session.execute(
                text("""
                    SELECT * FROM billing 
                    WHERE customer_id = :customer_id AND paid = FALSE 
                    ORDER BY created_at DESC
                """),
                {"customer_id": customer_id}
            )
            return [dict(row._mapping) for row in result.fetchall()]
        except SQLAlchemyError as e:
            logger.error(f"Failed to get unpaid bills for {customer_id}: {e}")
            return []

    async def mark_bill_paid(self, bill_id: int) -> bool:
        """Mark bill as paid"""
        session = await self._get_session()
        try:
            await session.execute(
                text("UPDATE billing SET paid = TRUE WHERE id = :bill_id"),
                {"bill_id": bill_id}
            )
            await session.commit()
            return True
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to mark bill {bill_id} as paid: {e}")
            return False

    # ========================================================================
    # CHARITY ALLOCATION (60% TO ZSU)
    # ========================================================================

    async def record_charity_allocation(self, total_revenue: float) -> Dict:
        """
        Record charity allocation (60% to Come Back Alive Foundation)

        Args:
            total_revenue: Total revenue amount

        Returns:
            Dictionary with allocation details
        """
        charity_amount = total_revenue * 0.60

        session = await self._get_session()
        try:
            await session.execute(
                text("""
                    INSERT INTO charity_allocations 
                    (total_revenue, charity_amount) VALUES (:total_revenue, 
                    :charity_amount)
                """),
                {
                    "total_revenue": total_revenue,
                    "charity_amount": charity_amount
                }
            )
            await session.commit()

            return {
                "total_revenue": total_revenue,
                "charity_amount": charity_amount,
                "charity_percent": 60.0,
                "charity_fund": "Come Back Alive Foundation"
            }
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to record charity allocation: {e}")
            raise

    async def get_charity_summary(self) -> Dict:
        """Get total charity allocation summary"""
        session = await self._get_session()
        try:
            result = await session.execute(
                text("""
                    SELECT SUM(total_revenue) as total_revenue, 
                    SUM(charity_amount) as total_donated, 
                    COUNT(*) as allocation_count 
                    FROM charity_allocations
                """)
            )
            row = result.fetchone()
            if row:
                return dict(row._mapping)
            return {}
        except SQLAlchemyError as e:
            logger.error(f"Failed to get charity summary: {e}")
            return {}

    # ========================================================================
    # MISSION LOGS (ORIGINAL FUNCTIONALITY)
    # ========================================================================

    async def create_mission(self, mission_id: str, qubits: int,
                             target_count: int) -> bool:
        """Create mission record (original functionality)"""
        session = await self._get_session()
        try:
            timestamp = datetime.now().isoformat()
            await session.execute(
                text("""
                    INSERT INTO missions (mission_id, qubits, 
                    target_count, timestamp) VALUES (:mission_id, :qubits, 
                    :target_count, :timestamp)
                """),
                {
                    "mission_id": mission_id,
                    "qubits": qubits,
                    "target_count": target_count,
                    "timestamp": timestamp
                }
            )
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to create mission {mission_id}: {e}")
            return False

    async def log_verification(self, mission_id: str, agent_name: str,
                               probability: float, shadow_amplitude: float,
                               light_amplitude: float,
                               unitarity_verified: bool):
        """Log verification result (original functionality)"""
        session = await self._get_session()
        try:
            await session.execute(
                text("""
                    INSERT INTO verification_logs 
                    (mission_id, agent_name, probability, 
                    shadow_amplitude, light_amplitude, 
                    unitarity_verified) VALUES (:mission_id, :agent_name, 
                    :probability, :shadow_amplitude, :light_amplitude, 
                    :unitarity_verified)
                """),
                {
                    "mission_id": mission_id,
                    "agent_name": agent_name,
                    "probability": probability,
                    "shadow_amplitude": shadow_amplitude,
                    "light_amplitude": light_amplitude,
                    "unitarity_verified": unitarity_verified
                }
            )
            await session.commit()
        except SQLAlchemyError as e:
            await session.rollback()
            logger.error(f"Failed to log verification: {e}")
            raise

    # ========================================================================
    # ANALYTICS
    # ========================================================================

    async def get_revenue_analytics(self) -> Dict:
        """Get comprehensive revenue analytics"""
        session = await self._get_session()
        try:
            result = await session.execute(
                text("""
                    SELECT SUM(monthly_revenue) as total_monthly_revenue, 
                    COUNT(*) as active_customers, 
                    AVG(monthly_revenue) as avg_revenue_per_customer 
                    FROM customers WHERE status = 'active'
                """)
            )
            revenue_stats = dict(result.fetchone()._mapping)

            charity_stats = await self.get_charity_summary()

            return {
                **revenue_stats,
                **charity_stats
            }
        except SQLAlchemyError as e:
            logger.error(f"Failed to get revenue analytics: {e}")
            return {}

    async def close(self):
        """Close database session"""
        await self._close_session()

    async def __aenter__(self):
        """Async context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
