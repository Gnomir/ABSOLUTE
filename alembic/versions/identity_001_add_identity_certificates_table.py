'''add identity_certificates table for sovereign identity verification

Revision ID: identity_001
Revises: synergy_001
Create Date: 2026-05-01 12:00:00.000000

'''
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'identity_001'
down_revision = 'synergy_001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create identity_certificates table for sovereign identity verification."""
    from sqlalchemy import text

    conn = op.get_bind()

    # Check if table already exists
    result = conn.execute(text("""
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name = 'identity_certificates'
        )
    """))

    table_exists = result.scalar()

    if not table_exists:
        op.create_table(
            'identity_certificates',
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
                'identity_type',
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
            sa.Column(
                'expires_at',
                sa.DateTime(timezone=True),
                nullable=True
            ),
            sa.Column(
                'revoked',
                sa.Boolean(),
                default=False,
                nullable=False
            ),
            sa.Column(
                'revocation_reason',
                sa.String(length=255),
                nullable=True
            ),
        )

        # Create indexes
        op.create_index(
            'idx_identity_cert_cert_id',
            'identity_certificates',
            ['certificate_id']
        )
        op.create_index(
            'idx_identity_cert_job_id',
            'identity_certificates',
            ['job_id']
        )
        op.create_index(
            'idx_identity_cert_user_id',
            'identity_certificates',
            ['user_id']
        )
        op.create_index(
            'idx_identity_cert_created_at',
            'identity_certificates',
            ['created_at']
        )
        op.create_index(
            'idx_identity_cert_hash',
            'identity_certificates',
            ['immutable_hash']
        )
        op.create_index(
            'idx_identity_cert_expires_at',
            'identity_certificates',
            ['expires_at']
        )
        op.create_index(
            'idx_identity_cert_revoked',
            'identity_certificates',
            ['revoked']
        )
    else:
        print("  ⚠️  identity_certificates table already exists, skipping")


def downgrade() -> None:
    """Remove identity_certificates table."""
    op.drop_index('idx_identity_cert_revoked',
                  table_name='identity_certificates')
    op.drop_index('idx_identity_cert_expires_at',
                  table_name='identity_certificates')
    op.drop_index('idx_identity_cert_hash',
                  table_name='identity_certificates')
    op.drop_index('idx_identity_cert_created_at',
                  table_name='identity_certificates')
    op.drop_index('idx_identity_cert_user_id',
                  table_name='identity_certificates')
    op.drop_index('idx_identity_cert_job_id',
                  table_name='identity_certificates')
    op.drop_index('idx_identity_cert_cert_id',
                  table_name='identity_certificates')
    op.drop_table('identity_certificates')
