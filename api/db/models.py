"""
A.B.S.O.L.U.T.E. - Database Models

SQLAlchemy models for PostgreSQL.
Replaces SQLite schema from compute_db.py

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
"""

from sqlalchemy import (
    BigInteger,
    Column,
    String,
    Integer,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    Index,
    Enum as SAEnum,
    JSON,
    Uuid,
    UniqueConstraint,
)
from sqlalchemy.sql import func
from sqlalchemy.types import TypeDecorator

from api.db.database import Base

import enum
import uuid


# ------------------------------------------------------------------ #
# Custom Enum Type for Case-Insensitive Mapping                       #
# ------------------------------------------------------------------ #

class CaseInsensitiveEnum(TypeDecorator):
    """Custom enum type that handles mixed-case database values.

    The production database has inconsistent enum casing (some records
    are UPPERCASE, some are lowercase). This type decorator normalizes
    all values to lowercase when reading from the database, ensuring
    compatibility with the enum definitions.

    Usage:
        status = Column(
            CaseInsensitiveEnum(JobStatus),
            nullable=False,
            default=JobStatus.QUEUED
        )
    """
    impl = String(50)
    cache_ok = True

    def __init__(self, enum_class, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.enum_class = enum_class

    def process_bind_param(self, value, dialect):
        """Convert enum to lowercase string for database storage."""
        if value is None:
            return None
        if isinstance(value, self.enum_class):
            return value.value.lower()
        return str(value).lower()

    def process_result_value(self, value, dialect):
        """Convert database string to enum, handling mixed case."""
        if value is None:
            return None
        # Normalize to lowercase for enum lookup
        normalized = value.lower()
        try:
            # Find matching enum by value
            for member in self.enum_class:
                if member.value.lower() == normalized:
                    return member
            # If no match, return the string value (fallback)
            return value
        except Exception:
            return value


# ------------------------------------------------------------------ #
# Enums                                                               #
# ------------------------------------------------------------------ #

class JobStatus(str, enum.Enum):
    """Compute job status."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PlanType(str, enum.Enum):
    """Subscription plan types."""
    FREE = "free"
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    UNLIMITED = "unlimited"
    # K-245 (06.09.2026): admin-only tier for organizations with a signed
    # custom agreement (pharma companies, clinics, universities, government
    # bodies). Never selectable via Stripe checkout -- created/configured
    # only through api/routes/admin_contracts.py. Every limit column on a
    # fresh contract row is NULL ("not configured") until an admin fills
    # it in; see LicenseV2.is_configured in api/utils/license_v2.py.
    CONTRACT = "contract"


class SubscriptionStatus(str, enum.Enum):
    """Subscription status."""
    ACTIVE = "active"
    CANCELLED = "cancelled"
    PAST_DUE = "past_due"
    TRIALING = "trialing"


# ------------------------------------------------------------------ #
# Models                                                              #
# ------------------------------------------------------------------ #

class User(Base):
    """User account model."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    phone = Column(String(20), nullable=True)
    two_factor_enabled = Column(Boolean, default=False)
    two_factor_secret = Column(String(64), nullable=True)
    role = Column(String(20), default="user")
    is_active = Column(Boolean, default=True)
    phone_verified = Column(Boolean, default=False,
                            nullable=False, server_default="false")
    # K-334 (20.09.2026, audit/findings/K.md): these 5 columns were real,
    # live on Postgres (alembic/versions/users_002..005) and already used
    # by api/routes/auth.py via raw SQL, but missing from this ORM model
    # -- found while investigating K-328's failover mirror, whose schema
    # is built FROM this model, not from the live Postgres table. Types
    # copied verbatim from each column's own migration, not guessed.
    full_name = Column(String(128), nullable=True)
    company = Column(String(128), nullable=True)
    backup_codes_hash = Column(JSON, nullable=True)
    training_consent = Column(Boolean, nullable=False, server_default="false")
    training_consent_bonus_claimed = Column(Boolean, nullable=False, server_default="false")
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    # K-328 (19.09.2026, audit/findings/K.md): last-write-wins timestamp
    # for the Postgres<->SQLite failover mirror (api/db/failover.py).
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
                        onupdate=func.now(), nullable=True)

    # Relationships
    # licenses = relationship("License", back_populates="user")
    # jobs = relationship("ComputeJob", back_populates="user")

    __table_args__ = (
        Index("idx_users_email", "email"),
    )


