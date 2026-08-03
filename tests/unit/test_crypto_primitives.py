# -*- coding: utf-8 -*-
"""
Tests for core/crypto_primitives.py — PUF/Fingerprint/KEX/Signature

Validates:
- PUFGenerator: golden ratio PUF chip fingerprinting
- SentinelFingerprint: SHA-256 sentinel fingerprints
- KeyExchange: post-quantum key exchange simulation
- DigitalSignature: amplitude-based digital signatures
"""

import math

import pytest
from core.crypto_primitives import (
    PUFGenerator, PUFResult,
    SentinelFingerprint, FingerprintResult,
    KeyExchange, KeyExchangeResult,
    DigitalSignature, SignatureResult,
    _compute_amplitude,
)


# ─── PUFGenerator Tests ─────────────────────────────────────────────────────

class TestPUFGenerator:

    def setup_method(self):
        self.gen = PUFGenerator()

    def test_generate_default(self):
        """Generate PUF with defaults."""
        result = self.gen.generate()
        assert isinstance(result, PUFResult)
        assert result.chip_id == "stm32h743"
        assert result.seed == "DEADBEEF"
        assert len(result.puf_map) == 8

    def test_generate_custom(self):
        """Generate PUF with custom parameters."""
        result = self.gen.generate(seed="CAFEBABE", chip_id="nrf52", count=16)
        assert result.chip_id == "nrf52"
        assert len(result.puf_map) == 16

    def test_puf_map_structure(self):
        """Each PUF entry has logical, offset, offset_hex."""
        result = self.gen.generate()
        for entry in result.puf_map:
            assert "logical" in entry
            assert "offset" in entry
            assert "offset_hex" in entry
            assert isinstance(entry["offset"], int)

    def test_puf_deterministic(self):
        """Same seed produces same PUF map."""
        r1 = self.gen.generate(seed="TEST1234", count=4)
        r2 = self.gen.generate(seed="TEST1234", count=4)
        assert r1.puf_map == r2.puf_map
        assert r1.fingerprint == r2.fingerprint

    def test_puf_different_seeds(self):
        """Different seeds produce different maps."""
        r1 = self.gen.generate(seed="AAAA")
        r2 = self.gen.generate(seed="BBBB")
        assert r1.fingerprint != r2.fingerprint

    def test_uniqueness_check(self):
        """PUF uniqueness is checked."""
        result = self.gen.generate(count=8)
        assert isinstance(result.uniqueness, bool)
        assert isinstance(result.collision_rate, float)

    def test_golden_ratio_in_result(self):
        """Result contains golden ratio info."""
        result = self.gen.generate()
        assert "9E3779B1" in result.golden_ratio

    def test_algorithm_description(self):
        """Result contains algorithm description."""
        result = self.gen.generate()
        assert "rotate_left" in result.algorithm

    def test_fingerprint_is_sha256(self):
        """Fingerprint is 64-char hex."""
        result = self.gen.generate()
        assert len(result.fingerprint) == 64


# ─── SentinelFingerprint Tests ───────────────────────────────────────────────

