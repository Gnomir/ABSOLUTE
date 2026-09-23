"""Quantum Credits: add credit_accounts, credit_ledger, credit_packages, promo_codes

Revision ID: credits_001_quantum_credits
Revises: engine_pref_001_add_engine_preferences
Create Date: 2026-05-16

Pay-as-you-go credits system. 1 QC = 1 API call.
Idempotent: skips table creation if already exists.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text


revision = "credits_001_quantum_credits"
down_revision = "engine_pref_001_add_engine_preferences"
branch_labels = None
depends_on = None

# K-229 (03.09.2026): price_cents halved for market fit vs comparable
# cheminformatics tools — see audit/findings/K.md. Existing seeded rows
# in a live DB are NOT touched by this file (ON CONFLICT DO NOTHING
# below) — updated separately via a live UPDATE against the running DB.
_PACKAGES = [
    ("micro",   "Micro",       1_000,       2_500,  90,  "Прототип / PoC"),
    ("starter", "Starter",    10_000,      20_000, 180,  "Невелике продакшн-навантаження"),
    ("growth",  "Growth",    100_000,     125_000, 365,  "Продакшн середнього масштабу"),
    ("scale",   "Scale",   1_000_000,   1_000_000, 365,  "Enterprise / інтегратор"),
]


def upgrade() -> None:
    conn = op.get_bind()

    # credit_accounts
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS credit_accounts (
            user_id         VARCHAR(255) PRIMARY KEY,
            balance         INTEGER      NOT NULL DEFAULT 0,
            lifetime_earned INTEGER      NOT NULL DEFAULT 0,
            lifetime_spent  INTEGER      NOT NULL DEFAULT 0,
            updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))

    # credit_ledger
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS credit_ledger (
            id                UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id           VARCHAR(255) NOT NULL,
            amount            INTEGER      NOT NULL,
            balance_after     INTEGER      NOT NULL,
            operation_type    VARCHAR(32)  NOT NULL,
            job_id            VARCHAR(255),
            package_id        VARCHAR(64),
            stripe_payment_id VARCHAR(255),
            expires_at        TIMESTAMPTZ,
            endpoint          VARCHAR(255),
            metadata_json     TEXT         DEFAULT '{}',
            created_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_credit_ledger_user_ts
        ON credit_ledger (user_id, created_at DESC)
    """))

    # credit_packages
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS credit_packages (
            id              VARCHAR(64)  PRIMARY KEY,
            name            VARCHAR(128) NOT NULL,
            credits_amount  INTEGER      NOT NULL,
            price_cents     INTEGER      NOT NULL,
            validity_days   INTEGER      NOT NULL DEFAULT 365,
            is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
            stripe_price_id VARCHAR(255),
            best_for        VARCHAR(255),
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))

    # seed default packages (idempotent)
    for pkg_id, name, credits, price_cents, validity, best_for in _PACKAGES:
        conn.execute(text("""
            INSERT INTO credit_packages (id, name, credits_amount, price_cents, validity_days, best_for)
            VALUES (:id, :name, :credits, :price, :validity, :best_for)
            ON CONFLICT (id) DO NOTHING
        """), {"id": pkg_id, "name": name, "credits": credits,
               "price": price_cents, "validity": validity, "best_for": best_for})

    # promo_codes
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS promo_codes (
            code           VARCHAR(64)  PRIMARY KEY,
            credits_amount INTEGER      NOT NULL,
            max_uses       INTEGER      NOT NULL DEFAULT 1,
            used_count     INTEGER      NOT NULL DEFAULT 0,
            valid_until    TIMESTAMPTZ,
            created_by     VARCHAR(255) NOT NULL,
            created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_promo_codes_valid
        ON promo_codes (code, valid_until)
    """))

    # Add license_type column to licenses if missing
    conn.execute(text("""
        ALTER TABLE licenses
        ADD COLUMN IF NOT EXISTS license_type VARCHAR(20) NOT NULL DEFAULT 'subscription'
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS idx_licenses_type
        ON licenses (license_type)
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("DROP TABLE IF EXISTS promo_codes"))
    conn.execute(text("DROP TABLE IF EXISTS credit_ledger"))
    conn.execute(text("DROP TABLE IF EXISTS credit_packages"))
    conn.execute(text("DROP TABLE IF EXISTS credit_accounts"))
    conn.execute(text("ALTER TABLE licenses DROP COLUMN IF EXISTS license_type"))
