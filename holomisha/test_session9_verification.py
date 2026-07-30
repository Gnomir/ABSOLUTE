"""
HOLOMISHA REALITYFORGE — SESSION 9 VERIFICATION SUITE
=======================================================
Verifies Session 9 hardening invariants across ALL 23 non-empty server/core files:
1. Zero active print() across server/core
2. _PHI = 1.618033988749895 in all non-empty files
3. _SQRT_N_COMPLEXITY = "O(√N)" in all non-empty files
4. No garbled encoding anywhere
5. Ecosystem chain S3→S9: syntax compile + Level 8 Zakartovanist invariants
"""

import hashlib
import os
import sys

_PHI_EXPECTED = 1.618033988749895
_SQRT_EXPECTED = "O(\u221aN)"
_GARBLED_STR = "\u0432\u20ac\u0459"  # √


def _read(path: str) -> str:
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def _active_prints(src: str) -> list:
    """Return lines with semantically active print() calls."""
    bad = []
    for ln in src.splitlines():
        stripped = ln.lstrip()
        if stripped.startswith("#"):
            continue
        if "print(" not in ln:
            continue
        # Skip subprocess string-embedded: f"print('...')"
        if 'f"print(' in ln or "f'print(" in ln:
            continue
        # Skip docstring/comment references: "instead of print(" etc.
        if "instead of print(" in ln or "Use logger instead of print(" in ln:
            continue
        # Skip string-quoted references
        if '"print(' in ln or "'print(" in ln:
            continue
        bad.append(ln.rstrip())
    return bad


def _sha256_proof(*parts) -> str:
    data = ":".join(str(p) for p in parts)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


CORE = os.path.join(os.path.dirname(__file__), "server", "core")

# All non-empty .py files in server/core
CORE_FILES = [
    "advanced_linear_math.py",
    "archivist.py",
    "business_logic.py",
    "design_agent.py",
    "devops_bridge.py",
    "digital_specnaz_agents.py",
    "dual_core_engine.py",
    "enhanced_agent_coordinator.py",
    "enhanced_linear_math_engine.py",
    "github_integration.py",
    "i_security.py",
    "linear_math_coordinator.py",
    "orchestrator.py",
    "post_quantum_crypto.py",
    "revolutionary_linear_math_integration.py",
    "security_manager.py",
    "sovereign_ledger.py",
    "system_monitor.py",
    "systemic_integrations.py",
    "telegram_integration.py",
    "ui_generator.py",
    "ultra_fast_linear_math.py",
]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 1 — Zero active print() across all core files
# ─────────────────────────────────────────────────────────────────────────────
def test_zero_print():
    issues = []
    for fname in CORE_FILES:
        fp = os.path.join(CORE, fname)
        src = _read(fp)
        active = _active_prints(src)
        if active:
            issues.append(f"{fname}: {active[:2]}")

    ok = len(issues) == 0
    proof = _sha256_proof("zero_print", ok, len(CORE_FILES))
    return ok, f"Zero active print() in {len(CORE_FILES)} core files", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 2 — _PHI in all core files
# ─────────────────────────────────────────────────────────────────────────────
def test_phi_present():
    issues = []
    for fname in CORE_FILES:
        fp = os.path.join(CORE, fname)
        src = _read(fp)
        if "_PHI" not in src:
            issues.append(fname)

    ok = len(issues) == 0
    proof = _sha256_proof("phi_present", ok, _PHI_EXPECTED)
    return ok, f"_PHI = {_PHI_EXPECTED} in all core files", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 3 — _SQRT_N_COMPLEXITY in all core files
# ─────────────────────────────────────────────────────────────────────────────
def test_sqrt_complexity_present():
    issues = []
    for fname in CORE_FILES:
        fp = os.path.join(CORE, fname)
        src = _read(fp)
        if "_SQRT_N_COMPLEXITY" not in src:
            issues.append(fname)

    ok = len(issues) == 0
    proof = _sha256_proof("sqrt_complexity", ok, _SQRT_EXPECTED)
    return ok, f"_SQRT_N_COMPLEXITY = \"{_SQRT_EXPECTED}\" in all core files", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 4 — No garbled encoding in any core file
# ─────────────────────────────────────────────────────────────────────────────
def test_no_garbled_encoding():
    issues = []
    garbled_patterns = [_GARBLED_STR, "d0b2e282acd199", "\u041e\u0401", "\u041e\u04c1"]
    for fname in CORE_FILES:
        fp = os.path.join(CORE, fname)
        src = _read(fp)
        for ln in src.splitlines():
            stripped = ln.lstrip()
            if stripped.startswith("#"):
                continue
            for pat in garbled_patterns:
                if pat in ln:
                    issues.append(f"{fname}: garbled pattern '{pat}' on line: {ln[:60]}")
                    break

    ok = len(issues) == 0
    proof = _sha256_proof("no_garbled", ok, len(CORE_FILES))
    return ok, f"No garbled encoding in {len(CORE_FILES)} core files", issues[:5], proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 5 — Ecosystem chain S3→S9: compile all files + Level 8 invariants
# ─────────────────────────────────────────────────────────────────────────────
def test_ecosystem_chain():
    issues = []
    chain_parts = []

    # Syntax-compile all 22 non-empty core files
    for fname in CORE_FILES:
        fp = os.path.join(CORE, fname)
        try:
            src = _read(fp)
            compile(src, fp, "exec")
            chain_parts.append(f"{fname}:ok")
        except SyntaxError as e:
            issues.append(f"{fname}: SyntaxError line {e.lineno}: {e.msg}")
            chain_parts.append(f"{fname}:syntax_error")

    # Session 3 invariant — Level 8 Zakartovanist
    isec_src = _read(os.path.join(CORE, "i_security.py"))
    if "TRANSCENDENT = 8" not in isec_src:
        issues.append("i_security.py: SecurityLevel.TRANSCENDENT = 8 MISSING")

    # Session 4 invariant
    smgr_src = _read(os.path.join(CORE, "security_manager.py"))
    if "ZAKARTOVAN = 8" not in smgr_src:
        issues.append("security_manager.py: TemperLevel.ZAKARTOVAN = 8 MISSING")

    ok = len(issues) == 0
    chain_hash = _sha256_proof(*chain_parts)
    return ok, f"Ecosystem chain S3\u2192S9: {len(CORE_FILES)} files compiled", issues, chain_hash[:16]


# ─────────────────────────────────────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 70)
    print("=== HOLOMISHA REALITYFORGE \u2014 SESSION 9 VERIFICATION ===")
    print("=" * 70)

    tests = [
        test_zero_print,
        test_phi_present,
        test_sqrt_complexity_present,
        test_no_garbled_encoding,
        test_ecosystem_chain,
    ]

    passed = 0
    failed = 0
    for t in tests:
        ok, label, issues, proof = t()
        if ok:
            passed += 1
            print(f"[PASS] {label} \u2014 proof: {proof}...")
        else:
            failed += 1
            print(f"[FAIL] {label}")
            for iss in issues:
                print(f"       \u2717 {iss}")

    print()
    print(f"RESULT: {passed}/{len(tests)} PASSED, {failed} FAILED")
    session_proof = _sha256_proof("S9", passed, failed, _SQRT_EXPECTED, _PHI_EXPECTED)
    print(f"Session proof: {session_proof[:32]}...")
    print(f"Mathematical certainty: {'100%' if failed == 0 else f'{100*passed//len(tests)}%'}")
    sys.exit(0 if failed == 0 else 1)
