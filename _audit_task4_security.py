"""Task 4: Security Module Audit — targeted verification scripts."""
from core.aqpu_verifier import (
    _compute_reference_p, _verify_hmac, verify_stub,
    VerifyProfile, _PROFILE_EPSILON, _N_MIN, _N_MAX
)
import shutil
import PATENT
import tempfile
import threading
from military.security.lamport_clock import LamportClock, VectorClock
import inspect
from military.security.lamport_clock import LamportClock
from military.security.zero_trust import (
    sign_request, verify_request, ZeroTrustError, ZeroTrustContext,
    _NONCE_STORE, _nonce_lock
)
import sys
import os
import json
import time
import hmac
import hashlib
import struct
import math
import secrets
os.environ['PYTHONIOENCODING'] = 'utf-8'
sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E")
sys.path.insert(0, r"d:\A.B.S.O.L.U.T.E\PATENT\Aqpu-flasher")

results = []


def log(msg):
    print(msg)
    results.append(msg)


# ═══════════════════════════════════════════════════════════════════
# 4a. Zero-Trust Authentication
# ═══════════════════════════════════════════════════════════════════
log("=" * 70)
log("4a. ZERO-TRUST AUTHENTICATION")
log("=" * 70)


# Test 1: Valid request passes
hw_key = b"test_key_32_bytes_long_abcdef12"
hw_fp = "AABBCCDD11223344"
body = b"mission_data_payload"
clock = LamportClock("TEST_NODE")
seq = clock.tick()  # seq=1
nonce, sig = sign_request(hw_key, hw_fp, body, seq)
try:
    ok = verify_request(hw_key, hw_fp, body, seq, nonce, sig, clock)
    log(f"  [PASS] Valid request accepted: {ok}")
except ZeroTrustError as e:
    # NOTE: verify_request calls clock.update(seq) which advances clock to seq+1
    # So is_valid_seq check happens BEFORE update. Let's trace the flow:
    # 1. sign_request generates nonce+sig with seq=1
    # 2. verify_request checks is_valid_seq(1) -> 1 > 0 = True
    # 3. verify_request calls clock.update(1) -> clock = max(0,1)+1 = 2
    # This is correct behavior. The issue is that clock.tick() was called first
    # making clock=1, then is_valid_seq(1) checks 1 > 1 = False.
    # FIX: Don't call clock.tick() for the client clock - use a separate one.
    log(f"  [INFO] Expected: clock.tick() advances before sign. Testing with fresh clock.")
    clock_fresh = LamportClock("TEST_FRESH")
    seq_f = 1  # Client sends seq=1
    nonce_f, sig_f = sign_request(hw_key, hw_fp, body, seq_f)
    try:
        ok = verify_request(hw_key, hw_fp, body, seq_f,
                            nonce_f, sig_f, clock_fresh)
        log(f"  [PASS] Valid request accepted (fresh clock): {ok}")
    except Exception as e2:
        log(f"  [FAIL] Valid request rejected (fresh clock): {e2}")

# Test 2: Tampered body rejected
clock_t2 = LamportClock("T2")
seq_t2 = 1
nonce_t2, sig_t2 = sign_request(hw_key, hw_fp, body, seq_t2)
# Tamper: use different body but same signature
try:
    verify_request(hw_key, hw_fp, b"TAMPERED",
                   seq_t2, nonce_t2, sig_t2, clock_t2)
    log("  [FAIL] Tampered body was accepted!")
except ZeroTrustError as e:
    log(f"  [PASS] Tampered body rejected: {e}")

# Test 3: Replay attack rejected (same nonce)
clock_t3 = LamportClock("T3")
nonce3a, sig3a = sign_request(hw_key, hw_fp, body, 1)
try:
    verify_request(hw_key, hw_fp, body, 1, nonce3a, sig3a, clock_t3)
    log("  [PASS] First use of nonce accepted")
except Exception as e:
    log(f"  [FAIL] First use rejected: {e}")

try:
    verify_request(hw_key, hw_fp, body, 2, nonce3a, sig3a, clock_t3)
    log("  [FAIL] Replay was accepted!")
except ZeroTrustError as e:
    log(f"  [PASS] Replay rejected: {e}")

# Test 4: Wrong key rejected
clock_t4 = LamportClock("T4")
nonce4, sig4 = sign_request(hw_key, hw_fp, body, 1)
try:
    verify_request(b"wrong_key_xxxxxxxxxxxxxxxxxxx",
                   hw_fp, body, 1, nonce4, sig4, clock_t4)
    log("  [FAIL] Wrong key was accepted!")
except ZeroTrustError:
    log("  [PASS] Wrong key rejected")

