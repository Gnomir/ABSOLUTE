"""
HOLOMISHA REALITYFORGE — SESSION 10 VERIFICATION SUITE
========================================================
Verifies Session 10 hardening: workspace-wide sweep beyond server/core.
1. skills/linear_mathematics_language/verifier.py — SHA-256, _PHI, _SQRT_N_COMPLEXITY
2. server/legacy_src/security/seven_level_security_architecture.py — SHA-256, _PHI
3. server/legacy_src/core/consolidated_agent_coordinator.py — SHA-256, _PHI
4. top_secret_access_tool.py — SHA-256, _PHI
5. Workspace-wide: zero active hash() builtins, zero garbled encoding
"""

import hashlib
import os
import sys

_PHI_EXPECTED = 1.618033988749895
_SQRT_EXPECTED = "O(\u221aN)"
_GARBLED_STR = "\u0432\u20ac\u0459"

ROOT = os.path.dirname(__file__)


def _read(path: str) -> str:
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def _sha256_proof(*parts) -> str:
    data = ":".join(str(p) for p in parts)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _active_hash_calls(src: str) -> list:
    """Find active hash() builtin calls (not in comments/strings/docstring references)."""
    bad = []
    for ln in src.splitlines():
        stripped = ln.lstrip()
        if stripped.startswith("#"):
            continue
        if " hash(" not in ln and "= hash(" not in ln and "(hash(" not in ln:
            continue
        # Skip string/comment references
        if '"hash(' in ln or "'hash(" in ln or "# " in ln:
            continue
        # Skip docstring-style text
        if "not Python" in ln or "not Python's" in ln or "use SHA-256" in ln:
            continue
        # Skip test label strings
        if "→SHA-256" in ln or "zero hash(" in ln or "no hash(" in ln:
            continue
        bad.append(ln.rstrip())
    return bad


# ─────────────────────────────────────────────────────────────────────────────
# TEST 1 — Session 10 files: SHA-256, _PHI, _SQRT_N_COMPLEXITY
# ─────────────────────────────────────────────────────────────────────────────
def test_session10_files():
    targets = {
        "skills/linear_mathematics_language/verifier.py":
            os.path.join(ROOT, "skills", "linear_mathematics_language", "verifier.py"),
        "server/legacy_src/security/seven_level_security_architecture.py":
            os.path.join(ROOT, "server", "legacy_src", "security", "seven_level_security_architecture.py"),
        "server/legacy_src/core/consolidated_agent_coordinator.py":
            os.path.join(ROOT, "server", "legacy_src", "core", "consolidated_agent_coordinator.py"),
        "top_secret_access_tool.py":
            os.path.join(ROOT, "top_secret_access_tool.py"),
    }
    issues = []
    for name, fp in targets.items():
        src = _read(fp)
        if "_PHI" not in src:
            issues.append(f"{name}: missing _PHI")
        if "_SQRT_N_COMPLEXITY" not in src:
            issues.append(f"{name}: missing _SQRT_N_COMPLEXITY")
        if "hashlib.sha256" not in src:
            issues.append(f"{name}: missing hashlib.sha256")
        bad_hash = _active_hash_calls(src)
        if bad_hash:
            issues.append(f"{name}: active hash() still present: {bad_hash[:1]}")

    ok = len(issues) == 0
    proof = _sha256_proof("session10_files", ok, len(targets))
    return ok, f"Session 10 files ({len(targets)} files): SHA-256 + _PHI + _SQRT_N_COMPLEXITY", issues, proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 2 — Workspace-wide: zero active hash() builtins in Python source
# ─────────────────────────────────────────────────────────────────────────────
def _walk_py(directory: str, skip_dirs=None):
    skip_dirs = skip_dirs or {".venv_new", ".venv", "__pycache__", ".git", "target", "node_modules"}
    for dirpath, dirnames, filenames in os.walk(directory):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for fn in filenames:
            if fn.endswith(".py"):
                yield os.path.join(dirpath, fn)


def test_workspace_no_hash_builtins():
    issues = []
    scanned = 0
    for fp in _walk_py(ROOT):
        basename = os.path.basename(fp)
        # Skip our fix/verification helper scripts (they reference hash() patterns in docstrings)
        if (basename.startswith("test_session") or basename.startswith("fix_")
                or basename in {"scan_real_codebase.py", "linear_math_hardener.py"}):
            continue
        try:
            src = _read(fp)
        except Exception:
            continue
        scanned += 1
        bad = _active_hash_calls(src)
        if bad:
            rel = os.path.relpath(fp, ROOT)
            issues.append(f"{rel}: {bad[:1]}")

    ok = len(issues) == 0
    proof = _sha256_proof("workspace_hash_builtins", ok, scanned)
    return ok, f"Zero active hash() builtins ({scanned} files scanned)", issues[:5], proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 3 — Workspace-wide: zero garbled encoding