class UserPreferences(Base):
    """User interface preferences and settings.

    2026-08-09: brought to a working state — previously lived at
    api/db/models/user_preferences.py, a sibling directory shadowed by this
    very file (api/db/models.py) under Python's import resolution, so
    `api.db.models.user_preferences` could never actually be imported, and
    no migration ever created the table. Moved here, migrated
    (user_preferences_001_add_table.py), and wired to GET/PUT /preferences
    (api/routes/preferences.py).
    """
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)

    # Appearance
    theme = Column(String(20), default="system", nullable=False)  # light, dark, system
    language = Column(String(10), default="en", nullable=False)  # en, uk, etc.

    # Notifications
    email_notifications = Column(Boolean, default=True, nullable=False)
    job_completion_alerts = Column(Boolean, default=True, nullable=False)
    security_alerts = Column(Boolean, default=True, nullable=False)
    billing_notifications = Column(Boolean, default=True, nullable=False)

    # UI Customizations (flexible JSON for future features)
    ui_settings = Column(JSON, nullable=True)
    # Example: {"sidebar_collapsed": false, "default_module": "pharma", "items_per_page": 50}

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class License(Base):
    """License model."""
    __tablename__ = "licenses"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    license_key = Column(
        String(64),
        unique=True,
        nullable=False,
        index=True
    )
    # user_id stores the email string (consistent with ComputeJob and
    # Subscription). Auth layer uses SQLite with email as PK — there is
    # no Integer user ID in the auth system. The former Integer FK to
    # users.id was always NULL because admin passed emails, not integers.
    user_id = Column(String(255), nullable=True)
    plan_type = Column(
        CaseInsensitiveEnum(PlanType),
        nullable=False,
        default=PlanType.FREE
    )
    status = Column(String(20), nullable=False, default="active")
    # K-245 (06.09.2026): made nullable -- a fresh "contract" license row
    # needs max_qubits to start as NULL ("not configured") so
    # LicenseV2.is_configured is False until an admin fills it in.
    # Standard tiers still always get a real value (set at creation time
    # from api.utils.license_v2._TIER_DEFAULTS_V2). No `default=` here:
    # SQLAlchemy fires a Column-level scalar default whenever the
    # resolved value is None -- including an *explicit* max_qubits=None
    # (it cannot distinguish that from "omitted") -- so a `default=1023`
    # silently overwrote every contract's intentional NULL with 1023,
    # unblocking access before any admin configuration. Found live
    # (K-245 verification: a freshly created, unconfigured contract's
    # GET showed max_qubits=1023 instead of null). Every real INSERT
    # path (api/routes/admin.py, api/routes/admin_contracts.py) already
    # passes max_qubits explicitly, so no code relies on this default.
    max_qubits = Column(BigInteger, nullable=True)
    max_jobs_per_day = Column(Integer, nullable=False, default=10)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    expires_at = Column(DateTime(timezone=True), nullable=True)
    last_validated_at = Column(DateTime(timezone=True), nullable=True)
    # K-328 (19.09.2026, audit/findings/K.md): last-write-wins timestamp
    # for the Postgres<->SQLite failover mirror (api/db/failover.py) --
    # this table had no generic "last modified" column at all before.
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
                        onupdate=func.now(), nullable=True)

    # INT-04 / LicenseV2 extended fields (migrated from license_server.db)
    verify_credits = Column(Integer, nullable=True)
    max_n_elements = Column(BigInteger, nullable=True)
    coalition_tier = Column(String(50), nullable=True)
    chip_slots = Column(Integer, nullable=True)
    tier_allowed = Column(JSON, default=list)
    sovereign_mode = Column(Boolean, default=False,
                            nullable=False, server_default="false")

    # K-245 (06.09.2026): Layer 1 fields that api.utils.license_v2 has
    # always declared but that, before this, were never persisted per
    # account nor read back by api/middleware/license_checker.py -- every
    # account of a given tier silently shared one hardcoded static value.
    # All nullable=True: NULL means "use this tier's default"
    # (api.utils.license_v2.LicenseV2.from_state) for starter/professional/
    # enterprise/unlimited, and "not yet configured" (blocks all tool
    # access) for a fresh "contract" row.
    calls_per_day = Column(Integer, nullable=True)
    requests_per_minute = Column(Integer, nullable=True)
    search_credits = Column(Integer, nullable=True)
    cert_credits = Column(Integer, nullable=True)
    allowed_tools = Column(JSON, nullable=True)

    # K-306 (19.09.2026, audit/findings/K.md): a "contract" license's
    # own paper-trail (contract number, signed date, governing law,
    # NDA survival, permitted use scope, signatory contact) -- found
    # missing entirely: AdminContractCreate.notes was accepted by the
    # API, written to one log line, and never persisted anywhere.
    # Modeled on a real, publicly-filed pharma software license
    # agreement (Johnson & Johnson / Diversinet Corp, SEC EDGAR exhibit
    # 4.3, 2012) -- Term (§8.1), Confidentiality/Survival (§8.15/8.21),
    # Notices (§8.12), and the permitted-use-scope license grant
    # (§2.1) are the sections a real pharma contract actually separates
    # from the numeric compute/rate limits above. All nullable: a
    # contract's numeric limits (is_configured) are unaffected by
    # whether these paper-trail fields are filled in.
    contract_number = Column(String(100), nullable=True)
    signed_date = Column(DateTime(timezone=True), nullable=True)
    governing_law = Column(String(100), nullable=True)
    confidentiality_survives = Column(Boolean, nullable=True)
    permitted_use_scope = Column(Text, nullable=True)
    signatory_contact = Column(String(255), nullable=True)
    notes = Column(Text, nullable=True)

    __table_args__ = (
        Index("idx_licenses_user_id", "user_id"),
        Index("idx_licenses_status", "status"),
        Index("idx_licenses_license_key", "license_key"),
    )


class ComputeJob(Base):
    """Compute job model."""
    __tablename__ = "compute_jobs"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    user_id = Column(String(255), nullable=False)
    license_key = Column(String(64), nullable=True)

    # Job parameters
    problem_type = Column(String(100), nullable=False)
    qubit_count = Column(Integer, nullable=False)
    algorithm_params = Column(JSON, default={})
    engine_used = Column(String(50), nullable=True)
    performance_priority = Column(
        String(20),
        default="balanced"
    )

    # Job status
    status = Column(
        CaseInsensitiveEnum(JobStatus),
        nullable=False,
        default=JobStatus.QUEUED
    )

    # Results
    results = Column(JSON, nullable=True)
    execution_time_ms = Column(Float, nullable=True)
    ops_per_sec = Column(Float, nullable=True)
    progress = Column(Integer, default=0)

    # Metadata
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)

    # Relationships
    # user = relationship("User", back_populates="jobs")

    __table_args__ = (
        Index("idx_jobs_user_id", "user_id"),
        Index("idx_jobs_status", "status"),
        Index("idx_jobs_created_at", "created_at"),
        Index("idx_jobs_license_key", "license_key"),
    )


class Subscription(Base):
    """Subscription model."""
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(255), nullable=False)

    # Stripe integration
    stripe_subscription_id = Column(
        String(255),
        unique=True,
        nullable=True
    )
    stripe_customer_id = Column(String(255), nullable=True)

    # Plan details
    plan = Column(
        CaseInsensitiveEnum(PlanType),
        nullable=False,
        default=PlanType.FREE
    )
    billing_cycle = Column(String(20), default="monthly")
    amount_cents = Column(Integer, nullable=False, default=0)
    status = Column(
        CaseInsensitiveEnum(SubscriptionStatus),
        default=SubscriptionStatus.ACTIVE
    )
    current_period_start = Column(DateTime(timezone=True), nullable=True)
    current_period_end = Column(DateTime(timezone=True), nullable=True)
    cancel_at_period_end = Column(Boolean, default=False)

    # Stores the current_period_end value api/utils/notification_scheduler.py
    # already sent an expiry-warning email for. Self-resetting: any renewal
    # changes current_period_end, so the comparison naturally re-arms.
    expiry_alerted_for = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_subscriptions_user_id", "user_id"),
        Index("idx_subscriptions_stripe_id", "stripe_subscription_id"),
        Index("idx_subscriptions_status", "status"),
    )


class Invoice(Base):
    """Invoice model."""
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    subscription_id = Column(
        Integer,
        ForeignKey("subscriptions.id"),
        nullable=False
    )
    user_id = Column(String(255), nullable=False)

    # Stripe integration
    stripe_invoice_id = Column(String(255), unique=True, nullable=True)
    stripe_payment_intent_id = Column(String(255), nullable=True)

    # Invoice details
    amount = Column(Integer, nullable=False)  # Cents
    currency = Column(String(3), default="usd")
    status = Column(String(20), default="pending")
    paid_at = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    invoice_url = Column(String(500), nullable=True)

    __table_args__ = (
        Index("idx_invoices_user_id", "user_id"),
        Index("idx_invoices_subscription_id", "subscription_id"),
        Index("idx_invoices_status", "status"),
    )


class CharityAllocation(Base):
    """Charity allocation tracking model (60% to ZSU).

    Tracks revenue allocations to Come Back Alive Foundation
    as part of the 60% charity commitment.
    """
    __tablename__ = "charity_allocations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    total_revenue = Column(Float, nullable=False)
    charity_amount = Column(Float, nullable=False)
    charity_percent = Column(Float, default=0.60)
    charity_fund = Column(
        String(255),
        default='Come Back Alive Foundation'
    )
    allocation_date = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        Index("idx_charity_allocation_date", "allocation_date"),
    )


class Customer(Base):
    """Customer account model (B2B clients).

    Represents business customers who use the quantum computing platform.
    Tracks revenue, plan types, and customer lifecycle.
    """
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )
    company_name = Column(String(255), nullable=False)
    contact_email = Column(String(255), nullable=False)
    plan_type = Column(String(50), default='beta')
    monthly_revenue = Column(Float, default=0.0)
    status = Column(String(20), default='active')
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        Index("idx_customers_customer_id", "customer_id"),
        Index("idx_customers_status", "status"),
        Index("idx_customers_email", "contact_email"),
    )


