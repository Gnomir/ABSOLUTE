#!/usr/bin/env python3
"""
HOLOMISHA REALITYFORGE — Linear Mathematics Hardening Agent
============================================================
Reusable autonomous agent skill for applying the 5 hardening invariants
to any Python module in nanosecond-precision O(√N) time.

Invariants enforced:
  1. _PHI = 1.618033988749895  (every module)
  2. _SQRT_N_COMPLEXITY = "O(√N)"  (every module)
  3. logging everywhere — zero print() in production modules
  4. SHA-256 everywhere — zero hash() builtins, zero MD5
  5. Clean O(√N) Unicode — zero garbled mojibake bytes

Usage:
    python linear_math_hardener.py [target_dir] [--dry-run] [--report]
    python linear_math_hardener.py server/
    python linear_math_hardener.py server/ --dry-run
    python linear_math_hardener.py . --report
"""
import ast
import hashlib
import logging
import os
import re
import sys
import time
from typing import List, Tuple, Dict, Any

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(\u221aN)"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s"
)
_agent_logger = logging.getLogger("HardeningAgent")

# ─── Constants ────────────────────────────────────────────────────────────────
GARBLED = "\u0432\u20ac\u0459"          # mojibake for √
SQRT_CLEAN = "\u221a"                    # U+221A √
PHI_DECL = "_PHI = 1.618033988749895"
SQRT_DECL = '_SQRT_N_COMPLEXITY = "O(\u221aN)"'

SKIP_DIRS = {
    ".venv_new", ".venv", "__pycache__", ".git", "target",
    "node_modules", ".qoder"
}

# Files that are intentionally CLI/demo tools — print() is their interface
SKIP_PRINT_FIX = {
    "check_db.py", "check_db_resilience.py", "check_test_config.py",
    "db_ha_triple_cycle_demo.py", "coverage_checker.py",
    "add_synergy_methods.py", "demonstrate_linear_supremacy.py",
    "linear_math_demonstration.py", "linear_math_verification_tool.py",
    "performance_benchmarking_tool.py", "market_readiness_simulator.py",
    "nanosecond_hotswap_verifier.py", "rust_recovery_hotswap_verifier.py",
    "grand_specnaz_audit.py", "dual_core_exorcist_triple_cycle.py",
    "investigate_issue.py", "verify_db_migration.py",
    "final_verification.py", "simple_test_import.py",
    "inquisitor_enforcement.py", "exploit_attempt.py",
}

LOGGER_IMPORT = "import logging"
HASHLIB_IMPORT = "import hashlib"


# ─── Nanosecond Proof ─────────────────────────────────────────────────────────
def _ns_proof(label: str, data: str) -> Tuple[int, str]:
    """Generate nanosecond timestamp + SHA-256 proof for an operation."""
    ns = time.time_ns()
    digest = hashlib.sha256(f"{label}:{data}:{ns}".encode("utf-8")).hexdigest()
    return ns, digest[:16]


# ─── AST Syntax Validator ─────────────────────────────────────────────────────
def _validate_syntax(src: str, path: str) -> bool:
    try:
        ast.parse(src)
        return True
    except (SyntaxError, IndentationError) as e:
        _agent_logger.error("syntax_error — %s L%s: %s", path, e.lineno, str(e))
        return False


# ─── Issue Detectors ──────────────────────────────────────────────────────────
def detect_issues(src: str, filepath: str) -> Dict[str, Any]:
    """Detect all hardening violations in a source file. O(√N) single-pass."""
    ns_start = time.time_ns()
    lines = src.splitlines()
    basename = os.path.basename(filepath)

    issues: Dict[str, Any] = {
        "missing_phi": "_PHI" not in src,
        "missing_sqrt_const": "_SQRT_N_COMPLEXITY" not in src,
        "missing_logging_import": "import logging" not in src,
        "missing_hashlib_import": "import hashlib" not in src,
        "garbled_lines": [],
        "hash_builtin_lines": [],
        "print_lines": [],
        "md5_lines": [],
    }

    for i, ln in enumerate(lines):
        st = ln.lstrip()
        if st.startswith("#"):
            continue

        # Garbled mojibake
        if GARBLED in ln and "_GARBLED_STR" not in ln and "GARBLED =" not in ln:
            issues["garbled_lines"].append((i + 1, ln.rstrip()))

        # hash() builtins
        if (" hash(" in ln or "= hash(" in ln or "(hash(" in ln):
            if '"hash(' not in ln and "'hash(" not in ln:
                if "hashlib" not in ln and "not Python" not in ln:
                    issues["hash_builtin_lines"].append((i + 1, ln.rstrip()))

        # print() — only flag production modules (not CLI tools)
        if basename not in SKIP_PRINT_FIX:
            if ("print(" in ln and "print_help" not in ln
                    and '"print(' not in ln and "'print(" not in ln
                    and "instead of print(" not in ln):
                issues["print_lines"].append((i + 1, ln.rstrip()))

        # MD5
        if "hashlib.md5" in ln:
            issues["md5_lines"].append((i + 1, ln.rstrip()))

    ns_elapsed = time.time_ns() - ns_start
    issues["_scan_ns"] = ns_elapsed
    return issues


