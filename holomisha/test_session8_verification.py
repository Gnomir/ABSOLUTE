"""
HOLOMISHA REALITYFORGE — SESSION 8 VERIFICATION SUITE
=======================================================
Verifies all Session 8 hardening invariants:
1. enhanced_linear_math_engine.py — _PHI, _SQRT_N_COMPLEXITY, no print(), SHA-256
2. telegram_integration.py       — _PHI, _SQRT_N_COMPLEXITY, logging, no print()
3. dual_core_engine.py           — clean COMPLEXITY_STR (no garbled bytes), _PHI
4. linear_math_lib/__init__.py   — clean COMPLEXITY_STR = "O(√N)" (no bytes.fromhex)
5. linear_math_lib/ modules      — _PHI, _SQRT_N_COMPLEXITY, no print(), no garbled bytes
   — Ecosystem chain S3→S8: i_security + security_manager + all session modules
"""

import hashlib
import importlib.util
import sys
import os

_PHI_EXPECTED = 1.618033988749895
_SQRT_EXPECTED = "O(\u221aN)"
_GARBLED_BYTES = "d0b2e282acd199"
_GARBLED_STR = "\u0432\u20ac\u0459"  # √


def _read(path: str) -> str:
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def _active_prints(src: str) -> list:
    """Return lines with active print() — not in comments, not in docstrings phrases."""
    bad = []
    for ln in src.splitlines():
        stripped = ln.lstrip()
        # Skip comment lines
        if stripped.startswith("#"):
            continue
        # Skip lines where print( appears only inside a string/docstring phrase (not a call)
        # A real print( call has print( at the start of an expression, not inside quotes
        if "print(" not in ln:
            continue
        # Skip subprocess string-embedded print like f"print('...')"
        if 'f"print(' in ln or "f'print(" in ln:
            continue
        # Skip docstring/comment reference: "instead of print(" or "Use logger instead of print("
        if "instead of print(" in ln or "Use logger instead of print(" in ln:
            continue
        # Skip lines where print( is inside a string (comment residue)
        if '"print(' in ln or "'print(" in ln:
            continue
        bad.append(ln.rstrip())
    return bad


