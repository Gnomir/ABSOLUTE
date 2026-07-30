"""
A.B.S.O.L.U.T.E. Engine - License Validation Client SDK
Client-side library for license validation and enforcement

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Seamless license integration into engine execution
"""

import os
import time
import hashlib
import platform
from typing import Dict, Optional
from dataclasses import dataclass
import requests


@dataclass
class ValidationResult:
    """License validation result"""
    is_valid: bool
    license_key: str
    tier: str
    max_qubits: int
    hardware_id: str
    session_token: Optional[str]
    session_expires_at: Optional[float]
    error: Optional[str]


class LicenseValidationClient:
    """
    Client SDK for A.B.S.O.L.U.T.E. license validation
    
    Usage:
        client = LicenseValidationClient(
            license_key="ABS-ENT-2026-A7F3C9E2",
            validation_server="https://license.absolute-quantum.com"
        )
        
        result = client.validate()
        if result.is_valid:
            # Proceed with computation
            engine.execute(qubits=min(requested, result.max_qubits))
    """
    
    def __init__(
        self,
        license_key: str,
        validation_server: Optional[str] = None,
        hardware_id: Optional[str] = None,
        offline_mode: bool = False
    ):
        """
        Initialize validation client
        
        Args:
            license_key: Customer's license key
            validation_server: License server URL
            hardware_id: Hardware fingerprint (auto-generated if None)
            offline_mode: Enable offline validation (24h cache)
        """
        self.license_key = license_key
        self.validation_server = validation_server or os.getenv(
            "ABSOLUTE_LICENSE_SERVER",
            "https://license.absolute-quantum.com"
        )
        self.hardware_id = hardware_id or self._generate_hardware_id()
        self.offline_mode = offline_mode
        
        # Cached validation (for offline mode)
        self.cached_result = None
        self.cache_expiry = None
        self.grace_period_hours = 168  # 7 days
    
    def validate(self) -> ValidationResult:
        """
        Validate license with server
        
        Returns:
            ValidationResult with license details
        """
        # Try online validation first
        if not self.offline_mode:
            try:
                result = self._validate_online()
                
                # Cache result for offline mode
                self.cached_result = result
                self.cache_expiry = time.time() + 86400  # 24 hours
                
                return result
                
            except Exception as e:
                # Fall back to offline mode
                if self.cached_result:
                    return self._validate_offline()
                else:
                    return ValidationResult(
                        is_valid=False,
                        license_key=self.license_key,
                        tier="",
                        max_qubits=0,
                        hardware_id=self.hardware_id,
                        session_token=None,
                        session_expires_at=None,
                        error=f"Online validation failed: {str(e)}"
                    )
        else:
            # Offline mode
            return self._validate_offline()
    
    def validate_before_execution(
        self,
        requested_qubits: int
    ) -> Dict:
        """
        Validate license and check if requested qubits are allowed
        
        This is the MAIN entry point for engine execution
        
        Args:
            requested_qubits: Number of qubits for computation
            
        Returns:
            Execution permission with details
        """
        # Validate license
        result = self.validate()
        
        if not result.is_valid:
            return {
                "allowed": False,
                "error": result.error,
                "license_valid": False
            }
        
        # Check qubit limit
        if result.max_qubits != -1:
            if requested_qubits > result.max_qubits:
                return {
                    "allowed": False,
                    "error": (
                        f"Requested {requested_qubits} qubits exceeds "
                        f"license limit of {result.max_qubits:,}"
                    ),
                    "license_valid": True,
                    "qubit_limit_exceeded": True,
                    "upgrade_required": True
                }
        
        # All checks passed
        return {
            "allowed": True,
            "error": None,
            "license_valid": True,
            "tier": result.tier,
            "max_qubits": result.max_qubits,
            "session_token": result.session_token,
            "hardware_verified": True
        }
    
    def report_usage(
        self,
        session_id: str,
        qubits_processed: int,
        execution_time: float,
        engine_type: str
    ):
        """
        Report usage to license server
        
        Args:
            session_id: Computation session ID
            qubits_processed: Number of qubits processed
            execution_time: Execution time in seconds
            engine_type: Engine used (traditional_simd, log_tensor, etc.)
        """
        try:
            response = requests.post(
                f"{self.validation_server}/api/v1/usage/report",
                json={
                    "license_key": self.license_key,
                    "hardware_id": self.hardware_id,
                    "session_id": session_id,
                    "qubits_processed": qubits_processed,
                    "execution_time": execution_time,
                    "engine_type": engine_type,
                    "timestamp": int(time.time())
                },
                timeout=10
            )
            
            return response.status_code == 200
            
        except Exception:
            # Don't fail computation if usage reporting fails
            return False
    
    def _validate_online(self) -> ValidationResult:
        """
        Validate license with remote server
        
        Returns:
            ValidationResult
        """
        # Generate hardware fingerprint
        hardware_id = self.hardware_id
        
        # Build validation request
        request_data = {
            "license_key": self.license_key,
            "hardware_fingerprint": hardware_id,
            "timestamp": int(time.time()),
            "client_version": "1.0.0",
            "os": platform.system(),
            "architecture": platform.machine()
        }
        
        # Send request
        response = requests.post(
            f"{self.validation_server}/api/v1/validate",
            json=request_data,
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(
                f"Validation failed: HTTP {response.status_code}"
            )
        
        data = response.json()
        
        if not data.get("valid", False):
            return ValidationResult(
                is_valid=False,
                license_key=self.license_key,
                tier="",
                max_qubits=0,
                hardware_id=hardware_id,
                session_token=None,
                session_expires_at=None,
                error=data.get("error", "Unknown error")
            )
        
        # Extract validation result
        session_token = data.get("session_token")
        expires_at = data.get("expires_at")
        
        return ValidationResult(
            is_valid=True,
            license_key=self.license_key,
            tier=data.get("tier", ""),
            max_qubits=data.get("max_qubits", 0),
            hardware_id=hardware_id,
            session_token=session_token,
            session_expires_at=expires_at,
            error=None
        )
    
    def _validate_offline(self) -> ValidationResult:
        """
        Validate license using cached token (offline mode)
        
        Returns:
            ValidationResult
        """
        if not self.cached_result:
            return ValidationResult(
                is_valid=False,
                license_key=self.license_key,
                tier="",
                max_qubits=0,
                hardware_id=self.hardware_id,
                session_token=None,
                session_expires_at=None,
                error="No cached validation token available"
            )
        
        # Check cache expiry
        if self.cache_expiry and time.time() > self.cache_expiry:
            return ValidationResult(
                is_valid=False,
                license_key=self.license_key,
                tier="",
                max_qubits=0,
                hardware_id=self.hardware_id,
                session_token=None,
                session_expires_at=None,
                error="Cached validation token expired"
            )
        
        # Return cached result
        return self.cached_result
    
    def _generate_hardware_id(self) -> str:
        """
        Generate hardware fingerprint
        
        Returns:
            64-character hex string (SHA-256)
        """
        components = []
        
        # CPU information
        cpu_info = platform.processor()
        components.append(cpu_info)
        
        # System UUID (motherboard)
        try:
            import uuid
            system_uuid = str(uuid.getnode())
            components.append(system_uuid)
        except Exception:
            pass
        
        # Primary MAC address
        try:
            import uuid
            mac = hex(uuid.getnode())
            components.append(mac)
        except Exception:
            pass
        
        # Generate fingerprint
        fingerprint_str = "|".join(components)
        fingerprint = hashlib.sha256(fingerprint_str.encode()).hexdigest()
        
        return fingerprint
    
    def get_license_status(self) -> Dict:
        """
        Get current license status
        
        Returns:
            License status dictionary
        """
        validation = self.validate()
        
        return {
            "license_key": self.license_key,
            "is_valid": validation.is_valid,
            "tier": validation.tier,
            "max_qubits": validation.max_qubits,
            "hardware_id": validation.hardware_id,
            "offline_mode": self.offline_mode,
            "cache_valid": (
                self.cache_expiry and time.time() < self.cache_expiry
            )
        }


# Example usage
def example_validation_workflow():
    """Demonstrate complete validation workflow"""
    print("=" * 60)
    print("A.B.S.O.L.U.T.E. License Validation Client Example")
    print("=" * 60)
    
    # Initialize client
    client = LicenseValidationClient(
        license_key="ABS-ENT-2026-TEST003",
        validation_server="https://license.absolute-quantum.com"
    )
    
    # Validate license
    print("\n[Step 1] Validating license...")
    result = client.validate()
    
    print(f"  Valid: {result.is_valid}")
    print(f"  Tier: {result.tier}")
    print(f"  Max Qubits: {result.max_qubits:,}")
    print(f"  Hardware ID: {result.hardware_id[:16]}...")
    
    # Check execution permission
    print("\n[Step 2] Checking execution permission for 5B qubits...")
    permission = client.validate_before_execution(
        requested_qubits=5000000000
    )
    
    print(f"  Allowed: {permission['allowed']}")
    print(f"  License Valid: {permission['license_valid']}")
    
    if permission['allowed']:
        print("\n[Step 3] Proceeding with computation...")
        print("  Engine: Log-Scalar")
        print("  Qubits: 5,000,000,000")
        print("  Complexity: O(1)")
        print("  Certainty: 100%")
        
        # Model execution
        execution_time = 0.5  # Modeled
        
        print(f"  Execution Time: {execution_time}s")
        
        # Report usage
        print("\n[Step 4] Reporting usage...")
        reported = client.report_usage(
            session_id="session_123",
            qubits_processed=5000000000,
            execution_time=execution_time,
            engine_type="log_tensor"
        )
        
        print(f"  Usage Reported: {reported}")
    else:
        print(f"\n[FAIL] Execution denied: {permission['error']}")
    
    print("\n" + "=" * 60)
    print("VALIDATION WORKFLOW COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    example_validation_workflow()
