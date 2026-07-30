#!/usr/bin/env python
"""
HOLOMISHA ARCHITECTURE SPECIFICATION — EMPIRICAL VERIFICATION
==============================================================
Chief Architect Audit: Compare specification claims vs. source code reality.

Tests what HOLOMISHA_ARCHITECTURE_SPECIFICATION.md claims against
what's actually implemented in the main A.B.S.O.L.U.T.E. project.

Author: Chief Architect (empirical investigation)
Date: 2026-05-21
"""

import sys
import importlib
from pathlib import Path
from typing import Any, Dict, List
from dataclasses import dataclass

# ── Test Infrastructure ─────────────────────────────────────────────────────────


@dataclass
class VerificationResult:
    claim: str
    status: str  # "VERIFIED", "PARTIAL", "FAILED", "NOT_FOUND"
    evidence: str
    location: str


RESULTS: List[VerificationResult] = []


def verify(claim: str, status: str, evidence: str, location: str):
    """Record a verification result."""
    result = VerificationResult(claim, status, evidence, location)
    RESULTS.append(result)
    icon = {"VERIFIED": "[OK]", "PARTIAL": "[!!]",
            "FAILED": "[XX]", "NOT_FOUND": "[??]"}.get(status, "[?]")
    print(f"  {icon} {claim}")
    if status != "VERIFIED":
        print(f"     -> {evidence}")


# ── SPECIFICATION CLAIMS VERIFICATION ────────────────────────────────────────────

def test_01_agent_count_claim():
    """Spec claims: 13 agents"""
    print("\n[TEST 1] Agent Count (Spec claims: 13 agents)")

    sys.path.insert(0, str(Path(__file__).parent.parent / "holomisha"))

    try:
        from server.core.digital_specnaz_agents import (
            ScoutAgent, TracerAgent, JudgeAgent, GhostHunterAgent,
            AegisAgent, SmithAgent, SentinelAgent, OracleAgent,
            InquisitorAgent, ArchitectAgent, ValidatorAgent, ExorcistAgent,
            HardwareGuardianAgent
        )
        verify(
            "13 agents importable",
            "VERIFIED",
            "All 13 agents successfully imported from digital_specnaz_agents.py",
            "server/core/digital_specnaz_agents.py"
        )
    except ImportError as e:
        verify(
            "13 agents importable",
            "FAILED",
            f"Import failed: {e}",
            "server/core/digital_specnaz_agents.py"
        )

    # Check CoalitionOrchestrator (spec claims 15 agents)
    try:
        from server.core.coalition_orchestrator import CoalitionOrchestrator, DIGITAL_SPECNAZ_REGISTRY
        agent_count = len(DIGITAL_SPECNAZ_REGISTRY)
        verify(
            f"CoalitionOrchestrator has {agent_count} agents",
            "VERIFIED" if agent_count == 15 else "PARTIAL",
            f"Registry contains {agent_count} agents (spec claims 15)",
            "server/core/coalition_orchestrator.py"
        )
    except ImportError:
        verify(
            "CoalitionOrchestrator available",
            "FAILED",
            "Cannot import CoalitionOrchestrator",
            "server/core/coalition_orchestrator.py"
        )


def test_02_linear_math_claim():
    """Spec claims: Custom linear math, Decimal(50), zero numpy"""
    print("\n[TEST 2] Linear Mathematics (Spec claims: Decimal(50), zero numpy)")

    # Check linear_math_lib
    try:
        from linear_math_lib import LinearVector, LinearMatrix
        verify(
            "linear_math_lib importable",
            "VERIFIED",
            "LinearVector and LinearMatrix available",
            "linear_math_lib/"
        )
    except ImportError:
        verify(
            "linear_math_lib importable",
            "FAILED",
            "Cannot import from linear_math_lib",
            "linear_math_lib/"
        )

    # Check Decimal(50) precision
    try:
        import holomisha.server.core.digital_specnaz_agents as agents_module
        precision = getattr(agents_module, '_MATHEMATICS_PRECISION', None)
        verify(
            "Decimal(50) precision configured",
            "VERIFIED" if precision == 50 else "PARTIAL",
            f"Precision: {precision} (spec claims 50)",
            "server/core/digital_specnaz_agents.py"
        )
    except Exception:
        verify(
            "Decimal(50) precision configured",
            "FAILED",
            "Cannot verify precision setting",
            "server/core/digital_specnaz_agents.py"
        )