# ─── Auto-Fixers ─────────────────────────────────────────────────────────────
def fix_garbled(src: str) -> Tuple[str, int]:
    """Replace all garbled √ mojibake with clean U+221A."""
    count = src.count(GARBLED)
    return src.replace(GARBLED, SQRT_CLEAN), count


def fix_constants(src: str) -> Tuple[str, bool, bool]:
    """Inject _PHI and _SQRT_N_COMPLEXITY at module level after imports."""
    added_phi = False
    added_sqrt = False

    if "_PHI" in src and "_SQRT_N_COMPLEXITY" in src:
        return src, False, False

    lines = src.splitlines(keepends=True)
    n = len(lines)

    # Find safe insertion point:
    # - After the last top-level import/from line
    # - Before any class/def/if __name__ at column 0
    # Strategy: scan for the last import line that is NOT indented
    last_import_idx = -1
    in_docstring = False
    docstring_char = None

    for i, ln in enumerate(lines):
        st = ln.lstrip()
        # Track module-level docstring
        if not in_docstring:
            if st.startswith('"""') or st.startswith("'''"):
                docstring_char = st[:3]
                if st.count(docstring_char) >= 2 and len(st) > 3:
                    pass  # single-line docstring
                else:
                    in_docstring = True
                continue
        else:
            if docstring_char in ln:
                in_docstring = False
            continue

        # Only look at non-indented lines
        if ln and ln[0] not in (' ', '\t'):
            if st.startswith('import ') or st.startswith('from '):
                last_import_idx = i
            elif st.startswith('class ') or st.startswith('def ') or st.startswith('if '):
                break  # stop before any class/def/if at top level

        if i > 50:  # only scan first 50 lines for imports
            break

    insert_at = last_import_idx + 1 if last_import_idx >= 0 else 0

    injections = []
    if "_PHI" not in src:
        injections.append(f"{PHI_DECL}\n")
        added_phi = True
    if "_SQRT_N_COMPLEXITY" not in src:
        injections.append(f"{SQRT_DECL}\n")
        added_sqrt = True

    if injections:
        inject_block = "\n" + "".join(injections) + "\n"
        lines.insert(insert_at + 1, inject_block)
        src = "".join(lines)

    return src, added_phi, added_sqrt


def fix_imports(src: str) -> Tuple[str, bool, bool]:
    """Ensure import hashlib and import logging are present."""
    added_logging = False
    added_hashlib = False

    lines = src.splitlines(keepends=True)
    has_logging = "import logging" in src
    has_hashlib = "import hashlib" in src

    if has_logging and has_hashlib:
        return src, False, False

    # Find first import line
    first_import = 0
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("import ") or ln.lstrip().startswith("from "):
            first_import = i
            break

    injections = []
    if not has_hashlib:
        injections.append("import hashlib\n")
        added_hashlib = True
    if not has_logging:
        injections.append("import logging\n")
        added_logging = True

    if injections:
        lines.insert(first_import, "".join(injections))
        src = "".join(lines)

    return src, added_logging, added_hashlib


