"""system_config — centralized configuration table + seed defaults

Revision ID: config_001_system_config
Revises: merge_001_consolidate_heads
Create Date: 2026-05-14
"""
from __future__ import annotations

import json
from alembic import op
import sqlalchemy as sa

revision = "config_001_system_config"
down_revision = "merge_001_consolidate_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Create system_config table ────────────────────────────────────────────
    op.execute("""
        CREATE TABLE IF NOT EXISTS system_config (
            key         TEXT        PRIMARY KEY,
            value       JSONB       NOT NULL,
            category    TEXT        NOT NULL DEFAULT 'general',
            description TEXT,
            is_editable BOOLEAN     NOT NULL DEFAULT TRUE,
            updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS idx_system_config_category
        ON system_config (category)
    """)

    # ── Seed defaults ─────────────────────────────────────────────────────────
    # All values are stored as JSONB so integers, floats, strings all round-trip cleanly.
    _seed = [
        # category, key, value, description
        # Rate limits (requests / minute per tier)
        ("rate_limits", "rate_limits.free",         20,          "Free tier: max requests/min"),
        ("rate_limits", "rate_limits.starter",       60,          "Starter tier: max requests/min"),
        ("rate_limits", "rate_limits.professional",  100,         "Professional tier: max requests/min"),
        ("rate_limits", "rate_limits.enterprise",    500,         "Enterprise tier: max requests/min"),
        ("rate_limits", "rate_limits.unlimited",     10000,       "Unlimited tier: max requests/min"),

        # Qubit limits per license tier
        ("qubit_limits", "qubit_limits.free",         100,                         "Free tier: max qubits"),
        ("qubit_limits", "qubit_limits.starter",       1023,                        "Starter tier: max qubits (Rust Native ceiling)"),
        ("qubit_limits", "qubit_limits.professional",  5_000_000_000,               "Professional tier: max qubits (WASM SIMD128 ceiling)"),
        ("qubit_limits", "qubit_limits.enterprise",    5_000_000_000,               "Enterprise tier: max qubits"),
        ("qubit_limits", "qubit_limits.unlimited",     18446744073709551615,        "Unlimited tier: max qubits (u64::MAX)"),

        # Domain limits (pharma/logistics/finance/defense/government)
        ("domain_limits", "domain_limits.free",         100,          "Free tier: domain qubit budget"),
        ("domain_limits", "domain_limits.starter",       20000,        "Starter tier: domain qubit budget"),
        ("domain_limits", "domain_limits.professional",  200000,       "Professional tier: domain qubit budget"),
        ("domain_limits", "domain_limits.enterprise",    1000000,      "Enterprise tier: domain qubit budget"),
        ("domain_limits", "domain_limits.unlimited",     5000000000,   "Unlimited tier: domain qubit budget"),

        # Engine thresholds
        ("engine", "engine.rust_max_qubits",   1023,          "Rust Native engine: max qubits before WASM fallback"),
        ("engine", "engine.wasm_max_qubits",   5000000000,    "WASM SIMD128 engine: max qubits before Unlimited"),
        ("engine", "engine.mantissa_horizon",  106,           "Asymptotic crossover: qubits where f64 mantissa saturates"),

        # Circuit breaker
        ("circuit_breaker", "circuit_breaker.max_failures",    5,   "Engine: failures before opening circuit"),
        ("circuit_breaker", "circuit_breaker.window_seconds",  60,  "Engine: circuit breaker evaluation window (s)"),
        ("circuit_breaker", "circuit_breaker.cooldown_seconds", 30, "Engine: cooldown after circuit opens (s)"),

        # License brute-force protection
        ("security", "license.fail_window_secs",   300, "License: brute-force detection window (s)"),
        ("security", "license.fail_max_attempts",  20,  "License: max failed attempts before block"),
        ("security", "license.fail_block_secs",    300, "License: block duration after too many failures (s)"),

        # Cache TTLs
        ("cache", "cache.license_ttl_seconds",      3600,   "License validator: cache TTL (s)"),
        ("cache", "cache.max_license_entries",       100000, "License validator: max cached entries"),
        ("cache", "cache.fail_log_ttl_seconds",      600,    "License fail log: TTL (s)"),
        ("cache", "cache.max_fail_log_entries",      50000,  "License fail log: max entries"),
        ("cache", "cache.rate_limit_window_secs",    120,    "Rate limiter: sliding window (s)"),
        ("cache", "cache.rate_limit_max_clients",    100000, "Rate limiter: max tracked clients"),

        # Business constants
        ("business", "business.charity_percentage",  0.60,                     "Portion of revenue → Come Back Alive Foundation"),
        ("business", "business.charity_foundation",  "Come Back Alive Foundation", "Charity recipient name"),

        # Benchmark record (updated 2026-08-08, matches docs/ARCHITECTURE.md's
        # 2026-07-30 measurement — a fresh install running this migration must
        # not seed the April-2026 pre-upgrade figures; see config_manager.py's
        # _DEFAULTS for the same numbers and the reasoning behind them)
        ("benchmark", "benchmark.rust_avg_ops_sec",  1250000000, "Rust Native: avg ops/sec (8-core, batch=10k, qubits=1000, 2026-07-30 hw)"),
        ("benchmark", "benchmark.rust_peak_ops_sec", 1350000000, "Rust Native: peak ops/sec"),
        ("benchmark", "benchmark.wasm_avg_ops_sec",  135000000,  "WASM SIMD128: avg ops/sec"),
        ("benchmark", "benchmark.wasm_peak_ops_sec", 150000000,  "WASM SIMD128: peak ops/sec"),
        ("benchmark", "benchmark.speedup_avg",       9.3,        "Rust/WASM average speedup"),
        ("benchmark", "benchmark.speedup_peak",      9.0,        "Rust/WASM peak speedup"),
        ("benchmark", "benchmark.measured_at",       "2026-07-30", "Date of benchmark measurement"),

        # Lab pricing (Phase 6 — LAB BRIDGE)
        ("pricing", "pricing.lab_trial_days",       90,   "Lab-Trial: free trial duration (days)"),
        ("pricing", "pricing.lab_research_usd",     299,  "Lab-Research: monthly price (USD)"),
        ("pricing", "pricing.lab_pro_usd",          2499, "Lab-Pro: monthly price (USD)"),
        ("pricing", "pricing.lab_enterprise_usd",   9999, "Lab-Enterprise: monthly price (USD)"),
        ("pricing", "pricing.lab_hardware_usd",     1999, "Lab-Hardware: per-device price (USD)"),
        ("pricing", "pricing.clinical_trial_eur",   499,  "Clinical Trial Pack: per-study price (EUR)"),
        ("pricing", "pricing.publication_pack_eur", 49,   "Publication Pack: price (EUR)"),
    ]

    conn = op.get_bind()
    for category, key, value, description in _seed:
        conn.execute(
            sa.text("""
                INSERT INTO system_config (key, value, category, description, is_editable)
                VALUES (:key, CAST(:val AS jsonb), :category, :description, TRUE)
                ON CONFLICT (key) DO NOTHING
            """),
            {
                "key": key,
                "val": json.dumps(value),
                "category": category,
                "description": description,
            },
        )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS system_config CASCADE")
