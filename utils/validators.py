"""
Input Validators

Purpose: Validate input parameters for A.B.S.O.L.U.T.E. engine
"""

import ipaddress
import os
from fastapi import Request

from config.constants import QUANTUM_CONSTANTS


# ── Trusted-proxy aware client-IP extraction ──────────────────────────────────

# Secure by default: trust NOTHING unless explicitly configured.
#
# K-92 (audit/findings/K.md, 2026-08-23): the previous default trusted the
# *entire* RFC 1918 space, which — in this project's actual Docker topology
# — includes not just nginx (a real reverse proxy that unconditionally
# overwrites X-Real-IP with its own $remote_addr, so a client can't forge
# it) but ALSO medicine-portal's own Next.js container, whose rewrites()
# is a naive pass-through that forwards a client-supplied X-Real-IP/
# X-Forwarded-For header completely unmodified. Live-verified: any request
# through the Next.js proxy with a hand-set X-Real-IP header was accepted
# as the "real" client IP, bypassing rate limiting, license brute-force
# lockout, and license IP/24 binding — because the Next.js container's
# docker-bridge IP coincidentally fell inside the trusted default.
#
# A CIDR range can't distinguish "trust nginx, not the Next.js container"
# when both sit in the same docker-compose bridge subnet with dynamic
# IPs — so the safe default is to trust NO proxy at all, and require an
# operator to explicitly opt a real reverse proxy in.
# Configure via env: TRUSTED_PROXY_CIDRS="172.20.0.0/16" (nginx's subnet in
# docker-compose.prod.yml — see that file's `api` service).
_DEFAULT_TRUSTED_CIDRS = ""


def get_real_client_ip(request: Request, trusted_cidrs: str = None) -> str:
    """
    Return the real client IP for rate-limiting and audit logging.

    Security model:
    - Only trusts proxy headers (X-Real-IP, X-Forwarded-For) when the direct
      TCP peer (request.client.host) is in a configured trusted proxy CIDR.
    - External clients that forge X-Real-IP or X-Forwarded-For are ignored —
      their own TCP connection IP is used instead.
    - This prevents IP spoofing to bypass rate limits or impersonate trusted IPs.

    Configure trusted proxies via TRUSTED_PROXY_CIDRS env var (comma-separated
    CIDRs). Defaults to trusting nothing — without this var set, every
    X-Real-IP/X-Forwarded-For header is ignored and request.client.host (the
    real TCP peer) is used, even behind a proxy. Set it ONLY to the CIDR of a
    proxy you've verified unconditionally overwrites these headers (like
    nginx's `proxy_set_header X-Real-IP $remote_addr;`) — never to a range
    that might also contain a naive pass-through (see K-92 above).

    `trusted_cidrs` overrides the env var for a caller that configures its
    trust list some other way. ISS-060 (10.11.2026): `license_server` had its
    own second IP extractor that returned the first X-Forwarded-For entry
    unconditionally — i.e. any client could set its own audit-log IP — and
    its `TRUSTED_PROXY_HOST` variable was read by nothing at all. Two trust
    models in one codebase is how the weaker one survived unnoticed, so
    license_server now passes its host here as a /32 instead of reimplementing
    the check.
    """
    direct_ip = request.client.host if request.client else "unknown"

    if trusted_cidrs is None:
        cidrs_raw = os.environ.get("TRUSTED_PROXY_CIDRS", _DEFAULT_TRUSTED_CIDRS)
    else:
        cidrs_raw = trusted_cidrs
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