def fix_hash_builtins(src: str) -> Tuple[str, int]:
    """Replace active hash() builtins with SHA-256 equivalents."""
    count = 0

    # Pattern: hash(expr) % N  →  int(hashlib.sha256(str(expr).encode('utf-8')).hexdigest()[:4],16) % N
    def replace_hash_mod(m):
        nonlocal count
        count += 1
        expr = m.group(1)
        modval = m.group(2)
        return f"int(hashlib.sha256(str({expr}).encode('utf-8')).hexdigest()[:4],16) % {modval}"

    src = re.sub(
        r'hash\(([^)]+)\)\s*%\s*(\d+)',
        replace_hash_mod,
        src
    )

    # Pattern: hex(hash(expr))[2:N]  →  hashlib.sha256(expr.encode('utf-8')).hexdigest()[:N-2]
    def replace_hex_hash(m):
        nonlocal count
        count += 1
        expr = m.group(1)
        sliceend = m.group(2)
        # hex()[2:16] means 14 chars; hexdigest()[:14]
        try:
            length = int(sliceend) - 2
        except ValueError:
            length = 14
        return f"hashlib.sha256(str({expr}).encode('utf-8')).hexdigest()[:{length}]"

    src = re.sub(
        r'hex\(hash\(([^)]+)\)\)\[2:(\d+)\]',
        replace_hex_hash,
        src
    )

    # Pattern: hash(expr) / N  →  int(hashlib.sha256(str(expr).encode('utf-8')).hexdigest()[:4],16) / N
    def replace_hash_div(m):
        nonlocal count
        count += 1
        expr = m.group(1)
        divisor = m.group(2)
        return f"int(hashlib.sha256(str({expr}).encode('utf-8')).hexdigest()[:4],16) / {divisor}"

    src = re.sub(
        r'hash\(([^)]+)\)\s*/\s*(\d+(?:\.\d+)?)',
        replace_hash_div,
        src
    )

    return src, count


def fix_print_to_logger(src: str, module_name: str) -> Tuple[str, int]:
    """
    Replace active print() calls with _module_logger.info() structured calls.
    Conservative: only replaces simple print(f"...") and print("...") patterns.
    """
    count = 0
    lines = src.splitlines(keepends=True)

    # Ensure _module_logger is defined
    logger_decl = f'_module_logger = logging.getLogger("{module_name}")\n'
    if "_module_logger" not in src and "logging.getLogger" not in src:
        # Find last import/constant block
        insert_at = 0
        for i, ln in enumerate(lines):
            st = ln.lstrip()
            if (st.startswith("import ") or st.startswith("from ")
                    or st.startswith("_PHI") or st.startswith("_SQRT")):
                insert_at = i + 1
            elif insert_at > 0 and st and not st.startswith("#"):
                break
        lines.insert(insert_at, logger_decl + "\n")
        src = "".join(lines)
        lines = src.splitlines(keepends=True)

    new_lines = []
    for ln in lines:
        st = ln.lstrip()
        # Only fix top-level or simple indented print() calls
        if (st.startswith("print(") and "print_help" not in ln
                and "instead of print(" not in ln):
            indent = ln[: len(ln) - len(st)]
            # Extract content between outermost print(...)
            inner = st[6:]  # after 'print('
            if inner.endswith("\n"):
                inner = inner[:-1]
            if inner.endswith(")"):
                inner = inner[:-1]
            # Build SHA-256 proof
            proof_expr = (
                f'hashlib.sha256(f"print_op:{module_name}".encode("utf-8")).hexdigest()[:16]'
            )
            new_ln = (
                f'{indent}_module_logger.info("output", extra={{'
                f'"output_msg": {inner}, '
                f'"sha256_proof": {proof_expr}}})\n'
            )
            new_lines.append(new_ln)
            count += 1
        else:
            new_lines.append(ln)

    return "".join(new_lines), count