class TestSentinelFingerprint:

    def setup_method(self):
        self.sf = SentinelFingerprint()

    def test_compute_math_invariant(self):
        """Compute math-invariant fingerprint."""
        result = self.sf.compute("math-invariant")
        assert isinstance(result, FingerprintResult)
        assert result.sentinel == "math-invariant"
        assert result.paper == 14
        assert result.probes == 7

    def test_compute_temperature(self):
        result = self.sf.compute("temperature")
        assert result.paper == 15
        assert result.probes == 5

    def test_compute_horner(self):
        result = self.sf.compute("horner")
        assert result.paper == 17
        assert result.probes == 3

    def test_compute_poincare(self):
        result = self.sf.compute("poincare")
        assert result.paper == 18
        assert result.probes == 6

    def test_compute_shor(self):
        result = self.sf.compute("shor")
        assert result.paper == 20
        assert result.probes == 8

    def test_compute_invalid_sentinel(self):
        with pytest.raises(ValueError, match="Unknown sentinel"):
            self.sf.compute("nonexistent")

    def test_fingerprint_deterministic(self):
        fp1 = self.sf.compute("math-invariant").fingerprint
        fp2 = self.sf.compute("math-invariant").fingerprint
        assert fp1 == fp2

    def test_different_sentinels_different_fps(self):
        fp1 = self.sf.compute("math-invariant").fingerprint
        fp2 = self.sf.compute("shor").fingerprint
        assert fp1 != fp2

    def test_action_in_result(self):
        result = self.sf.compute("math-invariant", action="verify")
        assert result.action == "verify"

    def test_details_present(self):
        result = self.sf.compute("math-invariant")
        assert len(result.details) == 7
        assert "probe" in result.details[0]
        assert "value" in result.details[0]

    def test_get_sentinels(self):
        sentinels = self.sf.get_sentinels()
        assert len(sentinels) == 5
        assert "math-invariant" in sentinels
        assert "shor" in sentinels

    def test_get_paper_number(self):
        assert self.sf.get_paper_number("math-invariant") == 14
        assert self.sf.get_paper_number("shor") == 20

    def test_get_paper_number_invalid(self):
        with pytest.raises(ValueError):
            self.sf.get_paper_number("nonexistent")


# ─── KeyExchange Tests ───────────────────────────────────────────────────────

class TestKeyExchange:

    def setup_method(self):
        self.kex = KeyExchange()

    def test_exchange_default(self):
        result = self.kex.exchange()
        assert isinstance(result, KeyExchangeResult)
        assert result.algorithm == "ml-kem"
        assert result.security_level == 3
        assert result.qubits == 256

    def test_exchange_x25519(self):
        result = self.kex.exchange(algorithm="x25519")
        assert result.algorithm == "x25519"

    def test_exchange_custom_params(self):
        result = self.kex.exchange(algorithm="ml-kem", security_level=5, qubits=512)
        assert result.security_level == 5
        assert result.qubits == 512

    def test_alice_bob_present(self):
        result = self.kex.exchange()
        assert "nonce" in result.alice
        assert "amplitude" in result.alice
        assert "public_key_hash" in result.alice
        assert "nonce" in result.bob
        assert "amplitude" in result.bob

    def test_shared_secret_present(self):
        result = self.kex.exchange()
        assert len(result.shared_secret) == 64

    def test_key_sizes_present(self):
        result = self.kex.exchange()
        assert "public_key_bytes" in result.key_sizes
        assert "secret_key_bytes" in result.key_sizes

    def test_quantum_resistant_ml_kem(self):
        result = self.kex.exchange(algorithm="ml-kem")
        assert result.quantum_resistant is True

    def test_different_runs_different_nonces(self):
        r1 = self.kex.exchange()
        r2 = self.kex.exchange()
        assert r1.alice["nonce"] != r2.alice["nonce"]

    def test_to_dict(self):
        result = self.kex.exchange()
        d = result.to_dict()
        assert "algorithm" in d
        assert "alice" in d
        assert "shared_secret" in d


# ─── DigitalSignature Tests ──────────────────────────────────────────────────

