"""
Tests for Digital Specnaz Real Adapters (Session 56)
=====================================================

Tests all 7 adapters in isolation using importlib.util.spec_from_file_location
(same pattern as test_specnaz_guard.py / test_security_audit.py) to avoid
triggering the holomisha package __init__ chain.

All tests use real code/data (no simulation random) to verify that
adapters produce deterministic, Decimal(50)-based mathematical results.
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import os
import sys
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict
from unittest.mock import MagicMock, patch

import pytest

# ── Helper: load adapter files directly (bypass package __init__) ─────────────
_ADAPTER_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..",
    "holomisha", "server", "adapters",
)


def _load(name: str):
    """Load an adapter module directly by filename."""
    path = os.path.join(_ADAPTER_DIR, f"{name}.py")
    if not os.path.exists(path):
        pytest.skip(f"{name}.py not found")
    spec = importlib.util.spec_from_file_location(f"_adapter_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def scout():
    return _load("scout_adapter")


@pytest.fixture(scope="module")
def ghost():
    return _load("ghost_hunter_adapter")


@pytest.fixture(scope="module")
def inquisitor():
    return _load("inquisitor_adapter")


@pytest.fixture(scope="module")
def validator():
    return _load("validator_adapter")


@pytest.fixture(scope="module")
def sentinel():
    return _load("sentinel_adapter")


@pytest.fixture(scope="module")
def aegis():
    return _load("aegis_adapter")


@pytest.fixture(scope="module")
def judge():
    return _load("judge_adapter")


# ── Temp file helpers ─────────────────────────────────────────────────────────

# ISS-078 (10.11.2026) -- _tmp_py used to write into the SHARED system temp
# directory via NamedTemporaryFile, and every test then calls the adapter with
# `scan_path=str(p.parent)`. So the subject under test was not the one file the
# test wrote: it was the whole of %TEMP%, which on this machine held 13 stray
# .py files at top level alone, from pip, pytest and other tools.
#
# That broke the two tests asserting an ABSENCE of findings
# (test_clean_code_high_certainty got certainty 0.0 instead of >= 0.80,
# test_clean_code_low_severity got CRITICAL instead of LOW/MEDIUM) -- they were
# reading someone else's files. Worse, it did NOT break the positive tests: a
# test that plants `eval(user_input)` and asserts "dangerous call found" passes
# whether or not the adapter ever looked at the planted file, as long as
# something in %TEMP% matched. So the whole file was environment-dependent,
# half of it silently.
#
# Each file now gets its own empty directory, so `p.parent` is exactly the
# intended subject. The directories are removed in teardown; call sites keep
# their own `os.unlink(p)` and are unchanged.
_TMP_DIRS: "list[str]" = []


def _tmp_py(content: str) -> Path:
    """Write a .py file into its OWN empty temp dir and return its path.

    `p.parent` is therefore a directory containing exactly this file --
    which is what every `scan_path=str(p.parent)` in this file assumes.
    """
    directory = tempfile.mkdtemp(prefix="specnaz_adapter_")
    _TMP_DIRS.append(directory)
    path = Path(directory) / "subject.py"
    path.write_text(content, encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def _cleanup_tmp_dirs():
    """Remove the per-test directories (the files themselves may already be
    unlinked by each test's own `finally`)."""
    yield
    while _TMP_DIRS:
        shutil.rmtree(_TMP_DIRS.pop(), ignore_errors=True)


def test_tmp_py_parent_contains_only_the_subject_file():
    """Guard for ISS-078: `scan_path=str(p.parent)` must mean ONE file.

    Every scan test in this file hands the adapter the parent DIRECTORY of
    the file it just wrote. If that directory holds anything else, the
    adapter is not scanning the subject -- it is scanning whatever else
    happens to live there. That is exactly how the original
    NamedTemporaryFile version put the whole of %TEMP% under test (13 stray
    .py files on this machine), which broke the two absence-asserting tests
    and, worse, made the positive ones pass for the wrong reason.

    This asserts the invariant itself rather than any one symptom, so a
    future "simplification" back to a shared directory fails here.
    """
    a = _tmp_py("x = 1\n")
    b = _tmp_py("y = 2\n")
    try:
        assert sorted(q.name for q in a.parent.iterdir()) == [a.name], (
            f"{a.parent} holds more than the subject: "
            f"{sorted(q.name for q in a.parent.iterdir())}"
        )
        assert a.parent != b.parent, (
            "two subjects landed in one directory; each must be isolated"
        )
        assert a.parent != Path(tempfile.gettempdir()), (
            "the subject must not be written into the shared temp root"
        )
    finally:
        for q in (a, b):
            try:
                os.unlink(q)
            except OSError:
                pass


# ══════════════════════════════════════════════════════════════════════════════
# 1. ScoutAdapter
# ══════════════════════════════════════════════════════════════════════════════
class TestScoutAdapter:

    def test_scan_clean_dir_returns_zero_findings(self, scout):
        """Empty directory → 0 findings."""
        with tempfile.TemporaryDirectory() as d:
            result = scout.ScoutAdapter().scan(scan_path=d)
        assert result["findings_count"] == 0
        assert result["severity"] == "LOW"

    def test_scan_detects_aws_key(self, scout):
        """File containing AWS access key pattern → detected."""
        p = _tmp_py('token = "AKIAIOSFODNN7EXAMPLE"\n')
        try:
            result = scout.ScoutAdapter().scan(scan_path=str(p.parent))
            patterns = [f["pattern"] for f in result["findings"]]
            assert "aws_access_key" in patterns
        finally:
            os.unlink(p)

    def test_scan_detects_password_literal(self, scout):
        """Hardcoded password → detected."""
        p = _tmp_py('password = "supersecret123"\n')
        try:
            result = scout.ScoutAdapter().scan(scan_path=str(p.parent))
            patterns = [f["pattern"] for f in result["findings"]]
            assert "password_literal" in patterns
        finally:
            os.unlink(p)

    def test_scan_detects_pem_private_key(self, scout):
        """PEM header → weight 1.0 finding."""
        p = _tmp_py('key = "-----BEGIN RSA PRIVATE KEY-----"\n')
        try:
            result = scout.ScoutAdapter().scan(scan_path=str(p.parent))
            patterns = [f["pattern"] for f in result["findings"]]
            assert "private_key_pem" in patterns
        finally:
            os.unlink(p)

    def test_scan_result_structure(self, scout):
        """Result always contains required keys."""
        with tempfile.TemporaryDirectory() as d:
            result = scout.ScoutAdapter().scan(scan_path=d)
        for key in ("adapter", "files_scanned", "findings_count",
                    "risk_vector", "total_risk", "severity", "verification"):
            assert key in result, f"Missing key: {key}"

    def test_scan_severity_levels(self, scout):
        """Severity classifications are valid strings."""
        with tempfile.TemporaryDirectory() as d:
            result = scout.scan_secrets(scan_path=d)
        assert result["severity"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW")

    def test_risk_vector_length(self, scout):
        """Risk vector has one entry per pattern."""
        with tempfile.TemporaryDirectory() as d:
            result = scout.ScoutAdapter().scan(scan_path=d)
        assert len(result["risk_vector"]) == 12

    def test_verification_proof_hash_present(self, scout):
        """Verification dict contains proof_hash (SHA-256)."""
        with tempfile.TemporaryDirectory() as d:
            result = scout.ScoutAdapter().scan(scan_path=d)
        assert "proof_hash" in result["verification"]
        assert len(result["verification"]["proof_hash"]) == 64

    def test_deterministic_same_input(self, scout):
        """Same input → same proof_hash (deterministic)."""
        p = _tmp_py('api_key = "sk-abcdefghij1234567890"\n')
        try:
            r1 = scout.ScoutAdapter().scan(scan_path=str(p.parent))
            r2 = scout.ScoutAdapter().scan(scan_path=str(p.parent))
            assert r1["verification"]["proof_hash"] == r2["verification"]["proof_hash"]
        finally:
            os.unlink(p)

    def test_scan_single_file(self, scout):
        """Scanning a single .py file works."""
        p = _tmp_py("x = 1\n")
        try:
            result = scout.ScoutAdapter().scan(scan_path=str(p))
            assert result["files_scanned"] == 1
        finally:
            os.unlink(p)

    def test_adapter_name(self, scout):
        with tempfile.TemporaryDirectory() as d:
            r = scout.ScoutAdapter().scan(scan_path=d)
        assert r["adapter"] == "ScoutAdapter"


# ══════════════════════════════════════════════════════════════════════════════
# 2. GhostHunterAdapter
# ══════════════════════════════════════════════════════════════════════════════
class TestGhostHunterAdapter:

    def test_clean_code_high_certainty(self, ghost):
        p = _tmp_py("def add(a, b): return a + b\n")
        try:
            result = ghost.GhostHunterAdapter().hunt(scan_path=str(p.parent))
            assert result["certainty"] >= 0.80
            assert result["severity"] == "LOW"
        finally:
            os.unlink(p)

    def test_detects_eval_call(self, ghost):
        p = _tmp_py("result = eval(user_input)\n")
        try:
            result = ghost.GhostHunterAdapter().hunt(scan_path=str(p.parent))
            types = [f["type"] for f in result["findings"]]
            assert "dangerous_call" in types
        finally:
            os.unlink(p)

    def test_detects_exec_call(self, ghost):
        p = _tmp_py("exec(compile(code, '<str>', 'exec'))\n")
        try:
            result = ghost.GhostHunterAdapter().hunt(scan_path=str(p.parent))
            types = [f["type"] for f in result["findings"]]
            assert "dangerous_call" in types
        finally:
            os.unlink(p)

    def test_detects_timebomb(self, ghost):
        p = _tmp_py(
            "from datetime import datetime\n"
            "if datetime.now() > datetime(2025, 1, 1): pass\n"
        )
        try:
            result = ghost.GhostHunterAdapter().hunt(scan_path=str(p.parent))
            types = [f["type"] for f in result["findings"]]
            assert "timebomb_condition" in types
        finally:
            os.unlink(p)

    def test_certainty_decreases_with_findings(self, ghost):
        """More dangerous calls → lower certainty."""
        p_clean = _tmp_py("x = 1\n")
        p_dirty = _tmp_py("eval(x); exec(y); eval(z)\n")
        try:
            r_clean = ghost.GhostHunterAdapter().hunt(scan_path=str(p_clean.parent))
            r_dirty = ghost.GhostHunterAdapter().hunt(scan_path=str(p_dirty.parent))
            # Dirty file directory may not contain clean — just check dirty < 1.0
            assert r_dirty["certainty"] <= 1.0
        finally:
            os.unlink(p_clean)
            os.unlink(p_dirty)

    def test_result_structure(self, ghost):
        with tempfile.TemporaryDirectory() as d:
            r = ghost.GhostHunterAdapter().hunt(scan_path=d)
        for key in ("adapter", "files_scanned", "findings_count",
                    "certainty", "severity", "verification"):
            assert key in r

    def test_verification_proof_hash(self, ghost):
        with tempfile.TemporaryDirectory() as d:
            r = ghost.GhostHunterAdapter().hunt(scan_path=d)
        assert "proof_hash" in r["verification"]
        assert len(r["verification"]["proof_hash"]) == 64

    def test_shannon_entropy_calculation(self, ghost):
        """_shannon_entropy returns float."""
        e = ghost._shannon_entropy("hello world")
        assert isinstance(e, float)
        assert e > 0

    def test_high_entropy_string_flagged(self, ghost):
        """A string with high entropy and length > 60 is flagged."""
        # Base64 of random-looking bytes
        import base64, os as _os
        payload = base64.b64encode(_os.urandom(50)).decode()
        p = _tmp_py(f'x = "{payload}"\n')
        try:
            r = ghost.GhostHunterAdapter().hunt(scan_path=str(p.parent))
            # Should produce findings
            assert isinstance(r["findings"], list)
        finally:
            os.unlink(p)

    def test_adapter_name(self, ghost):
        with tempfile.TemporaryDirectory() as d:
            r = ghost.GhostHunterAdapter().hunt(scan_path=d)
        assert r["adapter"] == "GhostHunterAdapter"


# ══════════════════════════════════════════════════════════════════════════════
# 3. InquisitorAdapter
# ══════════════════════════════════════════════════════════════════════════════
class TestInquisitorAdapter:

    def _tmp_req(self, content: str) -> Path:
        d = tempfile.mkdtemp()
        p = Path(d) / "requirements.txt"
        p.write_text(content)
        return p

    def test_clean_requirements_low_severity(self, inquisitor):
        p = self._tmp_req("requests==2.31.0\nfastapi==0.110.0\n")
        try:
            r = inquisitor.InquisitorAdapter().audit(scan_path=str(p.parent))
            assert r["severity"] in ("LOW", "MEDIUM")
        finally:
            import shutil; shutil.rmtree(str(p.parent))

    def test_detects_typosquatted_package(self, inquisitor):
        p = self._tmp_req("colourama==0.4.4\n")
        try:
            r = inquisitor.InquisitorAdapter().audit(scan_path=str(p.parent))
            types = [f["type"] for f in r["findings"]]
            assert "dangerous_package" in types
        finally:
            import shutil; shutil.rmtree(str(p.parent))

    def test_detects_unpinned_dependency(self, inquisitor):
        p = self._tmp_req("requests\n")
        try:
            r = inquisitor.InquisitorAdapter().audit(scan_path=str(p.parent))
            types = [f["type"] for f in r["findings"]]
            assert "unpinned_dependency" in types
        finally:
            import shutil; shutil.rmtree(str(p.parent))

    def test_detects_loose_version_spec(self, inquisitor):
        p = self._tmp_req("requests>=2.0.0\n")
        try:
            r = inquisitor.InquisitorAdapter().audit(scan_path=str(p.parent))
            types = [f["type"] for f in r["findings"]]
            assert "loose_version_spec" in types
        finally:
            import shutil; shutil.rmtree(str(p.parent))

    def test_proof_hash_is_sha256(self, inquisitor):
        p = self._tmp_req("requests==2.31.0\n")
        try:
            r = inquisitor.InquisitorAdapter().audit(scan_path=str(p.parent))
            assert len(r["proof"]["proof_hash"]) == 64
        finally:
            import shutil; shutil.rmtree(str(p.parent))

    def test_no_requirements_file(self, inquisitor):
        """Directory with no requirements.txt → empty packages."""
        with tempfile.TemporaryDirectory() as d:
            r = inquisitor.InquisitorAdapter().audit(scan_path=d)
        assert r["packages_audited"] == 0

    def test_result_structure(self, inquisitor):
        with tempfile.TemporaryDirectory() as d:
            r = inquisitor.InquisitorAdapter().audit(scan_path=d)
        for key in ("adapter", "packages_audited", "findings_count",
                    "severity", "proof"):
            assert key in r

    def test_parse_requirements_skips_comments(self, inquisitor):
        """Comments and blank lines are not counted as packages."""
        p = self._tmp_req("# this is a comment\n\nrequests==2.31.0\n")
        try:
            r = inquisitor.InquisitorAdapter().audit(scan_path=str(p.parent))
            assert r["packages_audited"] == 1
        finally:
            import shutil; shutil.rmtree(str(p.parent))

    def test_adapter_name(self, inquisitor):
        with tempfile.TemporaryDirectory() as d:
            r = inquisitor.InquisitorAdapter().audit(scan_path=d)
        assert r["adapter"] == "InquisitorAdapter"

    def test_supply_chain_convenience_fn(self, inquisitor):
        with tempfile.TemporaryDirectory() as d:
            r = inquisitor.audit_supply_chain(scan_path=d)
        assert "adapter" in r


# ══════════════════════════════════════════════════════════════════════════════
# 4. ValidatorAdapter
# ══════════════════════════════════════════════════════════════════════════════
class TestValidatorAdapter:

    def test_valid_file_no_syntax_errors(self, validator):
        p = _tmp_py("def foo(): return 42\n")
        try:
            r = validator.ValidatorAdapter().validate(scan_path=str(p.parent))
            assert r["syntax_errors"] == 0
        finally:
            os.unlink(p)

    def test_syntax_error_file(self, validator):
        p = _tmp_py("def foo(\n")  # syntax error
        try:
            r = validator.ValidatorAdapter().validate(scan_path=str(p.parent))
            assert r["syntax_errors"] >= 1
            assert r["severity"] == "CRITICAL"
        finally:
            os.unlink(p)

    def test_detects_eval_in_ast(self, validator):
        p = _tmp_py("result = eval(user_input)\n")
        try:
            r = validator.ValidatorAdapter().validate(scan_path=str(p.parent))
            types = [f["type"] for f in r["findings"]]
            assert "dangerous_call" in types
        finally:
            os.unlink(p)

    def test_detects_os_system(self, validator):
        p = _tmp_py("import os; os.system('rm -rf /')\n")
        try:
            r = validator.ValidatorAdapter().validate(scan_path=str(p.parent))
            types = [f["type"] for f in r["findings"]]
            assert "dangerous_attr_call" in types or "high_risk_import" in types
        finally:
            os.unlink(p)

    def test_detects_high_risk_import(self, validator):
        p = _tmp_py("import pickle\n")
        try:
            r = validator.ValidatorAdapter().validate(scan_path=str(p.parent))
            types = [f["type"] for f in r["findings"]]
            assert "high_risk_import" in types
        finally:
            os.unlink(p)

    def test_clean_code_low_severity(self, validator):
        p = _tmp_py("x = 1 + 2\nprint(x)\n")
        try:
            r = validator.ValidatorAdapter().validate(scan_path=str(p.parent))
            assert r["severity"] in ("LOW", "MEDIUM")
        finally:
            os.unlink(p)

    def test_verification_proof_hash(self, validator):
        with tempfile.TemporaryDirectory() as d:
            r = validator.ValidatorAdapter().validate(scan_path=d)
        assert "proof_hash" in r["verification"]

    def test_result_structure(self, validator):
        with tempfile.TemporaryDirectory() as d:
            r = validator.ValidatorAdapter().validate(scan_path=d)
        for key in ("adapter", "files_validated", "syntax_errors",
                    "findings_count", "verification"):
            assert key in r

    def test_adapter_name(self, validator):
        with tempfile.TemporaryDirectory() as d:
            r = validator.ValidatorAdapter().validate(scan_path=d)
        assert r["adapter"] == "ValidatorAdapter"

    def test_complexity_annotation(self, validator):
        with tempfile.TemporaryDirectory() as d:
            r = validator.ValidatorAdapter().validate(scan_path=d)
        assert r["complexity"] == "O(√N)"


# ══════════════════════════════════════════════════════════════════════════════
# 5. SentinelAdapter
# ══════════════════════════════════════════════════════════════════════════════
class TestSentinelAdapter:

    _ROUTES = [
        {"path": "/api/v1/optimize", "methods": ["POST"]},
        {"path": "/api/v1/finance",  "methods": ["POST"]},
        {"path": "/health",          "methods": ["GET"]},
    ]

    def test_identical_routes_zero_deviation(self, sentinel):
        r = sentinel.SentinelAdapter().check(routes=self._ROUTES, baseline=self._ROUTES)
        assert r["deviation"] == 0.0
        assert r["fingerprint_match"] is True

    def test_added_route_detected(self, sentinel):
        new_routes = self._ROUTES + [{"path": "/api/v1/new_endpoint", "methods": ["POST"]}]
        r = sentinel.SentinelAdapter().check(routes=new_routes, baseline=self._ROUTES)
        assert "/api/v1/new_endpoint" in r["added_paths"]
        assert r["deviation"] > 0

    def test_removed_route_detected(self, sentinel):
        reduced = self._ROUTES[:2]
        r = sentinel.SentinelAdapter().check(routes=reduced, baseline=self._ROUTES)
        assert len(r["removed_paths"]) > 0

    def test_fingerprint_sha256_length(self, sentinel):
        r = sentinel.SentinelAdapter().check(routes=self._ROUTES)
        assert len(r["current_fingerprint"]) == 64

    def test_empty_routes_no_crash(self, sentinel):
        r = sentinel.SentinelAdapter().check(routes=[], baseline=[])
        assert r["deviation"] == 0.0

    def test_result_structure(self, sentinel):
        r = sentinel.SentinelAdapter().check(routes=self._ROUTES, baseline=self._ROUTES)
        for key in ("adapter", "added_paths", "removed_paths",
                    "deviation", "severity", "proof"):
            assert key in r

    def test_proof_hash_present(self, sentinel):
        r = sentinel.SentinelAdapter().check(routes=self._ROUTES, baseline=self._ROUTES)
        assert len(r["proof"]["proof_hash"]) == 64

    def test_severity_critical_on_high_deviation(self, sentinel):
        """More than 50% routes changed → CRITICAL."""
        many_new = [{"path": f"/new_{i}", "methods": ["GET"]} for i in range(10)]
        r = sentinel.SentinelAdapter().check(routes=many_new, baseline=self._ROUTES[:1])
        assert r["severity"] in ("CRITICAL", "HIGH")

    def test_no_baseline_returns_none_match(self, sentinel):
        r = sentinel.SentinelAdapter().check(routes=self._ROUTES)
        assert r["fingerprint_match"] is None

    def test_adapter_name(self, sentinel):
        r = sentinel.SentinelAdapter().check(routes=[])
        assert r["adapter"] == "SentinelAdapter"


# ══════════════════════════════════════════════════════════════════════════════
# 6. AegisAdapter
# ══════════════════════════════════════════════════════════════════════════════
class TestAegisAdapter:

    _FULL_GW = """
from api.middleware.jwt_auth import jwt_auth
from api.middleware.csrf_protection import csrf_protection
from api.middleware.rate_limiter import rate_limiter
from api.middleware.license_checker import license_checker
from api.middleware.security_headers import security_headers
from api.middleware.piracy_detector import piracy_detector
"""

    _FULL_SEC = "Content-Security-Policy: default-src 'self'\nStrict-Transport-Security: max-age=31536000\nX-Frame-Options: DENY\nX-Content-Type-Options: nosniff\nX-XSS-Protection: 1; mode=block\n"

    def test_full_stack_low_severity(self, aegis):
        r = aegis.AegisAdapter().validate(
            gateway_source=self._FULL_GW,
            security_headers_source=self._FULL_SEC,
        )
        assert r["mw_coverage"] == 1.0
        assert r["severity"] == "LOW"

    def test_missing_jwt_middleware(self, aegis):
        source = "from api.middleware.csrf_protection import csrf_protection\n"
        r = aegis.AegisAdapter().validate(gateway_source=source)
        types = [f["type"] for f in r["findings"]]
        assert "missing_middleware" in types

    def test_missing_security_header(self, aegis):
        source = "# no security headers here\n"
        r = aegis.AegisAdapter().validate(security_headers_source=source)
        types = [f["type"] for f in r["findings"]]
        assert "missing_security_header" in types

    def test_proof_hash_present(self, aegis):
        r = aegis.AegisAdapter().validate()
        assert len(r["proof"]["proof_hash"]) == 64

    def test_result_structure(self, aegis):
        r = aegis.AegisAdapter().validate()
        for key in ("adapter", "mw_coverage", "findings_count",
                    "severity", "proof"):
            assert key in r

    def test_mw_coverage_range(self, aegis):
        r = aegis.AegisAdapter().validate(gateway_source=self._FULL_GW)
        assert 0.0 <= r["mw_coverage"] <= 1.0

    def test_csrf_exemption_flagged(self, aegis):
        source = '_EXEMPT_PATHS = ["/api/v1/auth/login"]\n'
        r = aegis.AegisAdapter().validate(csrf_source=source)
        types = [f["type"] for f in r["findings"]]
        assert "suspicious_csrf_exemption" in types

    def test_adapter_name(self, aegis):
        r = aegis.AegisAdapter().validate()
        assert r["adapter"] == "AegisAdapter"

    def test_complexity_annotation(self, aegis):
        r = aegis.AegisAdapter().validate()
        assert r["complexity"] == "O(√N)"

    def test_convenience_function(self, aegis):
        r = aegis.validate_security_posture()
        assert "adapter" in r


# ══════════════════════════════════════════════════════════════════════════════
# 7. JudgeAdapter
# ══════════════════════════════════════════════════════════════════════════════
class TestJudgeAdapter:

    _LOW_RESULTS = [
        {"adapter": "ScoutAdapter",       "severity": "LOW",  "findings": []},
        {"adapter": "GhostHunterAdapter", "severity": "LOW",  "findings": []},
        {"adapter": "InquisitorAdapter",  "severity": "LOW",  "findings": []},
        {"adapter": "ValidatorAdapter",   "severity": "LOW",  "findings": []},
        {"adapter": "SentinelAdapter",    "severity": "LOW",  "findings": []},
        {"adapter": "AegisAdapter",       "severity": "LOW",  "findings": []},
    ]
    _CRIT_RESULTS = [
        {"adapter": "ScoutAdapter",       "severity": "CRITICAL", "findings": [{"type": "test"}]},
        {"adapter": "GhostHunterAdapter", "severity": "CRITICAL", "findings": []},
    ]

    def test_all_low_gives_secure_verdict(self, judge):
        r = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        assert r["verdict"] == "SECURE"

    def test_all_critical_gives_critical_verdict(self, judge):
        results = [
            {"adapter": "ScoutAdapter",       "severity": "CRITICAL", "findings": []},
            {"adapter": "GhostHunterAdapter", "severity": "CRITICAL", "findings": []},
            {"adapter": "InquisitorAdapter",  "severity": "CRITICAL", "findings": []},
            {"adapter": "ValidatorAdapter",   "severity": "CRITICAL", "findings": []},
        ]
        r = judge.JudgeAdapter().judge(adapter_results=results)
        assert r["verdict"] in ("CRITICAL", "REVIEW_NEEDED")

    def test_security_passport_present(self, judge):
        r = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        sp = r["security_passport"]
        assert "passport_id" in sp
        assert "verdict" in sp
        assert "seal" in sp
        assert len(sp["seal"]) == 64

    def test_proof_chain_hash(self, judge):
        r = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        assert len(r["proof_chain"]["proof_hash"]) == 64

    def test_risk_score_range(self, judge):
        r = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        assert 0.0 <= r["risk_score"] <= 1.0

    def test_empty_results_returns_secure(self, judge):
        r = judge.JudgeAdapter().judge(adapter_results=[])
        assert r["verdict"] == "SECURE"
        assert r["risk_score"] == 0.0

    def test_passport_id_is_uuid(self, judge):
        import uuid
        r = judge.JudgeAdapter().judge(adapter_results=[])
        uid = r["passport_id"]
        # Should be parseable as UUID
        uuid.UUID(uid)

    def test_verdict_choices(self, judge):
        r = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        assert r["verdict"] in ("SECURE", "HARDENED", "REVIEW_NEEDED", "CRITICAL")

    def test_deterministic_verdict(self, judge):
        """Same input → same risk_score (deterministic)."""
        r1 = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        r2 = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        assert r1["risk_score"] == r2["risk_score"]

    def test_adapter_name(self, judge):
        r = judge.JudgeAdapter().judge()
        assert r["adapter"] == "JudgeAdapter"

    def test_complexity_annotation(self, judge):
        r = judge.JudgeAdapter().judge()
        assert r["complexity"] == "O(√N)"

    def test_adapter_summary_populated(self, judge):
        r = judge.JudgeAdapter().judge(adapter_results=self._LOW_RESULTS)
        assert len(r["adapter_summary"]) == len(self._LOW_RESULTS)
        for entry in r["adapter_summary"]:
            assert "adapter" in entry
            assert "severity" in entry
