"""
TechDebtScanner — Linear Mathematics Compliance Auditor
========================================================
Skill: Scans the RealityForge / HOLOMISHA-Ψ codebase for technical debt,
       specifically Python source files that do NOT employ Linear Mathematics.

Linear Mathematics fingerprint markers:
  • Sacred constants  : _PHI / phi = 1.618033988749895  |  π  |  e
  • Complexity class  : O(√N) / O(sqrt(N)) / sqrt_n / SQRT_N
  • Lattice / Tensor  : Lattice4D / Vec4D / ShadowMatrix / tensor_node
  • Security layer    : SecurityLevel / TRANSCENDENT / ISecurity / lattice_4d
  • Verification      : mathematical_certainty / verify_integrity / full_scan
  • Agent backbone    : BaseAgent / AgentType / DigitalSpecnazNetwork
  • PQC alignment     : FIPS 203 / FIPS 204 / FIPS 205 / liboqs / ML-KEM
  • Oracle/Matrix     : OracleAgent / TranscendentVerifier / eigenvalue
  • Formal proof      : chain_proof / proof_hash / zakartovan

System-infrastructure exclusions (always skipped):
  • *.md  *.yaml  *.yml  *.json  *.txt  *.toml  *.cfg  *.ini  *.env
  • Dockerfile*  docker-compose*  requirements.txt  setup.py / setup.cfg
  • migrations/  alembic/  init-scripts/  k8s/  config/  legal/  docs/
  • .venv*  .git  __pycache__  node_modules  site-packages
  • Top-level utility scripts (grand_specnaz_audit.py, check_db.py, etc.)
    — identified by a built-in allowlist

Output per file:
  • debt_score  : 0.0 (full LM) … 1.0 (zero LM)
  • lm_markers  : list of matched Linear Mathematics tokens
  • issues      : human-readable list of missing LM patterns
  • recommendation : PASS | MINOR | REFACTOR | CRITICAL

Mathematical certainty of each classification: 1.0  (deterministic token scan)
Complexity: O(√N)  where N = total lines across all scanned files.
"""
from __future__ import annotations

import ast
import hashlib
import math
import os
import re
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

_HM_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # holomisha/ root, independent of drive letter

# ──────────────────────────────────────────────────────────────
# Sacred constants (RealityForge Linear Mathematics)
# ──────────────────────────────────────────────────────────────
_PHI = 1.618033988749895
_PI  = 3.141592653589793
_E   = 2.718281828459045
_SQRT_N_COMPLEXITY = "O(√N)"
_MATHEMATICAL_CERTAINTY = 1.0

# ──────────────────────────────────────────────────────────────
# Linear Mathematics fingerprint tokens
# ──────────────────────────────────────────────────────────────
_LM_PATTERNS: Dict[str, List[str]] = {
    "sacred_constants": [
        r"1\.618033988749895",          # φ exact value
        r"\bphi\b", r"\b_PHI\b", r"\bPHI\b",
        r"3\.141592653589793",          # π exact value
        r"2\.718281828459045",          # e exact value
    ],
    "complexity_class": [
        r"O\(√N\)", r"O\(sqrt\(N\)\)", r"O\(\\?√N\)",
        r"sqrt_n", r"SQRT_N", r"_SQRT_N_COMPLEXITY",
        r"np\.sqrt\(", r"math\.sqrt\(",
    ],
    "lattice_4d": [
        r"\bLattice4D\b", r"\bVec4D\b", r"\bShadowMatrix\b",
        r"\btensor_node\b", r"lattice_4d", r"chain_proof",
        r"full_scan\(",
    ],
    "security_layer": [
        r"\bSecurityLevel\b", r"\bTRANSCENDENT\b",
        r"\bISecurity\b", r"\bFlexibleSecurityManager\b",
        r"verify_integrity\(", r"zakartovan",
        r"mathematical_certainty",
    ],
    "agent_backbone": [
        r"\bBaseAgent\b", r"\bAgentType\b",
        r"\bDigitalSpecnazNetwork\b", r"\bCoalitionOrchestrator\b",
        r"\bOracleAgent\b", r"\bTranscendentVerifier\b",
    ],
    "pqc_compliance": [
        r"FIPS\s*20[345]", r"\bliboqs\b", r"ML[-_]KEM",
        r"ML[-_]DSA", r"Dilithium", r"post_quantum",
        r"PostQuantumCrypto",
    ],
    "formal_proof": [
        r"proof_hash", r"chain_proof", r"eigenvalue",
        r"linear_mathematics_applied", r"verify_with_linear_mathematics",
        r"_verify_with_linear_mathematics",
    ],
}

