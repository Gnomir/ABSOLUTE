# -*- coding: utf-8 -*-
"""
Tests for Python SDK CryptographyModule

Validates:
- CryptographyModule methods construct correct API payloads
- Result models parse correctly
- Client.cryptography property is accessible
"""

import json
import pytest
from unittest.mock import MagicMock

from absolute_sdk import AbsoluteClient
from absolute_sdk.modules import CryptographyModule
from absolute_sdk.models import (
    NISTFIPSResult,
    CertVerifyResult,
    CryptoPUFResult,
    CryptoFingerprintResult,
    KeyExchangeResult,
    CryptoSignatureResult,
)


@pytest.fixture
def mock_transport():
    """Create a mock transport that returns controlled responses."""
    transport = MagicMock()
    transport.post = MagicMock()
    transport.get = MagicMock()
    return transport


@pytest.fixture
def crypto_module(mock_transport):
    return CryptographyModule(mock_transport)


class TestCryptographyModuleInit:
    """Test module initialization via client."""

    def test_client_has_cryptography(self):
        """AbsoluteClient has cryptography property."""
        client = AbsoluteClient(api_url="http://localhost:8000", license_key="test")
        assert hasattr(client, "cryptography")
        assert isinstance(client.cryptography, CryptographyModule)


class TestNISTFipsAnalysis:
    """Test nist_fips_analysis method."""

    def test_default_params(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {
            "module": "NIST Post-Quantum Cryptography Standards",
            "standards": {"FIPS 203": {"name": "ML-KEM"}},
            "amplitude_context": {"N": 256, "P": 0.999},
        }
        result = crypto_module.nist_fips_analysis()
        mock_transport.post.assert_called_once()
        call_args = mock_transport.post.call_args
        assert call_args[0][0] == "/api/v1/crypto/nist-fips"

    def test_custom_params(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"standards": {}}
        crypto_module.nist_fips_analysis(standard="FIPS 203", qubits=512)
        call_args = mock_transport.post.call_args
        payload = call_args[0][1]
        assert payload["standard"] == "FIPS 203"
        assert payload["qubits"] == 512


class TestCertVerify:
    """Test cert_verify method."""

    def test_default_cert_type(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"cert_type": "quality", "verification_ok": True}
        crypto_module.cert_verify()
        call_args = mock_transport.post.call_args
        assert call_args[0][0] == "/api/v1/crypto/cert-verify"
        assert call_args[0][1]["cert_type"] == "quality"

    def test_sentinel_cert(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"cert_type": "sentinel"}
        crypto_module.cert_verify(cert_type="sentinel")
        payload = mock_transport.post.call_args[0][1]
        assert payload["cert_type"] == "sentinel"


class TestPUFGenerate:
    """Test puf_generate method."""

    def test_default_params(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"chip_id": "stm32h743", "puf_map": []}
        crypto_module.puf_generate()
        call_args = mock_transport.post.call_args
        assert call_args[0][0] == "/api/v1/crypto/puf"
        payload = call_args[0][1]
        assert payload["seed"] == "DEADBEEF"
        assert payload["chip_id"] == "stm32h743"
        assert payload["count"] == 8


class TestFingerprintCompute:
    """Test fingerprint_compute method."""

    def test_default_params(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"sentinel": "math-invariant", "paper": 14}
        crypto_module.fingerprint_compute()
        call_args = mock_transport.post.call_args
        assert call_args[0][0] == "/api/v1/crypto/fingerprint"


class TestKeyExchange:
    """Test key_exchange method."""

    def test_default_params(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"algorithm": "ml-kem", "shared_secret": "abc"}
        crypto_module.key_exchange()
        call_args = mock_transport.post.call_args
        assert call_args[0][0] == "/api/v1/crypto/key-exchange"
        payload = call_args[0][1]
        assert payload["algorithm"] == "ml-kem"
        assert payload["security_level"] == 3


class TestSignatureSign:
    """Test signature_sign method."""

    def test_sign(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"signature": "abc123", "verified": True}
        crypto_module.signature_sign(message="Test")
        call_args = mock_transport.post.call_args
        assert call_args[0][0] == "/api/v1/crypto/signature"
        payload = call_args[0][1]
        assert payload["action"] == "sign"
        assert payload["message"] == "Test"


class TestSignatureVerify:
    """Test signature_verify method."""

    def test_verify(self, crypto_module, mock_transport):
        mock_transport.post.return_value = {"signature": "abc", "verified": False}
        crypto_module.signature_verify(
            message="Test", signature="abc", algorithm="ml-dsa"
        )
        call_args = mock_transport.post.call_args
        payload = call_args[0][1]
        assert payload["action"] == "verify"
        assert payload["signature"] == "abc"


class TestStatus:
    """Test status method."""

    def test_status(self, crypto_module, mock_transport):
        mock_transport.get.return_value = {"module": "cryptography"}
        result = crypto_module.status()
        mock_transport.get.assert_called_once_with("/api/v1/crypto/status")


class TestCryptoModels:
    """Test crypto result models."""

    def test_nistfips_result_from_dict(self):
        d = {"module": "NIST", "analysis_mode": "all", "standards": {}, "amplitude_context": {}}
        result = NISTFIPSResult.from_dict(d)
        assert result.module == "NIST"

    def test_cert_verify_result_from_dict(self):
        d = {"cert_type": "quality", "verification_ok": True, "layers": 3}
        result = CertVerifyResult.from_dict(d)
        assert result.cert_type == "quality"

    def test_puf_result_from_dict(self):
        d = {"chip_id": "test", "seed": "ABCD", "puf_map": []}
        result = CryptoPUFResult.from_dict(d)
        assert result.chip_id == "test"

    def test_fingerprint_result_from_dict(self):
        d = {"sentinel": "shor", "paper": 20, "fingerprint": "abc"}
        result = CryptoFingerprintResult.from_dict(d)
        assert result.sentinel == "shor"

    def test_key_exchange_result_from_dict(self):
        d = {"algorithm": "ml-kem", "shared_secret": "abc", "alice": {}, "bob": {}}
        result = KeyExchangeResult.from_dict(d)
        assert result.algorithm == "ml-kem"

    def test_signature_result_from_dict(self):
        d = {"algorithm": "ml-dsa", "signature": "abc", "verified": True}
        result = CryptoSignatureResult.from_dict(d)
        assert result.verified is True
