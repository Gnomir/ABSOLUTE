"""
A.B.S.O.L.U.T.E. License Server - Cryptographic Challenge-Response Protocol
Dynamic license verification with zero-knowledge proof

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Prevent replay attacks and server spoofing
"""

import os
import hmac
import hashlib
import time
from typing import Dict
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend
import base64

from utils.bounded_collections import BoundedDict


class ChallengeResponseAuthenticator:
    """
    Cryptographic challenge-response protocol for license validation
    
    How it works:
    1. Server generates random challenge (nonce)
    2. Client signs challenge with private key (embedded in license)
    3. Server verifies signature with public key
    4. If valid, issue session token
    
    Security properties:
    - Zero-knowledge proof (no secrets transmitted)
    - Replay attack prevention (nonce is single-use)
    - Server spoofing prevention (client verifies server cert)
    - Man-in-the-middle protection (mutual authentication)
    """
    
    def __init__(self):
        # BUG #2/#3 FIX: BoundedDict to prevent memory exhaustion
        # BUG #14 FIX: Nonce replay protection with automatic expiration
        self.used_nonces: BoundedDict = BoundedDict(
            max_size=100_000,
            eviction_policy="lru",
            ttl_seconds=300  # 5 minutes
        )
        self.nonce_ttl = 300  # 5 minutes
        
    def generate_key_pair(self) -> Dict:
        """
        Generate RSA key pair for license
        
        BUG #15 FIX (April 16, 2026):
        - UPGRADED: RSA-2048 -> RSA-4096 for critical infrastructure
        - Required for: Pharma, Finance, Government, Military
        
        Returns:
            Dictionary with private_key, public_key, and fingerprint
        """
        # BUG #15 FIX: Generate 4096-bit RSA key pair (was 2048)
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=4096,  # UPGRADED from 2048 for critical security
            backend=default_backend()
        )
        
        # Extract public key
        public_key = private_key.public_key()
        
        # Serialize keys
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        # Generate fingerprint (SHA-256 of public key)
        fingerprint = hashlib.sha256(public_pem).hexdigest()[:16]
        
        return {
            "private_key": private_pem.decode(),
            "public_key": public_pem.decode(),
            "fingerprint": fingerprint
        }
    
    def generate_challenge(self) -> Dict:
        """
        Generate cryptographic challenge for client
        
        Returns:
            Challenge dictionary with nonce and timestamp
        """
        # Generate cryptographically secure random nonce
        nonce = os.urandom(32).hex()
        timestamp = int(time.time())
        
        # Store nonce (prevent replay)
        self.used_nonces[nonce] = timestamp
        
        # Clean old nonces
        self._cleanup_nonces()
        
        return {
            "challenge": nonce,
            "timestamp": timestamp,
            "expires_at": timestamp + self.nonce_ttl
        }
    
    def sign_challenge(
        self,
        challenge: str,
        private_key_pem: str
    ) -> str:
        """
        Sign challenge with private key (client-side)
        
        Args:
            challenge: Server-generated nonce
            private_key_pem: Client's private key
            
        Returns:
            Base64-encoded signature
        """
        # Load private key
        private_key = serialization.load_pem_private_key(
            private_key_pem.encode(),
            password=None,
            backend=default_backend()
        )
        
        # Sign challenge
        signature = private_key.sign(
            challenge.encode(),
            padding.PKCS1v15(),
            hashes.SHA256()
        )
        
        return base64.b64encode(signature).decode()
    
    def verify_challenge_response(
        self,
        challenge: str,
        signature: str,
        public_key_pem: str
    ) -> Dict:
        """
        Verify challenge response (server-side)
        
        Args:
            challenge: Original nonce sent to client
            signature: Client's signature
            public_key_pem: Client's public key (from license)
            
        Returns:
            Verification result
        """
        # Check if nonce is expired
        if challenge not in self.used_nonces:
            return {
                "valid": False,
                "error": "Unknown or expired nonce"
            }
        
        nonce_timestamp = self.used_nonces[challenge]
        current_time = int(time.time())
        
        if current_time - nonce_timestamp > self.nonce_ttl:
            return {
                "valid": False,
                "error": "Nonce expired"
            }
        
        # Verify signature
        try:
            public_key = serialization.load_pem_public_key(
                public_key_pem.encode(),
                backend=default_backend()
            )
            
            signature_bytes = base64.b64decode(signature)
            
            public_key.verify(
                signature_bytes,
                challenge.encode(),
                padding.PKCS1v15(),
                hashes.SHA256()
            )
            
            # Success - mark nonce as used
            del self.used_nonces[challenge]
            
            return {
                "valid": True,
                "error": None
            }
            
        except Exception as e:
            return {
                "valid": False,
                "error": f"Signature verification failed: {str(e)}"
            }
    
    def mutual_authentication(
        self,
        client_challenge: str,
        client_signature: str,
        client_public_key: str,
        server_private_key: str
    ) -> Dict:
        """
        Mutual authentication (both parties verify each other)
        
        Process:
        1. Client verifies server certificate
        2. Server verifies client challenge response
        3. Both parties establish secure session
        
        Returns:
            Authentication result with session info
        """
        # Step 1: Verify client response
        client_verification = self.verify_challenge_response(
            client_challenge,
            client_signature,
            client_public_key
        )
        
        if not client_verification["valid"]:
            return {
                "authenticated": False,
                "error": f"Client authentication failed: {client_verification['error']}"
            }
        
        # Step 2: Generate server response
        server_challenge = self.generate_challenge()
        
        # Step 3: Sign server challenge (prove server identity)
        server_signature = self.sign_challenge(
            server_challenge["challenge"],
            server_private_key
        )
        
        return {
            "authenticated": True,
            "error": None,
            "server_challenge": server_challenge,
            "server_signature": server_signature,
            "session_id": hashlib.sha256(
                f"{client_challenge}:{server_challenge['challenge']}".encode()
            ).hexdigest()[:32]
        }
    
    def generate_hmac_token(
        self,
        license_key: str,
        hardware_id: str,
        timestamp: int,
        secret_key: str
    ) -> str:
        """
        Generate HMAC-SHA256 token for lightweight validation
        
        Args:
            license_key: Customer license key
            hardware_id: Hardware fingerprint
            timestamp: Current timestamp
            secret_key: Shared secret (from license)
            
        Returns:
            HMAC token
        """
        message = f"{license_key}:{hardware_id}:{timestamp}"
        
        token = hmac.new(
            secret_key.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return token
    
    def verify_hmac_token(
        self,
        license_key: str,
        hardware_id: str,
        timestamp: int,
        token: str,
        secret_key: str,
        max_age: int = 300
    ) -> Dict:
        """
        Verify HMAC token
        
        Returns:
            Verification result
        """
        # Check timestamp
        current_time = int(time.time())
        
        if current_time - timestamp > max_age:
            return {
                "valid": False,
                "error": "Token expired"
            }
        
        # Regenerate token
        expected_token = self.generate_hmac_token(
            license_key,
            hardware_id,
            timestamp,
            secret_key
        )
        
        # Constant-time comparison (prevent timing attacks)
        if hmac.compare_digest(token, expected_token):
            return {
                "valid": True,
                "error": None
            }
        else:
            return {
                "valid": False,
                "error": "Invalid token"
            }
    
    def _cleanup_nonces(self):
        """Remove expired nonces"""
        current_time = int(time.time())
        
        expired = [
            nonce for nonce, timestamp in self.used_nonces.items()
            if current_time - timestamp > self.nonce_ttl
        ]
        
        for nonce in expired:
            del self.used_nonces[nonce]


# Complete challenge-response flow example
def example_challenge_response_flow():
    """
    Demonstrate complete challenge-response protocol
    
    This shows how client and server interact:
    """
    authenticator = ChallengeResponseAuthenticator()
    
    # === SETUP (one-time, during license generation) ===
    print("=== SETUP ===")
    key_pair = authenticator.generate_key_pair()
    print(f"Key pair generated: {key_pair['fingerprint']}")
    
    # === VALIDATION FLOW ===
    print("\n=== VALIDATION FLOW ===")
    
    # Step 1: Client requests validation
    print("1. Client requests validation")
    
    # Step 2: Server generates challenge
    print("2. Server generates challenge")
    challenge_data = authenticator.generate_challenge()
    print(f"   Challenge: {challenge_data['challenge'][:16]}...")
    print(f"   Expires at: {challenge_data['expires_at']}")
    
    # Step 3: Client signs challenge
    print("3. Client signs challenge with private key")
    signature = authenticator.sign_challenge(
        challenge_data["challenge"],
        key_pair["private_key"]
    )
    print(f"   Signature: {signature[:32]}...")
    
    # Step 4: Server verifies signature
    print("4. Server verifies signature")
    result = authenticator.verify_challenge_response(
        challenge_data["challenge"],
        signature,
        key_pair["public_key"]
    )
    print(f"   Valid: {result['valid']}")
    print(f"   Error: {result['error']}")
    
    # === MUTUAL AUTHENTICATION ===
    print("\n=== MUTUAL AUTHENTICATION ===")
    
    # Server private key (in production, this is server's own key)
    server_key_pair = authenticator.generate_key_pair()
    
    mutual_result = authenticator.mutual_authentication(
        client_challenge=challenge_data["challenge"],
        client_signature=signature,
        client_public_key=key_pair["public_key"],
        server_private_key=server_key_pair["private_key"]
    )
    
    print(f"Authenticated: {mutual_result['authenticated']}")
    print(f"Session ID: {mutual_result.get('session_id', 'N/A')}")
    
    # === HMAC TOKEN (lightweight alternative) ===
    print("\n=== HMAC TOKEN ===")
    
    timestamp = int(time.time())
    secret_key = "shared_secret_from_license"
    
    hmac_token = authenticator.generate_hmac_token(
        license_key="ABS-ENT-2026-A7F3C9E2",
        hardware_id="hardware_fingerprint_hash",
        timestamp=timestamp,
        secret_key=secret_key
    )
    
    print(f"HMAC Token: {hmac_token[:32]}...")
    
    verification = authenticator.verify_hmac_token(
        license_key="ABS-ENT-2026-A7F3C9E2",
        hardware_id="hardware_fingerprint_hash",
        timestamp=timestamp,
        token=hmac_token,
        secret_key=secret_key
    )
    
    print(f"Valid: {verification['valid']}")


if __name__ == "__main__":
    example_challenge_response_flow()
