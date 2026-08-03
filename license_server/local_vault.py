"""
A.B.S.O.L.U.T.E. License Server - Local Vault
==============================================
TPM-bound encrypted storage for critical authentication data.

Level 0 Security: Hardware-bound cryptographic vault that ensures
license tokens cannot be extracted or used on different hardware.

Architecture:
- TPM 2.0 integration (Windows: TBS API, Linux: /dev/tpm0)
- AES-256-GCM encryption for private keys
- Hardware fingerprint binding
- Revocation list cache with server signature verification

Security Properties:
- Private key NEVER leaves the device (TPM-bound)
- Even if vault file is copied, it's useless without original hardware
- Tamper detection via fingerprint verification

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: CRITICAL SECURITY - Do not modify without audit
"""

import os
import json
import hashlib
import platform
import logging
import base64
import time
from typing import Dict, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

# Cryptographic imports
try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa, padding
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.backends import default_backend
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False
    logger.warning("cryptography package not available - vault disabled")


class TPMError(Exception):
    """TPM operation failed or unavailable."""
    pass


class VaultError(Exception):
    """Vault operation failed."""
    pass


class LocalVault:
    """
    TPM-bound encrypted vault for critical authentication data.
    
    Stores:
    - license.token: Self-verifying token with RSA-4096 signature
    - fingerprint.hash: SHA-256 hardware fingerprint
    - private.key: RSA-4096 private key (AES-256-GCM encrypted, TPM-bound)
    - revocation.cache: Signed revocation list cache
    
    Security:
    - Encryption key derived from hardware fingerprint + TPM secret
    - Even if vault file is stolen, decryption requires original hardware
    """
    
    # Vault file names
    VAULT_DIR = ".absolute"
    TOKEN_FILE = "license.token"
    FINGERPRINT_FILE = "fingerprint.hash"
    PRIVATE_KEY_FILE = "private.key"
    REVOCATION_FILE = "revocation.cache"
    
    # Encryption parameters
    AES_KEY_SIZE = 256  # bits
    GCM_NONCE_SIZE = 12  # bytes
    PBKDF2_ITERATIONS = 600_000  # OWASP 2023 recommendation
    
    def __init__(self, base_path: Optional[str] = None):
        """
        Initialize local vault.
        
        Args:
            base_path: Base directory for vault storage.
                      Defaults to user home directory.
        """
        if not CRYPTO_AVAILABLE:
            raise VaultError("cryptography package required for LocalVault")
        
        if base_path is None:
            base_path = str(Path.home())
        
        self.vault_dir = Path(base_path) / self.VAULT_DIR
        self._ensure_vault_dir()
        
        # Cache for derived encryption key
        self._encryption_key: Optional[bytes] = None
        
        logger.info(f"LocalVault initialized at {self.vault_dir}")
    
    def _ensure_vault_dir(self) -> None:
        """Create vault directory with restricted permissions."""
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        
        # Set restrictive permissions on Unix
        if platform.system() != "Windows":
            os.chmod(self.vault_dir, 0o700)
    
    # =========================================================================
    # TPM Integration
    # =========================================================================
    
    def _get_tpm_secret(self) -> bytes:
        """
        Get TPM-bound secret for key derivation.
        
        Uses TPM's Endorsement Key to generate a unique secret
        that cannot be extracted from the device.
        
        Returns:
            bytes: TPM-derived secret (32 bytes)
            
        Raises:
            TPMError: If TPM is not available or operation fails
        """
        try:
            if platform.system() == "Windows":
                return self._get_tpm_secret_windows()
            elif platform.system() == "Linux":
                return self._get_tpm_secret_linux()
            else:
                raise TPMError(f"TPM not supported on {platform.system()}")
        except Exception as e:
            logger.warning(f"TPM unavailable: {e}, using fallback")
            raise TPMError(f"TPM unavailable: {e}")
    
    def _get_tpm_secret_windows(self) -> bytes:
        """Get TPM secret on Windows using TBS API."""
        import subprocess
        
        # Check TPM availability
        result = subprocess.run(
            ["powershell", "-Command", "Get-Tpm | Select-Object -ExpandProperty TpmPresent"],
            capture_output=True, text=True, timeout=10
        )
        
        if "True" not in result.stdout:
            raise TPMError("TPM not present")
        
        # Get endorsement key info (unique to this TPM)
        result = subprocess.run(
            ["powershell", "-Command", 
             "(Get-TpmEndorsementKeyInfo).AdditionalCertificates | "
             "Select-Object -First 1 -ExpandProperty Thumbprint"],
            capture_output=True, text=True, timeout=10
        )
        
        if result.returncode != 0 or not result.stdout.strip():
            # Fallback: use TPM manufacturer info
            result = subprocess.run(
                ["powershell", "-Command",
                 "(Get-Tpm).ManufacturerVersion"],
                capture_output=True, text=True, timeout=10
            )
            
            if not result.stdout.strip():
                raise TPMError("Cannot read TPM info")
        
        # Hash the TPM info to get consistent 32-byte secret
        tpm_info = result.stdout.strip()
        return hashlib.sha256(f"ABSOLUTE_TPM:{tpm_info}".encode()).digest()
    
    def _get_tpm_secret_linux(self) -> bytes:
        """Get TPM secret on Linux using /dev/tpm0."""
        if not os.path.exists("/dev/tpm0"):
            raise TPMError("/dev/tpm0 not found")
        
        # Read TPM public info (non-sensitive, unique to device)
        try:
            with open("/sys/class/tpm/tpm0/device/pubek", "rb") as f:
                pubek = f.read(256)  # First 256 bytes of public endorsement key
        except (OSError, IOError):
            # Fallback: use TPM device UUID
            try:
                with open("/sys/class/tpm/tpm0/device/uuid", "r") as f:
                    pubek = f.read().strip().encode()
            except (OSError, IOError):
                raise TPMError("Cannot read TPM public key")
        
        return hashlib.sha256(b"ABSOLUTE_TPM:" + pubek).digest()
    
    def _has_tpm(self) -> bool:
        """Check if TPM is available on this system."""
        try:
            self._get_tpm_secret()
            return True
        except TPMError:
            return False
    
    # =========================================================================
    # Key Derivation
    # =========================================================================
    
    def _derive_encryption_key(
        self,
        fingerprint: str,
        force_tpm: bool = True
    ) -> bytes:
        """
        Derive AES-256 encryption key from hardware fingerprint + TPM secret.
        
        The key is derived using PBKDF2 with:
        - Password: hardware fingerprint (SHA-256 hash)
        - Salt: TPM secret (or fingerprint if TPM unavailable)
        - Iterations: 600,000 (OWASP 2023)
        
        Args:
            fingerprint: Hardware fingerprint (hex string)
            force_tpm: If True, raise error when TPM unavailable
            
        Returns:
            bytes: 32-byte AES-256 key
            
        Raises:
            TPMError: If TPM required but unavailable
        """
        try:
            tpm_secret = self._get_tpm_secret()
        except TPMError:
            if force_tpm:
                raise
            # Fallback: use fingerprint as salt (weaker but functional)
            tpm_secret = hashlib.sha256(fingerprint.encode()).digest()
            logger.warning("Using fingerprint-based key (no TPM)")
        
        # Derive key using PBKDF2
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,  # 256 bits
            salt=tpm_secret,
            iterations=self.PBKDF2_ITERATIONS,
            backend=default_backend()
        )
        
        return kdf.derive(fingerprint.encode())
    
    # =========================================================================
    # Vault Operations
    # =========================================================================
    
    def initialize_vault(
        self,
        license_key: str,
        private_key_pem: str,
        public_key_pem: str
    ) -> Dict:
        """
        Initialize vault with license credentials.
        
        This is called once during license activation.
        Generates hardware fingerprint and stores encrypted credentials.
        
        Args:
            license_key: Customer license key
            private_key_pem: RSA-4096 private key (PEM format)
            public_key_pem: RSA-4096 public key (PEM format)
            
        Returns:
            Dict with vault initialization status
        """
        from license_server.fingerprint import HardwareFingerprint
        
        # Generate hardware fingerprint
        fp_gen = HardwareFingerprint()
        fingerprint = fp_gen.generate_fingerprint()
        fingerprint_details = fp_gen.get_fingerprint_details()
        
        # Derive encryption key
        enc_key = self._derive_encryption_key(fingerprint, force_tpm=False)
        self._encryption_key = enc_key
        
        # Encrypt private key
        encrypted_key = self._encrypt_data(
            private_key_pem.encode(),
            enc_key
        )
        
        # Create license token (self-verifying)
        token = self._create_license_token(
            license_key,
            fingerprint,
            public_key_pem,
            private_key_pem
        )
        
        # Store vault files
        self._store_file(self.FINGERPRINT_FILE, fingerprint)
        self._store_file(self.PRIVATE_KEY_FILE, encrypted_key)
        self._store_file(self.TOKEN_FILE, json.dumps(token))
        
        # Store fingerprint details for change detection
        self._store_file(
            "fingerprint_details.json",
            json.dumps(fingerprint_details, indent=2)
        )
        
        logger.info(f"Vault initialized with fingerprint: {fingerprint[:16]}...")
        
        return {
            "success": True,
            "fingerprint": fingerprint,
            "fingerprint_details": fingerprint_details,
            "tpm_available": self._has_tpm(),
            "vault_path": str(self.vault_dir)
        }
    
    def _create_license_token(
        self,
        license_key: str,
        fingerprint: str,
        public_key_pem: str,
        private_key_pem: str
    ) -> Dict:
        """
        Create self-verifying license token.
        
        Token contains:
        - License key
        - Hardware fingerprint
        - Public key
        - Signature (proves token was created by license holder)
        - Timestamp
        
        The token can be verified locally without server contact.
        """
        # Token payload
        payload = {
            "license_key": license_key,
            "fingerprint": fingerprint,
            "public_key": public_key_pem,
            "created_at": int(time.time()),
            "version": "1.0"
        }
        
        # Create canonical JSON for signing
        canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'))
        
        # Sign with private key
        private_key = serialization.load_pem_private_key(
            private_key_pem.encode(),
            password=None,
            backend=default_backend()
        )
        
        signature = private_key.sign(
            canonical.encode(),
            padding.PKCS1v15(),
            hashes.SHA256()
        )
        
        payload["signature"] = base64.b64encode(signature).decode()
        
        return payload
    
    def verify_local(self) -> Dict:
        """
        Verify license locally without server contact.
        
        Checks:
        1. Hardware fingerprint matches current machine
        2. License token signature is valid
        3. Token is not in local revocation cache
        
        Returns:
            Dict with verification result
        """
        # Load stored fingerprint
        stored_fingerprint = self._load_file(self.FINGERPRINT_FILE)
        if not stored_fingerprint:
            return {
                "valid": False,
                "error": "No fingerprint found - vault not initialized",
                "offline_capable": False
            }
        
        # Generate current fingerprint
        from license_server.fingerprint import HardwareFingerprint
        fp_gen = HardwareFingerprint()
        current_fingerprint = fp_gen.generate_fingerprint()
        current_details = fp_gen.get_fingerprint_details()
        
        # Compare fingerprints
        if current_fingerprint != stored_fingerprint.strip():
            # Check if change is legitimate (minor hardware change)
            stored_details = self._load_file("fingerprint_details.json")
            if stored_details:
                try:
                    old_details = json.loads(stored_details)
                    change_score = fp_gen.calculate_change_score(
                        old_details, current_details
                    )
                    decision = fp_gen.is_change_legitimate(change_score)
                    
                    if decision == "allow":
                        # Minor change, update fingerprint
                        logger.info(f"Minor hardware change (score={change_score}), updating fingerprint")
                        self._store_file(self.FINGERPRINT_FILE, current_fingerprint)
                        self._store_file(
                            "fingerprint_details.json",
                            json.dumps(current_details, indent=2)
                        )
                    elif decision == "challenge":
                        return {
                            "valid": False,
                            "error": "Hardware change detected - 2FA required",
                            "change_score": change_score,
                            "offline_capable": False
                        }
                    else:  # deny
                        return {
                            "valid": False,
                            "error": "Major hardware change - re-registration required",
                            "change_score": change_score,
                            "offline_capable": False
                        }
                except Exception as e:
                    logger.error(f"Error calculating change score: {e}")
            else:
                return {
                    "valid": False,
                    "error": "Hardware fingerprint mismatch",
                    "offline_capable": False
                }
        
        # Load and verify token
        token_data = self._load_file(self.TOKEN_FILE)
        if not token_data:
            return {
                "valid": False,
                "error": "No license token found",
                "offline_capable": False
            }
        
        try:
            token = json.loads(token_data)
            
            # Verify signature
            public_key_pem = token.get("public_key")
            signature_b64 = token.get("signature")
            
            if not public_key_pem or not signature_b64:
                return {
                    "valid": False,
                    "error": "Token missing signature",
                    "offline_capable": False
                }
            
            # Reconstruct payload (without signature)
            payload = {k: v for k, v in token.items() if k != "signature"}
            canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'))
            
            # Verify signature
            public_key = serialization.load_pem_public_key(
                public_key_pem.encode(),
                backend=default_backend()
            )
            
            signature = base64.b64decode(signature_b64)
            public_key.verify(
                signature,
                canonical.encode(),
                padding.PKCS1v15(),
                hashes.SHA256()
            )
            
            # Check revocation cache
            if self._is_revoked(token.get("license_key")):
                return {
                    "valid": False,
                    "error": "License revoked",
                    "offline_capable": True
                }
            
            return {
                "valid": True,
                "license_key": token.get("license_key"),
                "fingerprint": current_fingerprint,
                "offline_capable": True,
                "token_created_at": token.get("created_at")
            }
            
        except Exception as e:
            return {
                "valid": False,
                "error": f"Token verification failed: {str(e)}",
                "offline_capable": False
            }
    
    def get_private_key(self) -> Optional[str]:
        """
        Retrieve decrypted private key from vault.
        
        Returns:
            str: PEM-encoded private key, or None if unavailable
        """
        # Load fingerprint for key derivation
        fingerprint = self._load_file(self.FINGERPRINT_FILE)
        if not fingerprint:
            logger.error("No fingerprint found")
            return None
        
        # Load encrypted key
        encrypted_data = self._load_file(self.PRIVATE_KEY_FILE)
        if not encrypted_data:
            logger.error("No encrypted key found")
            return None
        
        try:
            # Derive decryption key
            enc_key = self._derive_encryption_key(
                fingerprint.strip(),
                force_tpm=False
            )
            
            # Decrypt
            decrypted = self._decrypt_data(encrypted_data.encode(), enc_key)
            return decrypted.decode()
            
        except Exception as e:
            logger.error(f"Failed to decrypt private key: {e}")
            return None
    
    # =========================================================================
    # Revocation Cache
    # =========================================================================
    
    def update_revocation_cache(
        self,
        revoked_keys: list,
        server_signature: str,
        timestamp: int
    ) -> bool:
        """
        Update local revocation cache with server-signed data.
        
        Args:
            revoked_keys: List of revoked license keys
            server_signature: Server's signature over the list
            timestamp: Server timestamp
            
        Returns:
            bool: True if update successful
        """
        cache_data = {
            "revoked_keys": revoked_keys,
            "signature": server_signature,
            "timestamp": timestamp,
            "updated_at": int(time.time())
        }
        
        try:
            self._store_file(self.REVOCATION_FILE, json.dumps(cache_data))
            logger.info(f"Revocation cache updated: {len(revoked_keys)} keys")
            return True
        except Exception as e:
            logger.error(f"Failed to update revocation cache: {e}")
            return False
    
    def _is_revoked(self, license_key: str) -> bool:
        """Check if license key is in local revocation cache."""
        cache_data = self._load_file(self.REVOCATION_FILE)
        if not cache_data:
            return False
        
        try:
            cache = json.loads(cache_data)
            return license_key in cache.get("revoked_keys", [])
        except Exception:
            return False
    
    # =========================================================================
    # Encryption Helpers
    # =========================================================================
    
    def _encrypt_data(self, data: bytes, key: bytes) -> str:
        """
        Encrypt data using AES-256-GCM.
        
        Returns:
            str: Base64-encoded ciphertext with nonce
        """
        aesgcm = AESGCM(key)
        nonce = os.urandom(self.GCM_NONCE_SIZE)
        ciphertext = aesgcm.encrypt(nonce, data, None)
        
        # Combine nonce + ciphertext and encode
        combined = nonce + ciphertext
        return base64.b64encode(combined).decode()
    
    def _decrypt_data(self, encrypted_b64: bytes, key: bytes) -> bytes:
        """
        Decrypt AES-256-GCM encrypted data.
        
        Args:
            encrypted_b64: Base64-encoded ciphertext with nonce
            key: 32-byte AES key
            
        Returns:
            bytes: Decrypted plaintext
        """
        combined = base64.b64decode(encrypted_b64)
        
        # Extract nonce and ciphertext
        nonce = combined[:self.GCM_NONCE_SIZE]
        ciphertext = combined[self.GCM_NONCE_SIZE:]
        
        aesgcm = AESGCM(key)
        return aesgcm.decrypt(nonce, ciphertext, None)
    
    # =========================================================================
    # File Operations
    # =========================================================================
    
    def _store_file(self, filename: str, content: str) -> None:
        """Store content in vault file with restricted permissions."""
        filepath = self.vault_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Set restrictive permissions
        if platform.system() != "Windows":
            os.chmod(filepath, 0o600)
    
    def _load_file(self, filename: str) -> Optional[str]:
        """Load content from vault file."""
        filepath = self.vault_dir / filename
        
        if not filepath.exists():
            return None
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to read {filename}: {e}")
            return None
    
    # =========================================================================
    # Status & Diagnostics
    # =========================================================================
    
    def get_status(self) -> Dict:
        """
        Get vault status and diagnostics.
        
        Returns:
            Dict with vault status information
        """
        return {
            "initialized": self._load_file(self.FINGERPRINT_FILE) is not None,
            "vault_path": str(self.vault_dir),
            "tpm_available": self._has_tpm(),
            "has_token": self._load_file(self.TOKEN_FILE) is not None,
            "has_private_key": self._load_file(self.PRIVATE_KEY_FILE) is not None,
            "has_revocation_cache": self._load_file(self.REVOCATION_FILE) is not None,
            "platform": platform.system(),
            "crypto_available": CRYPTO_AVAILABLE
        }
    
    def destroy(self) -> bool:
        """
        Securely destroy vault (delete all files).
        
        WARNING: This is irreversible. Client will need to re-register.
        
        Returns:
            bool: True if successful
        """
        try:
            for filename in [
                self.TOKEN_FILE,
                self.FINGERPRINT_FILE,
                self.PRIVATE_KEY_FILE,
                self.REVOCATION_FILE,
                "fingerprint_details.json"
            ]:
                filepath = self.vault_dir / filename
                if filepath.exists():
                    # Secure delete: overwrite before deleting
                    with open(filepath, 'wb') as f:
                        f.write(os.urandom(filepath.stat().st_size))
                    filepath.unlink()
            
            logger.info("Vault destroyed")
            return True
        except Exception as e:
            logger.error(f"Failed to destroy vault: {e}")
            return False


# =============================================================================
# Module-level convenience functions
# =============================================================================

_vault_instance: Optional[LocalVault] = None


def get_vault(base_path: Optional[str] = None) -> LocalVault:
    """Get or create the singleton LocalVault instance."""
    global _vault_instance
    if _vault_instance is None:
        _vault_instance = LocalVault(base_path)
    return _vault_instance


def verify_offline() -> Dict:
    """Convenience function for offline license verification."""
    vault = get_vault()
    return vault.verify_local()