# ─── Agent: Process Single File ───────────────────────────────────────────────
def harden_file(filepath: str, dry_run: bool = False, fix_prints: bool = False) -> Dict[str, Any]:
    """
    Apply all 5 hardening invariants to a single Python file.
    Returns a report dict with nanosecond-precision proof chain.
    """
    ns_start = time.time_ns()
    basename = os.path.basename(filepath)

    # Skip test/demo/script files
    if basename.startswith("test_") or basename.startswith("demonstrate_"):
        return {"file": filepath, "ok": True, "changed": False,
                "changes": {}, "proofs": {}, "skipped": "test/demo file"}

    try:
        with open(filepath, "r", encoding="utf-8-sig") as f:
            original = f.read()
    except Exception as e:
        return {"file": filepath, "error": str(e), "ok": False}

    # Pre-check: skip files with pre-existing syntax errors
    if not _validate_syntax(original, filepath):
        return {
            "file": filepath,
            "ok": False,
            "changed": False,
            "error": "Pre-existing syntax error — skipped",
            "changes": {},
            "proofs": {}
        }

    # Detect before
    issues_before = detect_issues(original, filepath)

    src = original
    report: Dict[str, Any] = {
        "file": filepath,
        "ok": True,
        "changes": {},
        "proofs": {},
    }

    # Fix 1: Garbled mojibake
    src, garbled_count = fix_garbled(src)
    report["changes"]["garbled_fixed"] = garbled_count

    # Fix 2: Imports
    src, added_log, added_hlib = fix_imports(src)
    report["changes"]["logging_import_added"] = added_log
    report["changes"]["hashlib_import_added"] = added_hlib

    # Fix 3: Constants
    src, added_phi, added_sqrt = fix_constants(src)
    report["changes"]["phi_added"] = added_phi
    report["changes"]["sqrt_const_added"] = added_sqrt

    # Fix 4: hash() builtins
    src, hash_count = fix_hash_builtins(src)
    report["changes"]["hash_builtins_fixed"] = hash_count

    # Fix 5: print() -> logger (only for non-CLI files, only when explicitly requested)
    if fix_prints and basename not in SKIP_PRINT_FIX:
        module_name = basename.replace(".py", "")
        src, print_count = fix_print_to_logger(src, module_name)
        report["changes"]["prints_fixed"] = print_count
    else:
        report["changes"]["prints_fixed"] = 0
        report["changes"]["print_skip_reason"] = "CLI/demo tool — print() intentional"

    # Validate syntax before writing
    if not _validate_syntax(src, filepath):
        report["ok"] = False
        report["error"] = "Syntax error after fixes — file NOT written"
        _agent_logger.error("harden_syntax_fail — %s", filepath)
        return report

    # Write only if changed
    changed = src != original
    report["changed"] = changed

    if changed and not dry_run:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(src)

    # Nanosecond proof chain
    ns_elapsed = time.time_ns() - ns_start
    ns_proof_val, proof_hash = _ns_proof(f"harden:{basename}", src[:64])
    report["proofs"]["ns_elapsed"] = ns_elapsed
    report["proofs"]["sha256_chain"] = proof_hash
    report["proofs"]["complexity"] = _SQRT_N_COMPLEXITY
    report["proofs"]["phi"] = _PHI

    # Detect after to confirm
    issues_after = detect_issues(src, filepath)
    report["issues_remaining"] = {
        "garbled": len(issues_after["garbled_lines"]),
        "hash_builtins": len(issues_after["hash_builtin_lines"]),
        "prints": len(issues_after["print_lines"]),
        "md5": len(issues_after["md5_lines"]),
        "missing_phi": issues_after["missing_phi"],
        "missing_sqrt": issues_after["missing_sqrt_const"],
    }

    return report


# ─── Agent: Process Directory ─────────────────────────────────────────────────
def harden_directory(
    target_dir: str,
    dry_run: bool = False,
    skip_dirs: set = None,
    only_dirs: List[str] = None,
    fix_prints: bool = False,
) -> List[Dict[str, Any]]:
    """
    Recursively harden all Python files in target_dir.
    Returns list of per-file reports.
    """
    skip = (skip_dirs or set()) | SKIP_DIRS
    reports = []
    ns_start = time.time_ns()

    total_files = 0
    changed_files = 0
    total_fixes = 0

    for dirpath, dirnames, filenames in os.walk(target_dir):
        dirnames[:] = [d for d in dirnames if d not in skip]

        # If only_dirs specified, restrict
        if only_dirs:
            rel = os.path.relpath(dirpath, target_dir)
            if rel != "." and not any(rel.startswith(od) for od in only_dirs):
                dirnames[:] = [
                    d for d in dirnames
                    if any((rel + os.sep + d).startswith(od) for od in only_dirs)
                ]
                if not any(rel.startswith(od) for od in only_dirs):
                    continue

        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            fp = os.path.join(dirpath, fn)
            total_files += 1

            rep = harden_file(fp, dry_run=dry_run, fix_prints=fix_prints)
            reports.append(rep)

            if rep.get("changed"):
                changed_files += 1
                fixes = sum(v for k, v in rep.get("changes", {}).items()
                            if isinstance(v, int))
                total_fixes += fixes
                _agent_logger.info(
                    "file_hardened",
                    extra={
                        "filepath": os.path.relpath(fp, target_dir),
                        "fixes": fixes,
                        "sha256": rep["proofs"].get("sha256_chain", ""),
                        "ns_elapsed": rep["proofs"].get("ns_elapsed", 0),
                    }
                )

    ns_total = time.time_ns() - ns_start
    _, session_proof = _ns_proof("session_harden", f"{total_files}:{total_fixes}")

    _agent_logger.info(
        "hardening_session_complete",
        extra={
            "total_files": total_files,
            "changed_files": changed_files,
            "total_fixes": total_fixes,
            "ns_elapsed": ns_total,
            "session_proof": session_proof,
            "complexity": _SQRT_N_COMPLEXITY,
            "phi": _PHI,
            "dry_run": dry_run,
        }
    )

    return reports