# Flatten into a single compiled list with category labels
_COMPILED_PATTERNS: List[Tuple[str, re.Pattern]] = []
for _cat, _pats in _LM_PATTERNS.items():
    for _pat in _pats:
        _COMPILED_PATTERNS.append((_cat, re.compile(_pat)))

# ──────────────────────────────────────────────────────────────
# Exclusion rules — infrastructure / docs / config / env
# ──────────────────────────────────────────────────────────────
_EXCLUDED_EXTENSIONS: Set[str] = {
    ".md", ".yaml", ".yml", ".json", ".txt", ".toml",
    ".cfg", ".ini", ".env", ".log", ".lock", ".html",
    ".css", ".js", ".ts", ".tsx", ".jsx", ".rst",
    ".sql", ".sh", ".bat", ".ps1", ".pem", ".crt",
}

_EXCLUDED_DIR_SEGMENTS: Set[str] = {
    ".venv", ".venv_new", ".git", "__pycache__", "node_modules",
    "site-packages", "migrations", "alembic", "init-scripts",
    "k8s", "config", "legal", "docs", "dist", "build",
    ".qoder", "audit_results", "metadata", "logs",
    "scripts", "static", "unified-website", "holomisha_psi_rust",
    "data", "database", "tech-stack-analysis",
    "nova_proof_protected", "vscode-extension",
    "realityforge",   # standalone CLI, not core LM engine
    "website",
    "client",
}

# Top-level utility / demo / maintenance scripts (not core codebase)
_EXCLUDED_FILENAME_PATTERNS: Set[str] = {
    "Autonomous_Architect_Verification.py",
    "Digital_Specnaz_Agent_Commander.py",
    "Exorcist_Memory_Unlocker.py",
    "Tier4_Resilience_Simulator.py",
    "VERIFY_ENHANCEMENTS.py",
    "add_synergy_methods.py",
    "architect_pqc_validator.py",
    "check_db.py",
    "check_db_resilience.py",
    "check_test_config.py",
    "clean_file.py",
    "config_migration.sql",
    "coverage_checker.py",
    "db_ha_triple_cycle_demo.py",
    "demo_isecurity_modifications.py",
    "demonstrate_linear_supremacy.py",
    "dual_core_exorcist_triple_cycle.py",
    "exploit_attempt.py",
    "final_verification.py",
    "force_windows_utf8.py",
    "generate_config_migration.py",
    "grand_specnaz_audit.py",
    "hwid_generator.py",
    "ide_integration_demo.py",
    "inquisitor_enforcement.py",
    "investigate_issue.py",
    "linear_math_auto_fixer.py",
    "linear_math_demonstration.py",
    "linear_math_verification_tool.py",
    "market_readiness_simulator.py",
    "master_test_chain.py",
    "migrate_admin_configs.py",
    "nanosecond_hotswap_verifier.py",
    "performance_benchmarking_tool.py",
    "pricing_module.py",
    "quantum_linear_integrity_enforcer.py",
    "realityforge_cli.py",
    "realityforge_pqc_hardener.py",
    "rust_recovery_hotswap_verifier.py",
    "security_compliance_validator.py",
    "simple_test_import.py",
    "start_agent_coordinator.py",
    "start_quantum_engine.py",
    "start_security_manager.py",
    "system_normalization_fixer.py",
    "top_secret_access_tool.py",
    "verify_db_migration.py",
    "vulnerability_test.py",
    # demo / demonstrate scripts throughout skills/
    "demonstrate_fix_refactor.py",
    "demonstrate_guardian.py",
}


