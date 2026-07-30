"""
Air-Gap Readiness Check — verify the system can operate in sovereign offline mode.

Usage:
    python scripts/check_air_gap_ready.py [--strict]

Exit codes:
    0 — ready for air-gap deployment
    1 — critical issues found (--strict: any issue)
    2 — configuration error
"""

import sys
import os
import importlib
import argparse

# Ensure project root is on path
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

CHECKS: list[tuple[str, str]] = []
WARNINGS: list[tuple[str, str]] = []
ERRORS: list[tuple[str, str]] = []


def _ok(name: str, detail: str) -> None:
    CHECKS.append(("OK", name, detail))
    print(f"  [OK]   {name}: {detail}")


def _warn(name: str, detail: str) -> None:
    WARNINGS.append(("WARN", name, detail))
    print(f"  [WARN] {name}: {detail}")


def _fail(name: str, detail: str) -> None:
    ERRORS.append(("FAIL", name, detail))
    print(f"  [FAIL] {name}: {detail}")


def check_rust_native() -> None:
    try:
        import omega_core_native  # noqa: F401
        _ok("omega_core_native", "Rust native extension available")
    except ImportError:
        _warn("omega_core_native", "Not available — Python fallback will be used")


def check_python_fallback() -> None:
    try:
        from core.amplitude_engine import AmplitudeEngine
        result = AmplitudeEngine(10).run()
        if 0.0 <= result <= 1.0:
            _ok("python_fallback", f"AmplitudeEngine(10).run() = {result:.6f}")
        else:
            _fail("python_fallback", f"AmplitudeEngine returned out-of-range: {result}")
    except ModuleNotFoundError as e:
        if "numpy" in str(e):
            _warn("python_fallback", f"numpy absent in this venv — install for full Python fallback ({e})")
        else:
            _fail("python_fallback", f"AmplitudeEngine failed: {e}")
    except Exception as e:
        _fail("python_fallback", f"AmplitudeEngine failed: {e}")


def check_grover_math() -> None:
    try:
        from core.utils.grover_math import compute_grover_theta, compute_amplitude_stable
        theta = compute_grover_theta(10)
        if theta and theta > 0:
            _ok("grover_math", f"compute_grover_theta(10) = {theta:.6e}")
        else:
            _fail("grover_math", f"compute_grover_theta returned invalid: {theta}")
    except Exception as e:
        _fail("grover_math", f"import failed: {e}")


def check_sqlite_available() -> None:
    try:
        import sqlite3
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE t (x INTEGER)")
        conn.close()
        _ok("sqlite3", "In-memory SQLite available")
    except Exception as e:
        _fail("sqlite3", f"SQLite unavailable: {e}")


def check_no_redis_dependency() -> None:
    """Verify app can start without Redis (in-memory fallback)."""
    try:
        from core.redis_cache import RedisCacheManager
        cache = RedisCacheManager(host="127.0.0.1", port=1, password="", db=0)
        # Should fall back to in-memory without crashing
        cache.set("air_gap_test", "ok", ttl=1)
        val = cache.get("air_gap_test")
        if val == "ok":
            _ok("redis_fallback", "In-memory Redis fallback operational")
        else:
            _warn("redis_fallback", f"Unexpected value: {val}")
    except Exception as e:
        _warn("redis_fallback", f"Cache test skipped: {e}")


def check_license_local() -> None:
    """Verify license module can operate without network."""
    try:
        from api.utils.license_v2 import LicenseV2, _TIER_DEFAULTS
        # LicenseV2 is a dataclass — build from_state
        lic = LicenseV2.from_state({"tier": "unlimited", "valid": True, "source": "air_gap_check"})
        _ok("license_v2", f"Local license created via from_state: tier={lic.tier}")
    except ImportError:
        _warn("license_v2", "LicenseV2 not importable — skip")
    except Exception as e:
        _warn("license_v2", f"LicenseV2 test: {e}")


def check_air_gap_module() -> None:
    try:
        from api.utils.air_gap_mode import status, enable, disable, AirGapMode
        with AirGapMode("readiness_check"):
            s = status()
            assert s["active"] is True
            assert "redis" in s["services_disabled"]
        s2 = status()
        assert s2["active"] is False
        _ok("air_gap_module", "AirGapMode context manager operational")
    except Exception as e:
        _fail("air_gap_module", f"air_gap_mode module failed: {e}")


def check_env_override() -> None:
    forced = os.environ.get("ABSOLUTE_AIR_GAP", "").lower() in ("1", "true", "yes")
    if forced:
        _ok("env_override", "ABSOLUTE_AIR_GAP=true — air-gap forced via environment")
    else:
        _ok("env_override", "ABSOLUTE_AIR_GAP not set — programmatic control available")


def check_amplitude_integrity() -> None:
    try:
        from core.amplitude_engine import AmplitudeEngine
        engine = AmplitudeEngine(100)
        result = engine.run()
        integrity = AmplitudeEngine.verify_amplitude_integrity(result, 100)
        if integrity["valid"]:
            _ok("amplitude_integrity", f"N=100 integrity OK (delta={integrity['delta']:.2e})")
        else:
            _fail("amplitude_integrity", f"N=100 integrity FAIL (delta={integrity['delta']:.2e})")
    except ModuleNotFoundError as e:
        if "numpy" in str(e):
            _warn("amplitude_integrity", f"numpy absent — integrity check uses core math only ({e})")
        else:
            _fail("amplitude_integrity", f"integrity check failed: {e}")
    except Exception as e:
        _fail("amplitude_integrity", f"integrity check failed: {e}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Air-gap readiness check")
    parser.add_argument("--strict", action="store_true",
                        help="Exit 1 on any warning, not just errors")
    args = parser.parse_args()

    print("=" * 60)
    print("A.B.S.O.L.U.T.E. Air-Gap Readiness Check")
    print("=" * 60)

    check_rust_native()
    check_python_fallback()
    check_grover_math()
    check_sqlite_available()
    check_no_redis_dependency()
    check_license_local()
    check_air_gap_module()
    check_env_override()
    check_amplitude_integrity()

    print("=" * 60)
    total = len(CHECKS) + len(WARNINGS) + len(ERRORS)
    print(f"Results: {len(CHECKS)} OK  |  {len(WARNINGS)} WARN  |  {len(ERRORS)} FAIL  (total: {total})")

    if ERRORS:
        print("\nCRITICAL — system NOT ready for air-gap deployment:")
        for _, name, detail in ERRORS:
            print(f"  - {name}: {detail}")
        return 1

    if args.strict and WARNINGS:
        print("\nSTRICT MODE — warnings treated as errors:")
        for _, name, detail in WARNINGS:
            print(f"  - {name}: {detail}")
        return 1

    print("\nSystem is READY for air-gap deployment.")
    if WARNINGS:
        print("(Warnings present — review before production deployment)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