class UsageLog(Base):
    """API usage tracking model.

    Tracks API endpoint usage per customer for analytics and billing.
    """
    __tablename__ = "usage_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(255), nullable=False, index=True)
    endpoint = Column(String(255), nullable=False)
    qubit_count = Column(Integer, nullable=False)
    computation_time = Column(Float, nullable=False)
    timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        Index("idx_usage_customer", "customer_id"),
        Index("idx_usage_timestamp", "timestamp"),
    )


class BillingRecord(Base):
    """Billing record model.

    Tracks billing records for customers including payment status.
    """
    __tablename__ = "billing"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(255), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    currency = Column(String(3), default='usd')
    billing_period = Column(String(20), nullable=False)
    paid = Column(Boolean, default=False)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        Index("idx_billing_customer", "customer_id"),
        Index("idx_billing_period", "billing_period"),
    )


class Mission(Base):
    """Mission record model (legacy functionality).

    Original agent mission tracking from early platform versions.
    """
    __tablename__ = "missions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mission_id = Column(String(255), unique=True, nullable=False, index=True)
    qubits = Column(Integer, nullable=False)
    target_count = Column(Integer, nullable=False)
    timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class VerificationLog(Base):
    """Verification log model (legacy functionality).

    Stores verification results for quantum missions.
    """
    __tablename__ = "verification_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mission_id = Column(String(255), nullable=False, index=True)
    agent_name = Column(String(255), nullable=False)
    probability = Column(Float, nullable=False)
    shadow_amplitude = Column(Float, nullable=False)
    light_amplitude = Column(Float, nullable=False)
    unitarity_verified = Column(Boolean, nullable=False)
    timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        Index("idx_verification_mission", "mission_id"),
    )


class SynergyCertificate(Base):
    """Synergy certificate model (INT-02).

    Stores EU AI Act compliance certificates generated by the
    A.B.S.O.L.U.T.E. × holomisha Ψ integration pipeline.

    Each certificate represents a completed O(1) search + O(√N)
    verification cycle with formal mathematical proof.
    """
    __tablename__ = "synergy_certificates"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    certificate_id = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )
    job_id = Column(
        String(255),
        nullable=False,
        index=True
    )
    user_id = Column(
        String(255),
        nullable=True,
        index=True
    )
    license_key = Column(
        String(64),
        nullable=True,
        index=True
    )

    # Pipeline metadata
    task_type = Column(String(64), nullable=False)
    pipeline = Column(String(255), nullable=False)
    # Endpoint: certified-nas, certified-hyperopt, verify-architecture
    endpoint = Column(String(100), nullable=False)

    # A.B.S.O.L.U.T.E. search results
    search_result = Column(JSON, nullable=True)

    # holomisha verification results
    verification_result = Column(JSON, nullable=True)

    # Full EU AI Act certificate data
    certificate_data = Column(JSON, nullable=False)

    # Integrity verification
    immutable_hash = Column(
        String(64),
        nullable=False,
        index=True
    )

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    __table_args__ = (
        Index("idx_synergy_cert_cert_id", "certificate_id"),
        Index("idx_synergy_cert_job_id", "job_id"),
        Index("idx_synergy_cert_user_id", "user_id"),
        Index("idx_synergy_cert_created_at", "created_at"),
        Index("idx_synergy_cert_hash", "immutable_hash"),
    )


class IdentityCertificate(Base):
    """Identity certificate model (INT-02).

    Stores EU AI Act compliance certificates for sovereign identity verification.

    Each certificate represents a completed O(1) identity search + O(√N)
    verification cycle with formal mathematical proof.
    """
    __tablename__ = "identity_certificates"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )
    certificate_id = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )
    job_id = Column(
        String(255),
        nullable=False,
        index=True
    )
    user_id = Column(
        String(255),
        nullable=True,
        index=True
    )
    license_key = Column(
        String(64),
        nullable=True,
        index=True
    )

    # Identity metadata
    identity_type = Column(String(64), nullable=False)
    pipeline = Column(String(255), nullable=False)
    endpoint = Column(String(100), nullable=False)

    # holomisha verification results
    verification_result = Column(JSON, nullable=True)

    # Full EU AI Act certificate data
    certificate_data = Column(JSON, nullable=False)

    # Integrity verification
    immutable_hash = Column(
        String(64),
        nullable=False,
        index=True
    )

    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    expires_at = Column(DateTime(timezone=True), nullable=True)
    revoked = Column(Boolean, default=False,
                     nullable=False, server_default="false")
    revocation_reason = Column(String(255), nullable=True)

    __table_args__ = (
        Index("idx_identity_cert_cert_id", "certificate_id"),
        Index("idx_identity_cert_job_id", "job_id"),
        Index("idx_identity_cert_user_id", "user_id"),
        Index("idx_identity_cert_created_at", "created_at"),
        Index("idx_identity_cert_hash", "immutable_hash"),
        Index("idx_identity_cert_expires_at", "expires_at"),
        Index("idx_identity_cert_revoked", "revoked"),
    )


class BenchmarkRun(Base):
    """Stores engine benchmark results for historical analysis and performance tracking."""
    __tablename__ = "benchmark_runs"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_type = Column(String(20), nullable=False,
                      default="quick")  # quick | full
    triggered_by = Column(String(50), nullable=False,
                          default="api")  # api | scheduled | web

    # Rust Native engine metrics
    rust_avg_ops = Column(Float, nullable=True)
    rust_peak_ops = Column(Float, nullable=True)
    rust_avg_ms = Column(Float, nullable=True)
    rust_status = Column(String(20), nullable=False, default="ok")

    # WASM Log-Scalar engine metrics
    wasm_avg_ops = Column(Float, nullable=True)
    wasm_peak_ops = Column(Float, nullable=True)
    wasm_avg_ms = Column(Float, nullable=True)
    wasm_status = Column(String(20), nullable=False, default="ok")

    # WASM Unlimited engine metrics
    wasm3_avg_ops = Column(Float, nullable=True)
    wasm3_status = Column(String(20), nullable=False, default="ok")

    # Comparison
    speedup_avg = Column(Float, nullable=True)
    speedup_peak = Column(Float, nullable=True)

    # Test parameters
    qubits = Column(Integer, nullable=False, default=1000)
    batch_size = Column(Integer, nullable=False, default=1)
    iterations = Column(Integer, nullable=False, default=100)

    # Verification
    unitarity_rust_pass = Column(Boolean, nullable=True)
    unitarity_wasm_pass = Column(Boolean, nullable=True)
    unitarity_rust_error = Column(Float, nullable=True)
    unitarity_wasm_error = Column(Float, nullable=True)

    # Total benchmark execution time
    elapsed_s = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_benchmark_runs_created_at", "created_at"),
        Index("ix_benchmark_runs_run_type", "run_type"),
    )


