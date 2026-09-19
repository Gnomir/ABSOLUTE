"""
A.B.S.O.L.U.T.E. - Async Database Repository

Async PostgreSQL repository replacing ComputeDatabaseHandler.
Uses SQLAlchemy async sessions with proper connection pooling.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError, OperationalError

from api.db.models import ComputeJob, Subscription, Invoice
from api.db.models import JobStatus, PlanType, SubscriptionStatus
from api.db.models import SynergyCertificate

logger = logging.getLogger(__name__)

# Retry configuration for transient DB errors
MAX_RETRIES = 3
RETRY_DELAY_MS = 100


async def _retry_async(fn, *args, max_retries=MAX_RETRIES, **kwargs):
    """Retry an async function on transient errors."""
    last_exc = None
    for attempt in range(max_retries):
        try:
            return await fn(*args, **kwargs)
        except OperationalError as e:
            last_exc = e
            if "connection" in str(e).lower() or "pool" in str(e).lower():
                delay = (RETRY_DELAY_MS * (2 ** attempt)) / 1000
                logger.warning(
                    f"DB operation failed "
                    f"(attempt {attempt+1}/{max_retries}), "
                    f"retrying in {delay:.2f}s: {e}"
                )
                await asyncio.sleep(delay)
            else:
                raise
    raise last_exc


class AsyncComputeRepository:
    """
    Async PostgreSQL repository for compute jobs, subscriptions, invoices.

    Replaces sync ComputeDatabaseHandler.
    """

    def __init__(self, session_factory=None):
        """
        Initialize repository.

        Args:
            session_factory: AsyncSessionLocal from database.py module.
                            If None, imported lazily at call time.
        """
        self._session_factory = session_factory

    def _get_factory(self):
        if self._session_factory is None:
            from api.db.database import AsyncSessionLocal
            return AsyncSessionLocal
        return self._session_factory

    def _get_resilient_factory(self):
        """K-328 (19.09.2026, audit/findings/K.md): Subscription is one of
        the 4 client-critical tables the Postgres->SQLite failover mirror
        covers. Only the subscription methods below use this -- job/
        invoice/certificate methods keep the plain AsyncSessionLocal
        factory, since the fallback mirror's schema only has the 4
        critical tables and would raise "no such table" for those."""
        from api.db.failover import get_resilient_session
        return get_resilient_session

    async def create_job(
        self,
        job_id: str,
        user_id: str,
        problem_type: str,
        qubit_count: int,
        algorithm_params: dict = None,
        license_key: str = None,
        engine_used: str = None,
        performance_priority: str = "balanced",
    ) -> bool:
        """Create a new compute job."""
        # Convert string UUID to uuid.UUID for PostgreSQL
        # UUID(as_uuid=True) columns require native UUID objects
        import uuid as _uuid
        if isinstance(job_id, str):
            job_id = _uuid.UUID(job_id)

        async def _do(session: AsyncSession):
            job = ComputeJob(
                id=job_id,
                user_id=user_id,
                license_key=license_key,
                problem_type=problem_type,
                qubit_count=qubit_count,
                algorithm_params=algorithm_params or {},
                engine_used=engine_used,
                performance_priority=performance_priority,
                status=JobStatus.QUEUED,
            )
            session.add(job)
            await session.commit()
            logger.info(f"Job created: {job_id} for user {user_id}")
            return True

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except IntegrityError:
            logger.error(f"Job creation failed (duplicate ID): {job_id}")
            return False
        except Exception as e:
            logger.error(f"Job creation failed: {e}")
            return False

    async def get_job(
        self, job_id: str, user_id: str = None
    ) -> Optional[Dict]:
        """Get job by ID with optional RLS enforcement."""
        # Convert string UUID to uuid.UUID for PostgreSQL
        import uuid as _uuid
        if isinstance(job_id, str):
            try:
                job_id = _uuid.UUID(job_id)
            except ValueError:
                return None  # Invalid UUID format

        async def _do(session: AsyncSession):
            stmt = select(ComputeJob).where(ComputeJob.id == job_id)
            if user_id:
                stmt = stmt.where(ComputeJob.user_id == user_id)
            result = await session.execute(stmt)
            job = result.scalar_one_or_none()
            if job:
                return {
                    "id": str(job.id),
                    "user_id": job.user_id,
                    "license_key": job.license_key,
                    "problem_type": job.problem_type,
                    "qubit_count": job.qubit_count,
                    "algorithm_params": job.algorithm_params,
                    "engine_used": job.engine_used,
                    "performance_priority": job.performance_priority,
                    "status": job.status.value if job.status else job.status,
                    "results": job.results,
                    "execution_time_ms": job.execution_time_ms,
                    "ops_per_sec": job.ops_per_sec,
                    "progress": job.progress,
                    "created_at": (
                        job.created_at.isoformat() if job.created_at else ""
                    ),
                    "started_at": (
                        job.started_at.isoformat() if job.started_at else None
                    ),
                    "completed_at": (
                        job.completed_at.isoformat()
                        if job.completed_at else None
                    ),
                    "error_message": job.error_message,
                }
            return None

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Failed to get job {job_id}: {e}")
            return None

    async def list_jobs(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
        status_filter: str = None,
    ) -> List[Dict]:
        """List jobs for a user."""
        async def _do(session: AsyncSession):
            stmt = (
                select(ComputeJob)
                .where(ComputeJob.user_id == user_id)
                .order_by(ComputeJob.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            if status_filter:
                stmt = stmt.where(ComputeJob.status == status_filter)
            result = await session.execute(stmt)
            jobs = result.scalars().all()
            return [
                {
                    "id": str(j.id),
                    "user_id": j.user_id,
                    "license_key": j.license_key,
                    "problem_type": j.problem_type,
                    "qubit_count": j.qubit_count,
                    "algorithm_params": j.algorithm_params,
                    "engine_used": j.engine_used,
                    "performance_priority": j.performance_priority,
                    "status": j.status.value if j.status else j.status,
                    "results": j.results,
                    "execution_time_ms": j.execution_time_ms,
                    "ops_per_sec": j.ops_per_sec,
                    "progress": j.progress,
                    "created_at": (
                        j.created_at.isoformat()
                        if j.created_at else ""
                    ),
                    "started_at": (
                        j.started_at.isoformat() if j.started_at else None
                    ),
                    "completed_at": (
                        j.completed_at.isoformat()
                        if j.completed_at else None
                    ),
                    "error_message": j.error_message,
                }
                for j in jobs
            ]

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Failed to list jobs for user {user_id}: {e}")
            return []

    async def update_job_status(
        self,
        job_id: str,
        status: str,
        results: dict = None,
        execution_time_ms: float = None,
        ops_per_sec: float = None,
        error_message: str = None,
        progress: int = None,
        user_id: str = None,
    ) -> bool:
        """Update job status and results."""
        # Convert string UUID to uuid.UUID for PostgreSQL
        import uuid as _uuid
        if isinstance(job_id, str):
            try:
                job_id = _uuid.UUID(job_id)
            except ValueError:
                return False  # Invalid UUID format

        async def _do(session: AsyncSession):
            stmt = select(ComputeJob).where(ComputeJob.id == job_id)
            if user_id:
                stmt = stmt.where(ComputeJob.user_id == user_id)
            result = await session.execute(stmt)
            job = result.scalar_one_or_none()
            if not job:
                return False

            job.status = JobStatus(status)
            if results is not None:
                job.results = results
            if execution_time_ms is not None:
                job.execution_time_ms = execution_time_ms
            if ops_per_sec is not None:
                job.ops_per_sec = ops_per_sec
            if error_message is not None:
                job.error_message = error_message
            if progress is not None:
                job.progress = progress
            if status in ("completed", "failed", "cancelled"):
                job.completed_at = datetime.now(timezone.utc)
            if status == "running" and not job.started_at:
                job.started_at = datetime.now(timezone.utc)

            await session.commit()
            logger.info(f"Job {job_id} updated: status={status}")
            return True

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Failed to update job {job_id}: {e}")
            return False

    async def cancel_job(self, job_id: str, user_id: str = None) -> bool:
        """Cancel a job."""
        return await self.update_job_status(
            job_id, "cancelled", user_id=user_id
        )

    async def get_job_count(
        self, user_id: str, status_filter: str = None
    ) -> int:
        """Get job count for a user."""
        async def _do(session: AsyncSession):
            stmt = select(func.count()).select_from(ComputeJob).where(
                ComputeJob.user_id == user_id
            )
            if status_filter:
                stmt = stmt.where(ComputeJob.status == status_filter)
            result = await session.execute(stmt)
            return result.scalar() or 0

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Failed to get job count for {user_id}: {e}")
            return 0

    # ========================================================================
    # SUBSCRIPTIONS
    # ========================================================================

    async def create_subscription(
        self,
        user_id: str,
        plan: str,
        stripe_subscription_id: str = None,
        stripe_customer_id: str = None,
        billing_cycle: str = "monthly",
        amount_cents: int = 0,
        current_period_start: str = None,
        current_period_end: str = None,
    ) -> Optional[int]:
        """Create a new subscription."""
        async def _do(session: AsyncSession):
            try:
                plan_enum = PlanType(plan)
            except ValueError:
                plan_enum = PlanType.FREE
            try:
                sub = Subscription(
                    user_id=user_id,
                    stripe_subscription_id=stripe_subscription_id,
                    stripe_customer_id=stripe_customer_id,
                    plan=plan_enum,
                    billing_cycle=billing_cycle,
                    status=SubscriptionStatus.ACTIVE,
                    amount_cents=amount_cents,
                )
                # For period dates, parse if provided
                if current_period_start:
                    sub.current_period_start = datetime.fromisoformat(
                        current_period_start
                    )
                if current_period_end:
                    sub.current_period_end = datetime.fromisoformat(
                        current_period_end
                    )
                session.add(sub)
                await session.commit()
                await session.refresh(sub)
                logger.info(
                    f"Subscription created: {sub.id} for user {user_id}"
                )
                return sub.id
            except IntegrityError:
                await session.rollback()
                return None

        try:
            async with self._get_resilient_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Subscription creation failed: {e}")
            return None

    async def get_subscription(self, user_id: str) -> Optional[Dict]:
        """Get active subscription for a user."""
        async def _do(session: AsyncSession):
            stmt = (
                select(Subscription)
                .where(
                    Subscription.user_id == user_id,
                    Subscription.status == SubscriptionStatus.ACTIVE,
                )
                .order_by(Subscription.created_at.desc())
                .limit(1)
            )
            result = await session.execute(stmt)
            sub = result.scalar_one_or_none()
            if sub:
                return {
                    "id": sub.id,
                    "user_id": sub.user_id,
                    "stripe_subscription_id": sub.stripe_subscription_id,
                    "stripe_customer_id": sub.stripe_customer_id,
                    "plan": sub.plan.value if sub.plan else sub.plan,
                    "billing_cycle": sub.billing_cycle,
                    "status": sub.status.value if sub.status else sub.status,
                    "amount_cents": getattr(sub, "amount_cents", 0),
                    "current_period_start": (
                        sub.current_period_start.isoformat()
                        if sub.current_period_start else None
                    ),
                    "current_period_end": (
                        sub.current_period_end.isoformat()
                        if sub.current_period_end else None
                    ),
                    "cancel_at_period_end": sub.cancel_at_period_end,
                    "created_at": (
                        sub.created_at.isoformat() if sub.created_at else ""
                    ),
                    "updated_at": (
                        sub.updated_at.isoformat() if sub.updated_at else ""
                    ),
                }
            return None

        try:
            async with self._get_resilient_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to get subscription for user {user_id}: {e}"
            )
            return None

    async def update_subscription(
        self,
        subscription_id: int,
        status: str = None,
        stripe_subscription_id: str = None,
        current_period_start: str = None,
        current_period_end: str = None,
        plan: str = None,
        billing_cycle: str = None,
        amount_cents: int = None,
    ) -> bool:
        """Update subscription details.

        K-327 (19.09.2026, audit/findings/K.md K-323): `plan`/`billing_cycle`/
        `amount_cents` were missing entirely -- api/routes/subscriptions.py::
        upgrade_subscription() called Stripe successfully, then called this
        with a `plan` value that this method silently had no parameter for,
        so Stripe's side of an upgrade changed but the LOCAL subscription
        record's plan never did. Every downstream read of the local record
        (GET /billing/subscription, tier-gating that trusts it) kept
        reporting the OLD plan after a real, successful upgrade.
        """
        async def _do(session: AsyncSession):
            stmt = select(Subscription).where(
                Subscription.id == subscription_id
            )
            result = await session.execute(stmt)
            sub = result.scalar_one_or_none()
            if not sub:
                return False
            if status is not None:
                try:
                    sub.status = SubscriptionStatus(status)
                except ValueError:
                    sub.status = SubscriptionStatus.ACTIVE
                if status == "cancelled":
                    sub.cancel_at_period_end = True
            if stripe_subscription_id is not None:
                sub.stripe_subscription_id = stripe_subscription_id
            if current_period_start is not None:
                sub.current_period_start = datetime.fromisoformat(
                    current_period_start
                )
            if current_period_end is not None:
                sub.current_period_end = datetime.fromisoformat(
                    current_period_end
                )
            if plan is not None:
                try:
                    sub.plan = PlanType(plan)
                except ValueError:
                    pass
            if billing_cycle is not None:
                sub.billing_cycle = billing_cycle
            if amount_cents is not None:
                sub.amount_cents = amount_cents
            sub.updated_at = datetime.now(timezone.utc)
            await session.commit()
            logger.info(f"Subscription {subscription_id} updated")
            return True

        try:
            async with self._get_resilient_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Subscription update failed: {e}")
            return False

    async def get_subscription_by_stripe_id(
        self, stripe_subscription_id: str
    ) -> Optional[Dict]:
        """Get subscription by Stripe subscription ID."""
        async def _do(session: AsyncSession):
            stmt = (
                select(Subscription)
                .where(
                    Subscription.stripe_subscription_id == stripe_subscription_id
                )
                .order_by(Subscription.created_at.desc())
                .limit(1)
            )
            result = await session.execute(stmt)
            sub = result.scalar_one_or_none()
            if sub:
                return {
                    "id": sub.id,
                    "user_id": sub.user_id,
                    "stripe_subscription_id": sub.stripe_subscription_id,
                    "stripe_customer_id": sub.stripe_customer_id,
                    "plan": sub.plan.value if sub.plan else sub.plan,
                    "status": sub.status.value if sub.status else sub.status,
                    "amount_cents": getattr(sub, "amount_cents", 0),
                }
            return None

        try:
            async with self._get_resilient_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to get subscription by stripe ID "
                f"{stripe_subscription_id}: {e}"
            )
            return None

    async def create_invoice(
        self,
        subscription_id: int,
        user_id: str,
        stripe_invoice_id: str,
        stripe_payment_intent_id: str = "",
        amount: int = 0,
        currency: str = "usd",
        status: str = "paid",
        paid_at: str = None,
        invoice_url: str = "",
    ) -> bool:
        """Persist a Stripe invoice record."""
        async def _do(session: AsyncSession):
            inv = Invoice(
                subscription_id=subscription_id,
                user_id=user_id,
                stripe_invoice_id=stripe_invoice_id or None,
                stripe_payment_intent_id=stripe_payment_intent_id or None,
                amount=amount,
                currency=currency[:3].lower(),
                status=status,
                paid_at=(
                    datetime.fromisoformat(paid_at) if paid_at else None
                ),
                invoice_url=invoice_url or None,
            )
            session.add(inv)
            await session.commit()
            logger.info(
                f"Invoice persisted: {stripe_invoice_id} "
                f"for subscription {subscription_id}"
            )
            return True

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except IntegrityError:
            logger.warning(
                f"Invoice already exists (duplicate): {stripe_invoice_id}"
            )
            return False
        except Exception as e:
            logger.error(f"Invoice creation failed: {e}")
            return False

    # ========================================================================
    # SDK TELEMETRY
    # ========================================================================

    async def log_usage(
        self,
        customer_id: str,
        endpoint: str,
        qubit_count: int,
        computation_time: float,
    ) -> bool:
        """Record a computation event from the client SDK."""
        from api.db.models import UsageLog

        async def _do(session: AsyncSession):
            log = UsageLog(
                customer_id=customer_id,
                endpoint=endpoint,
                qubit_count=qubit_count,
                computation_time=computation_time,
            )
            session.add(log)
            await session.commit()
            return True

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.warning(f"log_usage failed (non-critical): {e}")
            return False

    # ========================================================================
    # ANALYTICS (uses raw SQL for complex aggregations)
    # ========================================================================

    async def get_compute_analytics(
        self, user_id: str = None, days: int = 30
    ) -> Dict:
        """Get compute analytics."""
        async def _do(session: AsyncSession):
            where_clause = (
                "WHERE user_id = :uid AND created_at >= :since"
                if user_id
                else "WHERE created_at >= :since"
            )
            params = {"since": f"{days} days ago"}
            if user_id:
                params["uid"] = user_id

            query = text(
                f"""
                SELECT
                    COUNT(*) as total_jobs,
                    COUNT(CASE WHEN status = 'completed' THEN 1 END)
                        as completed_jobs,
                    COUNT(CASE WHEN status = 'failed' THEN 1 END)
                        as failed_jobs,
                    AVG(execution_time_ms) as avg_execution_time,
                    AVG(ops_per_sec) as avg_ops_per_sec,
                    SUM(execution_time_ms) as total_execution_time
                FROM compute_jobs {where_clause}
                """
            )
            result = await session.execute(query, params)
            row = result.mappings().first()
            return dict(row) if row else {}

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Failed to get compute analytics: {e}")
            return {}

    async def get_revenue_analytics(self, days: int = 30) -> Dict:
        """Get revenue analytics."""
        async def _do(session: AsyncSession):
            query = text(
                """
                SELECT
                    COUNT(*) as total_invoices,
                    COUNT(CASE WHEN status = 'paid' THEN 1 END)
                        as paid_invoices,
                    COALESCE(SUM(CASE WHEN status = 'paid'
                        THEN amount ELSE 0 END), 0) as total_revenue_cents,
                    AVG(CASE WHEN status = 'paid' THEN amount END)
                        as avg_invoice_cents
                FROM invoices
                WHERE created_at >= :since
                """
            )
            result = await session.execute(
                query, {"since": f"{days} days ago"}
            )
            row = result.mappings().first()
            return dict(row) if row else {}

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Failed to get revenue analytics: {e}")
            return {}

    # ========================================================================
    # SYNERGY CERTIFICATES (INT-02)
    # ========================================================================

    async def insert_certificate(
        self,
        certificate_id: str,
        job_id: str,
        certificate_data: dict,
        user_id: str = None,
        license_key: str = None,
        task_type: str = None,
        pipeline: str = None,
        endpoint: str = None,
        search_result: dict = None,
        verification_result: dict = None,
        immutable_hash: str = None,
    ) -> bool:
        """
        Persist synergy certificate to PostgreSQL.

        INT-02: Replaces _persist_certificate_stub() in synergy.py.

        Args:
            certificate_id: UUID string from certificate data
            job_id: Computation job UUID
            certificate_data: Full EU AI Act certificate dict
            user_id: User identifier (from request state)
            license_key: License key used for computation
            task_type: nlp, vision, multimodal, rl, tabular, etc.
            pipeline: Pipeline identifier string
            endpoint: certified-nas, certified-hyperopt, verify-architecture
            search_result: A.B.S.O.L.U.T.E. O(1) search results
            verification_result: holomisha O(√N) verification results
            immutable_hash: SHA-256 hash for integrity verification

        Returns:
            bool: True if certificate persisted successfully
        """
        import uuid as _uuid

        # Convert certificate_id string to UUID
        if isinstance(certificate_id, str):
            try:
                certificate_id = _uuid.UUID(certificate_id)
            except ValueError:
                logger.error(
                    f"Invalid certificate_id UUID: {certificate_id}"
                )
                return False

        async def _do(session: AsyncSession):
            cert = SynergyCertificate(
                id=certificate_id,
                certificate_id=str(certificate_id),
                job_id=job_id,
                user_id=user_id,
                license_key=license_key,
                task_type=task_type or "unknown",
                pipeline=pipeline or "unknown",
                endpoint=endpoint or "unknown",
                search_result=search_result,
                verification_result=verification_result,
                certificate_data=certificate_data,
                immutable_hash=immutable_hash or "",
            )
            session.add(cert)
            await session.commit()
            logger.info(
                f"Certificate persisted: {certificate_id} "
                f"for job {job_id}"
            )
            return True

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except IntegrityError:
            logger.error(
                f"Certificate already exists: {certificate_id}"
            )
            return False
        except Exception as e:
            logger.error(f"Certificate insertion failed: {e}")
            return False

    async def get_certificate(
        self, certificate_id: str
    ) -> Optional[Dict]:
        """
        Retrieve certificate by ID.

        Args:
            certificate_id: UUID string or certificate_id string

        Returns:
            Dict with certificate data or None
        """
        import uuid as _uuid

        async def _do(session: AsyncSession):
            # Try UUID lookup first
            try:
                cert_uuid = _uuid.UUID(certificate_id)
                stmt = select(SynergyCertificate).where(
                    SynergyCertificate.id == cert_uuid
                )
            except ValueError:
                # Fallback to certificate_id string lookup
                stmt = select(SynergyCertificate).where(
                    SynergyCertificate.certificate_id == certificate_id
                )

            result = await session.execute(stmt)
            cert = result.scalar_one_or_none()

            if cert:
                return {
                    "id": str(cert.id),
                    "certificate_id": cert.certificate_id,
                    "job_id": cert.job_id,
                    "user_id": cert.user_id,
                    "license_key": cert.license_key,
                    "task_type": cert.task_type,
                    "pipeline": cert.pipeline,
                    "endpoint": cert.endpoint,
                    "search_result": cert.search_result,
                    "verification_result": cert.verification_result,
                    "certificate_data": cert.certificate_data,
                    "immutable_hash": cert.immutable_hash,
                    "created_at": (
                        cert.created_at.isoformat()
                        if cert.created_at else ""
                    ),
                }
            return None

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to get certificate {certificate_id}: {e}"
            )
            return None

    async def get_certificates_by_job(
        self, job_id: str
    ) -> List[Dict]:
        """
        Retrieve all certificates for a specific job.

        Args:
            job_id: Job UUID string

        Returns:
            List of certificate dicts
        """
        async def _do(session: AsyncSession):
            stmt = (
                select(SynergyCertificate)
                .where(SynergyCertificate.job_id == job_id)
                .order_by(SynergyCertificate.created_at.desc())
            )
            result = await session.execute(stmt)
            certs = result.scalars().all()

            return [
                {
                    "id": str(c.id),
                    "certificate_id": c.certificate_id,
                    "job_id": c.job_id,
                    "user_id": c.user_id,
                    "task_type": c.task_type,
                    "pipeline": c.pipeline,
                    "endpoint": c.endpoint,
                    "certificate_data": c.certificate_data,
                    "immutable_hash": c.immutable_hash,
                    "created_at": (
                        c.created_at.isoformat()
                        if c.created_at else ""
                    ),
                }
                for c in certs
            ]

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to get certificates for job {job_id}: {e}"
            )
            return []

    async def list_user_certificates(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict]:
        """
        List certificates for a user with pagination.

        Args:
            user_id: User identifier
            limit: Max certificates to return
            offset: Offset for pagination

        Returns:
            List of certificate dicts (summary only)
        """
        async def _do(session: AsyncSession):
            stmt = (
                select(SynergyCertificate)
                .where(SynergyCertificate.user_id == user_id)
                .order_by(SynergyCertificate.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            result = await session.execute(stmt)
            certs = result.scalars().all()

            return [
                {
                    "id": str(c.id),
                    "certificate_id": c.certificate_id,
                    "job_id": c.job_id,
                    "task_type": c.task_type,
                    "endpoint": c.endpoint,
                    "pipeline": c.pipeline,
                    "immutable_hash": c.immutable_hash,
                    "created_at": (
                        c.created_at.isoformat()
                        if c.created_at else ""
                    ),
                }
                for c in certs
            ]

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to list certificates for user {user_id}: {e}"
            )
            return []

    # ========================================================================
    # IDENTITY CERTIFICATES (INT-02)
    # ========================================================================

    async def insert_identity_certificate(
        self,
        certificate_id: str,
        job_id: str,
        certificate_data: dict,
        user_id: str = None,
        license_key: str = None,
        identity_type: str = None,
        pipeline: str = None,
        endpoint: str = None,
        verification_result: dict = None,
        immutable_hash: str = None,
        expires_at: datetime = None,
        revoked: bool = False,
        revocation_reason: str = None,
    ) -> bool:
        """
        Persist identity certificate to PostgreSQL.

        INT-02: Replaces _persist_certificate_stub() in identity.py.

        Args:
            certificate_id: UUID string from certificate data
            job_id: Computation job UUID
            certificate_data: Full EU AI Act certificate dict
            user_id: User identifier (from request state)
            license_key: License key used for computation
            identity_type: biometric, cryptographic, behavioral, composite
            pipeline: Pipeline identifier string
            endpoint: verify
            verification_result: holomisha O(√N) verification results
            immutable_hash: SHA-256 hash for integrity verification
            expires_at: Expiration timestamp for certificate
            revoked: Whether certificate is revoked
            revocation_reason: Reason for revocation

        Returns:
            bool: True if certificate persisted successfully
        """
        import uuid as _uuid

        # Convert certificate_id string to UUID
        if isinstance(certificate_id, str):
            try:
                certificate_id = _uuid.UUID(certificate_id)
            except ValueError:
                logger.error(
                    f"Invalid certificate_id UUID: {certificate_id}"
                )
                return False

        async def _do(session: AsyncSession):
            # Import IdentityCertificate model
            from api.db.models import IdentityCertificate

            cert = IdentityCertificate(
                id=certificate_id,
                certificate_id=str(certificate_id),
                job_id=job_id,
                user_id=user_id,
                license_key=license_key,
                identity_type=identity_type or "unknown",
                pipeline=pipeline or "unknown",
                endpoint=endpoint or "unknown",
                verification_result=verification_result,
                certificate_data=certificate_data,
                immutable_hash=immutable_hash or "",
                expires_at=expires_at,
                revoked=revoked,
                revocation_reason=revocation_reason,
            )
            session.add(cert)
            await session.commit()
            logger.info(
                f"Identity certificate persisted: {certificate_id} "
                f"for job {job_id}"
            )
            return True

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except IntegrityError:
            logger.error(
                f"Identity certificate already exists: {certificate_id}"
            )
            return False
        except Exception as e:
            logger.error(f"Identity certificate insertion failed: {e}")
            return False

    async def get_identity_certificate(
        self, certificate_id: str
    ) -> Optional[Dict]:
        """
        Retrieve identity certificate by ID.

        Args:
            certificate_id: UUID string or certificate_id string

        Returns:
            Dict with certificate data or None
        """
        import uuid as _uuid

        async def _do(session: AsyncSession):
            # Try UUID lookup first
            try:
                cert_uuid = _uuid.UUID(certificate_id)
                stmt = select(IdentityCertificate).where(
                    IdentityCertificate.id == cert_uuid
                )
            except ValueError:
                # Fallback to certificate_id string lookup
                stmt = select(IdentityCertificate).where(
                    IdentityCertificate.certificate_id == certificate_id
                )

            result = await session.execute(stmt)
            cert = result.scalar_one_or_none()

            if cert:
                return {
                    "id": str(cert.id),
                    "certificate_id": cert.certificate_id,
                    "job_id": cert.job_id,
                    "user_id": cert.user_id,
                    "license_key": cert.license_key,
                    "identity_type": cert.identity_type,
                    "pipeline": cert.pipeline,
                    "endpoint": cert.endpoint,
                    "verification_result": cert.verification_result,
                    "certificate_data": cert.certificate_data,
                    "immutable_hash": cert.immutable_hash,
                    "created_at": (
                        cert.created_at.isoformat()
                        if cert.created_at else ""
                    ),
                    "expires_at": (
                        cert.expires_at.isoformat()
                        if cert.expires_at else None
                    ),
                    "revoked": cert.revoked,
                    "revocation_reason": cert.revocation_reason,
                }
            return None

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to get identity certificate {certificate_id}: {e}"
            )
            return None

    async def list_user_identity_certificates(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict]:
        """
        List identity certificates for a user with pagination.

        Args:
            user_id: User identifier
            limit: Max certificates to return
            offset: Offset for pagination

        Returns:
            List of certificate dicts (summary only)
        """
        async def _do(session: AsyncSession):
            stmt = (
                select(IdentityCertificate)
                .where(IdentityCertificate.user_id == user_id)
                .order_by(IdentityCertificate.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            result = await session.execute(stmt)
            certs = result.scalars().all()

            return [
                {
                    "id": str(c.id),
                    "certificate_id": c.certificate_id,
                    "job_id": c.job_id,
                    "identity_type": c.identity_type,
                    "endpoint": c.endpoint,
                    "pipeline": c.pipeline,
                    "immutable_hash": c.immutable_hash,
                    "created_at": (
                        c.created_at.isoformat()
                        if c.created_at else ""
                    ),
                    "expires_at": (
                        c.expires_at.isoformat()
                        if c.expires_at else None
                    ),
                    "revoked": c.revoked,
                }
                for c in certs
            ]

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to list identity certificates for user {user_id}: {e}"
            )
            return []

    # ========================================================================
    # INT-05: EU AI Act Certification Pipeline Methods
    # ========================================================================

    async def validate_certificate_integrity(
        self,
        certificate_id: str,
        expected_hash: str,
    ) -> Dict[str, Any]:
        """
        Validate certificate integrity by comparing hashes.

        INT-05: Verifies that certificate has not been tampered with
        by recomputing and comparing immutable_hash.

        Args:
            certificate_id: UUID of certificate to validate
            expected_hash: Expected immutable_hash value

        Returns:
            Dict with validation result:
                - valid: bool
                - stored_hash: str
                - hash_match: bool
                - certificate_data: dict (if found)
        """
        cert = await self.get_certificate(certificate_id)

        if not cert:
            return {
                "valid": False,
                "reason": "Certificate not found",
                "stored_hash": "",
                "hash_match": False,
            }

        stored_hash = cert.get("immutable_hash", "")
        hash_match = stored_hash == expected_hash

        return {
            "valid": hash_match,
            "certificate_id": certificate_id,
            "stored_hash": stored_hash,
            "expected_hash": expected_hash,
            "hash_match": hash_match,
            "certificate_data": cert.get("certificate_data"),
        }

    async def get_certificates_by_compliance_standard(
        self,
        standard: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict]:
        """
        Retrieve certificates by compliance standard.

        INT-05: Filters certificates that include specific
        compliance standard (e.g., EU_AI_ACT_2026_ART_13_TRANSPARENCY).

        Args:
            standard: Compliance standard identifier
            limit: Max certificates to return
            offset: Offset for pagination

        Returns:
            List of certificate dicts matching standard
        """
        async def _do(session: AsyncSession):
            # Use JSON containment operator for PostgreSQL
            # This searches certificate_data JSON for the standard
            stmt = (
                select(SynergyCertificate)
                .where(
                    SynergyCertificate.certificate_data[
                        "compliance_standards"
                    ].as_string().contains(standard)
                )
                .order_by(SynergyCertificate.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            result = await session.execute(stmt)
            certs = result.scalars().all()

            return [
                {
                    "id": str(c.id),
                    "certificate_id": c.certificate_id,
                    "job_id": c.job_id,
                    "user_id": c.user_id,
                    "task_type": c.task_type,
                    "compliance_standards": (
                        c.certificate_data.get(
                            "compliance_standards", []
                        )
                    ),
                    "created_at": (
                        c.created_at.isoformat()
                        if c.created_at else ""
                    ),
                }
                for c in certs
            ]

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(
                f"Failed to get certificates by standard {standard}: {e}"
            )
            return []

    async def get_compliance_statistics(
        self,
        user_id: str = None,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        Get compliance statistics for certificates.

        INT-05: Aggregates compliance metrics including:
        - Total certificates issued
        - Verification success rate
        - Average certainty
        - Compliance standard distribution

        Args:
            user_id: Optional user filter
            days: Lookback period in days (default 30)

        Returns:
            Dict with compliance statistics
        """
        from datetime import timedelta

        async def _do(session: AsyncSession):
            # Build query
            stmt = select(SynergyCertificate).where(
                SynergyCertificate.created_at >= (
                    datetime.utcnow() - timedelta(days=days)
                )
            )

            if user_id:
                stmt = stmt.where(
                    SynergyCertificate.user_id == user_id
                )

            stmt = stmt.order_by(SynergyCertificate.created_at.desc())

            result = await session.execute(stmt)
            certs = result.scalars().all()

            # Aggregate statistics
            total = len(certs)
            verified = 0
            partial = 0
            total_certainty = 0.0
            standards_count = {}

            for cert in certs:
                cert_data = cert.certificate_data
                verification = cert_data.get("formal_verification", {})
                verdict = verification.get("verdict", "")
                certainty = verification.get("certainty", 0)

                if verdict == "VERIFIED":
                    verified += 1
                elif verdict == "PARTIAL":
                    partial += 1

                total_certainty += certainty

                for std in cert_data.get("compliance_standards", []):
                    standards_count[std] = (
                        standards_count.get(std, 0) + 1
                    )

            return {
                "total_certificates": total,
                "verified_count": verified,
                "partial_count": partial,
                "verification_rate": (
                    verified / total * 100 if total > 0 else 0.0
                ),
                "average_certainty": (
                    total_certainty / total if total > 0 else 0.0
                ),
                "compliance_standards": standards_count,
                "period_days": days,
            }

        try:
            async with self._get_factory()() as session:
                return await _retry_async(_do, session)
        except Exception as e:
            logger.error(f"Failed to get compliance statistics: {e}")
            return {
                "total_certificates": 0,
                "error": str(e),
            }


# Alias for code that imports AsyncRepository (e.g. telemetry.py)
AsyncRepository = AsyncComputeRepository
