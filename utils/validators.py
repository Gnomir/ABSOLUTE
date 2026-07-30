"""
Input Validators

Purpose: Validate input parameters for A.B.S.O.L.U.T.E. engine
"""

import ipaddress
import os
from fastapi import Request

from config.constants import QUANTUM_CONSTANTS


# ── Trusted-proxy aware client-IP extraction ──────────────────────────────────

# Default: RFC 1918 private ranges + loopback — covers Docker, k8s, AWS VPC.
# Override via env: TRUSTED_PROXY_CIDRS="10.0.0.0/8,172.16.0.0/12,127.0.0.1/32"
_DEFAULT_TRUSTED_CIDRS = "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.1/32"


def get_real_client_ip(request: Request) -> str:
    """
    Return the real client IP for rate-limiting and audit logging.

    Security model:
    - Only trusts proxy headers (X-Real-IP, X-Forwarded-For) when the direct
      TCP peer (request.client.host) is in a configured trusted proxy CIDR.
    - External clients that forge X-Real-IP or X-Forwarded-For are ignored —
      their own TCP connection IP is used instead.
    - This prevents IP spoofing to bypass rate limits or impersonate trusted IPs.

    Configure trusted proxies via TRUSTED_PROXY_CIDRS env var (comma-separated CIDRs).
    Defaults to all RFC 1918 ranges (Docker, k8s, AWS VPC).
    """
    direct_ip = request.client.host if request.client else "unknown"

    cidrs_raw = os.environ.get("TRUSTED_PROXY_CIDRS", _DEFAULT_TRUSTED_CIDRS)
    try:
        direct_addr = ipaddress.ip_address(direct_ip)
        for cidr in cidrs_raw.split(","):
            cidr = cidr.strip()
            if not cidr:
                continue
            try:
                if direct_addr in ipaddress.ip_network(cidr, strict=False):
                    # TCP peer is a trusted proxy — use X-Real-IP (nginx sets this
                    # to $remote_addr, which cannot be faked by the end-client).
                    real_ip = request.headers.get("X-Real-IP", "").strip()
                    if real_ip:
                        return real_ip
                    # Fallback: first address in X-Forwarded-For
                    forwarded = request.headers.get("X-Forwarded-For", "").strip()
                    if forwarded:
                        return forwarded.split(",")[0].strip()
            except ValueError:
                continue
    except ValueError:
        pass

    return direct_ip


def validate_qubit_count(qubit_count: int) -> bool:
    """
    Validate qubit count is within acceptable range
    
    Args:
        qubit_count: Number of qubits to validate
        
    Returns:
        bool: True if valid
        
    Raises:
        ValueError: If qubit count is invalid
    """
    if qubit_count < QUANTUM_CONSTANTS["MIN_QUBITS"]:
        raise ValueError(
            f"qubit_count must be >= {QUANTUM_CONSTANTS['MIN_QUBITS']}"
        )
    
    if qubit_count > QUANTUM_CONSTANTS["MAX_QUBITS_LOG_TENSOR"]:
        raise ValueError(
            f"qubit_count must be <= "
            f"{QUANTUM_CONSTANTS['MAX_QUBITS_LOG_TENSOR']}"
        )
    
    return True


def validate_precision(precision: int) -> bool:
    """
    Validate precision is within acceptable range
    
    Args:
        precision: Decimal places of precision
        
    Returns:
        bool: True if valid
        
    Raises:
        ValueError: If precision is invalid
    """
    if precision < 1:
        raise ValueError("precision must be >= 1")
    
    if precision > 50:
        raise ValueError("precision must be <= 50")
    
    return True


def validate_engine_type(engine_type: str) -> bool:
    """
    Validate engine type
    
    Args:
        engine_type: Engine type string
        
    Returns:
        bool: True if valid
        
    Raises:
        ValueError: If engine type is invalid
    """
    valid_engines = ["logistics", "finance", "chemistry", "cybersecurity"]
    
    if engine_type not in valid_engines:
        raise ValueError(
            f"Invalid engine type: {engine_type}. "
            f"Must be one of: {valid_engines}"
        )
    
    return True