class ModuleResult(Base):
    """Stores computation results for all industry modules."""
    __tablename__ = "module_results"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(255), nullable=False, index=True)
    # pharma, government, defense, chemistry, uit... (logistics/finance
    # removed K-412 -- historical rows with those values remain, untouched)
    module = Column(String(50), nullable=False, index=True)
    # screen, fraud, route...
    operation = Column(String(100), nullable=False)
    # user-friendly name
    label = Column(String(255), nullable=True)
    # input parameters
    params = Column(JSON, nullable=True)
    # computation result (summary)
    result = Column(JSON, nullable=True)
    amplitude = Column(Float, nullable=True)
    certainty = Column(Float, nullable=True)
    # Rust/WASM/Python
    engine = Column(String(50), nullable=True)
    qubits = Column(Integer, nullable=True)
    compute_ms = Column(Float, nullable=True)
    verified = Column(Boolean, default=False)
    cert_id = Column(String(255), nullable=True)
    starred = Column(Boolean, default=False, server_default="false")
    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), index=True)
    # K-328 (19.09.2026, audit/findings/K.md): last-write-wins timestamp
    # for the Postgres<->SQLite failover mirror (api/db/failover.py) --
    # this table only had created_at (set once, never updated) before.
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
                        onupdate=func.now(), nullable=True)

    __table_args__ = (
        Index("ix_module_results_user_module", "user_id", "module"),
        Index("ix_module_results_user_created", "user_id", "created_at"),
    )


class IndustrialModuleConfig(Base):
    """Industrial module configuration parameters.

    Stores all parameters for industrial module executions:
    - Pharma (drug screening, protein folding, VQE, ADMET)
    - Government (budget allocation, policy simulation)
    - Defense (threat analysis, resource allocation)

    (Logistics/Finance modules removed -- K-412, medicine/pharma-only scope)
    """
    __tablename__ = "industrial_module_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # User & Module Identification
    user_id = Column(Integer, ForeignKey("users.id"),
                     nullable=False, index=True)
    # pharma, government, defense
    module = Column(String(50), nullable=False, index=True)
    # screen, fold, vqe, admet, etc.
    endpoint = Column(String(100), nullable=False)

    # Execution Metadata
    job_id = Column(String(255), unique=True, nullable=True,
                    index=True)  # Unique execution ID
    status = Column(
        CaseInsensitiveEnum(JobStatus),
        nullable=False,
        default=JobStatus.COMPLETED
    )

    # Input Parameters (stored as JSON for flexibility)
    input_parameters = Column(JSON, nullable=False)  # All input parameters
    # Number of items processed
    dataset_size = Column(BigInteger, nullable=True)

    # Engine Configuration
    # Rust Native, WASM Log-Scalar, WASM Unlimited
    engine_type = Column(String(50), nullable=True)
    qubits_used = Column(BigInteger, nullable=True)
    precision = Column(Integer, nullable=True, default=20)

    # License Tier Information
    license_key = Column(String(64), nullable=True, index=True)
    # free, starter, professional, enterprise, unlimited
    license_tier = Column(String(50), nullable=True)
    # Tier-specific restrictions applied
    license_restrictions = Column(JSON, nullable=True)

    # Performance Metrics
    computation_time_ms = Column(Float, nullable=True)
    memory_usage_mb = Column(Float, nullable=True)
    throughput_ops = Column(Float, nullable=True)  # Operations per second
    cpu_usage_pct = Column(Float, nullable=True)  # CPU utilization percentage

    # Results Summary (stored as JSON)
    result_summary = Column(JSON, nullable=True)  # Key results/metrics
    # Number of results (e.g., hits, routes)
    output_count = Column(Integer, nullable=True)

    # Quality Metrics
    success = Column(Boolean, default=True, nullable=False)
    error_message = Column(Text, nullable=True)
    warning_count = Column(Integer, default=0, nullable=False)

    # Tags & Projects
    # Research project association
    project_name = Column(String(255), nullable=True, index=True)
    tags = Column(JSON, nullable=True)  # User-defined tags for organization
    notes = Column(Text, nullable=True)  # User notes/annotations

    # Timestamps
    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True),
                        server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_industrial_configs_user_module", "user_id", "module"),
        Index("ix_industrial_configs_user_created", "user_id", "created_at"),
        Index("ix_industrial_configs_status", "status"),
        Index("ix_industrial_configs_project", "project_name"),
        Index("ix_industrial_configs_license", "license_key"),
    )


class ScientistDashboardStats(Base):
    """Aggregated statistics for scientist dashboards.

    Pre-computed statistics to enable fast dashboard loading.
    Updated asynchronously after each module execution.
    """
    __tablename__ = "scientist_dashboard_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # User Identification
    user_id = Column(Integer, ForeignKey("users.id"),
                     unique=True, nullable=False, index=True)

    # Overall Statistics
    total_executions = Column(Integer, default=0, nullable=False)
    total_computation_time_ms = Column(Float, default=0.0, nullable=False)
    total_items_processed = Column(BigInteger, default=0, nullable=False)
    success_rate = Column(Float, default=100.0, nullable=False)  # Percentage

    # Module-Specific Statistics (JSON for flexibility)
    module_stats = Column(JSON, nullable=True)  # Per-module breakdown
    # Example: {
    #   "pharma": {"executions": 150, "avg_time_ms": 45.2, "total_compounds": 1500000},
    #   "logistics": {"executions": 85, "avg_time_ms": 32.1, "total_routes": 42500}
    # }

    # Engine Usage Statistics
    engine_usage = Column(JSON, nullable=True)  # Per-engine breakdown
    # Example: {
    #   "Rust Native": {"count": 200, "avg_ops": 197796548},
    #   "WASM Log-Scalar": {"count": 35, "avg_ops": 14581511}
    # }

    # Time-Based Statistics
    daily_stats = Column(JSON, nullable=True)  # Last 30 days
    # Example: {
    #   "2026-05-10": {"executions": 15, "time_ms": 678.5},
    #   "2026-05-09": {"executions": 22, "time_ms": 1024.3}
    # }

    # Performance Metrics
    avg_computation_time_ms = Column(Float, nullable=True)
    peak_throughput_ops = Column(Float, nullable=True)
    avg_throughput_ops = Column(Float, nullable=True)

    # Resource Utilization
    avg_memory_usage_mb = Column(Float, nullable=True)
    peak_memory_usage_mb = Column(Float, nullable=True)
    avg_qubits_used = Column(Float, nullable=True)
    avg_cpu_usage_pct = Column(Float, nullable=True)  # Average CPU utilization

    # Quality Metrics
    total_errors = Column(Integer, default=0, nullable=False)
    total_warnings = Column(Integer, default=0, nullable=False)

    # License & Tier Statistics
    license_tier = Column(String(50), nullable=True)  # Current license tier
    # Usage by tier restrictions
    tier_usage_stats = Column(JSON, nullable=True)

    # Project Statistics
    project_stats = Column(JSON, nullable=True)  # Per-project breakdown
    # Example: {
    #   "Drug Discovery Q1": {"executions": 50, "modules": ["pharma"]},
    #   "Route Optimization": {"executions": 30, "modules": ["logistics"]}
    # }

    # Activity Tracking
    most_used_module = Column(String(50), nullable=True)
    most_used_engine = Column(String(50), nullable=True)
    # Most frequently used parameter sets
    favorite_parameters = Column(JSON, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True),
                        server_default=func.now(), onupdate=func.now())
    last_execution_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_scientist_stats_user", "user_id"),
    )