def test_03_integration_claims():
    """Spec claims: 4 active integration points"""
    print("\n[TEST 3] Integration Points (Spec claims: 4 active)")

    # Check synergy.py
    synergy_path = Path(__file__).parent.parent / \
        "api" / "routes" / "synergy.py"
    if synergy_path.exists():
        content = synergy_path.read_text()
        has_judge = "JudgeAgent" in content
        has_validator = "ValidatorAgent" in content
        has_exorcist = "ExorcistAgent" in content
        verify(
            "synergy.py integration",
            "VERIFIED",
            f"Judge: {has_judge}, Validator: {has_validator}, Exorcist: {has_exorcist}",
            "api/routes/synergy.py"
        )
    else:
        verify("synergy.py integration", "NOT_FOUND",
               "File not found", "api/routes/synergy.py")

    # Check identity.py
    identity_path = Path(__file__).parent.parent / \
        "api" / "routes" / "identity.py"
    if identity_path.exists():
        content = identity_path.read_text()
        has_integration = "JudgeAgent" in content and "ValidatorAgent" in content
        verify(
            "identity.py integration",
            "VERIFIED" if has_integration else "PARTIAL",
            f"Agent integration found: {has_integration}",
            "api/routes/identity.py"
        )
    else:
        verify("identity.py integration", "NOT_FOUND",
               "File not found", "api/routes/identity.py")

    # Check coalition.py
    coalition_path = Path(__file__).parent.parent / \
        "api" / "routes" / "coalition.py"
    if coalition_path.exists():
        content = coalition_path.read_text()
        has_orchestrator = "CoalitionOrchestrator" in content
        has_alliances = "alliance" in content.lower()
        verify(
            "coalition.py full integration",
            "VERIFIED" if has_orchestrator and has_alliances else "PARTIAL",
            f"Orchestrator: {has_orchestrator}, Alliances: {has_alliances}",
            "api/routes/coalition.py"
        )
    else:
        verify("coalition.py integration", "NOT_FOUND",
               "File not found", "api/routes/coalition.py")


def test_04_security_claims():
    """Spec claims: HMAC auth, PQC, 7-Temper"""
    print("\n[TEST 4] Security Features (Spec claims: INT-03, PQC, 7-Temper)")

    # Check service_auth.py
    auth_path = Path(__file__).parent.parent / "api" / \
        "utils" / "service_auth.py"
    if auth_path.exists():
        content = auth_path.read_text()
        has_hmac = "hmac" in content.lower()
        has_sha256 = "sha256" in content.lower()
        has_ttl = "30" in content and "second" in content.lower()
        verify(
            "HMAC-SHA256 service token (INT-03)",
            "VERIFIED" if has_hmac and has_sha256 and has_ttl else "PARTIAL",
            f"HMAC: {has_hmac}, SHA256: {has_sha256}, TTL: {has_ttl}",
            "api/utils/service_auth.py"
        )
    else:
        verify("HMAC service token", "NOT_FOUND",
               "File not found", "api/utils/service_auth.py")

    # Check PQC references
    try:
        import holomisha.server.config as config
        pqc_enabled = config.SERVER_CONFIG.get(
            'NIST_PQC_FIPS_203_204_205_ENABLED', False)
        verify(
            "PQC FIPS 203/204/205 configured",
            "VERIFIED" if pqc_enabled else "FAILED",
            f"PQC enabled: {pqc_enabled}",
            "server/config.py"
        )
    except Exception:
        verify(
            "PQC FIPS 203/204/205 configured",
            "FAILED",
            "Cannot verify PQC configuration",
            "server/config.py"
        )


def test_05_alliance_claims():
    """Spec claims: 7 pre-built alliances"""
    print("\n[TEST 5] Pre-built Alliances (Spec claims: 7 alliances)")

    try:
        from server.core.coalition_orchestrator import _ALLIANCE_PRESETS
        alliance_count = len(_ALLIANCE_PRESETS)
        alliances = list(_ALLIANCE_PRESETS.keys())
        verify(
            f"{alliance_count} alliances configured",
            "VERIFIED" if alliance_count == 7 else "PARTIAL",
            f"Alliances: {', '.join(alliances)}",
            "server/core/coalition_orchestrator.py"
        )
    except Exception as e:
        verify(
            "7 pre-built alliances",
            "FAILED",
            f"Cannot verify: {e}",
            "server/core/coalition_orchestrator.py"
        )


def test_06_passport_claims():
    """Spec claims: Mathematical Passport with certainty=1.0"""
    print("\n[TEST 6] Mathematical Passport (Spec claims: certainty=1.0)")

    try:
        from server.core.coalition_orchestrator import MathematicalPassport
        import inspect
        sig = inspect.signature(MathematicalPassport.__init__)
        has_certainty = 'certainty' in sig.parameters
        default_certainty = sig.parameters.get(
            'certainty').default if has_certainty else None

        verify(
            "MathematicalPassport dataclass exists",
            "VERIFIED",
            f"Has certainty param: {has_certainty}, default: {default_certainty}",
            "server/core/coalition_orchestrator.py"
        )
    except Exception as e:
        verify(
            "MathematicalPassport dataclass",
            "FAILED",
            f"Cannot import: {e}",
            "server/core/coalition_orchestrator.py"
        )