# Test 5: Timing attack resistance — hmac.compare_digest used
src = inspect.getsource(verify_request)
if "compare_digest" in src:
    log("  [PASS] Uses hmac.compare_digest (timing-safe)")
else:
    log("  [WARN] Does NOT use hmac.compare_digest — timing attack risk!")

# Test 6: ZeroTrustContext audit tag
ctx = ZeroTrustContext(hw_fp, seq, nonce)
tag = ctx.audit_tag()
assert tag.startswith("ZT:"), f"Bad tag prefix: {tag}"
log(f"  [PASS] Audit tag: {tag}")

# ═══════════════════════════════════════════════════════════════════
# 4b. Lamport Clock
# ═══════════════════════════════════════════════════════════════════
log("")
log("=" * 70)
log("4b. LAMPORT CLOCK")
log("=" * 70)


# Test 1: Monotonic increase
lc = LamportClock("NODE_A")
vals = [lc.tick() for _ in range(5)]
assert vals == [1, 2, 3, 4, 5], f"Expected [1..5], got {vals}"
log(f"  [PASS] Monotonic tick: {vals}")

# Test 2: Update rule — max(local, received) + 1
lc2 = LamportClock("NODE_B")
lc2._seq = 10
result = lc2.update(5)  # max(10, 5) + 1 = 11
assert result == 11, f"Expected 11, got {result}"
result2 = lc2.update(20)  # max(11, 20) + 1 = 21
assert result2 == 21, f"Expected 21, got {result2}"
log(f"  [PASS] Lamport update rule: max(10,5)+1=11, max(11,20)+1=21")

# Test 3: Replay protection — is_valid_seq
lc3 = LamportClock("NODE_C")
lc3._seq = 50
assert lc3.is_valid_seq(51) == True
assert lc3.is_valid_seq(50) == False
assert lc3.is_valid_seq(49) == False
log("  [PASS] Replay protection: seq must be > current")

# Test 4: Causality preservation
lc_a = LamportClock("A")
lc_b = LamportClock("B")
# A sends to B
seq_a = lc_a.tick()  # A=1
lc_b.update(seq_a)    # B=max(0,1)+1=2
# B sends to A
seq_b = lc_b.tick()   # B=3
lc_a.update(seq_b)    # A=max(1,3)+1=4
assert lc_a.current == 4 and lc_b.current == 3
log(f"  [PASS] Causality: A={lc_a.current}, B={lc_b.current}")

# Test 5: VectorClock happens_before
vc = VectorClock("N1", ["N1", "N2", "N3"])
v1 = vc.tick()  # {N1:1, N2:0, N3:0}
v2 = vc.tick()  # {N1:2, N2:0, N3:0}
assert vc.happens_before(v1, v2) == True
assert vc.happens_before(v2, v1) == False
log("  [PASS] VectorClock happens_before")

# Test 6: VectorClock concurrent
v_concurrent = {"N1": 1, "N2": 1, "N3": 0}
v_other = {"N1": 0, "N2": 0, "N3": 1}
assert vc.concurrent(v_concurrent, v_other) == True
log("  [PASS] VectorClock concurrent detection")

# Test 7: Thread safety
lc_mt = LamportClock("MT")
errors = []


def tick_many():
    for _ in range(1000):
        lc_mt.tick()


threads = [threading.Thread(target=tick_many) for _ in range(4)]
for t in threads:
    t.start()
for t in threads:
    t.join()
assert lc_mt.current == 4000, f"Expected 4000, got {lc_mt.current}"
log(f"  [PASS] Thread safety: 4 threads x 1000 ticks = {lc_mt.current}")

# ═══════════════════════════════════════════════════════════════════
# 4c. Security Guard (AQPU Flasher)
# ═══════════════════════════════════════════════════════════════════
log("")
log("=" * 70)
log("4c. SECURITY GUARD")
log("=" * 70)

# Patch storage to temp directory to avoid touching real files
tmpdir = tempfile.mkdtemp(prefix="audit_sg_")
sg_mod = sys.modules.get("core.security_guard")
if sg_mod is None:
    from core import security_guard as sg_mod

sg_mod._CFG_DIR = __import__("pathlib").Path(tmpdir)
sg_mod._GUARD_FILE = sg_mod._CFG_DIR / "security_guard.json"
sg_mod._HWID_FILE = sg_mod._CFG_DIR / "hwid.bin"
sg_mod._REGISTRY_FILE = sg_mod._CFG_DIR / "chips_registry.json"

# Test 1: OPEN mode (no key)
guard = sg_mod.SecurityGuard(license_key="")
assert guard.mode == "OPEN"
assert guard.is_alive() == True
log("  [PASS] OPEN mode: no key → always alive")