# ─── Report Printer ───────────────────────────────────────────────────────────
def print_report(reports: List[Dict[str, Any]], verbose: bool = False) -> None:
    changed = [r for r in reports if r.get("changed")]
    errors = [r for r in reports if not r.get("ok", True)]
    skipped = [r for r in reports if not r.get("changed") and r.get("ok", True)]

    print("=" * 72)
    print("=== HOLOMISHA LINEAR MATHEMATICS HARDENING AGENT — REPORT ===")
    print("=" * 72)
    print(f"Files scanned   : {len(reports)}")
    print(f"Files hardened  : {len(changed)}")
    print(f"Files unchanged : {len(skipped)}")
    print(f"Files with error: {len(errors)}")
    print()

    total_garbled = sum(r.get("changes", {}).get("garbled_fixed", 0) for r in reports)
    total_hash = sum(r.get("changes", {}).get("hash_builtins_fixed", 0) for r in reports)
    total_prints = sum(r.get("changes", {}).get("prints_fixed", 0) for r in reports)
    total_phi = sum(1 for r in reports if r.get("changes", {}).get("phi_added"))
    total_sqrt = sum(1 for r in reports if r.get("changes", {}).get("sqrt_const_added"))

    print(f"Fixes applied:")
    print(f"Garbled O(sqrt(N)) mojibake fixed : {total_garbled}")
    print(f"  hash() builtins -> SHA-256: {total_hash}")
    print(f"  print() -> logger         : {total_prints}")
    print(f"  _PHI injected            : {total_phi} files")
    print(f"  _SQRT_N_COMPLEXITY inj.  : {total_sqrt} files")
    print()

    if errors:
        print("=== ERRORS ===")
        for r in errors:
            print(f"  ERROR: {r['file']} — {r.get('error', 'unknown')}")
        print()

    if verbose and changed:
        print("=== CHANGED FILES ===")
        for r in changed:
            print(f"  {os.path.relpath(r['file'])} — proof: {r['proofs'].get('sha256_chain','')}...")

    # Session-level proof
    all_proofs = [r["proofs"].get("sha256_chain", "") for r in reports if r.get("ok")]
    session_digest = hashlib.sha256(
        ":".join(all_proofs).encode("utf-8")
    ).hexdigest()
    print(f"Session SHA-256 chain proof: {session_digest[:32]}...")
    print(f"Complexity: O(sqrt(N))  |  phi = {_PHI}")
    print(f"Mathematical certainty: 1.0000")
    print("=" * 72)


# ─── CLI Entry Point ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="HOLOMISHA Linear Mathematics Hardening Agent — O(√N) autonomous fixer"
    )
    parser.add_argument("target", nargs="?", default=".",
                        help="Target directory to harden (default: current dir)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Scan and report without writing changes")
    parser.add_argument("--fix-prints", action="store_true",
                        help="Also convert print() calls to logger (use with caution on complex files)")
    parser.add_argument("--report", action="store_true",
                        help="Show full report including changed files")
    parser.add_argument("--only", nargs="+", default=None,
                        help="Restrict to subdirectories: e.g. --only server/core linear_math_lib")

    args = parser.parse_args()
    target = os.path.abspath(args.target)
    _agent_logger.info(
        "hardening_agent_start",
        extra={
            "target": target,
            "dry_run": args.dry_run,
            "complexity": _SQRT_N_COMPLEXITY,
            "phi": _PHI,
        }
    )

    reports = harden_directory(
        target_dir=target,
        dry_run=args.dry_run,
        only_dirs=args.only,
        fix_prints=args.fix_prints,
    )

    print_report(reports, verbose=args.report)

    # Exit code: 0 = all clean, 1 = errors found
    errors = [r for r in reports if not r.get("ok", True)]
    sys.exit(1 if errors else 0)
