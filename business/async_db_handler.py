"""Async PostgreSQL Database Handler - Complete SQLite Migration."""
from typing import Optional, List, Dict
from sqlalchemy import select
from sqlalchemy import func as sa_func
from sqlalchemy.exc import IntegrityError
from api.db.database import AsyncSessionLocal
from api.db.models import (
    Customer, UsageLog, BillingRecord,
    Mission, VerificationLog, CharityAllocation
)
from datetime import datetime, timedelta, timezone
import logging

logger = logging.getLogger(__name__)


class AsyncDatabaseHandler:
    """Async PostgreSQL database handler.

    Replaces synchronous SQLite DatabaseHandler with async
    PostgreSQL using SQLAlchemy ORM and AsyncSessionLocal.
    """

    # ====================================================================
    # CUSTOMER MANAGEMENT
    # ====================================================================

    async def create_customer(
        self,
        customer_id: str,
        company_name: str,
        contact_email: str,
        plan_type: str = "beta"
    ) -> bool:
        """Register new customer."""
        try:
            async with AsyncSessionLocal() as session:
                customer = Customer(
                    customer_id=customer_id,
                    company_name=company_name,
                    contact_email=contact_email,
                    plan_type=plan_type
                )
                session.add(customer)
                await session.commit()
                return True
        except IntegrityError:
            return False
        except Exception as e:
            logger.error(
                "Failed to create customer: %s",
                e,
                exc_info=True
            )
            return False

    async def get_customer(
        self,
        customer_id: str
    ) -> Optional[Dict]:
        """Get customer by ID."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(Customer).where(
                        Customer.customer_id == customer_id
                    )
                )
                customer = result.scalar_one_or_none()

                if customer:
                    return {
                        'id': customer.id,
                        'customer_id': customer.customer_id,
                        'company_name': customer.company_name,
                        'contact_email': customer.contact_email,
                        'plan_type': customer.plan_type,
                        'monthly_revenue': customer.monthly_revenue,
                        'status': customer.status,
                        'created_at': customer.created_at
                    }
                return None
        except Exception as e:
            logger.error(
                "Failed to get customer: %s",
                e,
                exc_info=True
            )
            return None

    async def update_customer_revenue(
        self,
        customer_id: str,
        monthly_revenue: float
    ) -> bool:
        """Update customer monthly revenue."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(Customer).where(
                        Customer.customer_id == customer_id
                    )
                )
                customer = result.scalar_one_or_none()

                if customer:
                    # type: ignore[assignment]
                    customer.monthly_revenue = monthly_revenue
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(
                "Failed to update revenue: %s",
                e,
                exc_info=True
            )
            return False

    async def list_customers(
        self,
        status: str = "active"
    ) -> List[Dict]:
        """List customers by status."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(Customer)
                    .where(Customer.status == status)
                    .order_by(Customer.created_at.desc())
                )
                customers = result.scalars().all()

                return [
                    {
                        'id': c.id,
                        'customer_id': c.customer_id,
                        'company_name': c.company_name,
                        'contact_email': c.contact_email,
                        'plan_type': c.plan_type,
                        'monthly_revenue': c.monthly_revenue,
                        'status': c.status,
                        'created_at': c.created_at
                    }
                    for c in customers
                ]
        except Exception as e:
            logger.error(
                "Failed to list customers: %s",
                e,
                exc_info=True
            )
            return []

    # ====================================================================
    # USAGE TRACKING
    # ====================================================================

    async def log_usage(
        self,
        customer_id: str,
        endpoint: str,
        qubit_count: int,
        computation_time: float
    ):
        """Log API usage."""
        try:
            async with AsyncSessionLocal() as session:
                usage_log = UsageLog(
                    customer_id=customer_id,
                    endpoint=endpoint,
                    qubit_count=qubit_count,
                    computation_time=computation_time
                )
                session.add(usage_log)
                await session.commit()
        except Exception as e:
            logger.error(
                "Failed to log usage: %s",
                e,
                exc_info=True
            )

    async def get_usage_stats(
        self,
        customer_id: str,
        days: int = 30
    ) -> Dict:
        """Get usage statistics."""
        try:
            async with AsyncSessionLocal() as session:
                threshold = (
                    datetime.now(timezone.utc)
                    - timedelta(days=days)
                )

                result = await session.execute(
                    select(
                        sa_func.count(UsageLog.id)
                        .label('total_requests'),
                        sa_func.avg(UsageLog.computation_time)
                        .label('avg_time'),
                        sa_func.sum(UsageLog.computation_time)
                        .label('total_time'),
                        sa_func.avg(UsageLog.qubit_count)
                        .label('avg_qubits')
                    ).where(
                        (UsageLog.customer_id == customer_id)
                        & (UsageLog.timestamp >= threshold)
                    )
                )
                row = result.fetchone()

                if row:
                    return {
                        'total_requests': row.total_requests or 0,
                        'avg_time': float(row.avg_time or 0),
                        'total_time': float(row.total_time or 0),
                        'avg_qubits': float(row.avg_qubits or 0)
                    }
                return {}
        except Exception as e:
            logger.error(
                "Failed to get usage stats: %s",
                e,
                exc_info=True
            )
            return {}

    # ====================================================================
    # BILLING
    # ====================================================================

    async def create_billing_record(
        self,
        customer_id: str,
        amount: float,
        billing_period: str
    ) -> bool:
        """Create billing record."""
        try:
            async with AsyncSessionLocal() as session:
                billing = BillingRecord(
                    customer_id=customer_id,
                    amount=amount,
                    billing_period=billing_period
                )
                session.add(billing)
                await session.commit()
                return True
        except Exception as e:
            logger.error(
                "Failed to create billing: %s",
                e,
                exc_info=True
            )
            return False

    async def get_unpaid_bills(
        self,
        customer_id: str
    ) -> List[Dict]:
        """Get unpaid bills."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(BillingRecord)
                    .where(
                        (BillingRecord.customer_id == customer_id)
                        & (BillingRecord.paid.is_(False))
                    )
                    .order_by(BillingRecord.created_at.desc())
                )
                bills = result.scalars().all()

                return [
                    {
                        'id': b.id,
                        'customer_id': b.customer_id,
                        'amount': b.amount,
                        'currency': b.currency,
                        'billing_period': b.billing_period,
                        'paid': b.paid,
                        'created_at': b.created_at
                    }
                    for b in bills
                ]
        except Exception as e:
            logger.error(
                "Failed to get unpaid bills: %s",
                e,
                exc_info=True
            )
            return []

    async def mark_bill_paid(
        self,
        bill_id: int
    ) -> bool:
        """Mark bill as paid."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(BillingRecord).where(
                        BillingRecord.id == bill_id
                    )
                )
                bill = result.scalar_one_or_none()

                if bill:
                    # type: ignore[assignment]
                    bill.paid = True
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(
                "Failed to mark bill paid: %s",
                e,
                exc_info=True
            )
            return False

    # ====================================================================
    # CHARITY ALLOCATION
    # ====================================================================

    async def record_charity_allocation(
        self,
        total_revenue: float
    ) -> Dict:
        """Record charity allocation (60% to ZSU)."""
        try:
            charity_amount = total_revenue * 0.60

            async with AsyncSessionLocal() as session:
                allocation = CharityAllocation(
                    total_revenue=total_revenue,
                    charity_amount=charity_amount
                )
                session.add(allocation)
                await session.commit()

            return {
                "total_revenue": total_revenue,
                "charity_amount": charity_amount,
                "charity_percent": 60.0,
                "charity_fund": (
                    "Come Back Alive Foundation"
                )
            }
        except Exception as e:
            logger.error(
                "Failed to record charity: %s",
                e,
                exc_info=True
            )
            return {}

    async def get_charity_summary(self) -> Dict:
        """Get charity allocation summary."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(
                        sa_func.sum(
                            CharityAllocation.total_revenue
                        ).label('total_revenue'),
                        sa_func.sum(
                            CharityAllocation.charity_amount
                        ).label('total_donated'),
                        sa_func.count(
                            CharityAllocation.id
                        ).label('allocation_count')
                    )
                )
                row = result.fetchone()

                if row:
                    return {
                        'total_revenue': (
                            float(row.total_revenue or 0)
                        ),
                        'total_donated': (
                            float(row.total_donated or 0)
                        ),
                        'allocation_count': (
                            row.allocation_count or 0
                        )
                    }
                return {}
        except Exception as e:
            logger.error(
                "Failed to get charity summary: %s",
                e,
                exc_info=True
            )
            return {}

    # ====================================================================
    # MISSION LOGS
    # ====================================================================

    async def create_mission(
        self,
        mission_id: str,
        qubits: int,
        target_count: int
    ) -> bool:
        """Create mission record."""
        try:
            async with AsyncSessionLocal() as session:
                mission = Mission(
                    mission_id=mission_id,
                    qubits=qubits,
                    target_count=target_count
                )
                session.add(mission)
                await session.commit()
                return True
        except IntegrityError:
            return False
        except Exception as e:
            logger.error(
                "Failed to create mission: %s",
                e,
                exc_info=True
            )
            return False

    async def log_verification(
        self,
        mission_id: str,
        agent_name: str,
        probability: float,
        shadow_amplitude: float,
        light_amplitude: float,
        unitarity_verified: bool
    ):
        """Log verification result."""
        try:
            async with AsyncSessionLocal() as session:
                verification = VerificationLog(
                    mission_id=mission_id,
                    agent_name=agent_name,
                    probability=probability,
                    shadow_amplitude=shadow_amplitude,
                    light_amplitude=light_amplitude,
                    unitarity_verified=unitarity_verified
                )
                session.add(verification)
                await session.commit()
        except Exception as e:
            logger.error(
                "Failed to log verification: %s",
                e,
                exc_info=True
            )

    # ====================================================================
    # ANALYTICS
    # ====================================================================

    async def get_revenue_analytics(self) -> Dict:
        """Get comprehensive revenue analytics."""
        try:
            async with AsyncSessionLocal() as session:
                # Customer revenue
                customer_result = await session.execute(
                    select(
                        sa_func.sum(Customer.monthly_revenue)
                        .label('total_monthly_revenue'),
                        sa_func.count(Customer.id)
                        .label('active_customers'),
                        sa_func.avg(Customer.monthly_revenue)
                        .label('avg_revenue_per_customer')
                    ).where(Customer.status == 'active')
                )
                customer_row = customer_result.fetchone()

                revenue_stats = {}
                if customer_row:
                    revenue_stats = {
                        'total_monthly_revenue': float(
                            customer_row.total_monthly_revenue or 0
                        ),
                        'active_customers': (
                            customer_row.active_customers or 0
                        ),
                        'avg_revenue_per_customer': float(
                            customer_row.avg_revenue_per_customer or 0
                        )
                    }

                # Charity stats
                charity_stats = await self.get_charity_summary()

                return {
                    **revenue_stats,
                    **charity_stats
                }
        except Exception as e:
            logger.error(
                "Failed to get analytics: %s",
                e,
                exc_info=True
            )
            return {}