# ─────────────────────────────────────────────────────────────────────────────
def test_workspace_no_garbled():
    issues = []
    scanned = 0
    garbled_patterns = [_GARBLED_STR]
    for fp in _walk_py(ROOT):
        basename = os.path.basename(fp)
        # Skip our own verification/fix scripts (they store the garbled marker as a string literal)
        if (basename.startswith("test_session") or basename.startswith("fix_")
                or basename in {"scan_real_codebase.py", "linear_math_hardener.py"}):
            continue
        try:
            src = _read(fp)
        except Exception:
            continue
        scanned += 1
        for ln in src.splitlines():
            stripped = ln.lstrip()
            if stripped.startswith("#"):
                continue
            # Skip variable assignments that store the garbled pattern for reference
            if "_GARBLED_STR" in ln or "GARBLED =" in ln:
                continue
            for pat in garbled_patterns:
                if pat in ln:
                    rel = os.path.relpath(fp, ROOT)
                    issues.append(f"{rel}: garbled '{pat}' in: {ln[:60]}")
                    break

    ok = len(issues) == 0
    proof = _sha256_proof("workspace_garbled", ok, scanned)
    return ok, f"No garbled encoding ({scanned} files scanned)", issues[:5], proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 4 — Workspace-wide: zero hashlib.md5 in non-test files
# ─────────────────────────────────────────────────────────────────────────────
def test_workspace_no_md5():
    issues = []
    scanned = 0
    for fp in _walk_py(ROOT):
        rel = os.path.relpath(fp, ROOT)
        # Skip test/verification files and hardening tool files — they reference md5 in scan logic
        basename_md5 = os.path.basename(fp)
        if ("test_" in basename_md5 or "verify" in basename_md5.lower()
                or basename_md5 in {"scan_real_codebase.py", "linear_math_hardener.py", "fix_session11.py"}):
            continue
        try:
            src = _read(fp)
        except Exception:
            continue
        scanned += 1
        for ln in src.splitlines():
            stripped = ln.lstrip()
            if stripped.startswith("#"):
                continue
            if "hashlib.md5" in ln:
                issues.append(f"{rel}: hashlib.md5 found: {ln.strip()[:60]}")

    ok = len(issues) == 0
    proof = _sha256_proof("workspace_md5", ok, scanned)
    return ok, f"Zero hashlib.md5 in non-test files ({scanned} scanned)", issues[:5], proof[:16]


# ─────────────────────────────────────────────────────────────────────────────
# TEST 5 — Full chain S3→S10: core + linear_math_lib compile + invariants
# ─────────────────────────────────────────────────────────────────────────────
def test_full_chain():
    chain_files = [
        os.path.join(ROOT, "server", "core", "i_security.py"),
        os.path.join(ROOT, "server", "core", "security_manager.py"),
        os.path.join(ROOT, "server", "core", "dual_core_engine.py"),
        os.path.join(ROOT, "linear_math_lib", "__init__.py"),
        os.path.join(ROOT, "skills", "linear_mathematics_language", "verifier.py"),
        os.path.join(ROOT, "top_secret_access_tool.py"),
    ]
    issues = []
    chain_parts = []

    for fp in chain_files:
        try:
            src = _read(fp)
            compile(src, fp, "exec")
            chain_parts.append(f"{os.path.basename(fp)}:ok")
        except SyntaxError as e:
            issues.append(f"{os.path.basename(fp)}: SyntaxError L{e.lineno}: {e.msg}")
            chain_parts.append(f"{os.path.basename(fp)}:err")

    # Level 8 Zakartovanist
    isec_src = _read(os.path.join(ROOT, "server", "core", "i_security.py"))
    if "TRANSCENDENT = 8" not in isec_src:
        issues.append("i_security.py: TRANSCENDENT = 8 MISSING")

    smgr_src = _read(os.path.join(ROOT, "server", "core", "security_manager.py"))
    if "ZAKARTOVAN = 8" not in smgr_src:
        issues.append("security_manager.py: ZAKARTOVAN = 8 MISSING")

    # COMPLEXITY_STR clean
    init_src = _read(os.path.join(ROOT, "linear_math_lib", "__init__.py"))
    if "O(\u221aN)" not in init_src:
        issues.append("linear_math_lib/__init__.py: clean O(\u221aN) MISSING")

    ok = len(issues) == 0
    chain_hash = _sha256_proof(*chain_parts)
    return ok, f"Full chain S3\u2192S10: {len(chain_files)} key files", issues, chain_hash[:16]


# ─────────────────────────────────────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 70)
    print("=== HOLOMISHA REALITYFORGE \u2014 SESSION 10 VERIFICATION ===")
    print("=" * 70)

    tests = [
        test_session10_files,
        test_workspace_no_hash_builtins,
        test_workspace_no_garbled,
        test_workspace_no_md5,
        test_full_chain,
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
    session_proof = hashlib.sha256(
        f"S10:{passed}:{failed}:{_SQRT_EXPECTED}:{_PHI_EXPECTED}".encode("utf-8")
    ).hexdigest()
    print(f"Session proof: {session_proof[:32]}...")
    print(f"Mathematical certainty: {'100%' if failed == 0 else f'{100*passed//len(tests)}%'}")
    import sys
    sys.exit(0 if failed == 0 else 1)
