"""
generate_heartbeat.py — Activation Centre Token Generator
==========================================================

Run this script at BASE CAMP before sending the operator into the field.
The output JSON token is pasted into the Flasher (--heartbeat flag or GUI dialog).

Requirements:
  - AQPU_LICENSE_KEY environment variable (same key installed on the target Flasher)
  - Target machine's HWID hash (printed by: flasher.py --security-status)

Usage:
  python generate_heartbeat.py --hwid <16-char-hash> [--hours 72]
  python generate_heartbeat.py --hwid a1b2c3d4e5f6a7b8 --hours 168

Output (copy to operator):
  {"issued_utc": "...", "expires_utc": "...", "hwid_hash": "a1b2c3d4e5f6a7b8",
   "token_id": "...", "sig": "..."}
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta


def generate_token(
    license_key: str,
    hwid_hash: str,
    valid_hours: int = 72,
) -> str:
    """
    Generate a signed heartbeat token.

    Args:
        license_key:  Shared secret (same as AQPU_LICENSE_KEY on the Flasher).
        hwid_hash:    First 16 hex chars of SHA-256(hwid) from target machine.
        valid_hours:  Token validity window in hours (default 72).

    Returns:
        JSON string to pass to the Flasher operator.
    """
    if len(license_key) < 32:
        raise ValueError("license_key must be at least 32 characters")
    if len(hwid_hash) != 16 or not all(c in "0123456789abcdef" for c in hwid_hash.lower()):
        raise ValueError("hwid_hash must be exactly 16 lowercase hex characters")
    if not (1 <= valid_hours <= 720):
        raise ValueError("valid_hours must be 1–720")

    now     = datetime.now(timezone.utc)
    expires = now + timedelta(hours=valid_hours)
    token_id = uuid.uuid4().hex[:16]

    issued_str  = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_str = expires.strftime("%Y-%m-%dT%H:%M:%SZ")

    payload = f"{issued_str}|{expires_str}|{hwid_hash}|{token_id}"
    sig = hmac.new(license_key.encode(), payload.encode(), hashlib.sha256).hexdigest()

    token = {
        "issued_utc":  issued_str,
        "expires_utc": expires_str,
        "hwid_hash":   hwid_hash,
        "token_id":    token_id,
        "sig":         sig,
    }
    return json.dumps(token)


def _main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a heartbeat token for AQPU Flasher field deployment."
    )
    parser.add_argument(
        "--hwid",
        required=True,
        metavar="HASH16",
        help="16-char HWID hash from: flasher.py --security-status",
    )
    parser.add_argument(
        "--hours",
        type=int,
        default=72,
        metavar="N",
        help="Token validity in hours (default 72; max 720 = 30 days)",
    )
    parser.add_argument(
        "--key",
        default="",
        metavar="KEY",
        help="License key (if not set via AQPU_LICENSE_KEY env var)",
    )
    args = parser.parse_args()

    key = (args.key or os.environ.get("AQPU_LICENSE_KEY", "")).strip()
    if not key:
        print("ERROR: Set AQPU_LICENSE_KEY env var or pass --key", file=sys.stderr)
        sys.exit(1)

    try:
        token_json = generate_token(key, args.hwid.lower(), args.hours)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    tok = json.loads(token_json)
    print("\n" + "=" * 60)
    print("  AQPU FLASHER HEARTBEAT TOKEN")
    print("=" * 60)
    print(f"  Issued:   {tok['issued_utc']}")
    print(f"  Expires:  {tok['expires_utc']}  ({args.hours} h)")
    print(f"  HWID:     {tok['hwid_hash']}")
    print(f"  Token ID: {tok['token_id']}")
    print("=" * 60)
    print("\nCopy this line to the operator (flasher.py --heartbeat '<token>'):")
    print(f"\n{token_json}\n")


if __name__ == "__main__":
    _main()