class ParameterHistory(Base):
    """Historical tracking of parameter changes.

    Maintains complete audit trail of all parameter modifications
    for industrial modules, enabling rollback and analysis.
    """
    __tablename__ = "parameter_history"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # User & Module Identification
    user_id = Column(Integer, ForeignKey("users.id"),
                     nullable=False, index=True)
    module = Column(String(50), nullable=False, index=True)
    endpoint = Column(String(100), nullable=False)
    config_id = Column(Integer, ForeignKey(
        "industrial_module_configs.id"), nullable=True)

    # Parameter Information
    parameter_name = Column(String(255), nullable=False)
    old_value = Column(JSON, nullable=True)  # Previous value
    new_value = Column(JSON, nullable=False)  # New value

    # Change Metadata
    # created, updated, deleted, restored
    change_type = Column(String(50), nullable=False)
    # Why parameter was changed
    change_reason = Column(String(255), nullable=True)
    changed_by = Column(String(255), nullable=True)  # User email or system

    # License Context
    # License tier when change occurred
    license_tier_at_change = Column(String(50), nullable=True)

    # Timestamp
    changed_at = Column(DateTime(timezone=True),
                        server_default=func.now())

    __table_args__ = (
        Index("ix_parameter_history_user_module", "user_id", "module"),
        Index("ix_parameter_history_config", "config_id"),
        Index("ix_parameter_history_changed_at", "changed_at"),
        Index("ix_parameter_history_param_name", "parameter_name"),
    )


class ModuleUtilizationMetrics(Base):
    """Real-time module utilization and load distribution metrics.

    Tracks computational load, resource consumption, and performance
    metrics for each industrial module to enable capacity planning
    and optimization.
    """
    __tablename__ = "module_utilization_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # Module Identification
    module = Column(String(50), nullable=False, index=True)
    endpoint = Column(String(100), nullable=False)

    # Time Window
    metric_date = Column(DateTime(timezone=True), nullable=False, index=True)
    metric_hour = Column(Integer, nullable=False)  # Hour of day (0-23)

    # Load Metrics
    total_requests = Column(Integer, default=0, nullable=False)
    successful_requests = Column(Integer, default=0, nullable=False)
    failed_requests = Column(Integer, default=0, nullable=False)
    avg_response_time_ms = Column(Float, nullable=True)
    p95_response_time_ms = Column(Float, nullable=True)  # 95th percentile
    p99_response_time_ms = Column(Float, nullable=True)  # 99th percentile

    # Resource Consumption
    avg_memory_mb = Column(Float, nullable=True)
    peak_memory_mb = Column(Float, nullable=True)
    avg_cpu_pct = Column(Float, nullable=True)
    peak_cpu_pct = Column(Float, nullable=True)
    total_qubit_hours = Column(Float, nullable=True)  # Qubits × hours used

    # Throughput
    avg_throughput_ops = Column(Float, nullable=True)
    peak_throughput_ops = Column(Float, nullable=True)
    total_items_processed = Column(BigInteger, default=0, nullable=False)

    # Error Tracking
    error_breakdown = Column(JSON, nullable=True)  # Count by error type
    # Example: {"timeout": 5, "validation": 12, "compute_error": 3}

    # License Distribution
    tier_distribution = Column(JSON, nullable=True)  # Requests by license tier
    # Example: {"free": 100, "professional": 250, "enterprise": 50}

    # Created
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_utilization_module_date", "module", "metric_date"),
        Index("ix_utilization_date_hour", "metric_date", "metric_hour"),
    )


# ── Engine Preference ─────────────────────────────────────────────────────────

class EnginePreferenceMode(str, enum.Enum):
    AUTO = "auto"         # Poincaré Disk routing (default)
    RUST_NATIVE = "rust_native"  # Force Rust Native
    WASM = "wasm"         # Force WASM Log-Scalar (N<=5B)
    # K-318 (2026-09-19): WASM Unlimited Sovereign (N>5B, Mantissa
    # Horizon regime) -- column is plain VARCHAR(20) per
    # alembic/versions/engine_pref_001_add_engine_preferences.py, so no
    # migration needed for this new string value.
    WASM_UNLIMITED = "wasm_unlimited"  # Force WASM Unlimited Sovereign
    PYTHON = "python"       # Force Python fallback (internal only, K-318: not user-selectable)


class EnginePreference(Base):
    """Per-license engine selection preference.

    Stored in PostgreSQL for persistence; Redis caches with TTL=3600s.
    Maps license_key → mode so _amplitude() bypasses Poincaré routing.

    Preset resolution (applied before storage):
      max_speed     → rust_native
      balanced      → auto
      max_precision → wasm
    """
    __tablename__ = "engine_preferences"

    id = Column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    license_key = Column(String(64), unique=True, nullable=False, index=True)
    mode = Column(
        SAEnum(EnginePreferenceMode),
        nullable=False,
        default=EnginePreferenceMode.AUTO,
        server_default="auto",
    )
    preset = Column(String(20), nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True,
    )

    __table_args__ = (
        Index("idx_engine_pref_license_key", "license_key"),
    )


# ── Quantum Credits ───────────────────────────────────────────────────────────

class CreditOperationType(str, enum.Enum):
    PURCHASE = "purchase"
    API_CALL = "api_call"
    SUBSCRIPTION_GRANT = "subscription_grant"
    PROMO = "promo"
    ADMIN_GRANT = "admin_grant"
    EXPIRY = "expiry"
    REFUND = "refund"


class CreditAccount(Base):
    """Per-user quantum credits balance."""
    __tablename__ = "credit_accounts"

    user_id = Column(String(255), primary_key=True)
    balance = Column(Integer, nullable=False, default=0)
    lifetime_earned = Column(Integer, nullable=False, default=0)
    lifetime_spent = Column(Integer, nullable=False, default=0)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False,
    )
    # Cooldown for api/utils/notification_scheduler.py's low-balance email —
    # re-alerts at most once per 7 days, not every scheduler run.
    low_balance_alerted_at = Column(DateTime(timezone=True), nullable=True)


class CreditLedger(Base):
    """Immutable audit log of every credit operation."""
    __tablename__ = "credit_ledger"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(255), nullable=False, index=True)
    amount = Column(Integer, nullable=False)          # + add, - deduct
    balance_after = Column(Integer, nullable=False)
    operation_type = Column(SAEnum(CreditOperationType), nullable=False)
    job_id = Column(String(255), nullable=True)       # for api_call
    package_id = Column(String(64), nullable=True)        # for purchase
    stripe_payment_id = Column(String(255), nullable=True)       # for purchase
    expires_at = Column(DateTime(timezone=True), nullable=True)
    endpoint = Column(String(255), nullable=True)       # for api_call
    metadata_json = Column(Text, nullable=True, default="{}")
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )

    __table_args__ = (
        Index("idx_credit_ledger_user_ts", "user_id", "created_at"),
    )


class CreditPackage(Base):
    """Available credit packages (managed by admin)."""
    __tablename__ = "credit_packages"

    id = Column(String(64), primary_key=True)       # e.g. "micro"
    name = Column(String(128), nullable=False)
    credits_amount = Column(Integer, nullable=False)
    price_cents = Column(Integer, nullable=False)            # USD cents
    validity_days = Column(Integer, nullable=False, default=365)
    is_active = Column(Boolean, nullable=False, default=True)
    stripe_price_id = Column(String(255), nullable=True)
    best_for = Column(String(255), nullable=True)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )


