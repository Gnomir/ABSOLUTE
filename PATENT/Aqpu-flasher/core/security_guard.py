"""
SecurityGuard — Dead Man's Switch for AQPU Flasher
====================================================

Protects a captured field tool from being used by an adversary.

Three defence layers:
  1. HWID binding   — license key is bound to this machine's hardware fingerprint.
                      A copied key on different hardware is rejected.
  2. Heartbeat      — a time-limited, HWID-bound, HMAC-signed token from the
                      activation centre must be accepted within MAX_OFFLINE_HOURS.
                      Without a fresh token the tool enters LOCKOUT mode.
  3. Zeroize        — emergency wipe of all sensitive data (registry, HWID, state).
                      Can be triggered manually (--panic-wipe) or automatically
                      when MAX_OFFLINE_HOURS is exceeded.

Operation modes:
  OPEN      — no AQPU_LICENSE_KEY set → security bypassed (ЗСУ free mode)
  LICENSED  — license key present → heartbeat required, HWID enforced
  LOCKED    — heartbeat expired → all operations disabled, zeroize prompt shown

Typical field workflow:
  1. Base camp: run generate_heartbeat.py → prints token (valid 72 h)
  2. Field: flasher.py --heartbeat '<token>'  OR  paste token in GUI dialog
  3. Timer counts down; operator refreshes token before expiry via satcom/courier
  4. If captured: token expires → LOCKOUT after 72 h max; --panic-wipe for instant wipe

Environment variables:
  AQPU_LICENSE_KEY       Hex string (min 32 chars). If absent → OPEN mode.
  AQPU_MAX_OFFLINE_HOURS Override offline grace period (default 72).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import platform
import time
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Optional, Tuple

# ── Storage paths ──────────────────────────────────────────────────────────────
_CFG_DIR       = Path.home() / ".aqoe_flasher"
_GUARD_FILE    = _CFG_DIR / "security_guard.json"
_HWID_FILE     = _CFG_DIR / "hwid.bin"
_REGISTRY_FILE = _CFG_DIR / "chips_registry.json"

# ── Defaults ───────────────────────────────────────────────────────────────────
_DEFAULT_MAX_OFFLINE_HOURS = int(os.environ.get("AQPU_MAX_OFFLINE_HOURS", "72"))
_ZEROIZE_CONFIRM_WORD      = "ZEROIZE"
_WIPE_PASSES               = 3          # DoD 5220.22-M Basic: 3 overwrite passes


# ══════════════════════════════════════════════════════════════════════════════
class SecurityGuard:
    """
    Dead man's switch.  Instantiate once at flasher startup.

    Usage:
        guard = SecurityGuard()
        if not guard.is_alive():
            show_lockout_screen()
            return

        # ... normal operation ...

        # Accept a fresh heartbeat token from the operator:
        ok, msg = guard.accept_heartbeat(token_json)
    """

    def __init__(self, license_key: Optional[str] = None) -> None:
        self._key: str = (
            license_key
            or os.environ.get("AQPU_LICENSE_KEY", "")
        ).strip()

        _CFG_DIR.mkdir(parents=True, exist_ok=True)
        self._hwid: str = self._load_or_generate_hwid()
        self._state: Dict = self._load_state()

    # ── Public interface ───────────────────────────────────────────────────────

    @property
    def mode(self) -> str:
        """Returns 'OPEN', 'LICENSED', or 'LOCKED'."""
        if not self._key:
            return "OPEN"
        return "LICENSED" if self.is_alive() else "LOCKED"

    def is_alive(self) -> bool:
        """
        Returns True when the tool is authorized to operate.

        OPEN mode: always True.
        LICENSED mode: True while last heartbeat is within MAX_OFFLINE_HOURS.
          - Before ANY heartbeat is received the tool has a one-time 24 h grace
            window so the operator can accept the first token in the field.
        """
        if not self._key:
            return True

        last_hb = self._state.get("last_heartbeat_utc")
        if last_hb is None:
            # Grace window: 24 h after installation / first boot
            installed = self._state.get("first_boot_utc")
            if installed is None:
                self._state["first_boot_utc"] = _utcnow_iso()
                self._save_state()
                return True
            elapsed_h = _hours_since(installed)
            return elapsed_h < 24.0

        elapsed_h = _hours_since(last_hb)
        max_h = self._state.get("max_offline_hours", _DEFAULT_MAX_OFFLINE_HOURS)
        return elapsed_h <= max_h

    def hours_until_lockout(self) -> Optional[float]:
        """
        Hours remaining before lockout.
        Returns None in OPEN mode.
        Returns 0.0 when already locked.
        """
        if not self._key:
            return None

        last_hb = self._state.get("last_heartbeat_utc")
        if last_hb is None:
            installed = self._state.get("first_boot_utc", _utcnow_iso())
            max_h = 24.0
            elapsed_h = _hours_since(installed)
        else:
            max_h = float(self._state.get("max_offline_hours", _DEFAULT_MAX_OFFLINE_HOURS))
            elapsed_h = _hours_since(last_hb)

        return max(0.0, max_h - elapsed_h)

    def accept_heartbeat(self, token_json: str) -> Tuple[bool, str]:
        """
        Verify and store a heartbeat token.

        Token is produced by scripts/generate_heartbeat.py at the activation
        centre (base camp).  It is a JSON string containing:
          issued_utc  — ISO-8601 UTC
          expires_utc — ISO-8601 UTC
          hwid_hash   — first 16 hex chars of SHA-256(hwid)
          token_id    — random 16-char hex
          sig         — HMAC-SHA256(payload, license_key)

        Returns (True, "OK") on success, (False, reason) on failure.
        """
        if not self._key:
            return True, "OPEN mode — no heartbeat required"

        try:
            tok = json.loads(token_json)
        except Exception:
            return False, "Invalid JSON"

        required = ("issued_utc", "expires_utc", "hwid_hash", "token_id", "sig")
        if not all(k in tok for k in required):
            return False, f"Missing fields: {[k for k in required if k not in tok]}"

        # 1. HMAC signature
        payload = f"{tok['issued_utc']}|{tok['expires_utc']}|{tok['hwid_hash']}|{tok['token_id']}"
        expected_sig = _hmac(self._key, payload)
        if not hmac.compare_digest(expected_sig, tok["sig"]):
            return False, "Invalid signature — token forged or wrong license key"

        # 2. Expiration
        try:
            expires_dt = datetime.fromisoformat(tok["expires_utc"].replace("Z", "+00:00"))
        except ValueError:
            return False, "Bad expires_utc format"
        if datetime.now(timezone.utc) > expires_dt:
            return False, "Token expired"

        # 3. HWID binding
        hwid_hash = hashlib.sha256(self._hwid.encode()).hexdigest()[:16]
        if not hmac.compare_digest(hwid_hash, tok["hwid_hash"]):
            return False, "HWID mismatch — token bound to a different machine"

        # 4. Replay protection — reject if token_id already used
        seen = self._state.setdefault("seen_token_ids", [])
        if tok["token_id"] in seen:
            return False, "Replay detected — token_id already used"
        seen.append(tok["token_id"])
        if len(seen) > 1000:       # rolling window to prevent unbounded growth
            seen[:] = seen[-500:]

        # Accept
        max_h_in_token = _hours_between(tok["issued_utc"], tok["expires_utc"])
        self._state["last_heartbeat_utc"]  = _utcnow_iso()
        self._state["max_offline_hours"]   = max_h_in_token
        self._state["heartbeat_count"]     = self._state.get("heartbeat_count", 0) + 1
        self._save_state()
        return True, f"Heartbeat accepted — valid for {max_h_in_token:.0f} h"

    def emergency_zeroize(self, confirm: str = "") -> Tuple[bool, str]:
        """
        Irreversible emergency wipe.

        Overwrites chips_registry.json, security_guard.json, and hwid.bin with
        zeros (_WIPE_PASSES passes) then deletes them.

        Requires confirm == "ZEROIZE" to execute.
        Returns (success, message).

        WARNING — SSD / Flash storage: DoD 5220.22-M multi-pass overwrite is NOT
        effective on SSD, eMMC, or NVMe drives. Wear-leveling firmware redirects
        writes to new NAND blocks; old data remains in retired cells until the
        controller reuses them (potentially never within the device's lifetime).
        Forensic recovery of overwritten files from SSD is routinely demonstrated.

        EFFECTIVE alternatives for SSD-based hosts:
          - Full-disk encryption (BitLocker / LUKS / FileVault): cryptographic
            erasure via key destruction takes < 1 ms and is provably secure.
          - ATA Secure Erase (hdparm --security-erase) or NVMe Format NVM command:
            triggers the controller's own sanitize routine across all cells.
          - RAM-backed tmpfs: store sensitive files only in memory (never persisted
            to disk); reboot achieves guaranteed erasure.

        This function is fully effective only on HDD (magnetic) storage.
        """
        if confirm != _ZEROIZE_CONFIRM_WORD:
            return False, f'Must pass confirm="{_ZEROIZE_CONFIRM_WORD}" to execute'

        targets = [_REGISTRY_FILE, _GUARD_FILE, _HWID_FILE]
        wiped, failed = [], []

        for fpath in targets:
            if not fpath.exists():
                continue
            try:
                size = fpath.stat().st_size or 512
                with open(fpath, "r+b") as f:
                    for _ in range(_WIPE_PASSES):
                        f.seek(0)
                        f.write(b"\x00" * size)
                        f.flush()
                        os.fsync(f.fileno())
                fpath.unlink()
                wiped.append(fpath.name)
            except Exception as exc:
                failed.append(f"{fpath.name}: {exc}")

        # Also clear in-memory state so this object becomes inert
        self._state = {}
        self._hwid  = ""
        self._key   = ""

        if failed:
            return False, f"Wiped {wiped}; FAILED: {failed}"
        return True, f"Zeroized: {wiped}"

    def get_status(self) -> Dict:
        """Human-readable security status dict."""
        remaining = self.hours_until_lockout()
        return {
            "mode":              self.mode,
            "operational":       self.is_alive(),
            "hwid_prefix":       self._hwid[:8] + "..." if self._hwid else "–",
            "last_heartbeat":    self._state.get("last_heartbeat_utc", "never"),
            "hours_remaining":   round(remaining, 1) if remaining is not None else "∞",
            "heartbeat_count":   self._state.get("heartbeat_count", 0),
            "max_offline_hours": self._state.get("max_offline_hours", _DEFAULT_MAX_OFFLINE_HOURS),
        }

    def hwid_hash(self) -> str:
        """Returns first 16 hex chars of SHA-256(hwid) — safe to share for token generation."""
        return hashlib.sha256(self._hwid.encode()).hexdigest()[:16]

    # ── Private helpers ────────────────────────────────────────────────────────

    def _load_or_generate_hwid(self) -> str:
        if _HWID_FILE.exists():
            try:
                return _HWID_FILE.read_text().strip()
            except Exception:
                pass
        hwid = _generate_hwid()
        try:
            _HWID_FILE.write_text(hwid)
        except Exception:
            pass
        return hwid

    def _load_state(self) -> Dict:
        if _GUARD_FILE.exists():
            try:
                data = json.loads(_GUARD_FILE.read_text())
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return {}

    def _save_state(self) -> None:
        try:
            _GUARD_FILE.write_text(json.dumps(self._state, indent=2))
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════════════
# Utility functions
# ══════════════════════════════════════════════════════════════════════════════

def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hours_since(iso_str: str) -> float:
    """Hours elapsed since an ISO-8601 UTC timestamp string."""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - dt
        return delta.total_seconds() / 3600.0
    except Exception:
        return float("inf")   # Unknown → treat as expired


def _hours_between(iso_start: str, iso_end: str) -> float:
    try:
        start = datetime.fromisoformat(iso_start.replace("Z", "+00:00"))
        end   = datetime.fromisoformat(iso_end.replace("Z", "+00:00"))
        return (end - start).total_seconds() / 3600.0
    except Exception:
        return _DEFAULT_MAX_OFFLINE_HOURS


def _hmac(key: str, data: str) -> str:
    return hmac.new(key.encode(), data.encode(), hashlib.sha256).hexdigest()


def _generate_hwid() -> str:
    """
    Derive a stable hardware fingerprint.

    Combines hostname + CPU arch + MAC-based UUID.
    Not guaranteed unique across VMs with spoofed MACs, but sufficient for
    field equipment that has fixed hardware.
    """
    components = [
        platform.node(),
        platform.machine(),
        platform.processor(),
        str(uuid.getnode()),          # derived from MAC address
    ]
    raw = "|".join(c for c in components if c)
    return hashlib.sha256(raw.encode()).hexdigest()[:32]
