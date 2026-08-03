"""
Security Audit Tests — verify zero-trust implementation.
Tests HMAC, nonce, Lamport clock, and thread safety.
"""

import sys
import time
import threading
import types
import pytest

# Mock numpy
_np = types.ModuleType("numpy")
if "numpy" not in sys.modules:
    sys.modules["numpy"] = _np


class TestSecurityAudit:
    """Security audit tests for zero-trust module."""

    def test_hmac_generation(self):
        """Test HMAC signature generation."""
        from military.security.zero_trust import sign_request
        hw_key = b"test_key_32_bytes_long_for_hmac!"
        hw_fingerprint = "AABBCCDDEEFF0011"
        body = b"test body"
        lamport_seq = 1
        
        nonce, sig = sign_request(hw_key, hw_fingerprint, body, lamport_seq)
        
        assert isinstance(nonce, str)
        assert len(nonce) == 32  # 16 bytes hex
        assert isinstance(sig, str)
        assert len(sig) == 64  # SHA256 hex

    def test_hmac_verification(self):
        """Test HMAC verification succeeds with correct signature."""
        from military.security.zero_trust import sign_request, verify_request
        hw_key = b"test_key_32_bytes_long_for_hmac!"
        hw_fingerprint = "AABBCCDDEEFF0011"
        body = b"test body"
        lamport_seq = 1
        
        nonce, sig = sign_request(hw_key, hw_fingerprint, body, lamport_seq)
        result = verify_request(hw_key, hw_fingerprint, body, lamport_seq, nonce, sig)
        
        assert result is True

    def test_hmac_verification_failure(self):
        """Test HMAC verification fails with wrong key."""
        from military.security.zero_trust import sign_request, verify_request, ZeroTrustError
        hw_key = b"test_key_32_bytes_long_for_hmac!"
        wrong_key = b"wrong_key_32_bytes_long_for_hmac!"
        hw_fingerprint = "AABBCCDDEEFF0011"
        body = b"test body"
        lamport_seq = 1
        
        nonce, sig = sign_request(hw_key, hw_fingerprint, body, lamport_seq)
        
        with pytest.raises(ZeroTrustError):
            verify_request(wrong_key, hw_fingerprint, body, lamport_seq, nonce, sig)

    def test_replay_protection(self):
        """Test nonce replay protection."""
        from military.security.zero_trust import sign_request, verify_request, ZeroTrustError
        hw_key = b"test_key_32_bytes_long_for_hmac!"
        hw_fingerprint = "AABBCCDDEEFF0011"
        body = b"test body"
        lamport_seq = 1
        
        nonce, sig = sign_request(hw_key, hw_fingerprint, body, lamport_seq)
        
        # First verification succeeds
        verify_request(hw_key, hw_fingerprint, body, lamport_seq, nonce, sig)
        
        # Second verification with same nonce should fail
        with pytest.raises(ZeroTrustError, match="Replay detected"):
            verify_request(hw_key, hw_fingerprint, body, lamport_seq, nonce, sig)

    def test_thread_safety(self):
        """Test thread-safe nonce operations."""
        from military.security.zero_trust import sign_request, verify_request
        
        hw_key = b"test_key_32_bytes_long_for_hmac!"
        hw_fingerprint = "AABBCCDDEEFF0011"
        body = b"test body"
        
        errors = []
        
        def worker(worker_id):
            try:
                for i in range(10):
                    nonce, sig = sign_request(hw_key, hw_fingerprint, body, worker_id + i)
                    verify_request(hw_key, hw_fingerprint, body, worker_id + i, nonce, sig)
            except Exception as e:
                errors.append(str(e))
        
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(errors) == 0