class PromoCode(Base):
    """One-time promo codes for credit grants."""
    __tablename__ = "promo_codes"

    code = Column(String(64), primary_key=True)
    credits_amount = Column(Integer, nullable=False)
    max_uses = Column(Integer, nullable=False, default=1)
    used_count = Column(Integer, nullable=False, default=0)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(String(255), nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
    )

    __table_args__ = (
        Index("idx_promo_codes_valid", "code", "valid_until"),
    )


class DeveloperApiKey(Base):
    """Developer API keys for the Open AQOE Developer Platform.

    External developers authenticate with aqoe_live_* / aqoe_test_* keys
    instead of JWT tokens or license keys. Keys are stored hashed (SHA-256)
    — the plaintext is shown once at creation and never stored.

    Tiers: free | developer | startup | scale | enterprise
    Environments: live | test (test = sandbox, simulated data, free calls)
    """
    __tablename__ = "developer_api_keys"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Owner (email string, matches jwt_auth user_id convention)
    user_id = Column(String(255), nullable=False, index=True)

    # Display prefix: "aqoe_live_a3f8k2" (first 16 chars of full key)
    key_prefix = Column(String(20), nullable=False)

    # SHA-256 of the full key — used for fast lookup; unique enforced
    key_hash = Column(String(64), nullable=False, unique=True, index=True)

    # Human-readable label set by the developer
    name = Column(String(100), nullable=False, default="Default Key")

    # "live" → real billing; "test" → sandbox, always free
    environment = Column(String(10), nullable=False, default="live")

    # Pricing tier: free | developer | startup | scale | enterprise
    tier = Column(String(20), nullable=False, default="free")

    # Active flag — set to False on revocation (soft delete)
    is_active = Column(Boolean, nullable=False, default=True,
                       server_default="true")

    # Per-minute rate limit (enforced via Redis sliding window)
    rate_limit_per_min = Column(Integer, nullable=False, default=10)

    # Daily call ceiling (0 = unlimited)
    daily_call_limit = Column(Integer, nullable=False, default=1000)

    # Rolling counters (reset daily by cron / on-read lazily)
    calls_today = Column(Integer, nullable=False, default=0,
                         server_default="0")
    calls_total = Column(BigInteger, nullable=False, default=0,
                         server_default="0")
    calls_today_reset_at = Column(DateTime(timezone=True), nullable=True)

    # Optional IP allowlist (JSON list of CIDR strings, None = allow all)
    ip_allowlist = Column(JSON, nullable=True)

    # Webhook for async event delivery
    webhook_url = Column(String(500), nullable=True)
    webhook_secret = Column(String(64), nullable=True)

    # Timestamps
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("idx_dev_keys_user_id", "user_id"),
        Index("idx_dev_keys_key_hash", "key_hash"),
        Index("idx_dev_keys_active", "is_active"),
        Index("idx_dev_keys_environment", "environment"),
    )


class PartnerApplication(Base):
    """Open AQOE Developer Platform partner-program applications.

    K-442 (30.09.2026, audit/findings/K.md): api/routes/developer.py's
    partner endpoints used to store every application in a bare
    module-level Python dict -- lost on every restart, and split across
    workers in a multi-worker (gunicorn) deployment since each worker has
    its own process memory. This table gives it real persistence.
    """
    __tablename__ = "developer_partner_applications"

    # String, not Uuid -- preserves the exact id shape the original
    # in-memory implementation produced (secrets.token_hex(8), 16 hex
    # chars) and that the frontend/any existing caller already expects.
    id = Column(String(16), primary_key=True)

    # One application per user -- unique enforces the same "already
    # applied" invariant the original dict's single-key-per-user shape did.
    user_id = Column(String(255), nullable=False, unique=True, index=True)

    partner_tier = Column(String(20), nullable=False)
    company_name = Column(String(100), nullable=False)
    website = Column(String(500), nullable=False)
    use_case = Column(String(1000), nullable=False)
    estimated_monthly_calls = Column(Integer, nullable=False, default=0)

    status = Column(String(20), nullable=False, default="pending",
                    server_default="pending", index=True)
    review_reason = Column(String(1000), nullable=False, default="",
                           server_default="")
    benefits = Column(JSON, nullable=False)
    rev_share_pct = Column(Integer, nullable=False)

    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)


class NotificationRule(Base):
    """Developer alert rules (usage/error-rate/daily-limit/calls-spike
    threshold notifications, email or webhook channel).

    K-443 (30.09.2026, follow-up to K-442): used to be a bare
    module-level dict in api/routes/developer.py -- same persistence
    gap as PartnerApplication, publicly announced in the platform
    changelog as "Alert Rules (Notification) API".
    """
    __tablename__ = "developer_notification_rules"

    # String, not Uuid -- preserves the exact id shape the original
    # in-memory implementation produced (secrets.token_hex(8)).
    id = Column(String(16), primary_key=True)
    user_id = Column(String(255), nullable=False, index=True)

    trigger_type = Column(String(20), nullable=False)
    threshold = Column(Float, nullable=False)
    channel = Column(String(10), nullable=False)
    destination = Column(String(500), nullable=False)
    enabled = Column(Boolean, nullable=False, default=True, server_default="true")

    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)


class TeamMember(Base):
    """Developer-account team invites (viewer/developer/admin roles).

    K-444 (30.09.2026, follow-up to K-442): used to be a bare
    module-level dict in api/routes/developer.py -- same persistence
    gap as PartnerApplication/NotificationRule.
    """
    __tablename__ = "developer_team_members"

    id = Column(String(16), primary_key=True)
    owner_user_id = Column(String(255), nullable=False, index=True)
    email = Column(String(200), nullable=False)
    role = Column(String(20), nullable=False, default="developer", server_default="developer")
    note = Column(String(300), nullable=False, default="", server_default="")
    status = Column(String(20), nullable=False, default="pending", server_default="pending")

    invited_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)
    joined_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("owner_user_id", "email", name="uq_team_member_owner_email"),
    )


class RateLimitOverride(Base):
    """Per-API-key custom rate-limit override (rpm/daily_limit ceiling).

    K-445 (30.09.2026, follow-up to K-442): used to be a bare
    module-level dict in api/routes/developer.py -- same persistence
    gap as PartnerApplication/NotificationRule/TeamMember. Separately
    (documented, not addressed by this model): api/middleware/
    rate_limiter.py, the real enforcement layer, never reads this table
    either way -- the feature is cosmetic regardless of persistence.

    key_id is plain String, not a ForeignKey to developer_api_keys.id --
    see the migration's docstring (alembic/versions/
    dev_ratelimit_001_add_rate_limit_overrides.py) for why: the route
    already validates ownership via _fetch_owned_key() before writing
    here, and a DB-level FK would reject legitimate test doubles for no
    real integrity gain over what the old dict already had (none).
    """
    __tablename__ = "developer_rate_limit_overrides"

    key_id = Column(String(64), primary_key=True)
    rpm = Column(Integer, nullable=False)
    daily_limit = Column(Integer, nullable=False)
    note = Column(String(200), nullable=False, default="", server_default="")

    updated_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)


