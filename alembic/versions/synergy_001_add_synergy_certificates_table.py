"""add synergy_certificates table for INT-02

Revision ID: synergy_001
Revises: business_001_initial
Create Date: 2026-04-26 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'synergy_001'
down_revision = 'business_001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create synergy_certificates table for EU AI Act certificates."""
    from sqlalchemy import text

    conn = op.get_bind()

    # Check if table already exists
    result = conn.execute(text("""
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name = 'synergy_certificates'
        )
    """))

    table_exists = result.scalar()

    if not table_exists:
        op.create_table(
            'synergy_certificates',
            sa.Column(
                'id',
                sa.Uuid(as_uuid=True),
                primary_key=True,
                server_default=sa.text('gen_random_uuid()')
            ),
            sa.Column(
                'certificate_id',
                sa.String(length=255),
                unique=True,
                nullable=False
            ),
            sa.Column(
                'job_id',
                sa.String(length=255),
                nullable=False
            ),
            sa.Column(
                'user_id',
                sa.String(length=255),
                nullable=True
            ),
            sa.Column(
                'license_key',
                sa.String(length=64),
                nullable=True
            ),
            sa.Column(
                'task_type',
                sa.String(length=64),
                nullable=False
            ),
            sa.Column(
                'pipeline',
                sa.String(length=255),
                nullable=False
            ),
            sa.Column(
                'endpoint',
                sa.String(length=100),
                nullable=False
            ),
            sa.Column(
                'search_result',
                sa.JSON(),
                nullable=True
            ),
            sa.Column(
                'verification_result',
                sa.JSON(),
                nullable=True
            ),
            sa.Column(
                'certificate_data',
                sa.JSON(),
                nullable=False
            ),
            sa.Column(
                'immutable_hash',
                sa.String(length=64),
                nullable=False
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False
            ),
        )

        # Create indexes
        op.create_index(
            'idx_synergy_cert_cert_id',
            'synergy_certificates',
            ['certificate_id']
        )
        op.create_index(
            'idx_synergy_cert_job_id',
            'synergy_certificates',
            ['job_id']
        )
        op.create_index(
            'idx_synergy_cert_user_id',
            'synergy_certificates',
            ['user_id']
        )
        op.create_index(
            'idx_synergy_cert_created_at',
            'synergy_certificates',
            ['created_at']
        )
        op.create_index(
            'idx_synergy_cert_hash',
            'synergy_certificates',
            ['immutable_hash']
        )
    else:
        print("  ⚠️  synergy_certificates table already exists, skipping")


def downgrade() -> None:
    """Remove synergy_certificates table."""
    op.drop_index('idx_synergy_cert_hash',
                  table_name='synergy_certificates')
    op.drop_index('idx_synergy_cert_created_at',
                  table_name='synergy_certificates')
    op.drop_index('idx_synergy_cert_user_id',
                  table_name='synergy_certificates')
    op.drop_index('idx_synergy_cert_job_id',
                  table_name='synergy_certificates')
    op.drop_index('idx_synergy_cert_cert_id',
                  table_name='synergy_certificates')
    op.drop_table('synergy_certificates')