class TestDigitalSignature:

    def setup_method(self):
        self.sig = DigitalSignature()

    def test_sign_default(self):
        result = self.sig.sign()
        assert isinstance(result, SignatureResult)
        assert result.algorithm == "ml-dsa"
        assert result.action == "sign"
        assert result.verified is True

    def test_sign_custom_message(self):
        result = self.sig.sign(message="Hello World")
        assert "Hello World" in result.message

    def test_sign_slh_dsa(self):
        result = self.sig.sign(algorithm="slh-dsa")
        assert result.algorithm == "slh-dsa"

    def test_verify_correct_signature(self):
        """Verify with correct signature passes."""
        sign_result = self.sig.sign(message="Test message")
        verify_result = self.sig.verify(
            message="Test message",
            signature=sign_result.signature,
            timestamp=sign_result.timestamp,
        )
        assert verify_result.verified is True

    def test_verify_wrong_signature(self):
        """Verify with wrong signature fails."""
        verify_result = self.sig.verify(
            message="Test message",
            signature="0" * 64,
        )
        assert verify_result.verified is False

    def test_signature_is_sha256(self):
        result = self.sig.sign()
        assert len(result.signature) == 64

    def test_message_hash_present(self):
        result = self.sig.sign()
        assert len(result.message_hash) == 64

    def test_amplitude_in_range(self):
        result = self.sig.sign()
        assert 0.0 <= result.amplitude <= 1.0

    def test_quantum_resistant(self):
        result = self.sig.sign()
        assert result.quantum_resistant is True

    def test_signature_size_ml_dsa(self):
        result = self.sig.sign(algorithm="ml-dsa", level=3)
        assert result.signature_size_bytes == 3293

    def test_signature_size_slh_dsa(self):
        result = self.sig.sign(algorithm="slh-dsa", level=3)
        assert result.signature_size_bytes == 16224

    def test_timestamp_present(self):
        result = self.sig.sign()
        assert result.timestamp
        assert result.timestamp.isdigit()

    def test_elapsed_us_positive(self):
        result = self.sig.sign()
        assert result.elapsed_us > 0

    def test_to_dict(self):
        result = self.sig.sign()
        d = result.to_dict()
        assert "algorithm" in d
        assert "signature" in d
        assert "verified" in d
        assert "quantum_resistant" in d


# ─── _compute_amplitude Tests (canonical delegation) ────────────────────────

class TestComputeAmplitude:
    """Test the shared _compute_amplitude helper after canonical delegation."""

    def test_regime_I(self):
        """N <= 53: exact regime."""
        P = _compute_amplitude(10)
        assert 0.0 <= P <= 1.0

    def test_regime_II(self):
        """54 <= N <= 1023: log-scalar regime."""
        P = _compute_amplitude(256)
        assert 0.0 <= P <= 1.0

    def test_regime_III_no_crash(self):
        """N > 1023: must return 1.0 without ZeroDivisionError."""
        P = _compute_amplitude(2048)
        assert P == 1.0

    def test_regime_III_large_N(self):
        """Very large N returns 1.0."""
        for n in [1024, 4096, 10000]:
            P = _compute_amplitude(n)
            assert P == 1.0

    def test_offset_parameter(self):
        """Offset shifts the effective N."""
        P_no_offset = _compute_amplitude(100, offset=0)
        P_with_offset = _compute_amplitude(100, offset=50)
        # Both should be valid probabilities
        assert 0.0 <= P_no_offset <= 1.0
        assert 0.0 <= P_with_offset <= 1.0

    def test_offset_pushes_to_regime_III(self):
        """Offset can push N into Regime III."""
        P = _compute_amplitude(500, offset=1000)
        assert P == 1.0  # N=1500 > 1023 → Regime III

    def test_deterministic(self):
        """Same input produces same output."""
        assert _compute_amplitude(256) == _compute_amplitude(256)

    def test_boundary_regime_I_II(self):
        """N=53 is Regime I, N=54 is Regime II."""
        P_53 = _compute_amplitude(53)
        P_54 = _compute_amplitude(54)
        assert math.isfinite(P_53)
        assert math.isfinite(P_54)


# ─── KeyExchange Regime III Tests ────────────────────────────────────────────

class TestKeyExchangeRegimeIII:
    """KeyExchange with Regime III qubit counts (previously crashed)."""

    def setup_method(self):
        self.kex = KeyExchange()

    def test_exchange_regime_III(self):
        """Key exchange with N > 1023 must not crash."""
        result = self.kex.exchange(qubits=2048)
        assert isinstance(result, KeyExchangeResult)
        assert result.alice["amplitude"] == 1.0
        assert result.bob["amplitude"] == 1.0


# ─── DigitalSignature Regime III Tests ───────────────────────────────────────

class TestDigitalSignatureRegimeIII:
    """DigitalSignature with Regime III qubit counts (previously crashed)."""

    def setup_method(self):
        self.sig = DigitalSignature()

    def test_sign_regime_III(self):
        """Sign with N > 1023 must not crash."""
        result = self.sig.sign(qubits=2048)
        assert isinstance(result, SignatureResult)
        assert result.amplitude == 1.0
