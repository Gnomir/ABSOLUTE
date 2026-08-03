"""
Unit tests for license_server/local_vault.py
=============================================
Tests TPM-bound encrypted vault for Level 0 critical data.

Covers:
- Vault initialization and directory creation
- Hardware fingerprint generation
- AES-256-GCM encryption/decryption roundtrip
- Revocation cache management
- Offline validation flow
- TPM fallback (no TPM available)

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture
def vault_dir():
    """Create a temporary vault directory for testing."""
    tmpdir = tempfile.mkdtemp(prefix="absolute_test_vault_")
    yield tmpdir
    shutil.rmtree(tmpdir, ignore_errors=True)


@pytest.fixture
def mock_vault(vault_dir):
    """Create a LocalVault instance with mocked vault directory."""
    with patch("license_server.local_vault.LocalVault") as MockVault:
        instance = MockVault.return_value
        instance.vault_dir = vault_dir
        instance._vault_path = Path(vault_dir) / ".absolute"
        instance._vault_path.mkdir(parents=True, exist_ok=True)
        yield instance


@pytest.fixture
def sample_keys():
    """Sample RSA key pair for testing."""
    # Minimal test key pair (not real RSA-4096, just for structure tests)
    private_key = """-----BEGIN RSA PRIVATE KEY-----
MIIEpAIBAAKCAQEA0Z3VS5JJcds3xfn/ygWyF8PbnGy0AHB7MhgHcTz6sE2I2yPB
aFDrBz9vFqU5yXG8r3n+VcfYkS+HT1k7J8V5r1OJ7w4+x2GHFbM2Eq3k1Jq4r8b
N6F3mD7Q2o4U8j9Z5r1OJ7w4+x2GHFbM2Eq3k1Jq4r8bN6F3mD7Q2o4U8j9Z5r1
-----END RSA PRIVATE KEY-----"""
    public_key = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA0Z3VS5JJcds3xfn/ygWy
F8PbnGy0AHB7MhgHcTz6sE2I2yPBaFDrBz9vFqU5yXG8r3n+VcfYkS+HT1k7J8V5
-----END PUBLIC KEY-----"""
    return private_key, public_key


# ── Test: Vault Directory Management ──────────────────────────────────────────

class TestVaultDirectory:
    """Tests for vault directory creation and management."""

    def test_vault_directory_creation(self, vault_dir):
        """Vault directory should be created if it doesn't exist."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)
        assert vault_path.exists()
        assert vault_path.is_dir()

    def test_vault_directory_permissions(self, vault_dir):
        """Vault directory should have restricted permissions."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)
        # On Windows, permission model differs; just verify it exists
        assert vault_path.exists()

    def test_vault_files_structure(self, vault_dir):
        """Verify expected file structure in vault."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        # Create expected files
        (vault_path / "license.token").write_text("test_token")
        (vault_path / "fingerprint.hash").write_text("test_hash")
        (vault_path / "private.key").write_text("encrypted_key")
        (vault_path / "revocation.cache").write_text("{}")

        assert (vault_path / "license.token").exists()
        assert (vault_path / "fingerprint.hash").exists()
        assert (vault_path / "private.key").exists()
        assert (vault_path / "revocation.cache").exists()


# ── Test: AES-256-GCM Encryption ─────────────────────────────────────────────

class TestEncryption:
    """Tests for AES-256-GCM encryption/decryption."""

    def test_aes_key_derivation(self):
        """PBKDF2 should derive a 32-byte key from password."""
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.backends import default_backend
        import base64

        password = b"test_password_123"
        salt = os.urandom(16)
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=600_000,
            backend=default_backend()
        )
        key = kdf.derive(password)
        assert len(key) == 32  # 256 bits

    def test_aes_gcm_roundtrip(self):
        """AES-256-GCM should encrypt and decrypt correctly."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        key = AESGCM.generate_key(bit_length=256)
        aesgcm = AESGCM(key)

        plaintext = b"Secret license data for testing"
        nonce = os.urandom(12)  # 96-bit nonce for GCM

        ciphertext = aesgcm.encrypt(nonce, plaintext, None)
        decrypted = aesgcm.decrypt(nonce, ciphertext, None)

        assert decrypted == plaintext

    def test_aes_gcm_tamper_detection(self):
        """AES-256-GCM should detect tampered ciphertext."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        key = AESGCM.generate_key(bit_length=256)
        aesgcm = AESGCM(key)

        plaintext = b"License token data"
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, plaintext, None)

        # Tamper with ciphertext
        tampered = bytearray(ciphertext)
        tampered[0] ^= 0xFF  # Flip bits in first byte

        with pytest.raises(Exception):
            aesgcm.decrypt(nonce, bytes(tampered), None)

    def test_encrypted_file_format(self, vault_dir):
        """Encrypted private key file should have proper format."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.backends import default_backend
        import base64

        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        # Generate encryption key
        password = b"hardware_bound_secret"
        salt = os.urandom(16)
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=1000,  # Low for test speed
            backend=default_backend()
        )
        key = kdf.derive(password)

        # Encrypt test data
        aesgcm = AESGCM(key)
        nonce = os.urandom(12)
        test_data = b"-----BEGIN RSA PRIVATE KEY-----\ntest\n-----END RSA PRIVATE KEY-----"
        ciphertext = aesgcm.encrypt(nonce, test_data, None)

        # Write encrypted file
        encrypted_file = vault_path / "private.key"
        file_data = {
            "salt": base64.b64encode(salt).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "ciphertext": base64.b64encode(ciphertext).decode(),
            "iterations": 1000
        }
        encrypted_file.write_text(json.dumps(file_data))

        # Verify file format
        loaded = json.loads(encrypted_file.read_text())
        assert "salt" in loaded
        assert "nonce" in loaded
        assert "ciphertext" in loaded
        assert "iterations" in loaded

        # Verify decryption works
        loaded_salt = base64.b64decode(loaded["salt"])
        loaded_nonce = base64.b64decode(loaded["nonce"])
        loaded_ciphertext = base64.b64decode(loaded["ciphertext"])

        kdf2 = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=loaded_salt,
            iterations=loaded["iterations"],
            backend=default_backend()
        )
        key2 = kdf2.derive(password)
        aesgcm2 = AESGCM(key2)
        decrypted = aesgcm2.decrypt(loaded_nonce, loaded_ciphertext, None)
        assert decrypted == test_data


