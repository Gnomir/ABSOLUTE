"""
Parameter Schema Loader — seeds module_parameter_schemas table on startup.

Idempotent: uses INSERT ... ON CONFLICT (param_key) DO NOTHING so repeated
calls never overwrite admin-adjusted defaults or cause duplicate-key errors.

Called from api/gateway.py lifespan after PostgreSQL is confirmed available.
"""

import logging
from typing import Tuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.db.param_schema_registry import ALL_SCHEMAS

logger = logging.getLogger(__name__)


async def seed_parameter_schemas(session: AsyncSession) -> Tuple[int, int]:
    """
    Insert all registry entries into module_parameter_schemas.

    Returns:
        (inserted, skipped) — rows newly added vs already present
    """
    if not ALL_SCHEMAS:
        logger.warning("param_schema_registry.ALL_SCHEMAS is empty — nothing to seed")
        return 0, 0

    inserted = 0
    skipped = 0

    for entry in ALL_SCHEMAS:
        result = await session.execute(
            text("""
                INSERT INTO module_parameter_schemas
                    (module, endpoint, param_key, param_name, description,
                     scientific_ref, data_type, default_value, min_value,
                     max_value, allowed_values, unit, category,
                     is_fixed, min_tier, is_active)
                VALUES
                    (:module, :endpoint, :param_key, :param_name, :description,
                     :scientific_ref, :data_type,
                     CAST(:default_value AS jsonb),
                     CAST(:min_value AS jsonb),
                     CAST(:max_value AS jsonb),
                     CAST(:allowed_values AS jsonb),
                     :unit, :category, :is_fixed, :min_tier, :is_active)
                ON CONFLICT (param_key) DO NOTHING
                RETURNING id
            """),
            {
                "module":         entry["module"],
                "endpoint":       entry.get("endpoint"),
                "param_key":      entry["param_key"],
                "param_name":     entry["param_name"],
                "description":    entry.get("description"),
                "scientific_ref": entry.get("scientific_ref"),
                "data_type":      entry["data_type"],
                "default_value":  _to_json(entry["default_value"]),
                "min_value":      _to_json(entry.get("min_value")),
                "max_value":      _to_json(entry.get("max_value")),
                "allowed_values": _to_json(entry.get("allowed_values")),
                "unit":           entry.get("unit"),
                "category":       entry["category"],
                "is_fixed":       entry.get("is_fixed", False),
                "min_tier":       entry.get("min_tier", "starter"),
                "is_active":      entry.get("is_active", True),
            },
        )
        row = result.fetchone()
        if row is not None:
            inserted += 1
        else:
            skipped += 1

    await session.commit()

    logger.info(
        "Parameter schema seed complete: %d inserted, %d skipped (already present)",
        inserted, skipped,
    )
    return inserted, skipped


async def load_schemas(session: AsyncSession) -> Tuple[int, int]:
    """Alias kept for backward-compat; delegates to seed_parameter_schemas."""
    return await seed_parameter_schemas(session)


def _to_json(value) -> str | None:
    """Serialize a Python value to JSON string for CAST(:x AS jsonb)."""
    if value is None:
        return None
    import json
    return json.dumps(value)


async def get_schema_count(session: AsyncSession) -> int:
    """Return how many rows exist in module_parameter_schemas."""
    result = await session.execute(
        text("SELECT COUNT(*) FROM module_parameter_schemas")
    )
    return result.scalar() or 0


async def ensure_schemas_seeded(session: AsyncSession) -> bool:
    """
    Seed only when table is empty (fast-path for repeated restarts).
    Returns True if seeding ran, False if table already populated.
    """
    count = await get_schema_count(session)
    if count > 0:
        logger.debug(
            "module_parameter_schemas already has %d rows — skipping seed", count
        )
        return False
    inserted, _ = await seed_parameter_schemas(session)
    return inserted > 0
