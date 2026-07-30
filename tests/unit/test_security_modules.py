"""
Tests for S-3.1 (sqlite_integrity) and S-4.1 (hardware_attestation).
"""

import sys
import types
import os
import pytest
from unittest.mock import patch

# Minimal numpy stub — security modules don't use numpy, but core/__init__ does
_np = types.ModuleType("numpy")
_np.ndarray = list
_np.float64 = float
_np.bool_ = bool
_np.integer = int
_np.isscalar = lambda x: not hasattr(x, "__len__")
_np.zeros = lambda *a, **k: []
_np.array = lambda *a, **k: []
if "numpy" not in sys.modules:
    sys.modules["numpy"] = _np
if "numpy.random" not in sys.modules:
    sys.modules["numpy.random"] = types.ModuleType("numpy.random")

from core.security.sqlite_integrity import (
    SqliteIntegrityChecker,
    SqliteIntegrityError,
)
from core.security.hardware_attestation import (
    HardwareAttestor,
    HardwareAttestationError,
)


# ── SqliteIntegrityChecker (S-3.1) ───────────────────────────────────────────

class TestSqliteIntegrityCheckerInit:
    def test_accepts_valid_key(self):
        c = SqliteIntegrityChecker(b"0" * 32)
        assert c is not None

    def test_rejects_short_key(self):
        with pytest.raises(ValueError, match="at least 16 bytes"):
            SqliteIntegrityChecker(b"short")

    def test_generate_key_is_hex(self):
        k = SqliteIntegrityChecker.generate_key()
        assert len(k) == 64  # 32 bytes = 64 hex chars
        bytes.fromhex(k)  # must be valid hex

    def test_from_env_with_valid_key(self):
        key = SqliteIntegrityChecker.generate_key()
        with patch.dict(os.environ, {"SQLITE_INTEGRITY_KEY": key}):
            c = SqliteIntegrityChecker.from_env()
            assert c is not None

    def test_from_env_without_key(self):
        with patch.dict(os.environ, {}, clear=True):
            if "SQLITE_INTEGRITY_KEY" in os.environ:
                del os.environ["SQLITE_INTEGRITY_KEY"]
            c = SqliteIntegrityChecker.from_env()
            assert c is not None  # falls back to ephemeral key


class TestSqliteIntegritySign:
    @pytest.fixture
    def checker(self):
        return SqliteIntegrityChecker(b"test-key-32bytes-0000000000000000")

    def test_sign_returns_string(self, checker):
        sig = checker.sign("users", 1, {"email": "a@b.com"})
        assert isinstance(sig, str)

    def test_sign_is_hex(self, checker):
        sig = checker.sign("users", 1, {"email": "a@b.com"})
        assert len(sig) == 64  # SHA-256 = 32 bytes = 64 hex chars
        bytes.fromhex(sig)

    def test_sign_deterministic(self, checker):
        sig1 = checker.sign("users", 1, {"email": "a@b.com"})
        sig2 = checker.sign("users", 1, {"email": "a@b.com"})
        assert sig1 == sig2

    def test_sign_changes_with_table(self, checker):
        s1 = checker.sign("users", 1, {"x": 1})
        s2 = checker.sign("licenses", 1, {"x": 1})
        assert s1 != s2

    def test_sign_changes_with_pk(self, checker):
        s1 = checker.sign("users", 1, {"x": 1})
        s2 = checker.sign("users", 2, {"x": 1})
        assert s1 != s2

    def test_sign_changes_with_data(self, checker):
        s1 = checker.sign("users", 1, {"email": "a@b.com"})
        s2 = checker.sign("users", 1, {"email": "x@y.com"})
        assert s1 != s2

    def test_sign_with_nested_data(self, checker):
        sig = checker.sign("t", 1, {"meta": {"k": "v"}, "val": 42})
        assert len(sig) == 64


class TestSqliteIntegrityVerify:
    @pytest.fixture
    def checker(self):
        return SqliteIntegrityChecker(b"test-key-32bytes-0000000000000000")

    def test_verify_correct_sig(self, checker):
        data = {"email": "a@b.com", "tier": "pro"}
        sig = checker.sign("users", 5, data)
        assert checker.verify("users", 5, data, sig) is True

    def test_verify_wrong_sig_returns_false(self, checker):
        data = {"email": "a@b.com"}
        assert checker.verify("users", 1, data, "deadbeef" * 8) is False

    def test_verify_tampered_data_returns_false(self, checker):
        data = {"tier": "free"}
        sig = checker.sign("licenses", 1, data)
        tampered = {"tier": "enterprise"}  # attacker upgrades tier
        assert checker.verify("licenses", 1, tampered, sig) is False

    def test_verify_raise_on_fail(self, checker):
        data = {"x": 1}
        sig = checker.sign("t", 1, data)
        bad = {"x": 99}
        with pytest.raises(SqliteIntegrityError):
            checker.verify("t", 1, bad, sig, raise_on_fail=True)

    def test_verify_ok_no_exception(self, checker):
        data = {"x": 1}
        sig = checker.sign("t", 1, data)
        checker.verify("t", 1, data, sig, raise_on_fail=True)  # should not raise