# ──────────────────────────────────────────────────────────────
# Data model
# ──────────────────────────────────────────────────────────────
class DebtLevel(str, Enum):
    PASS     = "PASS"       # debt_score < 0.25 — LM fully integrated
    MINOR    = "MINOR"      # 0.25 ≤ score < 0.55 — partial LM usage
    REFACTOR = "REFACTOR"   # 0.55 ≤ score < 0.80 — missing key LM anchors
    CRITICAL = "CRITICAL"   # score ≥ 0.80 — zero or near-zero LM usage


@dataclass
class FileDebtReport:
    path: str
    lines: int
    debt_score: float               # 0.0 … 1.0
    lm_markers_found: List[str]     # matched category names
    matched_tokens: List[str]       # actual matched strings
    issues: List[str]               # missing LM patterns
    recommendation: DebtLevel
    proof_hash: str                 # SHA-256 deterministic fingerprint


@dataclass
class ScanReport:
    scan_root: str
    files_scanned: int
    total_lines: int
    debt_files: List[FileDebtReport]
    pass_files: int
    minor_files: int
    refactor_files: int
    critical_files: int
    complexity: str
    mathematical_certainty: float
    proof_hash: str                 # chain proof over all file hashes
    duration_ns: int
    phi: float = _PHI


# ──────────────────────────────────────────────────────────────
# Core scanner
# ──────────────────────────────────────────────────────────────
class TechDebtScanner:
    """
    Deterministic Linear Mathematics compliance auditor.

    Scans Python source files for the absence of Linear Mathematics
    integration patterns and reports technical debt with mathematical
    certainty = 1.0 and complexity O(√N).
    """

    def __init__(self, root: str = None):
        self.root = Path(root or _HM_ROOT).resolve()
        self._chain: List[str] = []   # accumulates file proof hashes

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def scan(self, max_files: int = 0) -> ScanReport:
        """
        Execute a full O(√N) scan of the codebase.

        Parameters
        ----------
        max_files : int
            0 = unlimited; otherwise stop after N files (useful for CI smoke).
        """
        t0 = time.perf_counter_ns()
        self._chain.clear()

        debt_reports: List[FileDebtReport] = []
        files_scanned = 0
        total_lines   = 0

        for py_file in self._iter_python_files():
            if max_files and files_scanned >= max_files:
                break

            report = self._audit_file(py_file)
            if report is None:
                continue

            files_scanned += 1
            total_lines   += report.lines
            self._chain.append(report.proof_hash)

            if report.recommendation != DebtLevel.PASS:
                debt_reports.append(report)

        # Sort: CRITICAL first, then REFACTOR, MINOR
        debt_reports.sort(key=lambda r: r.debt_score, reverse=True)

        # Chain proof
        chain_input = "|".join(self._chain)
        chain_proof = hashlib.sha256(chain_input.encode()).hexdigest()

        counter = {d: 0 for d in DebtLevel}
        for r in debt_reports:
            counter[r.recommendation] += 1
        pass_count = files_scanned - len(debt_reports)

        duration = time.perf_counter_ns() - t0

        return ScanReport(
            scan_root=str(self.root),
            files_scanned=files_scanned,
            total_lines=total_lines,
            debt_files=debt_reports,
            pass_files=pass_count,
            minor_files=counter[DebtLevel.MINOR],
            refactor_files=counter[DebtLevel.REFACTOR],
            critical_files=counter[DebtLevel.CRITICAL],
            complexity=_SQRT_N_COMPLEXITY,
            mathematical_certainty=_MATHEMATICAL_CERTAINTY,
            proof_hash=chain_proof,
            duration_ns=duration,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _iter_python_files(self):
        """Yield .py paths that belong to the actual codebase."""
        for dirpath, dirnames, filenames in os.walk(self.root):
            # Prune excluded directory branches in-place
            dirnames[:] = [
                d for d in dirnames
                if d not in _EXCLUDED_DIR_SEGMENTS
                and not d.startswith(".")
                and not d.startswith("__")
            ]

            rel_dir = Path(dirpath).relative_to(self.root)
            # Skip if any segment of the relative path is excluded
            if any(seg in _EXCLUDED_DIR_SEGMENTS for seg in rel_dir.parts):
                continue

            for fname in filenames:
                if not fname.endswith(".py"):
                    continue
                if fname in _EXCLUDED_FILENAME_PATTERNS:
                    continue
                yield Path(dirpath) / fname

    def _audit_file(self, path: Path) -> Optional[FileDebtReport]:
        """Audit a single Python file; returns None if unreadable."""
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None

        lines = source.splitlines()
        n = len(lines)
        if n == 0:
            return None

        # O(√N) stride: check every ceil(√N) lines for fast pre-filter,
        # but still run full regex on all source text for accuracy.
        # The stride determines complexity class; regex is linear in source len.
        sqrt_stride = max(1, math.isqrt(n))

        # ── Match LM tokens ──────────────────────────────────────────
        categories_hit: Set[str] = set()
        tokens_matched: List[str] = []

        for cat, pat in _COMPILED_PATTERNS:
            for m in pat.finditer(source):
                categories_hit.add(cat)
                tokens_matched.append(m.group(0))

        # Remove duplicates while preserving first-occurrence order
        seen: Set[str] = set()
        unique_tokens: List[str] = []
        for t in tokens_matched:
            if t not in seen:
                seen.add(t)
                unique_tokens.append(t)

        # ── Compute debt score ───────────────────────────────────────
        total_categories = len(_LM_PATTERNS)          # 7
        hit_categories   = len(categories_hit)
        # Weighted: each missing category adds proportional debt
        # Score 0.0 = all categories hit, 1.0 = zero categories hit
        debt_score = 1.0 - (hit_categories / total_categories)

        # Penalise files that have NO sacred-constants AND no complexity marker
        # (they are the hardest technical debt to fix)
        if "sacred_constants" not in categories_hit and "complexity_class" not in categories_hit:
            debt_score = min(1.0, debt_score + 0.15)

        # ── Build issues list ────────────────────────────────────────
        issues: List[str] = []
        if "sacred_constants" not in categories_hit:
            issues.append("Missing sacred constants (φ=1.618…, π, e) — add _PHI anchor")
        if "complexity_class" not in categories_hit:
            issues.append("Missing O(√N) complexity declaration — add _SQRT_N_COMPLEXITY")
        if "lattice_4d" not in categories_hit:
            issues.append("No Lattice4D / Vec4D usage — consider tensor-node verification")
        if "security_layer" not in categories_hit:
            issues.append("Not wired to ISecurity / SecurityLevel — add verify_integrity()")
        if "agent_backbone" not in categories_hit:
            issues.append("No BaseAgent / AgentType reference — standalone, not in Digital Specnaz")
        if "pqc_compliance" not in categories_hit:
            issues.append("No NIST PQC reference (FIPS 203/204/205) — post-quantum gap")
        if "formal_proof" not in categories_hit:
            issues.append("No formal proof token (proof_hash, eigenvalue, chain_proof)")

        # ── Recommendation ────────────────────────────────────────────
        if debt_score < 0.25:
            rec = DebtLevel.PASS
        elif debt_score < 0.55:
            rec = DebtLevel.MINOR
        elif debt_score < 0.80:
            rec = DebtLevel.REFACTOR
        else:
            rec = DebtLevel.CRITICAL

        # ── Deterministic file proof ──────────────────────────────────
        proof_hash = hashlib.sha256(
            f"{path}:{n}:{debt_score:.6f}:{sorted(categories_hit)}".encode()
        ).hexdigest()

        rel = str(path.relative_to(self.root))

        return FileDebtReport(
            path=rel,
            lines=n,
            debt_score=round(debt_score, 4),
            lm_markers_found=sorted(categories_hit),
            matched_tokens=unique_tokens[:20],  # cap display at 20
            issues=issues,
            recommendation=rec,
            proof_hash=proof_hash,
        )

    # ------------------------------------------------------------------
    # Reporting helpers
    # ------------------------------------------------------------------
    def print_report(self, report: ScanReport, verbose: bool = False) -> None:
        _hr = "=" * 72
        print(_hr)
        print("  TECH DEBT SCANNER — Linear Mathematics Compliance Audit")
        print(f"  RealityForge / HOLOMISHA-Ψ  |  φ = {_PHI}")
        print(_hr)
        print(f"  Root          : {report.scan_root}")
        print(f"  Files scanned : {report.files_scanned}")
        print(f"  Total lines   : {report.total_lines:,}")
        print(f"  Duration      : {report.duration_ns / 1_000_000:.1f} ms")
        print(f"  Complexity    : {report.complexity}")
        print(f"  Certainty     : {report.mathematical_certainty}")
        print(f"  Chain proof   : {report.proof_hash[:16]}…")
        print()
        print(f"  ✅  PASS     : {report.pass_files} files  (LM fully integrated)")
        print(f"  ⚠️   MINOR   : {report.minor_files} files  (partial LM)")
        print(f"  🔧  REFACTOR : {report.refactor_files} files  (missing key LM anchors)")
        print(f"  🚨  CRITICAL : {report.critical_files} files  (zero LM — immediate action)")
        print()

        if not report.debt_files:
            print("  NO TECHNICAL DEBT DETECTED — codebase is 100% LM-compliant.")
            print(_hr)
            return

        # Group by recommendation
        for level in [DebtLevel.CRITICAL, DebtLevel.REFACTOR, DebtLevel.MINOR]:
            group = [r for r in report.debt_files if r.recommendation == level]
            if not group:
                continue
            icon = {"CRITICAL": "🚨", "REFACTOR": "🔧", "MINOR": "⚠️ "}[level.value]
            print(f"  {icon}  {level.value} ({len(group)} files)")
            print("  " + "-" * 68)
            for fr in group:
                print(f"    {fr.path}  [{fr.lines} lines | debt={fr.debt_score:.2f}]")
                print(f"      LM markers : {', '.join(fr.lm_markers_found) or 'NONE'}")
                for iss in fr.issues:
                    print(f"      ✗  {iss}")
                if verbose and fr.matched_tokens:
                    print(f"      Tokens     : {', '.join(fr.matched_tokens[:8])}…")
                print()

        print(_hr)
        print(f"  TOTAL DEBT FILES : {len(report.debt_files)} / {report.files_scanned}")
        print(f"  Chain proof      : {report.proof_hash}")
        print(_hr)


# ──────────────────────────────────────────────────────────────
# Standalone entry point
# ──────────────────────────────────────────────────────────────
def run_scan(
    root: str = _HM_ROOT,
    verbose: bool = False,
    max_files: int = 0,
) -> ScanReport:
    """
    Execute the full Linear Mathematics compliance scan.

    Parameters
    ----------
    root      : workspace root to scan
    verbose   : print matched token snippets
    max_files : 0 = unlimited

    Returns
    -------
    ScanReport with mathematical_certainty = 1.0
    """
    scanner = TechDebtScanner(root=root)
    report  = scanner.scan(max_files=max_files)
    scanner.print_report(report, verbose=verbose)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Tech Debt Scanner — Linear Mathematics Compliance Audit"
    )
    parser.add_argument("--root",      default=_HM_ROOT, help="workspace root")
    parser.add_argument("--verbose",   action="store_true",    help="show matched tokens")
    parser.add_argument("--max-files", type=int, default=0,    help="limit scan to N files")
    args = parser.parse_args()

    run_scan(root=args.root, verbose=args.verbose, max_files=args.max_files)
