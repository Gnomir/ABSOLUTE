"""
Unit tests for real PQC implementation (FIPS 203 ML-KEM + FIPS 204 ML-DSA).

Tests cover:
  - pqc_adapter: capability flags, key sizes, round-trips
  - PostQuantumCryptoManager: real operations, accurate compliance flags, health check
  - _verify_foundation in realityforge_pqc_hardener (4 foundations)
  - EnhancedLinearMathematicsEngine: compliance flags + four_foundations init
"""

import importlib.util
import os
import sys
import pytest

# ── resolve paths ─────────────────────────────────────────────────────────────
_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_HOLOMISHA_SERVER = os.path.join(_REPO, "holomisha", "server")
_HOLOMISHA_ROOT = os.path.join(_REPO, "holomisha")


def _load(module_name: str, path: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Lazy-load to avoid import errors if the venv is missing
@pytest.fixture(scope="module")
def pqc_adapter():
    path = os.path.join(_HOLOMISHA_SERVER, "core", "pqc_adapter.py")
    return _load("pqc_adapter", path)


@pytest.fixture(scope="module")
def pqc_manager_module(pqc_adapter):
    # Ensure the core directory is in sys.path so the fallback absolute import
    # inside post_quantum_crypto.py (from pqc_adapter import ...) resolves.
    core_dir = os.path.join(_HOLOMISHA_SERVER, "core")
    if core_dir not in sys.path:
        sys.path.insert(0, core_dir)
    sys.modules.setdefault("pqc_adapter", pqc_adapter)
    path = os.path.join(core_dir, "post_quantum_crypto.py")
    mod = _load("post_quantum_crypto", path)
    return mod


# ─────────────────────────────────────────────────────────────────────────────
# TestPQCAdapter
# ─────────────────────────────────────────────────────────────────────────────

class TestPQCAdapter:

    def test_fips_203_available(self, pqc_adapter):
        assert pqc_adapter.FIPS_203_AVAILABLE is True, (
            "kyber-py must be installed in holomisha .venv_new"
        )

    def test_fips_204_available(self, pqc_adapter):
        assert pqc_adapter.FIPS_204_AVAILABLE is True, (
            "dilithium-py must be installed in holomisha .venv_new"
        )

    def test_fips_205_not_available_on_windows(self, pqc_adapter):
        # FIPS 205 (SLH-DSA) has no pure-Python Windows wheel
        assert pqc_adapter.FIPS_205_AVAILABLE is False

    def test_key_size_constants(self, pqc_adapter):
        assert pqc_adapter.KYBER768_PK_BYTES == 1184
        assert pqc_adapter.KYBER768_SK_BYTES == 2400
        assert pqc_adapter.KYBER768_CT_BYTES == 1088
        assert pqc_adapter.KYBER768_SS_BYTES == 32
        assert pqc_adapter.DILITHIUM3_PK_BYTES == 1952
        assert pqc_adapter.DILITHIUM3_SK_BYTES == 4000

    def test_ml_kem_keygen_sizes(self, pqc_adapter):
        pk, sk = pqc_adapter.ml_kem_keygen()
        assert len(pk) == pqc_adapter.KYBER768_PK_BYTES
        assert len(sk) == pqc_adapter.KYBER768_SK_BYTES

    def test_ml_kem_encaps_returns_ct_ss(self, pqc_adapter):
        pk, _sk = pqc_adapter.ml_kem_keygen()
        ct, ss = pqc_adapter.ml_kem_encaps(pk)
        assert len(ct) == pqc_adapter.KYBER768_CT_BYTES
        assert len(ss) == pqc_adapter.KYBER768_SS_BYTES

    def test_ml_kem_round_trip(self, pqc_adapter):
        pk, sk = pqc_adapter.ml_kem_keygen()
        ct, ss_enc = pqc_adapter.ml_kem_encaps(pk)
        ss_dec = pqc_adapter.ml_kem_decaps(sk, ct)
        assert ss_enc == ss_dec, "KEM round-trip: shared secrets must match"

    def test_ml_kem_different_keys_produce_different_ss(self, pqc_adapter):
        pk1, sk1 = pqc_adapter.ml_kem_keygen()
        pk2, sk2 = pqc_adapter.ml_kem_keygen()
        _ct1, ss1 = pqc_adapter.ml_kem_encaps(pk1)
        _ct2, ss2 = pqc_adapter.ml_kem_encaps(pk2)
        assert ss1 != ss2

    def test_ml_dsa_keygen_sizes(self, pqc_adapter):
        pk, sk = pqc_adapter.ml_dsa_keygen()
        assert len(pk) == pqc_adapter.DILITHIUM3_PK_BYTES
        assert len(sk) == pqc_adapter.DILITHIUM3_SK_BYTES

    def test_ml_dsa_sign_verify_round_trip(self, pqc_adapter):
        pk, sk = pqc_adapter.ml_dsa_keygen()
        msg = b"test message for dilithium3"
        sig = pqc_adapter.ml_dsa_sign(sk, msg)
        assert pqc_adapter.ml_dsa_verify(pk, msg, sig) is True

    def test_ml_dsa_tamper_detection(self, pqc_adapter):
        pk, sk = pqc_adapter.ml_dsa_keygen()
        msg = b"original message"
        sig = pqc_adapter.ml_dsa_sign(sk, msg)
        assert pqc_adapter.ml_dsa_verify(pk, msg + b"tamper", sig) is False

    def test_ml_dsa_wrong_key_fails(self, pqc_adapter):
        pk1, sk1 = pqc_adapter.ml_dsa_keygen()
        pk2, _sk2 = pqc_adapter.ml_dsa_keygen()
        msg = b"cross-key test"
        sig = pqc_adapter.ml_dsa_sign(sk1, msg)
        assert pqc_adapter.ml_dsa_verify(pk2, msg, sig) is False

    def test_encaps_order_ct_first(self, pqc_adapter):
        """Adapter must return (ct, ss) — ciphertext first, shared_secret second."""
        pk, sk = pqc_adapter.ml_kem_keygen()
        ct, ss = pqc_adapter.ml_kem_encaps(pk)
        # ct is 1088 bytes; ss is 32 bytes — ensure they are not swapped
        assert len(ct) == pqc_adapter.KYBER768_CT_BYTES
        assert len(ss) == pqc_adapter.KYBER768_SS_BYTES

    def test_slh_dsa_fallback_keygen(self, pqc_adapter):
        pk, sk = pqc_adapter.slh_dsa_keygen()
        assert len(pk) == 32   # Ed25519 public key
        assert len(sk) == 32   # Ed25519 private key (raw)

    def test_slh_dsa_fallback_round_trip(self, pqc_adapter):
        pk, sk = pqc_adapter.slh_dsa_keygen()
        msg = b"ed25519 fallback test"
        sig = pqc_adapter.slh_dsa_sign(sk, msg)
        assert pqc_adapter.slh_dsa_verify(pk, msg, sig) is True

    def test_slh_dsa_fallback_tamper(self, pqc_adapter):
        pk, sk = pqc_adapter.slh_dsa_keygen()
        msg = b"original"
        sig = pqc_adapter.slh_dsa_sign(sk, msg)
        assert pqc_adapter.slh_dsa_verify(pk, msg + b"x", sig) is False


# ─────────────────────────────────────────────────────────────────────────────
# TestPostQuantumCryptoManager
# ─────────────────────────────────────────────────────────────────────────────

class TestPostQuantumCryptoManager:

    @pytest.fixture(scope="class")
    def manager(self, pqc_manager_module):
        return pqc_manager_module.PostQuantumCryptoManager()

    def test_not_simulation_mode(self, manager):
        assert not hasattr(manager, "simulation_mode"), (
            "simulation_mode attribute must be removed"
        )

    def test_compliance_flags_accurate(self, manager):
        from kyber_py.kyber import Kyber768  # must be importable in .venv_new
        from dilithium_py.dilithium import Dilithium3
        assert manager.fips_203_compliant is True
        assert manager.fips_204_compliant is True
        assert manager.fips_205_compliant is False  # no Windows SLH-DSA wheel
        assert manager.nist_pqc_compliant is True

    def test_generate_kyber_keys_real_sizes(self, manager):
        pk, sk = manager.generate_kyber_keys()
        assert len(pk) == 1184
        assert len(sk) == 2400

    def test_kyber_kem_round_trip(self, manager):
        pk, sk = manager.generate_kyber_keys()
        ct, ss_enc = manager.kyber_encapsulate(pk)
        ss_dec = manager.kyber_decapsulate(ct, sk)
        assert ss_enc == ss_dec, "KEM shared secrets must match"

    def test_generate_dilithium_keys_real_sizes(self, manager):
        pk, sk = manager.generate_dilithium_keys()
        assert len(pk) == 1952
        assert len(sk) == 4000

    def test_dilithium_sign_verify(self, manager):
        pk, sk = manager.generate_dilithium_keys()
        msg = b"test message for pqc manager"
        sig = manager.dilithium_sign(msg, sk)
        assert manager.dilithium_verify(msg, sig, pk) is True

    def test_dilithium_verify_fails_tampered(self, manager):
        pk, sk = manager.generate_dilithium_keys()
        msg = b"original"
        sig = manager.dilithium_sign(msg, sk)
        assert manager.dilithium_verify(msg + b"X", sig, pk) is False

    def test_dilithium_verify_fails_wrong_key(self, manager):
        pk1, sk1 = manager.generate_dilithium_keys()
        pk2, _sk2 = manager.generate_dilithium_keys()
        msg = b"cross-key"
        sig = manager.dilithium_sign(msg, sk1)
        assert manager.dilithium_verify(msg, sig, pk2) is False

    def test_jwt_token_accurate_claims(self, manager):
        token = manager.create_pqc_secure_token({"user": "test"})
        import jwt as _jwt
        # Skip expiry validation — testing claims structure only
        payload = _jwt.decode(
            token,
            manager.jwt_secret,
            algorithms=["HS256"],
            options={"verify_exp": False},
        )
        assert payload["fips_203_compliant"] is True
        assert payload["fips_204_compliant"] is True
        assert payload["fips_205_compliant"] is False
        # Must NOT falsely claim 203+204+205 all compliant as a single flag
        assert "fips_203_204_205_compliant" not in payload

    def test_pqc_health_check_passes(self, manager):
        report = manager.pqc_health_check()
        assert report["pqc_health_status"] == "HEALTHY", (
            f"Health check must pass with real libraries. Report: {report}"
        )
        checks = report["checks_performed"]
        assert checks["kyber_functionality"] is True
        assert checks["dilithium_functionality"] is True
        assert checks["hybrid_operations"] is True
        assert checks["enhanced_encryption"] is True

    def test_enhanced_encrypt_decrypt_round_trip(self, manager):
        plaintext = "RealityForge Ω-7 MAXIMA — encrypted message"
        pkg = manager.enhanced_pqc_encrypt(plaintext)
        assert pkg["quantum_safe"] is True
        decrypted = manager.enhanced_pqc_decrypt(pkg)
        assert decrypted == plaintext

    def test_compliance_report_accurate(self, manager):
        report = manager.get_pqc_compliance_report()
        nist = report["nist_pqc_compliance"]
        assert nist["fips_203_kyber"] is True
        assert nist["fips_204_dilithium"] is True
        assert nist["fips_205_additional"] is False
        assert nist["overall_compliance"] is True

    def test_metrics_incremented(self, manager):
        m = manager.metrics
        before_kem = m["kyber_operations"]
        manager.generate_kyber_keys()
        assert m["kyber_operations"] == before_kem + 1

    def test_key_rotation(self, manager):
        report = manager.pqc_key_rotation()
        assert report["rotation_performed"] is True
        assert report["keys_rotated_successfully"] is True
        # New keys must actually be stored
        assert hasattr(manager, "_current_kyber_public")
        assert len(manager._current_kyber_public) == 1184


# ─────────────────────────────────────────────────────────────────────────────
# TestVerifyFoundation (realityforge_pqc_hardener)
# ─────────────────────────────────────────────────────────────────────────────

class TestVerifyFoundation:
    """Tests that each of the 4 foundations uses real PQC verification."""

    @pytest.fixture(scope="class")
    def orchestrator(self):
        import asyncio
        hardener_path = os.path.join(_HOLOMISHA_ROOT, "realityforge_pqc_hardener.py")
        # Add linear_math_lib to path
        if _HOLOMISHA_ROOT not in sys.path:
            sys.path.insert(0, _HOLOMISHA_ROOT)
        mod = _load("realityforge_pqc_hardener", hardener_path)
        return mod.DigitalSpecnazOrchestrator()

    @pytest.mark.asyncio
    async def test_zero_state_integrity(self, orchestrator):
        result = await orchestrator._verify_foundation("Zero-State Integrity")
        assert result is True, "KEM round-trip must pass with real kyber-py"

    @pytest.mark.asyncio
    async def test_memory_safety_proof(self, orchestrator):
        result = await orchestrator._verify_foundation("Memory Safety Proof")
        assert result is True, "Kyber768 key sizes must match NIST FIPS 203 spec"

    @pytest.mark.asyncio
    async def test_logical_invariance(self, orchestrator):
        result = await orchestrator._verify_foundation("Logical Invariance")
        assert result is True, "Dilithium3 sign+verify round-trip must pass"

    @pytest.mark.asyncio
    async def test_infinite_loop_immunity(self, orchestrator):
        result = await orchestrator._verify_foundation("Infinite Loop Immunity")
        assert result is True, "PQC keygen must complete within 5 seconds"

    @pytest.mark.asyncio
    async def test_unknown_foundation_returns_false(self, orchestrator):
        result = await orchestrator._verify_foundation("Unknown Foundation XYZ")
        assert result is False

    @pytest.mark.asyncio
    async def test_all_foundations_covered(self, orchestrator):
        for f in orchestrator.foundations:
            result = await orchestrator._verify_foundation(f)
            assert result is True, f"Foundation '{f}' must return True with real PQC"


# ─────────────────────────────────────────────────────────────────────────────
# TestEnhancedLinearMathEngine compliance flags
# ─────────────────────────────────────────────────────────────────────────────

class TestEnhancedLinearMathEngineCompliance:

    @pytest.fixture(scope="class")
    def engine(self):
        if _HOLOMISHA_SERVER not in sys.path:
            sys.path.insert(0, _HOLOMISHA_SERVER)
        path = os.path.join(_HOLOMISHA_SERVER, "core", "enhanced_linear_math_engine.py")
        mod = _load("enhanced_linear_math_engine", path)
        return mod.EnhancedLinearMathematicsEngine()

    def test_fips_203_flag_true(self, engine):
        assert engine.fips_203_compliant is True

    def test_fips_204_flag_true(self, engine):
        assert engine.fips_204_compliant is True

    def test_fips_205_flag_false(self, engine):
        assert engine.fips_205_compliant is False

    def test_nist_pqc_flag_true(self, engine):
        assert engine.nist_pqc_compliant is True

    def test_four_foundations_real_results(self, engine):
        ff = engine.performance_metrics["four_foundations_verification"]
        assert ff["zero_state_integrity_verified"] is True
        assert ff["memory_safety_proof_verified"] is True
        assert ff["logical_invariance_verified"] is True
        assert ff["infinite_loop_immunity_verified"] is True

    def test_four_foundations_dict_shape(self, engine):
        ff = engine.performance_metrics["four_foundations_verification"]
        assert set(ff.keys()) == {
            "zero_state_integrity_verified",
            "memory_safety_proof_verified",
            "logical_invariance_verified",
            "infinite_loop_immunity_verified",
        }