class TestSqliteIntegrityBatch:
    @pytest.fixture
    def checker(self):
        return SqliteIntegrityChecker(b"test-key-32bytes-0000000000000000")

    def test_all_valid(self, checker):
        rows = []
        for i in range(5):
            d = {"val": i}
            sig = checker.sign("t", i, d)
            rows.append(("t", i, d, sig))
        result = checker.verify_batch(rows)
        assert result["integrity_ok"] is True
        assert result["valid"] == 5
        assert result["invalid"] == []

    def test_one_invalid(self, checker):
        rows = [
            ("t", 1, {"v": 1}, checker.sign("t", 1, {"v": 1})),
            ("t", 2, {"v": 2}, "badbad" * 10 + "ab12"),  # wrong sig
        ]
        result = checker.verify_batch(rows)
        assert result["integrity_ok"] is False
        assert result["valid"] == 1
        assert ("t", 2) in result["invalid"]

    def test_empty_batch(self, checker):
        result = checker.verify_batch([])
        assert result["integrity_ok"] is True
        assert result["total"] == 0


class TestSqliteRowDict:
    @pytest.fixture
    def checker(self):
        return SqliteIntegrityChecker(b"test-key-32bytes-0000000000000000")

    def test_sign_row_dict(self, checker):
        row = {"id": 1, "email": "a@b.com", "tier": "pro"}
        sig = checker.sign_row_dict("users", row)
        assert len(sig) == 64

    def test_verify_row_dict_valid(self, checker):
        row = {"id": 1, "email": "a@b.com", "tier": "pro"}
        sig = checker.sign_row_dict("users", row)
        row_with_sig = dict(row, _hmac_sig=sig)
        assert checker.verify_row_dict("users", row_with_sig) is True

    def test_verify_row_dict_tampered(self, checker):
        row = {"id": 1, "tier": "free"}
        sig = checker.sign_row_dict("users", row)
        row_with_sig = {"id": 1, "tier": "enterprise", "_hmac_sig": sig}  # tampered
        assert checker.verify_row_dict("users", row_with_sig) is False


# ── HardwareAttestor (S-4.1) ─────────────────────────────────────────────────

class TestHardwareAttestorInit:
    def test_accepts_valid_key(self):
        a = HardwareAttestor(b"0" * 32)
        assert a is not None

    def test_rejects_short_key(self):
        with pytest.raises(ValueError):
            HardwareAttestor(b"short")

    def test_generate_key(self):
        k = HardwareAttestor.generate_key()
        assert len(k) == 64
        bytes.fromhex(k)

    def test_from_env_no_key(self):
        with patch.dict(os.environ, {}, clear=True):
            if "HARDWARE_ATTESTATION_KEY" in os.environ:
                del os.environ["HARDWARE_ATTESTATION_KEY"]
            a = HardwareAttestor.from_env()
            assert a is not None


class TestHardwareFingerprint:
    @pytest.fixture
    def attestor(self):
        return HardwareAttestor(b"attestation-key-32-bytes-00000000")

    def test_fingerprint_is_hex(self, attestor):
        fp = attestor.get_fingerprint()
        assert len(fp) == 64
        bytes.fromhex(fp)

    def test_fingerprint_deterministic(self, attestor):
        fp1 = attestor.get_fingerprint()
        fp2 = attestor.get_fingerprint()
        assert fp1 == fp2

    def test_fingerprint_cached(self, attestor):
        fp1 = attestor.get_fingerprint()
        fp2 = attestor.get_fingerprint(force_refresh=False)
        assert fp1 is fp2  # same object (cached)

    def test_fingerprint_changes_with_key(self):
        a1 = HardwareAttestor(b"key1" + b"0" * 28)
        a2 = HardwareAttestor(b"key2" + b"0" * 28)
        assert a1.get_fingerprint() != a2.get_fingerprint()

    def test_hw_info_dict_has_fields(self, attestor):
        hw = attestor.get_hw_info()
        assert "system" in hw
        assert "machine" in hw
        assert "hostname" in hw


class TestHardwareLicenseBinding:
    @pytest.fixture
    def attestor(self):
        return HardwareAttestor(b"attestation-key-32-bytes-00000000")

    def test_bind_returns_hex(self, attestor):
        sig = attestor.bind_license("AQOE-TEST-KEY")
        assert len(sig) == 64
        bytes.fromhex(sig)

    def test_bind_deterministic(self, attestor):
        s1 = attestor.bind_license("AQOE-TEST-KEY")
        s2 = attestor.bind_license("AQOE-TEST-KEY")
        assert s1 == s2

    def test_bind_differs_per_license(self, attestor):
        s1 = attestor.bind_license("KEY-AAA")
        s2 = attestor.bind_license("KEY-BBB")
        assert s1 != s2

    def test_verify_valid_binding(self, attestor):
        sig = attestor.bind_license("AQOE-LICENSE-001")
        assert attestor.verify_license_binding("AQOE-LICENSE-001", sig) is True

    def test_verify_wrong_license_fails(self, attestor):
        sig = attestor.bind_license("KEY-A")
        assert attestor.verify_license_binding("KEY-B", sig) is False

    def test_verify_tampered_sig_fails(self, attestor):
        assert attestor.verify_license_binding("KEY-A", "ff" * 32) is False

    def test_verify_raise_on_fail(self, attestor):
        with pytest.raises(HardwareAttestationError):
            attestor.verify_license_binding("KEY", "bad_sig", raise_on_fail=True)

    def test_status_dict(self, attestor):
        s = attestor.status()
        assert "fingerprint" in s
        assert "hardware" in s
        assert "key_source" in s
        assert s["key_source"] == "ephemeral"
