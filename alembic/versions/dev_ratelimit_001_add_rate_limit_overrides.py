"""Add developer_rate_limit_overrides table

Revision ID: dev_ratelimit_001
Revises: dev_team_001
Create Date: 2026-09-30

K-445 (30.09.2026, follow-up architectural review after K-442):
api/routes/developer.py's rate-limit override endpoints (GET
/developer/rate-limits, PUT/DELETE .../{key_id}) stored every override
in a bare module-level Python dict (_RATE_LIMIT_OVERRIDES), same pattern
as K-442's _PARTNER_APPS -- lost on every process restart and split
across gunicorn workers in production. Separately (documented, not
fixed by this migration): api/middleware/rate_limiter.py, the real
enforcement layer, never reads this table either way -- the feature is
cosmetic regardless of persistence, tracked as a follow-up decision.

key_id is plain VARCHAR, not a FOREIGN KEY into developer_api_keys(id):
the route handler already validates key ownership via _fetch_owned_key()
before ever writing here (same as it did against the old dict), and a
DB-level FK would reject a real production key_id (a UUID string) as a
false negative purely on test doubles -- no invariant is lost, since the
old dict enforced no referential integrity either.
"""
from alembic import op
import sqlalchemy as sa

revision = 'dev_ratelimit_001'
down_revision = 'dev_team_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS developer_rate_limit_overrides (
            key_id          VARCHAR(64)  PRIMARY KEY,
            rpm             INTEGER      NOT NULL,
            daily_limit     INTEGER      NOT NULL,
            note            VARCHAR(200) NOT NULL DEFAULT '',
            updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS developer_rate_limit_overrides")
