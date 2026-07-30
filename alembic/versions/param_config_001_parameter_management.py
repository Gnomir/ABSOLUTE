"""Add Parameter Configuration System tables

Revision ID: param_config_001
Revises: f1f9dedb1161
Create Date: 2026-05-19

Four new tables for the Parameter Configuration System (PCS):
  module_parameter_schemas  — static registry seeded from code
  module_parameter_profiles — named profiles per scientist
  module_parameter_values   — values within a profile
  module_parameter_defaults — platform-level admin defaults
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'param_config_001'
down_revision = 'f1f9dedb1161'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # ── module_parameter_schemas ──────────────────────────────────────
    if not _table_exists(conn, "module_parameter_schemas"):
        op.create_table(
            "module_parameter_schemas",
            sa.Column("id",            sa.Integer(),     primary_key=True, autoincrement=True),
            sa.Column("module",        sa.String(50),    nullable=False),
            sa.Column("endpoint",      sa.String(100),   nullable=True),
            sa.Column("param_key",     sa.String(200),   nullable=False),
            sa.Column("param_name",    sa.String(200),   nullable=False),
            sa.Column("description",   sa.Text(),        nullable=True),
            sa.Column("scientific_ref", sa.Text(),       nullable=True),
            sa.Column("data_type",     sa.String(20),    nullable=False),
            sa.Column("default_value", postgresql.JSONB(), nullable=False),
            sa.Column("min_value",     postgresql.JSONB(), nullable=True),
            sa.Column("max_value",     postgresql.JSONB(), nullable=True),
            sa.Column("allowed_values", postgresql.JSONB(), nullable=True),
            sa.Column("unit",          sa.String(50),    nullable=True),
            sa.Column("category",      sa.String(50),    nullable=False),
            sa.Column("is_fixed",      sa.Boolean(),     nullable=False, server_default="false"),
            sa.Column("min_tier",      sa.String(20),    nullable=False, server_default="starter"),
            sa.Column("is_active",     sa.Boolean(),     nullable=False, server_default="true"),
            sa.Column("created_at",    sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_param_schemas_module",          "module_parameter_schemas", ["module"])
        op.create_index("ix_param_schemas_module_endpoint", "module_parameter_schemas", ["module", "endpoint"])
        op.create_index("ix_param_schemas_key",             "module_parameter_schemas", ["param_key"], unique=True)
        op.create_index("ix_param_schemas_category",        "module_parameter_schemas", ["category"])

    # ── module_parameter_profiles ─────────────────────────────────────
    if not _table_exists(conn, "module_parameter_profiles"):
        op.create_table(
            "module_parameter_profiles",
            sa.Column("id",             sa.Integer(),    primary_key=True, autoincrement=True),
            sa.Column("user_id",        sa.Integer(),    sa.ForeignKey("users.id"), nullable=False),
            sa.Column("module",         sa.String(50),   nullable=False),
            sa.Column("profile_name",   sa.String(200),  nullable=False),
            sa.Column("description",    sa.Text(),       nullable=True),
            sa.Column("is_default",     sa.Boolean(),    nullable=False, server_default="false"),
            sa.Column("is_shared",      sa.Boolean(),    nullable=False, server_default="false"),
            sa.Column("endpoint_scope", sa.String(100),  nullable=True),
            sa.Column("license_tier",   sa.String(20),   nullable=True),
            sa.Column("created_at",     sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at",     sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_profiles_user_module", "module_parameter_profiles", ["user_id", "module"])
        op.create_index("ix_profiles_default",     "module_parameter_profiles", ["user_id", "module", "is_default"])
        op.create_index("ix_profiles_shared",      "module_parameter_profiles", ["module", "is_shared"])

    # ── module_parameter_values ───────────────────────────────────────
    if not _table_exists(conn, "module_parameter_values"):
        op.create_table(
            "module_parameter_values",
            sa.Column("id",            sa.Integer(),    primary_key=True, autoincrement=True),
            sa.Column("profile_id",    sa.Integer(),    sa.ForeignKey("module_parameter_profiles.id", ondelete="CASCADE"), nullable=False),
            sa.Column("schema_id",     sa.Integer(),    sa.ForeignKey("module_parameter_schemas.id"),  nullable=False),
            sa.Column("param_key",     sa.String(200),  nullable=False),
            sa.Column("value",         postgresql.JSONB(), nullable=False),
            sa.Column("validation_ok", sa.Boolean(),    nullable=False, server_default="true"),
            sa.Column("set_at",        sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("set_by",        sa.String(200),  nullable=True),
        )
        op.create_index("ix_param_values_profile",     "module_parameter_values", ["profile_id"])
        op.create_index("ix_param_values_profile_key", "module_parameter_values", ["profile_id", "param_key"], unique=True)

    # ── module_parameter_defaults ─────────────────────────────────────
    if not _table_exists(conn, "module_parameter_defaults"):
        op.create_table(
            "module_parameter_defaults",
            sa.Column("id",         sa.Integer(),    primary_key=True, autoincrement=True),
            sa.Column("schema_id",  sa.Integer(),    sa.ForeignKey("module_parameter_schemas.id"), nullable=False, unique=True),
            sa.Column("param_key",  sa.String(200),  nullable=False, unique=True),
            sa.Column("value",      postgresql.JSONB(), nullable=False),
            sa.Column("changed_by", sa.String(200),  nullable=True),
            sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_param_defaults_key", "module_parameter_defaults", ["param_key"])


def downgrade() -> None:
    op.drop_table("module_parameter_defaults")
    op.drop_table("module_parameter_values")
    op.drop_table("module_parameter_profiles")
    op.drop_table("module_parameter_schemas")


def _table_exists(conn, table_name: str) -> bool:
    result = conn.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = :t)"
        ),
        {"t": table_name},
    )
    return result.scalar()