class DeveloperSettings(Base):
    """Per-developer account preferences (notification email, default
    engine, timezone, webhook/alert thresholds).

    K-447 (30.09.2026, follow-up to K-442): used to be a bare
    module-level dict in api/routes/developer.py -- same persistence
    gap as PartnerApplication/NotificationRule/TeamMember/
    RateLimitOverride.
    """
    __tablename__ = "developer_settings"

    user_id = Column(String(255), primary_key=True)
    notification_email = Column(String(200), nullable=False, default="", server_default="")
    default_engine = Column(String(20), nullable=False, default="auto", server_default="auto")
    timezone = Column(String(50), nullable=False, default="UTC", server_default="UTC")
    webhook_retry_count = Column(Integer, nullable=False, default=3, server_default="3")
    key_expiry_alert_days = Column(Integer, nullable=False, default=7, server_default="7")
    rate_limit_alert_pct = Column(Integer, nullable=False, default=80, server_default="80")

    updated_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)


class CompoundLibrary(Base):
    """Personal compound library for scientists — stores custom molecules."""
    __tablename__ = "compound_library"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(128), nullable=False, index=True)
    # groups entries per upload
    library_id = Column(String(64), nullable=False, index=True)
    name = Column(String(256), nullable=False)
    smiles = Column(Text, nullable=True)
    formula = Column(String(128), nullable=True)
    mw = Column(Float, nullable=True)
    logp = Column(Float, nullable=True)
    hbd = Column(Integer, nullable=True)
    hba = Column(Integer, nullable=True)
    rotatable_bonds = Column(Integer, nullable=True)
    tpsa = Column(Float, nullable=True)
    source = Column(String(256), nullable=True)   # e.g. "Lab synthesis 2025"
    notes = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True)
    lipinski_pass = Column(Boolean, nullable=True)
    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("idx_clib_user_lib", "user_id", "library_id"),
        Index("idx_clib_name", "name"),
    )


class ClientLLMCredential(Base):
    """BYOK LLM API key per client, one row per (user_id, provider).

    encrypted_key holds AES-256-GCM ciphertext (api/utils/credential_vault.py)
    -- the plaintext key is never stored, logged, or returned by any API
    response after creation. key_last4 exists purely so the UI can show
    "...ab12" without ever decrypting.
    """
    __tablename__ = "client_llm_credentials"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(128), nullable=False, index=True)
    provider = Column(String(32), nullable=False)
    encrypted_key = Column(Text, nullable=False)
    key_last4 = Column(String(8), nullable=False)
    model_override = Column(String(128), nullable=True)
    is_active = Column(Boolean, nullable=False, server_default="true")
    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True),
                        server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("idx_client_llm_cred_user_provider", "user_id", "provider", unique=True),
    )


class HybridPipelineJob(Base):
    """Hybrid Pipeline training job model.

    Tracks Two-Phase Crystalline Pipeline executions:
    - Phase 1: Silicon Monolith (Architecture Search)
    - Phase 2: Method A SGD (High-Precision Training)

    Stores configuration, progress, results, and energy metrics.
    """
    __tablename__ = "hybrid_pipeline_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # Job Identification
    job_id = Column(String(64), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"),
                     nullable=False, index=True)

    # Phase 1 Configuration (Silicon Monolith)
    monolith_epochs = Column(Integer, nullable=False, default=50)
    monolith_K = Column(Integer, nullable=False,
                        default=8)  # 2^K discrete levels
    target_symmetry = Column(Float, nullable=False, default=0.85)

    # Phase 2 Configuration (Method A SGD)
    training_epochs = Column(Integer, nullable=False, default=50)
    learning_rate = Column(Float, nullable=False, default=0.001)
    batch_size = Column(Integer, nullable=False, default=32)

    # Dataset Configuration
    n_samples = Column(BigInteger, nullable=False, default=10000)
    n_features = Column(Integer, nullable=False, default=64)

    # Execution Status
    status = Column(
        CaseInsensitiveEnum(JobStatus),
        nullable=False,
        default=JobStatus.QUEUED
    )
    progress = Column(Float, nullable=False, default=0.0)
    current_epoch = Column(Integer, nullable=False, default=0)

    # Phase 1 Results (Architecture)
    symmetry = Column(Float, nullable=True)
    sparsity = Column(Float, nullable=True)
    top_features = Column(Integer, nullable=True)  # Top 10% features count

    # Phase 2 Results (Training)
    final_accuracy = Column(Float, nullable=True)
    final_loss = Column(Float, nullable=True)
    quality_score = Column(Float, nullable=True)

    # Timing Metrics
    # Architecture search time (seconds)
    phase1_time = Column(Float, nullable=True)
    phase2_time = Column(Float, nullable=True)  # Training time (seconds)
    total_time = Column(Float, nullable=True)   # Total pipeline time (seconds)

    # Energy Metrics
    energy_kwh = Column(Float, nullable=True)       # Energy consumed (kWh)
    co2_saved_kg = Column(Float, nullable=True)     # CO₂ saved vs GPU (kg)

    # Model & Results Storage
    model_path = Column(String(500), nullable=True)
    result_json = Column(JSON, nullable=True)       # Full results dict

    # Error Tracking
    error_message = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True),
                        server_default=func.now(), index=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_hybrid_jobs_job_id", "job_id"),
        Index("ix_hybrid_jobs_user_id", "user_id"),
        Index("ix_hybrid_jobs_status", "status"),
        Index("ix_hybrid_jobs_created_at", "created_at"),
    )


# ------------------------------------------------------------------ #
# Parameter Configuration System (PCS)  — Session 52                 #
# ------------------------------------------------------------------ #

class ModuleParameterSchema(Base):
    """Registry of all configurable parameters across industrial modules.

    Seeded from api/db/param_schema_registry.py on startup (idempotent).
    Never modified by users — only by code deploys or admin seed refresh.
    """
    __tablename__ = "module_parameter_schemas"

    id = Column(Integer, primary_key=True, autoincrement=True)

    # Identity
    module   = Column(String(50),  nullable=False)   # pharma, defense, government, chemistry, uit
    endpoint = Column(String(100), nullable=True)    # screen, admet, var, sitrep — NULL = module-wide
    param_key = Column(String(200), nullable=False)  # 'pharma.screen.default_binding_threshold_kcal_mol'

    # Human-readable metadata
    param_name    = Column(String(200), nullable=False)
    description   = Column(Text,        nullable=True)
    scientific_ref = Column(Text,        nullable=True)  # publication / standard

    # Type & validation
    data_type      = Column(String(20),  nullable=False)  # float, int, bool, string, enum, json_list
    default_value  = Column(JSON,        nullable=False)
    min_value      = Column(JSON,        nullable=True)
    max_value      = Column(JSON,        nullable=True)
    allowed_values = Column(JSON,        nullable=True)   # for enum type
    unit           = Column(String(50),  nullable=True)   # kcal/mol, Da, %, km/h

    # Access control
    category  = Column(String(50),  nullable=False)          # scoring_weight | threshold | algorithm_param | physical_constant
    is_fixed  = Column(Boolean,     nullable=False, default=False)  # True = scientific constant, never user-editable
    min_tier  = Column(String(20),  nullable=False, default="starter")  # free | starter | professional | enterprise

    is_active  = Column(Boolean,  nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_param_schemas_module", "module"),
        Index("ix_param_schemas_module_endpoint", "module", "endpoint"),
        Index("ix_param_schemas_key", "param_key", unique=True),
        Index("ix_param_schemas_category", "category"),
    )