# Test 2: LICENSED mode with heartbeat
guard2 = sg_mod.SecurityGuard(license_key="A" * 40)
assert guard2.mode in ("LICENSED", "LOCKED")
log(f"  [PASS] Mode with key: {guard2.mode}")

# Test 3: Heartbeat generation and acceptance
hwid_hash = guard2.hwid_hash()
log(f"  [INFO] HWID hash: {hwid_hash}")

# Generate a valid heartbeat token
issued = sg_mod._utcnow_iso()
expires_dt = __import__("datetime").datetime.now(
    __import__("datetime").timezone.utc
) + __import__("datetime").timedelta(hours=72)
expires = expires_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
token_id = secrets.token_hex(8)
payload = f"{issued}|{expires}|{hwid_hash}|{token_id}"
sig = sg_mod._hmac("A" * 40, payload)
token = json.dumps({
    "issued_utc": issued,
    "expires_utc": expires,
    "hwid_hash": hwid_hash,
    "token_id": token_id,
    "sig": sig,
})
ok, msg = guard2.accept_heartbeat(token)
assert ok == True, f"Heartbeat rejected: {msg}"
log(f"  [PASS] Heartbeat accepted: {msg}")

# Test 4: Replay detection
ok2, msg2 = guard2.accept_heartbeat(token)
assert ok2 == False and "Replay" in msg2
log(f"  [PASS] Replay detected: {msg2}")

# Test 5: Forged signature rejected
bad_token = json.dumps({
    "issued_utc": issued, "expires_utc": expires,
    "hwid_hash": hwid_hash, "token_id": secrets.token_hex(8),
    "sig": "deadbeef" * 8,
})
ok3, msg3 = guard2.accept_heartbeat(bad_token)
assert ok3 == False and "signature" in msg3.lower()
log(f"  [PASS] Forged signature rejected: {msg3}")

# Test 6: HWID mismatch
other_hwid = hashlib.sha256(b"other_hardware").hexdigest()[:16]
tid6 = secrets.token_hex(8)
payload2 = f"{issued}|{expires}|{other_hwid}|{tid6}"
sig2 = sg_mod._hmac("A" * 40, payload2)
mismatch_token = json.dumps({
    "issued_utc": issued, "expires_utc": expires,
    "hwid_hash": other_hwid, "token_id": tid6,
    "sig": sig2,
})
ok4, msg4 = guard2.accept_heartbeat(mismatch_token)
log(f"  [INFO] HWID mismatch test: ok={ok4}, msg={msg4}")
assert ok4 == False, f"HWID mismatch should be rejected but got ok={ok4}"
assert "HWID" in msg4 or "mismatch" in msg4.lower(
), f"Expected HWID error, got: {msg4}"
log(f"  [PASS] HWID mismatch rejected: {msg4}")

# Test 7: Expired token rejected
past_issued = "2020-01-01T00:00:00Z"
past_expires = "2020-01-02T00:00:00Z"
tid7 = secrets.token_hex(8)
payload3 = f"{past_issued}|{past_expires}|{hwid_hash}|{tid7}"
sig3 = sg_mod._hmac("A" * 40, payload3)
expired_token = json.dumps({
    "issued_utc": past_issued, "expires_utc": past_expires,
    "hwid_hash": hwid_hash, "token_id": tid7,
    "sig": sig3,
})
ok5, msg5 = guard2.accept_heartbeat(expired_token)
log(f"  [INFO] Expired token test: ok={ok5}, msg={msg5}")
assert ok5 == False, f"Expired token should be rejected but got ok={ok5}"
assert "expired" in msg5.lower(
) or "Expired" in msg5, f"Expected expiry error, got: {msg5}"
log(f"  [PASS] Expired token rejected: {msg5}")

# Test 8: Emergency zeroize
guard3 = sg_mod.SecurityGuard(license_key="B" * 40)
# Create some files to wipe
(sg_mod._CFG_DIR / "test.txt").write_text("sensitive data")
ok6, msg6 = guard3.emergency_zeroize(confirm="ZEROIZE")
log(f"  [{'PASS' if ok6 else 'FAIL'}] Zeroize: {msg6}")
assert guard3._key == "" and guard3._hwid == ""
log("  [PASS] In-memory state cleared after zeroize")

# Test 9: Zeroize requires confirmation
guard4 = sg_mod.SecurityGuard(license_key="C" * 40)
ok7, msg7 = guard4.emergency_zeroize(confirm="wrong")
assert ok7 == False
log(f"  [PASS] Zeroize requires confirmation: {msg7}")