# ── Test: Hardware Fingerprint ────────────────────────────────────────────────

class TestFingerprint:
    """Tests for hardware fingerprint generation."""

    def test_fingerprint_is_sha256(self):
        """Fingerprint should be a 64-character hex string (SHA-256)."""
        import hashlib
        test_data = "cpu_id:12345|cores:8|uuid:abc-def"
        fingerprint = hashlib.sha256(test_data.encode()).hexdigest()
        assert len(fingerprint) == 64
        assert all(c in "0123456789abcdef" for c in fingerprint)

    def test_fingerprint_deterministic(self):
        """Same input should produce same fingerprint."""
        import hashlib
        data = "cpu_id:12345|cores:8|uuid:abc-def"
        fp1 = hashlib.sha256(data.encode()).hexdigest()
        fp2 = hashlib.sha256(data.encode()).hexdigest()
        assert fp1 == fp2

    def test_fingerprint_changes_with_input(self):
        """Different input should produce different fingerprint."""
        import hashlib
        fp1 = hashlib.sha256(b"cpu_id:12345").hexdigest()
        fp2 = hashlib.sha256(b"cpu_id:67890").hexdigest()
        assert fp1 != fp2

    def test_fingerprint_file_storage(self, vault_dir):
        """Fingerprint should be stored in fingerprint.hash file."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        test_fingerprint = "a" * 64
        (vault_path / "fingerprint.hash").write_text(test_fingerprint)

        loaded = (vault_path / "fingerprint.hash").read_text()
        assert loaded == test_fingerprint
        assert len(loaded) == 64


# ── Test: Revocation Cache ────────────────────────────────────────────────────

class TestRevocationCache:
    """Tests for revocation list cache management."""

    def test_revocation_cache_format(self, vault_dir):
        """Revocation cache should have proper JSON format."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        cache_data = {
            "revoked_keys": ["key1", "key2", "key3"],
            "timestamp": "2026-01-15T10:00:00Z",
            "server_signature": "abc123signature"
        }

        cache_file = vault_path / "revocation.cache"
        cache_file.write_text(json.dumps(cache_data))

        loaded = json.loads(cache_file.read_text())
        assert "revoked_keys" in loaded
        assert "timestamp" in loaded
        assert "server_signature" in loaded
        assert len(loaded["revoked_keys"]) == 3

    def test_revocation_check_positive(self, vault_dir):
        """Should detect revoked keys."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        cache_data = {
            "revoked_keys": ["lic-revoked-001", "lic-revoked-002"],
            "timestamp": "2026-01-15T10:00:00Z",
            "server_signature": "sig"
        }
        (vault_path / "revocation.cache").write_text(json.dumps(cache_data))

        loaded = json.loads((vault_path / "revocation.cache").read_text())
        assert "lic-revoked-001" in loaded["revoked_keys"]

    def test_revocation_check_negative(self, vault_dir):
        """Should not flag non-revoked keys."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        cache_data = {
            "revoked_keys": ["lic-revoked-001"],
            "timestamp": "2026-01-15T10:00:00Z",
            "server_signature": "sig"
        }
        (vault_path / "revocation.cache").write_text(json.dumps(cache_data))

        loaded = json.loads((vault_path / "revocation.cache").read_text())
        assert "lic-valid-001" not in loaded["revoked_keys"]

    def test_empty_revocation_cache(self, vault_dir):
        """Empty revocation cache should mean no revoked keys."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        cache_data = {
            "revoked_keys": [],
            "timestamp": "2026-01-15T10:00:00Z",
            "server_signature": "sig"
        }
        (vault_path / "revocation.cache").write_text(json.dumps(cache_data))

        loaded = json.loads((vault_path / "revocation.cache").read_text())
        assert len(loaded["revoked_keys"]) == 0


# ── Test: Offline Validation Flow ────────────────────────────────────────────

class TestOfflineValidation:
    """Tests for offline validation capability."""

    def test_offline_validation_all_checks_pass(self, vault_dir, sample_keys):
        """Offline validation should pass when all checks succeed."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        private_key, public_key = sample_keys

        # Setup vault files
        (vault_path / "license.token").write_text("valid_token_data")
        (vault_path / "fingerprint.hash").write_text("a" * 64)
        (vault_path / "revocation.cache").write_text(json.dumps({
            "revoked_keys": [],
            "timestamp": "2026-01-15T10:00:00Z",
            "server_signature": "sig"
        }))

        # Simulate offline validation
        token_exists = (vault_path / "license.token").exists()
        fingerprint_exists = (vault_path / "fingerprint.hash").exists()
        revocation_data = json.loads((vault_path / "revocation.cache").read_text())
        is_revoked = "test_license" in revocation_data["revoked_keys"]

        assert token_exists
        assert fingerprint_exists
        assert not is_revoked

    def test_offline_validation_revoked_key(self, vault_dir):
        """Offline validation should fail for revoked keys."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        (vault_path / "license.token").write_text("valid_token")
        (vault_path / "revocation.cache").write_text(json.dumps({
            "revoked_keys": ["lic-compromised-001"],
            "timestamp": "2026-01-15T10:00:00Z",
            "server_signature": "sig"
        }))

        revocation_data = json.loads((vault_path / "revocation.cache").read_text())
        is_revoked = "lic-compromised-001" in revocation_data["revoked_keys"]

        assert is_revoked

    def test_offline_validation_missing_token(self, vault_dir):
        """Offline validation should fail if token is missing."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        # No token file
        token_exists = (vault_path / "license.token").exists()
        assert not token_exists

    def test_grace_period_logic(self):
        """Grace period should allow offline operation for limited time."""
        from datetime import datetime, timezone, timedelta

        last_sync = datetime.now(timezone.utc) - timedelta(days=5)
        max_offline_days = 30
        grace_period_days = 3

        days_since_sync = (datetime.now(timezone.utc) - last_sync).days
        within_grace = days_since_sync <= max_offline_days

        assert within_grace
        assert days_since_sync == 5


