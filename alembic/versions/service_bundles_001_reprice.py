"""Replace mispriced generic credit packages with real service bundles

Revision ID: service_bundles_001
Revises: contract_terms_001
Create Date: 2026-09-19

K-308 (19.09.2026, audit/findings/K.md): partner audit of /billing/credits
found the original 4 packages (credits_001_quantum_credits.py) priced at
$0.01-0.025/credit -- 100-250x more expensive per API call than the
cheapest self-service subscription ($29/mo Starter implies ~$0.0001/
call). Confirmed mathematically wrong, not just "expensive": a user was
NEVER better off buying credits than subscribing, defeating the entire
point of a pay-as-you-go alternative for occasional/guest users.

Replaced with real SERVICE BUNDLES (partner's own framing: "послуга
префільтра + сертифікат $5", not abstract credit counts) -- each grants
a generous credit allowance (deduct_credit() is charged once per gated
API call, not per compound in a batch, so a handful of credits already
covers a full real job with retry margin) at the partner's confirmed
price points. Old packages are deactivated (is_active=FALSE), not
deleted -- any historical ledger rows referencing them stay valid.
"""
from alembic import op
from sqlalchemy import text


revision = "service_bundles_001"
down_revision = "contract_terms_001"
branch_labels = None
depends_on = None

_OLD_PACKAGE_IDS = ("micro", "starter", "growth", "scale")

# (id, name, credits, price_cents, validity_days, best_for)
_SERVICE_BUNDLES = [
    ("svc_screening_cert", "Скринінг + сертифікат", 20, 500, 90,
     "Один реальний прогін Discovery/Prefilter-скринінгу з EU AI Act сертифікатом"),
    ("svc_admet", "ADMET-аналіз", 5, 100, 90,
     "Прогноз ADMET-властивостей для однієї сполуки"),
    ("svc_chemistry_vqe", "Квантова хімія (VQE)", 5, 200, 90,
     "Розрахунок енергії основного стану однієї молекули"),
    ("svc_full_pipeline", "Повний пайплайн", 30, 800, 90,
     "Скринінг + ADMET + сертифікат в одному запиті (об'єднаний конвеєр)"),
]


def upgrade() -> None:
    conn = op.get_bind()

    for pkg_id in _OLD_PACKAGE_IDS:
        conn.execute(text("""
            UPDATE credit_packages SET is_active = FALSE WHERE id = :id
        """), {"id": pkg_id})

    for pkg_id, name, credits, price_cents, validity, best_for in _SERVICE_BUNDLES:
        conn.execute(text("""
            INSERT INTO credit_packages (id, name, credits_amount, price_cents, validity_days, best_for, is_active)
            VALUES (:id, :name, :credits, :price, :validity, :best_for, TRUE)
            ON CONFLICT (id) DO UPDATE
                SET name = EXCLUDED.name, credits_amount = EXCLUDED.credits_amount,
                    price_cents = EXCLUDED.price_cents, validity_days = EXCLUDED.validity_days,
                    best_for = EXCLUDED.best_for, is_active = TRUE
        """), {"id": pkg_id, "name": name, "credits": credits,
               "price": price_cents, "validity": validity, "best_for": best_for})


def downgrade() -> None:
    conn = op.get_bind()
    for pkg_id, *_ in _SERVICE_BUNDLES:
        conn.execute(text("""
            UPDATE credit_packages SET is_active = FALSE WHERE id = :id
        """), {"id": pkg_id})
    for pkg_id in _OLD_PACKAGE_IDS:
        conn.execute(text("""
            UPDATE credit_packages SET is_active = TRUE WHERE id = :id
        """), {"id": pkg_id})