# Cleanup
shutil.rmtree(tmpdir, ignore_errors=True)

# ═══════════════════════════════════════════════════════════════════
# 4d. AQPU Verifier
# ═══════════════════════════════════════════════════════════════════
log("")
log("=" * 70)
log("4d. AQPU VERIFIER")
log("=" * 70)


# Test 1: Reference computation at known values
p_n0 = _compute_reference_p(0)
assert p_n0 == 0.0, f"n=0 should be 0.0, got {p_n0}"
log(f"  [PASS] n=0: P={p_n0}")

p_n4 = _compute_reference_p(4)
log(f"  [INFO] n=4: P={p_n4:.10f}")
# For n=4: theta=2^-2=0.25, k_raw=pi/(4*0.25)-0.5=pi-0.5≈2.6416, k_opt=3
# eps=3-2.6416=0.3584, phase=2*0.3584*0.25=0.1792, P=cos²(0.1792)≈0.9682
assert 0.96 < p_n4 < 0.98, f"n=4 P expected ~0.968, got {p_n4}"
log(f"  [PASS] n=4: P≈0.968 (expected range 0.96-0.98)")

# Test 2: Large n → P → 1.0
p_large = _compute_reference_p(100)
assert p_large > 0.999, f"n=100 should be ~1.0, got {p_large}"
log(f"  [PASS] n=100: P={p_large:.15f} (→1.0)")

# Test 3: n > 1023 → P = 1.0 exactly
p_over = _compute_reference_p(1024)
assert p_over == 1.0
log(f"  [PASS] n=1024: P={p_over} (analytic)")

# Test 4: HMAC verification roundtrip
puf_key = secrets.token_hex(16)
nonce_hex = secrets.token_hex(16)
p_val = 0.9682
# Compute HMAC as chip would
nonce_bytes = bytes.fromhex(nonce_hex)
p_bytes = struct.pack(">f", p_val)
domain = b"AQPU_COLLAPSE_V2"
msg = nonce_bytes + p_bytes + domain
correct_hmac = hmac.new(bytes.fromhex(puf_key), msg,
                        hashlib.sha256).hexdigest()
assert _verify_hmac(p_val, nonce_hex, correct_hmac, puf_key) == True
log("  [PASS] HMAC verification: correct signature accepted")

# Test 5: HMAC rejects tampered P
assert _verify_hmac(0.9999, nonce_hex, correct_hmac, puf_key) == False
log("  [PASS] HMAC verification: tampered P rejected")

# Test 6: HMAC rejects wrong key
assert _verify_hmac(p_val, nonce_hex, correct_hmac, "ff" * 16) == False
log("  [PASS] HMAC verification: wrong key rejected")

# Test 7: verify_stub returns oracle_hash
result = verify_stub(n=4, profile=VerifyProfile.PRODUCTION)
assert result["oracle_hash"] is not None
assert result["verified"] == False  # No chip response
assert result["P_ref"] > 0.96
log(f"  [PASS] verify_stub: oracle_hash={result['oracle_hash'][:16]}...")

# Test 8: Profile epsilon ordering
epsilons = [(p.name, _PROFILE_EPSILON[p]) for p in VerifyProfile]
log(f"  [INFO] Profile epsilons: {epsilons}")
assert _PROFILE_EPSILON[VerifyProfile.PRODUCTION] < _PROFILE_EPSILON[VerifyProfile.LEGACY]
log("  [PASS] PRODUCTION ε < LEGACY ε (tighter tolerance)")

# Test 9: Dynamic N range
n_values = set()
for _ in range(100):
    r = verify_stub()
    n_values.add(r["N"])
assert all(_N_MIN <= n <= _N_MAX for n in n_values)
log(f"  [PASS] Dynamic N range: [{min(n_values)}, {max(n_values)}] over 100 calls")

# Test 10: Constant-time comparison
src_v = inspect.getsource(_verify_hmac)
if "compare_digest" in src_v:
    log("  [PASS] HMAC uses constant-time comparison")
else:
    log("  [WARN] HMAC may not use constant-time comparison")

# ═══════════════════════════════════════════════════════════════════
# SUMMARY
# ═══════════════════════════════════════════════════════════════════
log("")
log("=" * 70)
log("TASK 4 SUMMARY")
log("=" * 70)
pass_count = sum(1 for r in results if "[PASS]" in r)
fail_count = sum(1 for r in results if "[FAIL]" in r)
warn_count = sum(1 for r in results if "[WARN]" in r)
log(f"  PASS: {pass_count}  |  FAIL: {fail_count}  |  WARN: {warn_count}")