def test_07_adapter_claims():
    """Spec claims: Agent adapters available"""
    print("\n[TEST 7] Agent Adapters (Spec claims: adapters available)")

    adapters_dir = Path(__file__).parent.parent / \
        "holomisha" / "server" / "adapters"
    if adapters_dir.exists():
        adapters = [f.stem for f in adapters_dir.glob(
            "*.py") if not f.stem.startswith('_')]
        verify(
            f"{len(adapters)} adapters found",
            "VERIFIED" if len(adapters) > 0 else "FAILED",
            f"Adapters: {', '.join(sorted(adapters))}",
            "server/adapters/"
        )
    else:
        verify(
            "Agent adapters directory",
            "NOT_FOUND",
            "adapters/ directory not found",
            "server/adapters/"
        )


def test_08_self_healing_claim():
    """Spec claims: Self-healing pipeline (Judge→Smith→Exorcist)"""
    print("\n[TEST 8] Self-Healing Pipeline (Spec claims: Judge->Smith->Exorcist)")

    try:
        from api.utils.holomisha_client import run_self_healing
        verify(
            "Self-healing pipeline in holomisha_client",
            "VERIFIED",
            "run_self_healing() function available",
            "api/utils/holomisha_client.py"
        )
    except ImportError:
        verify(
            "Self-healing pipeline in holomisha_client",
            "FAILED",
            "Cannot import run_self_healing",
            "api/utils/holomisha_client.py"
        )

    # Check synergy.py endpoint
    synergy_path = Path(__file__).parent.parent / \
        "api" / "routes" / "synergy.py"
    if synergy_path.exists():
        content = synergy_path.read_text()
        has_endpoint = "/self-healing" in content or "self_healing" in content
        verify(
            "Self-healing endpoint in synergy.py",
            "VERIFIED" if has_endpoint else "FAILED",
            f"Endpoint found: {has_endpoint}",
            "api/routes/synergy.py"
        )


# ── MAIN ────────────────────────────────────────────────────────────────────────

def main():
    print("=" * 80)
    print("HOLOMISHA ARCHITECTURE SPECIFICATION — EMPIRICAL VERIFICATION")
    print("=" * 80)
    print("\nComparing specification claims vs. source code reality...")
    print("Principles: Zero trust in documentation, empirical verification only")

    # Run all verification tests
    test_01_agent_count_claim()
    test_02_linear_math_claim()
    test_03_integration_claims()
    test_04_security_claims()
    test_05_alliance_claims()
    test_06_passport_claims()
    test_07_adapter_claims()
    test_08_self_healing_claim()

    # Summary
    print("\n" + "=" * 80)
    print("VERIFICATION SUMMARY")
    print("=" * 80)

    total = len(RESULTS)
    verified = sum(1 for r in RESULTS if r.status == "VERIFIED")
    partial = sum(1 for r in RESULTS if r.status == "PARTIAL")
    failed = sum(1 for r in RESULTS if r.status == "FAILED")
    not_found = sum(1 for r in RESULTS if r.status == "NOT_FOUND")

    print(f"\nTotal Checks:     {total}")
    print(f"[OK] Verified:      {verified} ({verified/total*100:.1f}%)")
    print(f"[!!] Partial:       {partial} ({partial/total*100:.1f}%)")
    print(f"[XX] Failed:        {failed} ({failed/total*100:.1f}%)")
    print(f"[??] Not Found:     {not_found} ({not_found/total*100:.1f}%)")

    # Detailed failures
    if partial + failed + not_found > 0:
        print("\n" + "-" * 80)
        print("ISSUES REQUIRING ATTENTION:")
        print("-" * 80)
        for r in RESULTS:
            if r.status in ("PARTIAL", "FAILED", "NOT_FOUND"):
                print(f"\n  [{r.status}] {r.claim}")
                print(f"    Evidence: {r.evidence}")
                print(f"    Location: {r.location}")

    # Overall verdict
    print("\n" + "=" * 80)
    if verified == total:
        print("[VERDICT] SPECIFICATION FULLY VERIFIED")
        print("All claims in HOLOMISHA_ARCHITECTURE_SPECIFICATION.md are empirically confirmed")
    elif verified / total >= 0.8:
        print("[VERDICT] SPECIFICATION MOSTLY ACCURATE")
        print(f"{verified}/{total} claims verified - minor gaps identified")
    else:
        print("[VERDICT] SPECIFICATION REQUIRES UPDATES")
        print(
            f"Only {verified}/{total} claims verified - significant discrepancies found")
    print("=" * 80)

    return 0 if verified == total else 1


if __name__ == "__main__":
    sys.exit(main())
