"""Reprice credit_packages to a uniform $0.20/credit (5 QC/$1) rate

Revision ID: credit_packages_002
Revises: ha_failover_001
Create Date: 2026-09-21

Партнер (21.09.2026, audit/findings/K.md K-345): "зараз послуги
оцінюються одна дорожче другой ще дорожче ... клієнт платить за виклик,
а не за цілісну операцію" -- живо перевірено на /billing/credits: 4
service-bundle-пакети з service_bundles_001_reprice.py (K-308,
19.09.2026) мали різний $/credit, попри те що кожен credit = 1
однаковий API-виклик (deduct_credit() списує рівно 1 credit за виклик,
незалежно від інструменту, api/utils/credit_manager.py):

    svc_admet          $1 / 5cr  = $0.200/credit  (вже правильно)
    svc_chemistry_vqe  $2 / 5cr  = $0.400/credit  (2x дорожче)
    svc_screening_cert $5 / 20cr = $0.250/credit  (1.25x дорожче)
    svc_full_pipeline  $8 / 30cr = $0.267/credit  (1.33x дорожче)

Базовий курс $0.20/credit (5 QC/$1) уже встановлений і підтверджений
партнером двічі -- на svc_admet (єдиний з 4 пакетів, що вже мав цю
ціну) і окремо для нарахування кредитів за підписку (K-344,
subscriptions.py::_subscription_credits). Ця міграція вирівнює решту 3
пакети до того самого курсу, не змінюючи ціну в доларах (partner-
confirmed price points з K-308 лишаються):

    svc_admet          $1 -> 5cr   (без змін)
    svc_chemistry_vqe  $2 -> 10cr  (було 5)
    svc_screening_cert $5 -> 25cr  (було 20)
    svc_full_pipeline  $8 -> 40cr  (було 30)
"""
from alembic import op
from sqlalchemy import text


revision = "credit_packages_002"
down_revision = "ha_failover_001"
branch_labels = None
depends_on = None

# (id, new credits_amount) -- price_cents unchanged, only credits_amount
# moves to match the uniform $0.20/credit rate.
_REPRICED = [
    ("svc_chemistry_vqe", 10),
    ("svc_screening_cert", 25),
    ("svc_full_pipeline", 40),
]

# For downgrade(): the K-308 values being replaced.
_PREVIOUS = [
    ("svc_chemistry_vqe", 5),
    ("svc_screening_cert", 20),
    ("svc_full_pipeline", 30),
]


def upgrade() -> None:
    conn = op.get_bind()
    for pkg_id, credits in _REPRICED:
        conn.execute(
            text("UPDATE credit_packages SET credits_amount = :credits WHERE id = :id"),
            {"id": pkg_id, "credits": credits},
        )


def downgrade() -> None:
    conn = op.get_bind()
    for pkg_id, credits in _PREVIOUS:
        conn.execute(
            text("UPDATE credit_packages SET credits_amount = :credits WHERE id = :id"),
            {"id": pkg_id, "credits": credits},
        )
