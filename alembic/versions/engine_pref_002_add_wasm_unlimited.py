"""engine_preferences: add WASM_UNLIMITED to the enginepreferencemode enum

Revision ID: engine_pref_002_add_wasm_unlimited
Revises: service_bundles_001
Create Date: 2026-09-19

K-318 (партнер): new selectable "WASM Unlimited (BigDecimal)" mode for
the real wasm_unlimited_sovereign regime (N > 5B qubits,
api/routes/_engine_shared.py). The `engine_preferences.mode` column
itself is plain VARCHAR(20) (engine_pref_001_add_engine_preferences.py),
but a real Postgres native enum TYPE named `enginepreferencemode`
independently exists in this database (created by SQLAlchemy's ORM
`Enum(EnginePreferenceMode)` type at some earlier point, never through
an Alembic migration) -- asyncpg casts bind parameters to it
(`$1::enginepreferencemode`) whenever api/db/models.py's
`SAEnum(EnginePreferenceMode)` column type is used, regardless of the
column's own real VARCHAR type. Live-confirmed missing value caused
every "wasm_unlimited" PUT to fail with
`InvalidTextRepresentationError: invalid input value for enum
enginepreferencemode: "WASM_UNLIMITED"` (member NAME, not .value --
matches this type's existing labels AUTO/RUST_NATIVE/WASM/PYTHON, also
uppercase member names).

Idempotent: skips if the value already exists (safe to re-run).

ALTER TYPE ... ADD VALUE cannot run inside the same transaction as a
statement that USES the new value, but running the ADD VALUE itself
inside a transaction is fine on PostgreSQL 12+ (this DB: 16.13).
"""
from alembic import op
from sqlalchemy import text

revision = 'engine_pref_002_add_wasm_unlimited'
down_revision = 'service_bundles_001'
branch_labels = None
depends_on = None


def _enum_type_exists(conn, type_name: str) -> bool:
    result = conn.execute(text(
        "SELECT EXISTS (SELECT 1 FROM pg_type WHERE typname = :t)"
    ), {"t": type_name})
    return bool(result.scalar())


def _enum_value_exists(conn, type_name: str, value: str) -> bool:
    result = conn.execute(text(
        "SELECT EXISTS ("
        "  SELECT 1 FROM pg_enum e"
        "  JOIN pg_type t ON t.oid = e.enumtypid"
        "  WHERE t.typname = :t AND e.enumlabel = :v"
        ")"
    ), {"t": type_name, "v": value})
    return bool(result.scalar())


def upgrade() -> None:
    conn = op.get_bind()
    if not _enum_type_exists(conn, 'enginepreferencemode'):
        # Type doesn't exist in this environment (e.g. a fresh DB where
        # the ORM never auto-created it) -- nothing to alter.
        return
    if _enum_value_exists(conn, 'enginepreferencemode', 'WASM_UNLIMITED'):
        return
    op.execute("ALTER TYPE enginepreferencemode ADD VALUE 'WASM_UNLIMITED'")


def downgrade() -> None:
    # PostgreSQL has no ALTER TYPE ... DROP VALUE -- removing an enum
    # label requires rebuilding the type, which isn't worth it for a
    # value that (per this migration's own upgrade()) may not even be
    # in use anywhere as a real column type. No-op.
    pass
