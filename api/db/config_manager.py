# -*- coding: utf-8 -*-
"""
ConfigManager — PostgreSQL-backed system configuration with in-memory LRU cache.

Replaces hardcoded constants in:
  api/middleware/rate_limiter.py   — tier rate limits
  api/middleware/license_checker.py — brute-force constants, cache TTLs
  api/routes/_engine_shared.py    — circuit breaker settings

Architecture:
  PostgreSQL system_config table
    ↓ async refresh (startup + background every 5 min)
  In-memory dict (sync reads — zero latency for middleware)
    ↓ fallback
  Hardcoded DEFAULTS (system works without DB connection)

Usage:
  # sync read (middleware, routes):
  limit = config_manager.get("rate_limits.starter", 60)

  # async write (admin API):
  await config_manager.set("rate_limits.starter", 120)

  # async refresh (startup lifespan):
  await config_manager.refresh()
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# ── Hardcoded defaults (system works even without PostgreSQL) ─────────────────
_DEFAULTS: Dict[str, Any] = {
    # ── Rate limits (requests/min per tier) ──────────────────────────────────
    "rate_limits.free":         20,
    "rate_limits.starter":      60,
    "rate_limits.professional": 100,
    "rate_limits.enterprise":   500,
    "rate_limits.unlimited":    10_000,

    # ── Qubit limits per license tier ────────────────────────────────────────
    "qubit_limits.free":         100,
    "qubit_limits.starter":      1_023,
    "qubit_limits.professional": 5_000_000_000,
    "qubit_limits.enterprise":   5_000_000_000,
    "qubit_limits.unlimited":    18_446_744_073_709_551_615,

    # ── Domain limits (pharma/logistics/finance/defense/government) ──────────
    "domain_limits.free":         100,
    "domain_limits.starter":      20_000,
    "domain_limits.professional": 200_000,
    "domain_limits.enterprise":   1_000_000,
    "domain_limits.unlimited":    5_000_000_000,

    # ── Engine thresholds ────────────────────────────────────────────────────
    "engine.rust_max_qubits":      1_023,
    "engine.wasm_max_qubits":      5_000_000_000,
    "engine.mantissa_horizon":     106,

    # ── Circuit breaker ──────────────────────────────────────────────────────
    "circuit_breaker.max_failures":    5,
    "circuit_breaker.window_seconds":  60,
    "circuit_breaker.cooldown_seconds": 30,

    # ── License brute-force protection ───────────────────────────────────────
    "license.fail_window_secs":   300,
    "license.fail_max_attempts":  20,
    "license.fail_block_secs":    300,

    # ── SpecnazGuard live threat detection (agentic defense) ─────────────────
    # Alliance activation thresholds — score >= these values dispatches a
    # holomisha coalition alliance (see api/middleware/specnaz_guard.py).
    "specnaz.threshold_guardian":         0.5,   # -> GUARDIAN_SITE
    "specnaz.threshold_singularity":      0.8,   # -> SINGULARITY_GUARD
    # Per-pattern scoring weights (_score_threat additive contributions)
    "specnaz.weight_traversal":           0.6,
    "specnaz.weight_sql_injection":       0.5,
    "specnaz.weight_xss":                 0.5,
    "specnaz.weight_bad_user_agent":      0.8,
    "specnaz.weight_missing_accept":      0.1,
    # Adaptive auto-tighten: when the SAME threat_type from the SAME IP
    # repeats >= repeat_attack_count_trigger times within
    # repeat_attack_window_secs, the Smith->Exorcist patch pipeline lowers
    # the relevant threshold by auto_tighten_step (never below auto_tighten_min).
    # This is the only class of patch auto-applied without a human in the
    # loop — see api/utils/specnaz_patch_applicator.py for the safety bounds.
    "specnaz.auto_tighten_enabled":       True,
    "specnaz.auto_tighten_step":          0.05,
    "specnaz.auto_tighten_min":           0.2,
    "specnaz.repeat_attack_window_secs":  300,
    "specnaz.repeat_attack_count_trigger": 3,

    # ── Cache TTLs (seconds) ─────────────────────────────────────────────────
    "cache.license_ttl_seconds":      3_600,
    "cache.max_license_entries":      100_000,
    "cache.fail_log_ttl_seconds":     600,
    "cache.max_fail_log_entries":     50_000,
    "cache.rate_limit_window_secs":   120,
    "cache.rate_limit_max_clients":   100_000,

    # ── Business constants ───────────────────────────────────────────────────
    "business.charity_percentage":    0.60,
    "business.charity_foundation":    "Come Back Alive Foundation",

    # ── Benchmark specs (updated 2026-08-08 — see docs/ARCHITECTURE.md
    #    2026-07-30 benchmark; also matches config/constants.py::AQOE_PEAK_OPS) ──
    "benchmark.rust_avg_ops_sec":     1_250_000_000,
    "benchmark.rust_peak_ops_sec":    1_350_000_000,
    "benchmark.wasm_avg_ops_sec":     135_000_000,
    "benchmark.wasm_peak_ops_sec":    150_000_000,
    "benchmark.speedup_avg":          9.3,
    "benchmark.speedup_peak":         9.0,
    "benchmark.measured_at":          "2026-07-30",

    # ── Lab tiers pricing ────────────────────────────────────────────────────
    "pricing.lab_trial_days":      90,
    "pricing.lab_research_usd":    299,
    "pricing.lab_pro_usd":         2_499,
    "pricing.lab_enterprise_usd":  9_999,
    "pricing.lab_hardware_usd":    1_999,
    "pricing.clinical_trial_eur":  499,
    "pricing.publication_pack_eur": 49,

    # ── Subscription packages (editable via Admin Ecosystem panel) ────────────
    "packages.starter": {
        "name": "Starter",
        "tagline": "For individual researchers and startups",
        "price_usd": 99,
        "price_annual_usd": 79,
        "currency": "USD",
        "qubit_limit": 1023,
        "rate_limit_per_min": 60,
        "max_batch_size": 10000,
        "modules": ["pharma", "logistics", "finance", "government", "defense"],
        "engine": "Rust Native (O(1))",
        "support": "Email (48h)",
        "features": [
            "Rust Native engine (1.35B ops/sec)",
            "5 industry modules",
            "EU AI Act certificates",
            "Personal Compound Library",
            "10,000 API calls/day",
        ],
        "stripe_price_id": "",
        "is_active": True,
    },
    "packages.professional": {
        "name": "Professional",
        "tagline": "For labs and professional teams",
        "price_usd": 499,
        "price_annual_usd": 399,
        "currency": "USD",
        "qubit_limit": 5_000_000_000,
        "rate_limit_per_min": 100,
        "max_batch_size": 100000,
        "modules": ["pharma", "logistics", "finance", "government", "defense", "chemistry", "security"],
        "engine": "WASM SIMD128 (O(1))",
        "support": "Email (24h) + Slack",
        "features": [
            "WASM SIMD128 engine (up to 5B qubits)",
            "All 18 industry modules",
            "holomisha Ψ O(√N) verification",
            "Monte Carlo VaR + BSM + ADMET",
            "STANAG 4586 / ISR / EW defense tools",
            "100,000 API calls/day",
            "Slack support channel",
        ],
        "stripe_price_id": "",
        "is_active": True,
    },
    "packages.enterprise": {
        "name": "Enterprise",
        "tagline": "For organizations and research institutions",
        "price_usd": 2499,
        "price_annual_usd": 1999,
        "currency": "USD",
        "qubit_limit": 5_000_000_000,
        "rate_limit_per_min": 500,
        "max_batch_size": 1000000,
        "modules": ["all"],
        "engine": "Turbo Mode (Rust auto-selected)",
        "support": "Dedicated CSM + SLA 4h",
        "features": [
            "Turbo Mode (enterprise auto-routes to Rust Native)",
            "Unlimited API calls",
            "Sovereign air-gap mode",
            "SPI Ring topology (defense)",
            "Custom contract terms",
            "Dedicated Customer Success Manager",
            "SLA: 4-hour response",
            "On-premise deployment option",
        ],
        "stripe_price_id": "",
        "is_active": True,
    },
    "packages.unlimited": {
        "name": "Unlimited / Contract",
        "tagline": "Custom terms for strategic partners",
        "price_usd": 0,
        "price_annual_usd": 0,
        "currency": "USD",
        "qubit_limit": 18_446_744_073_709_551_615,
        "rate_limit_per_min": 10_000,
        "max_batch_size": 10_000_000,
        "modules": ["all"],
        "engine": "All engines + AQPU hardware",
        "support": "Direct line to inventor",
        "features": [
            "No qubit limit",
            "Custom pricing negotiated",
            "AQPU hardware access",
            "Source code escrow option",
            "Strategic partnership terms",
            "Dedicated infrastructure",
            "60% revenue → Come Back Alive Foundation",
        ],
        "stripe_price_id": "",
        "is_active": True,
    },

    # ── Feature flags (toggle without redeploy) ────────────────────────────
    "feature_flags.registration_open":       True,
    "feature_flags.pharma_module":           True,
    "feature_flags.defense_module":          True,
    "feature_flags.government_module":       True,
    "feature_flags.finance_module":          True,
    "feature_flags.logistics_module":        True,
    "feature_flags.chemistry_module":        True,
    "feature_flags.security_audit":          True,
    "feature_flags.developer_api_keys":      True,
    "feature_flags.quantum_credits":         True,
    "feature_flags.lab_assistant":           True,
    "feature_flags.blockchain_certificates": False,
    "feature_flags.mcp_server":             True,
    "feature_flags.demo_mode":              True,
}


class ConfigManager:
    """
    Singleton config manager — PostgreSQL-backed, in-memory cache, sync reads.

    Thread-safe: reads are lock-free (dict is GIL-protected).
    Async refresh: runs in background, updates _cache atomically.
    Fallback: if PG unavailable, _DEFAULTS are used transparently.
    """

    def __init__(self) -> None:
        self._cache: Dict[str, Any] = dict(_DEFAULTS)
        self._loaded_at: float = 0.0
        self._ttl: float = 300.0          # 5 minutes
        self._pg_available: bool = False
        self._refresh_lock: Optional[asyncio.Lock] = None  # created lazily

    # ── Sync read API (zero-cost for middleware) ───────────────────────────────

    def get(self, key: str, default: Any = None) -> Any:
        """Sync read from in-memory cache. Falls back to default."""
        return self._cache.get(key, _DEFAULTS.get(key, default))

    def get_int(self, key: str, default: int = 0) -> int:
        return int(self.get(key, default))

    def get_float(self, key: str, default: float = 0.0) -> float:
        return float(self.get(key, default))

    def get_str(self, key: str, default: str = "") -> str:
        return str(self.get(key, default))

    def get_bool(self, key: str, default: bool = False) -> bool:
        v = self.get(key, default)
        if isinstance(v, bool):
            return v
        return str(v).lower() in ("true", "1", "yes")

    def get_section(self, prefix: str) -> Dict[str, Any]:
        """Return all keys starting with prefix (without the prefix)."""
        dot = prefix if prefix.endswith(".") else prefix + "."
        return {
            k[len(dot):]: v
            for k, v in self._cache.items()
            if k.startswith(dot)
        }

    def all(self) -> Dict[str, Any]:
        """Return full config snapshot."""
        return dict(self._cache)

    def is_stale(self) -> bool:
        """True if cache hasn't been refreshed from PG recently."""
        return (time.monotonic() - self._loaded_at) > self._ttl

    # ── Async write / refresh ─────────────────────────────────────────────────

    async def refresh(self) -> bool:
        """
        Load all config from PostgreSQL into in-memory cache.
        Returns True if PG was reachable, False if fell back to defaults.
        Safe to call concurrently — uses lock to avoid duplicate queries.
        """
        if self._refresh_lock is None:
            self._refresh_lock = asyncio.Lock()

        async with self._refresh_lock:
            # Double-checked: another coroutine may have refreshed while we waited
            if not self.is_stale():
                return self._pg_available

            try:
                from api.db.database import AsyncSessionLocal
                from sqlalchemy import text

                async with AsyncSessionLocal() as session:
                    rows = await session.execute(
                        text("SELECT key, value FROM system_config")
                    )
                    loaded: Dict[str, Any] = {}
                    for row in rows:
                        try:
                            loaded[row.key] = json.loads(row.value)
                        except (json.JSONDecodeError, TypeError):
                            loaded[row.key] = row.value

                # Merge: PG overrides defaults, but defaults fill missing keys
                new_cache = dict(_DEFAULTS)
                new_cache.update(loaded)
                self._cache = new_cache
                self._loaded_at = time.monotonic()
                self._pg_available = True
                logger.debug(
                    "ConfigManager: loaded %d keys from PostgreSQL", len(loaded)
                )
                return True

            except Exception as exc:
                # PG unavailable → keep current cache (defaults or last good load)
                self._pg_available = False
                self._loaded_at = time.monotonic()  # avoid hammering PG on every request
                logger.warning(
                    "ConfigManager: PG unavailable, using cached/default config: %s", exc
                )
                return False

    async def set(self, key: str, value: Any) -> None:
        """
        Write a config value to PostgreSQL and update in-memory cache immediately.
        Raises if PG is unavailable.
        """
        from api.db.database import AsyncSessionLocal
        from sqlalchemy import text

        json_value = json.dumps(value)

        async with AsyncSessionLocal() as session:
            await session.execute(
                text("""
                    INSERT INTO system_config (key, value, updated_at)
                    VALUES (:key, :value, NOW())
                    ON CONFLICT (key) DO UPDATE
                    SET value = EXCLUDED.value,
                        updated_at = NOW()
                """),
                {"key": key, "value": json_value},
            )
            await session.commit()

        # Update in-memory cache immediately (no need to wait for next refresh)
        self._cache[key] = value
        logger.info("ConfigManager: set %s = %r", key, value)

    async def delete(self, key: str) -> None:
        """Remove a key from PG and revert to default in cache."""
        from api.db.database import AsyncSessionLocal
        from sqlalchemy import text

        async with AsyncSessionLocal() as session:
            await session.execute(
                text("DELETE FROM system_config WHERE key = :key"),
                {"key": key},
            )
            await session.commit()

        # Revert to default in cache
        self._cache[key] = _DEFAULTS.get(key)
        logger.info("ConfigManager: deleted %s (reverted to default)", key)

    async def get_from_pg(self, key: str) -> Optional[Any]:
        """Direct PG read, bypassing cache. Use sparingly."""
        from api.db.database import AsyncSessionLocal
        from sqlalchemy import text

        async with AsyncSessionLocal() as session:
            row = await session.execute(
                text("SELECT value FROM system_config WHERE key = :key"),
                {"key": key},
            )
            result = row.fetchone()
            if result:
                try:
                    return json.loads(result.value)
                except (json.JSONDecodeError, TypeError):
                    return result.value
        return None

    async def bulk_set(self, updates: Dict[str, Any]) -> None:
        """Write multiple keys atomically."""
        from api.db.database import AsyncSessionLocal
        from sqlalchemy import text

        async with AsyncSessionLocal() as session:
            for key, value in updates.items():
                await session.execute(
                    text("""
                        INSERT INTO system_config (key, value, updated_at)
                        VALUES (:key, :value, NOW())
                        ON CONFLICT (key) DO UPDATE
                        SET value = EXCLUDED.value, updated_at = NOW()
                    """),
                    {"key": key, "value": json.dumps(value)},
                )
            await session.commit()

        # Update cache
        self._cache.update(updates)
        logger.info("ConfigManager: bulk_set %d keys", len(updates))

    def invalidate(self, key: Optional[str] = None) -> None:
        """
        Force next get() to use defaults until next refresh().
        If key is None, resets entire cache to defaults.
        """
        if key is None:
            self._cache = dict(_DEFAULTS)
            self._loaded_at = 0.0
        else:
            self._cache[key] = _DEFAULTS.get(key)

    # ── Convenience: tier helpers ─────────────────────────────────────────────

    def rate_limit_for_tier(self, tier: str) -> int:
        """Rate limit (req/min) for a license tier."""
        return self.get_int(f"rate_limits.{tier.lower()}",
                            _DEFAULTS.get(f"rate_limits.{tier.lower()}", 60))

    def qubit_limit_for_tier(self, tier: str) -> int:
        """Max qubits for a license tier."""
        return self.get_int(f"qubit_limits.{tier.lower()}",
                            _DEFAULTS.get(f"qubit_limits.{tier.lower()}", 100))

    def domain_limit_for_tier(self, tier: str) -> int:
        """Max domain qubits for a license tier."""
        return self.get_int(f"domain_limits.{tier.lower()}",
                            _DEFAULTS.get(f"domain_limits.{tier.lower()}", 100))

    @property
    def rust_max_qubits(self) -> int:
        return self.get_int("engine.rust_max_qubits", 1_023)

    @property
    def wasm_max_qubits(self) -> int:
        return self.get_int("engine.wasm_max_qubits", 5_000_000_000)

    @property
    def circuit_breaker_max_failures(self) -> int:
        return self.get_int("circuit_breaker.max_failures", 5)

    @property
    def circuit_breaker_window(self) -> int:
        return self.get_int("circuit_breaker.window_seconds", 60)

    @property
    def circuit_breaker_cooldown(self) -> int:
        return self.get_int("circuit_breaker.cooldown_seconds", 30)

    @property
    def license_fail_window(self) -> int:
        return self.get_int("license.fail_window_secs", 300)

    @property
    def license_fail_max_attempts(self) -> int:
        return self.get_int("license.fail_max_attempts", 20)

    @property
    def license_fail_block_secs(self) -> int:
        return self.get_int("license.fail_block_secs", 300)

    # ── repr ──────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        age = time.monotonic() - self._loaded_at
        return (
            f"<ConfigManager keys={len(self._cache)} "
            f"pg={'ok' if self._pg_available else 'offline'} "
            f"age={age:.0f}s>"
        )


# ── Global singleton ──────────────────────────────────────────────────────────
config_manager = ConfigManager()