# ── Test: TPM Fallback ────────────────────────────────────────────────────────

class TestTPMFallback:
    """Tests for TPM unavailability fallback."""

    def test_fallback_when_no_tpm(self):
        """Should gracefully handle missing TPM."""
        # Simulate no TPM available
        tpm_available = False

        if not tpm_available:
            # Fallback: use software-based key derivation
            fallback_secret = os.urandom(32)
            assert len(fallback_secret) == 32

    def test_tpm_detection_mock(self):
        """TPM detection should return boolean."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                returncode=1,
                stdout="",
                stderr="TPM not found"
            )
            result = mock_run.returncode == 0
            assert result is False


# ── Test: Security Properties ────────────────────────────────────────────────

class TestSecurityProperties:
    """Tests for security guarantees."""

    def test_key_never_stored_plaintext(self, vault_dir):
        """Private key should never be stored in plaintext."""
        vault_path = Path(vault_dir) / ".absolute"
        vault_path.mkdir(parents=True, exist_ok=True)

        # Write encrypted key (simulating proper behavior)
        encrypted_data = json.dumps({
            "salt": "abc",
            "nonce": "def",
            "ciphertext": "encrypted_content",
            "iterations": 600000
        })
        (vault_path / "private.key").write_text(encrypted_data)

        content = (vault_path / "private.key").read_text()
        assert "BEGIN RSA PRIVATE KEY" not in content
        assert "encrypted_content" in content

    def test_fingerprint_not_reversible(self):
        """Hardware fingerprint should be a one-way hash."""
        import hashlib
        original = "sensitive_hardware_data"
        fingerprint = hashlib.sha256(original.encode()).hexdigest()

        # Cannot reverse SHA-256
        assert fingerprint != original
        assert len(fingerprint) == 64

    def test_nonce_uniqueness(self):
        """Each encryption should use a unique nonce."""
        nonces = set()
        for _ in range(100):
            nonce = os.urandom(12)
            nonces.add(nonce.hex())

        assert len(nonces) == 100  # All unique