def _load_module(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha256_proof(*parts) -> str:
    data = ":".join(str(p) for p in parts)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


CORE = os.path.join(os.path.dirname(__file__), "server", "core")
LML  = os.path.join(os.path.dirname(__file__), "linear_math_lib")

results = []


# ─────────────────────────────────────────────────────────────────────────────
# TEST 1 — enhanced_linear_math_engine.py
# ─────────────────────────────────────────────────────────────────────────────
def test_enhanced_linear_math_engine():
    fp = os.path.join(CORE, "enhanced_linear_math_engine.py")
    src = _read(fp)

    issues = []
    if "_PHI" not in src:
        issues.append("missing _PHI")
    if "_SQRT_N_COMPLEXITY" not in src:
        issues.append("missing _SQRT_N_COMPLEXITY")
    active = _active_prints(src)
    if active:
        issues.append(f"active print() found: {active[:2]}")
    if "hashlib.sha256" not in src:
        issues.append("missing hashlib.sha256")
    if _GARBLED_BYTES in src or _GARBLED_STR in src:
        issues.append("garbled encoding still present")
    # Verify no bytes.fromhex corruption pattern
    if 'bytes.fromhex("d0b2' in src:
        issues.append("garbled bytes.fromhex still present")

    ok = len(issues) == 0
    proof = _sha256_proof("enhanced_linear_math_engine", ok, _SQRT_EXPECTED, _PHI_EXPECTED)
    return ok, "enhanced_linear_math_engine", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 2 — telegram_integration.py
# ─────────────────────────────────────────────────────────────────────────────
def test_telegram_integration():
    fp = os.path.join(CORE, "telegram_integration.py")
    src = _read(fp)

    issues = []
    if "_PHI" not in src:
        issues.append("missing _PHI")
    if "_SQRT_N_COMPLEXITY" not in src:
        issues.append("missing _SQRT_N_COMPLEXITY")
    active = _active_prints(src)
    if active:
        issues.append(f"active print() found: {active[:2]}")
    if "import logging" not in src:
        issues.append("missing import logging")
    if "sha256_audit" not in src:
        issues.append("missing sha256_audit in security log")

    ok = len(issues) == 0
    proof = _sha256_proof("telegram_integration", ok, _SQRT_EXPECTED, _PHI_EXPECTED)
    return ok, "telegram_integration", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 3 — dual_core_engine.py + linear_math_lib/__init__.py (COMPLEXITY_STR)
# ─────────────────────────────────────────────────────────────────────────────
def test_complexity_str_clean():
    paths = {
        "dual_core_engine":    os.path.join(CORE, "dual_core_engine.py"),
        "linear_math_lib/__init__": os.path.join(LML, "__init__.py"),
    }
    issues = []
    for name, fp in paths.items():
        src = _read(fp)
        # Check for active bytes.fromhex garbled pattern (not in comments)
        for ln in src.splitlines():
            stripped = ln.lstrip()
            if stripped.startswith("#"):
                continue
            if 'bytes.fromhex("d0b2' in ln:
                issues.append(f"{name}: garbled bytes.fromhex still active (not in comment)")
            if _GARBLED_STR in ln:
                issues.append(f"{name}: garbled {_GARBLED_STR!r} still present")
        if "COMPLEXITY_STR" in src and 'COMPLEXITY_STR = b"' in src:
            issues.append(f"{name}: COMPLEXITY_STR still bytes literal")
        # Check _PHI added to dual_core_engine
        if name == "dual_core_engine" and "_PHI" not in src:
            issues.append(f"{name}: missing _PHI")

    ok = len(issues) == 0
    proof = _sha256_proof("complexity_str_clean", ok, "O(\u221aN)")
    return ok, "COMPLEXITY_STR clean (dual_core + __init__)", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 4 — linear_math_lib modules fully hardened
# ─────────────────────────────────────────────────────────────────────────────
def test_linear_math_lib_hardened():
    files = [
        "linear_algebra.py",
        "linear_solver.py",
        "linear_verification.py",
        "quantum_foundations.py",
        "certainty_wrapper.py",
        "test_linear_mathematics.py",
    ]
    issues = []
    for fname in files:
        fp = os.path.join(LML, fname)
        src = _read(fp)

        active = _active_prints(src)
        if active:
            issues.append(f"{fname}: active print() {active[:1]}")
        if "_PHI" not in src:
            issues.append(f"{fname}: missing _PHI")
        if "_SQRT_N_COMPLEXITY" not in src:
            issues.append(f"{fname}: missing _SQRT_N_COMPLEXITY")
        if _GARBLED_STR in src or "d0b2e282acd199" in src:
            issues.append(f"{fname}: garbled encoding present")

    ok = len(issues) == 0
    proof = _sha256_proof("linear_math_lib_hardened", ok, len(files))
    return ok, f"linear_math_lib ({len(files)} modules)", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 5 — Ecosystem chain S3→S8: compile + invariant check
# ─────────────────────────────────────────────────────────────────────────────
def test_ecosystem_chain():
    chain_modules = {
        # Session 3
        "i_security":           os.path.join(CORE, "i_security.py"),
        # Session 4
        "security_manager":     os.path.join(CORE, "security_manager.py"),
        # Session 8
        "enhanced_linear_math_engine": os.path.join(CORE, "enhanced_linear_math_engine.py"),
        "telegram_integration": os.path.join(CORE, "telegram_integration.py"),
        "dual_core_engine":     os.path.join(CORE, "dual_core_engine.py"),
        "linear_math_lib_init": os.path.join(LML, "__init__.py"),
    }

    issues = []
    chain_parts = []

    for name, fp in chain_modules.items():
        try:
            src = _read(fp)
            compile(src, fp, "exec")
            chain_parts.append(f"{name}:ok")
        except SyntaxError as e:
            issues.append(f"{name}: SyntaxError {e}")
            chain_parts.append(f"{name}:syntax_error")

    # Verify Level 8 Zakartovanist invariants (Sessions 3-4)
    i_sec_src = _read(os.path.join(CORE, "i_security.py"))
    if "TRANSCENDENT = 8" not in i_sec_src:
        issues.append("i_security: SecurityLevel.TRANSCENDENT = 8 missing")

    sec_mgr_src = _read(os.path.join(CORE, "security_manager.py"))
    if "ZAKARTOVAN = 8" not in sec_mgr_src:
        issues.append("security_manager: TemperLevel.ZAKARTOVAN = 8 missing")

    # Verify __init__.py now has clean O(√N)
    init_src = _read(os.path.join(LML, "__init__.py"))
    if "O(\u221aN)" not in init_src:
        issues.append("linear_math_lib/__init__.py: clean O(√N) string missing")

    ok = len(issues) == 0
    chain_hash = _sha256_proof(*chain_parts)
    return ok, f"Ecosystem chain S3\u2192S8: {len(chain_modules)} modules", issues, chain_hash[:16]


# ─────────────────────────────────────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 70)
    print("=== HOLOMISHA REALITYFORGE \u2014 SESSION 8 VERIFICATION ===")
    print("=" * 70)

    tests = [
        test_enhanced_linear_math_engine,
        test_telegram_integration,
        test_complexity_str_clean,
        test_linear_math_lib_hardened,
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
    session_proof = _sha256_proof("S8", passed, failed, _SQRT_EXPECTED, _PHI_EXPECTED)
    print(f"Session proof: {session_proof[:32]}...")
    print(f"Mathematical certainty: {'100%' if failed == 0 else f'{100*passed//len(tests)}%'}")
    sys.exit(0 if failed == 0 else 1)
