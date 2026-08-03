# -*- coding: utf-8 -*-
"""
Tests for core/crypto_cert.py — CertificateChainVerifier

Validates:
- SHA-256 hash chain building and verification
- Three certificate types: quality, sentinel, firmware
- Custom chain verification
- Fingerprint generation
"""

import pytest
from core.crypto_cert import CertificateChainVerifier, CertVerifyResult, ChainEntry


class TestChainEntry:
    """Test ChainEntry dataclass."""

    def test_to_dict(self):
        entry = ChainEntry(layer="TestLayer", hash="abc123", index=0)
        d = entry.to_dict()
        assert d == {"layer": "TestLayer", "hash": "abc123", "index": 0}


class TestCertVerifyResult:
    """Test CertVerifyResult dataclass."""

    def test_to_dict(self):
        result = CertVerifyResult(
            cert_type="quality",
            layers=3,
            chain_fingerprint="fp123",
            verification_ok=True,
            elapsed_us=42.5,
        )
        d = result.to_dict()
        assert d["cert_type"] == "quality"
        assert d["layers"] == 3
        assert d["verification_ok"] is True
        assert d["elapsed_us"] == 42.5
        assert d["hash_algorithm"] == "SHA-256"


class TestCertificateChainVerifier:
    """Test CertificateChainVerifier class."""

    def setup_method(self):
        self.verifier = CertificateChainVerifier()

    def test_verify_quality(self):
        """Verify quality certificate chain (3 layers)."""
        result = self.verifier.verify("quality")
        assert isinstance(result, CertVerifyResult)
        assert result.cert_type == "quality"
        assert result.layers == 3
        assert result.verification_ok is True
        assert result.hash_algorithm == "SHA-256"
        assert len(result.chain) == 3

    def test_verify_sentinel(self):
        """Verify sentinel certificate chain (7 layers)."""
        result = self.verifier.verify("sentinel")
        assert result.cert_type == "sentinel"
        assert result.layers == 7
        assert result.verification_ok is True
        assert len(result.chain) == 7

    def test_verify_firmware(self):
        """Verify firmware certificate chain (7 layers)."""
        result = self.verifier.verify("firmware")
        assert result.cert_type == "firmware"
        assert result.layers == 7
        assert result.verification_ok is True

    def test_verify_invalid_type(self):
        """Raises ValueError for unknown cert type."""
        with pytest.raises(ValueError, match="Unknown cert type"):
            self.verifier.verify("nonexistent")

    def test_chain_fingerprint_deterministic(self):
        """Same cert type produces same fingerprint."""
        fp1 = self.verifier.verify("quality").chain_fingerprint
        fp2 = self.verifier.verify("quality").chain_fingerprint
        assert fp1 == fp2

    def test_different_types_different_fingerprints(self):
        """Different cert types produce different fingerprints."""
        fp_quality = self.verifier.verify("quality").chain_fingerprint
        fp_sentinel = self.verifier.verify("sentinel").chain_fingerprint
        assert fp_quality != fp_sentinel

    def test_chain_entries_sequential(self):
        """Chain entries have sequential indices."""
        result = self.verifier.verify("sentinel")
        for i, entry in enumerate(result.chain):
            assert entry["index"] == i

    def test_chain_hash_format(self):
        """Chain hashes are 64-char hex (SHA-256)."""
        result = self.verifier.verify("quality")
        for entry in result.chain:
            assert len(entry["hash"]) == 64
            assert all(c in "0123456789abcdef" for c in entry["hash"])

    def test_verify_custom_chain(self):
        """Verify a custom chain."""
        layers = ["Step1", "Step2", "Step3"]
        result = self.verifier.verify_custom("my_chain", layers)
        assert result.cert_type == "my_chain"
        assert result.layers == 3
        assert result.verification_ok is True

    def test_get_fingerprint(self):
        """Get fingerprint without full result."""
        fp = self.verifier.get_fingerprint("quality")
        assert len(fp) == 64
        assert all(c in "0123456789abcdef" for c in fp)

    def test_get_chain_types(self):
        """Get available chain types."""
        types = self.verifier.get_chain_types()
        assert "quality" in types
        assert "sentinel" in types
        assert "firmware" in types
        assert len(types) == 3

    def test_get_chain_layers(self):
        """Get layers for a cert type."""
        layers = self.verifier.get_chain_layers("quality")
        assert len(layers) == 3
        assert "O(1) Engine" in layers

    def test_get_chain_layers_invalid(self):
        """Raises ValueError for invalid cert type."""
        with pytest.raises(ValueError):
            self.verifier.get_chain_layers("nonexistent")

    def test_elapsed_us_positive(self):
        """Elapsed time is positive."""
        result = self.verifier.verify("quality")
        assert result.elapsed_us > 0