class ModuleParameterProfile(Base):
    """Named set of parameter overrides saved by a scientist.

    A profile belongs to one user and one module. One profile per module
    can be marked is_default — that one is automatically applied to all
    requests for that module.
    """
    __tablename__ = "module_parameter_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)

    user_id      = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    module       = Column(String(50),  nullable=False, index=True)
    profile_name = Column(String(200), nullable=False)
    description  = Column(Text,        nullable=True)

    is_default     = Column(Boolean, nullable=False, default=False)  # one per user+module
    is_shared      = Column(Boolean, nullable=False, default=False)  # visible to team
    endpoint_scope = Column(String(100), nullable=True)  # NULL = all endpoints, else specific

    license_tier = Column(String(20), nullable=True)  # tier at creation time

    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_profiles_user_module", "user_id", "module"),
        Index("ix_profiles_default", "user_id", "module", "is_default"),
        Index("ix_profiles_shared", "module", "is_shared"),
    )


class ModuleParameterValue(Base):
    """Individual parameter value within a profile.

    Each row is one param_key → value override inside a profile.
    Values are validated against ModuleParameterSchema on write.
    """
    __tablename__ = "module_parameter_values"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    profile_id = Column(Integer, ForeignKey("module_parameter_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    schema_id  = Column(Integer, ForeignKey("module_parameter_schemas.id"), nullable=False)
    param_key  = Column(String(200), nullable=False)
    value      = Column(JSON,        nullable=False)

    validation_ok = Column(Boolean, nullable=False, default=True)
    set_at  = Column(DateTime(timezone=True), server_default=func.now())
    set_by  = Column(String(200), nullable=True)  # user email

    __table_args__ = (
        Index("ix_param_values_profile", "profile_id"),
        Index("ix_param_values_profile_key", "profile_id", "param_key", unique=True),
    )


class ModuleParameterDefault(Base):
    """Platform-level parameter defaults managed by admins.

    Overrides the hardcoded default_value from ModuleParameterSchema
    for all users who have no personal profile for that parameter.
    Sits between hardcoded fallback and user profiles in priority chain.
    """
    __tablename__ = "module_parameter_defaults"

    id        = Column(Integer, primary_key=True, autoincrement=True)
    schema_id = Column(Integer, ForeignKey("module_parameter_schemas.id"), nullable=False, unique=True)
    param_key = Column(String(200), nullable=False, unique=True)
    value     = Column(JSON,        nullable=False)

    changed_by = Column(String(200), nullable=True)   # admin email
    changed_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_param_defaults_key", "param_key"),
    )


# ------------------------------------------------------------------ #
# INNO-003: Immutable Security Audit Ledger  — Session 65             #
# ------------------------------------------------------------------ #

class SecurityAuditEventType(str, enum.Enum):
    THREAT_DETECTED    = "threat_detected"
    COALITION_ACTIVATED = "coalition_activated"
    HEAL_COMPLETED     = "heal_completed"
    AUDIT_RUN          = "audit_run"
    MANUAL_TRIGGER     = "manual_trigger"
    SYSTEM_STARTUP     = "system_startup"
    RATE_LIMIT_HIT     = "rate_limit_hit"


class SecurityAuditLog(Base):
    """Immutable append-only security audit ledger with SHA-256 chain.

    Each entry contains:
      - previous_hash : SHA-256 of the previous entry's entry_hash
      - entry_hash    : SHA-256(previous_hash | event_type | actor_id |
                                resource_id | severity | ts_ns | details_json)

    This creates a tamper-evident chain identical to a blockchain append log.
    Any modification to a past record breaks all subsequent hashes.

    EU AI Act Article 12 (Transparency & Logging) compliance:
    Every security-relevant event is permanently recorded with cryptographic
    proof that the record was not modified after creation.
    """
    __tablename__ = "security_audit_log"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # ── Chain link ──────────────────────────────────────────────────────────
    # SHA-256 of the previous entry's entry_hash ("0" * 64 for genesis)
    previous_hash = Column(String(64), nullable=False)
    # SHA-256(previous_hash | event_type | actor_id | resource_id | severity | ts_ns | details)
    entry_hash    = Column(String(64), nullable=False, unique=True, index=True)

    # ── Event metadata ──────────────────────────────────────────────────────
    event_type = Column(SAEnum(SecurityAuditEventType), nullable=False, index=True)
    actor_id   = Column(String(256), nullable=False)   # IP, user_id, or "system"
    resource_id = Column(String(256), nullable=True)   # path, audit_id, coalition_id
    severity   = Column(String(16), nullable=False, default="INFO")  # INFO/WARNING/HIGH/CRITICAL

    # ── Security-specific fields ────────────────────────────────────────────
    threat_score = Column(Float, nullable=True)         # 0.0-1.0 for threat events
    alliance     = Column(String(64), nullable=True)    # GUARDIAN_SITE / SINGULARITY_GUARD
    verdict      = Column(String(64), nullable=True)    # SECURE / REVIEW_NEEDED / CRITICAL

    # ── Payload ─────────────────────────────────────────────────────────────
    details = Column(JSON, nullable=True)               # event-specific data

    # ── Immutable timestamp (nanosecond precision for unique chaining) ──────
    ts_ns      = Column(BigInteger, nullable=False)     # time.time_ns() at creation
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_audit_log_event_type",  "event_type"),
        Index("ix_audit_log_actor_id",    "actor_id"),
        Index("ix_audit_log_created_at",  "created_at"),
        Index("ix_audit_log_severity",    "severity"),
        Index("ix_audit_log_entry_hash",  "entry_hash"),
    )


class ClientErrorReport(Base):
    """Browser-side JS error report from medicine-portal (K-227, 02.09.2026).

    Partner: users hitting a non-obvious bug (wrong browser, missing
    extension, environment quirk) should be able to report it the moment
    it happens, with real context attached, instead of it going
    unnoticed. A global window.onerror/unhandledrejection catcher in the
    portal shows a modal offering to send this report OR open the AI
    assistant with the same context pre-filled (same /assistant?q=
    mechanism as K-226's help-page FAQ) -- deliberately NOT an "AI fixes
    it instantly" promise (no such live-patching pipeline exists here);
    this is a real, durable report queue an admin can review.
    """
    __tablename__ = "client_error_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(128), nullable=False, index=True)
    page_url = Column(String(500), nullable=True)
    error_message = Column(Text, nullable=False)
    error_stack = Column(Text, nullable=True)
    user_agent = Column(String(500), nullable=True)
    viewport = Column(String(32), nullable=True)
    user_note = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="new", server_default="new")
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index("idx_error_reports_user", "user_id"),
        Index("idx_error_reports_created", "created_at"),
        Index("idx_error_reports_status", "status"),
    )
