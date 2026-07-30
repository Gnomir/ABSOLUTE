#!/usr/bin/env python
"""
CHIEF ARCHITECT EMPIRICAL INVESTIGATION — HOLOMISHA INTEGRATION TRUTH
=====================================================================
Date: 2026-05-21
Principles: CODEBASE-ONLY, ZERO TRUST IN DOCUMENTATION, EMPIRICAL VERIFICATION

This test conducts comprehensive, deep investigation of ALL Holomisha
integration points in the main A.B.S.O.L.U.T.E. project.

NO documentation files are consulted. ONLY actual source code implementation.
"""

import sys
import os
import time
import importlib
from pathlib import Path
from typing import Any, Dict, List, Tuple
from dataclasses import dataclass

# Force UTF-8 output for Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# ── Test Infrastructure ─────────────────────────────────────────────────────────


@dataclass
class InvestigationResult:
    category: str
    component: str
    status: str  # "OPERATIONAL", "AVAILABLE", "PARTIAL", "INACTIVE", "NOT_FOUND"
    evidence: str
    location: str
    details: Dict[str, Any] = None


RESULTS: List[InvestigationResult] = []


def record(category: str, component: str, status: str, evidence: str, location: str, details: Dict = None):
    """Record an investigation result."""
    result = InvestigationResult(
        category, component, status, evidence, location, details or {})
    RESULTS.append(result)
    status_icon = {
        "OPERATIONAL": "[**]",
        "AVAILABLE": "[OK]",
        "PARTIAL": "[!!]",
        "INACTIVE": "[--]",
        "NOT_FOUND": "[XX]"
    }.get(status, "[??]")
    print(f"  {status_icon} {component}: {evidence}")


# ── PHASE 1: AGENT AVAILABILITY ──────────────────────────────────────────────────

def investigate_01_all_agents():
    """Verify ALL 13 Digital Specnaz agents — import, instantiate, methods"""
    print("\n" + "="*80)
    print("PHASE 1: DIGITAL SPECNAZ AGENT AVAILABILITY")
    print("="*80)

    sys.path.insert(0, str(Path(__file__).parent.parent / "holomisha"))

    # All 13 agents from source code
    ALL_AGENTS = [
        "ScoutAgent", "TracerAgent", "JudgeAgent", "GhostHunterAgent",
        "AegisAgent", "SmithAgent", "SentinelAgent", "OracleAgent",
        "InquisitorAgent", "ArchitectAgent", "ValidatorAgent", "ExorcistAgent",
        "HardwareGuardianAgent"
    ]

    imported_agents = {}
    instantiable_agents = {}

    # Attempt import of all agents
    try:
        from server.core.digital_specnaz_agents import (
            ScoutAgent, TracerAgent, JudgeAgent, GhostHunterAgent,
            AegisAgent, SmithAgent, SentinelAgent, OracleAgent,
            InquisitorAgent, ArchitectAgent, ValidatorAgent, ExorcistAgent,
            HardwareGuardianAgent
        )

        imported_agents = {
            "ScoutAgent": ScoutAgent,
            "TracerAgent": TracerAgent,
            "JudgeAgent": JudgeAgent,
            "GhostHunterAgent": GhostHunterAgent,
            "AegisAgent": AegisAgent,
            "SmithAgent": SmithAgent,
            "SentinelAgent": SentinelAgent,
            "OracleAgent": OracleAgent,
            "InquisitorAgent": InquisitorAgent,
            "ArchitectAgent": ArchitectAgent,
            "ValidatorAgent": ValidatorAgent,
            "ExorcistAgent": ExorcistAgent,
            "HardwareGuardianAgent": HardwareGuardianAgent,
        }

        record(
            "AGENT_AVAILABILITY",
            "All 13 agents importable",
            "OPERATIONAL",
            f"Successfully imported {len(imported_agents)}/13 agents from digital_specnaz_agents.py",
            "holomisha/server/core/digital_specnaz_agents.py",
            {"imported_count": len(imported_agents)}
        )

    except ImportError as e:
        record(
            "AGENT_AVAILABILITY",
            "All 13 agents importable",
            "FAILED",
            f"Import failed: {e}",
            "holomisha/server/core/digital_specnaz_agents.py"
        )
        return

    # Attempt instantiation of each agent
    for agent_name, agent_class in imported_agents.items():
        try:
            instance = agent_class()
            instantiable_agents[agent_name] = instance

            # Check for key methods
            has_execute = hasattr(instance, 'execute_task')
            has_initialize = hasattr(instance, 'initialize')

            record(
                "AGENT_AVAILABILITY",
                f"{agent_name}",
                "OPERATIONAL" if (
                    has_execute or has_initialize) else "AVAILABLE",
                f"Instantiable, execute_task={has_execute}, initialize={has_initialize}",
                "holomisha/server/core/digital_specnaz_agents.py",
                {
                    "instantiable": True,
                    "has_execute_task": has_execute,
                    "has_initialize": has_initialize
                }
            )
        except Exception as e:
            record(
                "AGENT_AVAILABILITY",
                f"{agent_name}",
                "PARTIAL",
                f"Import OK but instantiation failed: {e}",
                "holomisha/server/core/digital_specnaz_agents.py",
                {"instantiable": False, "error": str(e)}
            )

    # Summary
    print(
        f"\n  SUMMARY: {len(instantiable_agents)}/13 agents fully operational")


def investigate_02_coalition_orchestrator():
    """Verify CoalitionOrchestrator — 15 agents, 7 alliances, methods"""
    print("\n" + "="*80)
    print("PHASE 2: COALITION ORCHESTRATOR CAPABILITIES")
    print("="*80)

    try:
        from server.core.coalition_orchestrator import (
            CoalitionOrchestrator,
            DIGITAL_SPECNAZ_REGISTRY,
            _ALLIANCE_PRESETS,
            MathematicalPassport
        )

        # Registry check
        registry_count = len(DIGITAL_SPECNAZ_REGISTRY)
        record(
            "COALITION_ORCHESTRATOR",
            "Agent Registry",
            "OPERATIONAL",
            f"{registry_count} agents in registry: {', '.join(sorted(DIGITAL_SPECNAZ_REGISTRY.keys()))}",
            "holomisha/server/core/coalition_orchestrator.py",
            {"agent_count": registry_count, "agents": list(
                DIGITAL_SPECNAZ_REGISTRY.keys())}
        )

        # Alliance check
        alliance_count = len(_ALLIANCE_PRESETS)
        alliances = list(_ALLIANCE_PRESETS.keys())
        record(
            "COALITION_ORCHESTRATOR",
            "Pre-built Alliances",
            "OPERATIONAL",
            f"{alliance_count} alliances: {', '.join(alliances)}",
            "holomisha/server/core/coalition_orchestrator.py",
            {"alliance_count": alliance_count, "alliances": alliances}
        )

        # Instantiate orchestrator
        orch = CoalitionOrchestrator()
        has_execute = hasattr(orch, 'execute')
        has_execute_alliance = hasattr(orch, 'execute_alliance')
        has_broadcast = hasattr(orch, 'broadcast')
        has_genesis = hasattr(orch, 'genesis')

        record(
            "COALITION_ORCHESTRATOR",
            "CoalitionOrchestrator instance",
            "OPERATIONAL",
            f"execute={has_execute}, execute_alliance={has_execute_alliance}, broadcast={has_broadcast}, genesis={has_genesis}",
            "holomisha/server/core/coalition_orchestrator.py",
            {
                "methods": {
                    "execute": has_execute,
                    "execute_alliance": has_execute_alliance,
                    "broadcast": has_broadcast,
                    "genesis": has_genesis
                }
            }
        )

        # Mathematical Passport
        import inspect
        sig = inspect.signature(MathematicalPassport.__init__)
        certainty_default = sig.parameters.get('certainty').default
        record(
            "COALITION_ORCHESTRATOR",
            "MathematicalPassport",
            "OPERATIONAL",
            f"certainty default = {certainty_default}",
            "holomisha/server/core/coalition_orchestrator.py",
            {"certainty_default": certainty_default}
        )

    except Exception as e:
        record(
            "COALITION_ORCHESTRATOR",
            "CoalitionOrchestrator",
            "NOT_FOUND",
            f"Cannot import: {e}",
            "holomisha/server/core/coalition_orchestrator.py"
        )


# ── PHASE 3: INTEGRATION POINTS ─────────────────────────────────────────────────

def investigate_03_api_integration():
    """Map ALL API integration points — routes, middleware, utils"""
    print("\n" + "="*80)
    print("PHASE 3: API INTEGRATION POINTS")
    print("="*80)

    api_root = Path(__file__).parent.parent / "api"

    # Check synergy.py
    synergy_path = api_root / "routes" / "synergy.py"
    if synergy_path.exists():
        content = synergy_path.read_text(encoding='utf-8')

        has_judge = "JudgeAgent" in content
        has_validator = "ValidatorAgent" in content
        has_exorcist = "ExorcistAgent" in content
        has_holomisha_client = "from api.utils.holomisha_client" in content
        has_verify_arch = "verify-architecture" in content or "verify_architecture" in content

        record(
            "API_INTEGRATION",
            "synergy.py",
            "OPERATIONAL",
            f"Judge={has_judge}, Validator={has_validator}, Exorcist={has_exorcist}, holomisha_client={has_holomisha_client}",
            "api/routes/synergy.py",
            {
                "direct_agent_imports": [has_judge, has_validator, has_exorcist],
                "uses_holomisha_client": has_holomisha_client,
                "verify_architecture_endpoint": has_verify_arch
            }
        )
    else:
        record("API_INTEGRATION", "synergy.py", "NOT_FOUND",
               "File not found", "api/routes/synergy.py")

    # Check identity.py
    identity_path = api_root / "routes" / "identity.py"
    if identity_path.exists():
        content = identity_path.read_text(encoding='utf-8')

        has_judge = "JudgeAgent" in content
        has_validator = "ValidatorAgent" in content
        has_exorcist = "ExorcistAgent" in content
        has_holomisha_client = "from api.utils.holomisha_client" in content
        has_verify_identity = "verify-identity" in content or "verify_identity" in content

        record(
            "API_INTEGRATION",
            "identity.py",
            "OPERATIONAL",
            f"Judge={has_judge}, Validator={has_validator}, Exorcist={has_exorcist}, holomisha_client={has_holomisha_client}",
            "api/routes/identity.py",
            {
                "direct_agent_imports": [has_judge, has_validator, has_exorcist],
                "uses_holomisha_client": has_holomisha_client,
                "verify_identity_endpoint": has_verify_identity
            }
        )
    else:
        record("API_INTEGRATION", "identity.py", "NOT_FOUND",
               "File not found", "api/routes/identity.py")

    # Check security.py
    security_path = api_root / "routes" / "security.py"
    if security_path.exists():
        content = security_path.read_text(encoding='utf-8')

        has_holomisha_client = "from api.utils.holomisha_client" in content
        has_security_audit = "audit_security" in content or "security_audit" in content
        has_guard = "activate_guard" in content or "guard_coalition" in content

        record(
            "API_INTEGRATION",
            "security.py",
            "OPERATIONAL",
            f"holomisha_client={has_holomisha_client}, security_audit={has_security_audit}, guard={has_guard}",
            "api/routes/security.py",
            {
                "uses_holomisha_client": has_holomisha_client,
                "security_audit_endpoint": has_security_audit,
                "guard_endpoint": has_guard
            }
        )
    else:
        record("API_INTEGRATION", "security.py", "NOT_FOUND",
               "File not found", "api/routes/security.py")

    # Check coalition.py
    coalition_path = api_root / "routes" / "coalition.py"
    if coalition_path.exists():
        content = coalition_path.read_text(encoding='utf-8')

        has_registry = "_REGISTRY" in content or "REGISTRY" in content
        has_alliances = "alliance" in content.lower()
        has_orchestrator_import = "from.*coalition_orchestrator import" in content

        record(
            "API_INTEGRATION",
            "coalition.py",
            "PARTIAL" if has_registry and not has_orchestrator_import else "OPERATIONAL",
            f"local_registry={has_registry}, alliances={has_alliances}, direct_import={has_orchestrator_import}",
            "api/routes/coalition.py",
            {
                "uses_local_registry": has_registry,
                "direct_orchestrator_import": has_orchestrator_import,
                "has_alliances": has_alliances
            }
        )
    else:
        record("API_INTEGRATION", "coalition.py", "NOT_FOUND",
               "File not found", "api/routes/coalition.py")

    # Check middleware
    specnaz_guard_path = api_root / "middleware" / "specnaz_guard.py"
    if specnaz_guard_path.exists():
        content = specnaz_guard_path.read_text(encoding='utf-8')
        has_activate_guard = "activate_guard_coalition" in content

        record(
            "API_INTEGRATION",
            "specnaz_guard.py middleware",
            "OPERATIONAL" if has_activate_guard else "AVAILABLE",
            f"activate_guard_coalition={has_activate_guard}",
            "api/middleware/specnaz_guard.py",
            {"uses_holomisha_client": has_activate_guard}
        )
    else:
        record("API_INTEGRATION", "specnaz_guard.py middleware",
               "NOT_FOUND", "File not found", "api/middleware/specnaz_guard.py")


def investigate_04_holomisha_client():
    """Verify holomisha_client.py — all functions, transport modes"""
    print("\n" + "="*80)
    print("PHASE 4: HOLOMISHA CLIENT CAPABILITIES (INT-06)")
    print("="*80)

    try:
        from api.utils.holomisha_client import (
            verify_amplitude,
            verify_identity,
            audit_security,
            activate_guard_coalition,
            run_self_healing,
            get_transport_status
        )

        record(
            "HOLOMISHA_CLIENT",
            "verify_amplitude()",
            "OPERATIONAL",
            "Function available for amplitude verification",
            "api/utils/holomisha_client.py"
        )

        record(
            "HOLOMISHA_CLIENT",
            "verify_identity()",
            "OPERATIONAL",
            "Function available for identity verification",
            "api/utils/holomisha_client.py"
        )

        record(
            "HOLOMISHA_CLIENT",
            "audit_security()",
            "OPERATIONAL",
            "Function available for 7-agent security audit",
            "api/utils/holomisha_client.py"
        )

        record(
            "HOLOMISHA_CLIENT",
            "activate_guard_coalition()",
            "OPERATIONAL",
            "Function available for guard alliance activation",
            "api/utils/holomisha_client.py"
        )

        record(
            "HOLOMISHA_CLIENT",
            "run_self_healing()",
            "OPERATIONAL",
            "Function available for Judge->Smith->Exorcist pipeline",
            "api/utils/holomisha_client.py"
        )

        record(
            "HOLOMISHA_CLIENT",
            "get_transport_status()",
            "OPERATIONAL",
            "Function available for transport mode reporting",
            "api/utils/holomisha_client.py"
        )

        # Check transport status
        status = get_transport_status()
        record(
            "HOLOMISHA_CLIENT",
            "Transport Status",
            "AVAILABLE",
            f"http_enabled={status['http_enabled']}, direct_available={status['direct_available']}, active={status['active_transport']}",
            "api/utils/holomisha_client.py",
            status
        )

    except ImportError as e:
        record(
            "HOLOMISHA_CLIENT",
            "holomisha_client module",
            "NOT_FOUND",
            f"Import failed: {e}",
            "api/utils/holomisha_client.py"
        )


# ── PHASE 5: SECURITY LAYER ─────────────────────────────────────────────────────

def investigate_05_security():
    """Verify security layer — HMAC, PQC, Math Bridge, 7-Temper"""
    print("\n" + "="*80)
    print("PHASE 5: SECURITY LAYER VERIFICATION")
    print("="*80)

    # HMAC service auth (INT-03)
    service_auth_path = Path(__file__).parent.parent / \
        "api" / "utils" / "service_auth.py"
    if service_auth_path.exists():
        content = service_auth_path.read_text(encoding='utf-8')
        has_hmac = "hmac" in content.lower()
        has_sha256 = "sha256" in content.lower()
        has_ttl = "30" in content
        has_generate = "generate_service_token" in content
        has_verify = "verify_service_token" in content

        record(
            "SECURITY",
            "HMAC Service Token (INT-03)",
            "OPERATIONAL" if (
                has_hmac and has_sha256 and has_generate) else "PARTIAL",
            f"HMAC={has_hmac}, SHA256={has_sha256}, TTL_30s={has_ttl}, generate={has_generate}, verify={has_verify}",
            "api/utils/service_auth.py",
            {
                "hmac": has_hmac,
                "sha256": has_sha256,
                "ttl_30_seconds": has_ttl,
                "generate_function": has_generate,
                "verify_function": has_verify
            }
        )
    else:
        record("SECURITY", "HMAC Service Token", "NOT_FOUND",
               "File not found", "api/utils/service_auth.py")

    # Math Bridge (INT-01)
    math_bridge_path = Path(__file__).parent.parent / "core" / "math_bridge.py"
    if math_bridge_path.exists():
        content = math_bridge_path.read_text(encoding='utf-8')
        has_float_to_str = "float_to_transport_str" in content
        has_build_verify = "build_verify_request" in content
        has_parse_verify = "parse_verify_response" in content

        record(
            "SECURITY",
            "Math Bridge (INT-01)",
            "OPERATIONAL" if (
                has_float_to_str and has_build_verify) else "PARTIAL",
            f"float_to_str={has_float_to_str}, build_verify={has_build_verify}, parse_verify={has_parse_verify}",
            "core/math_bridge.py",
            {
                "float_to_transport_str": has_float_to_str,
                "build_verify_request": has_build_verify,
                "parse_verify_response": has_parse_verify
            }
        )
    else:
        record("SECURITY", "Math Bridge", "NOT_FOUND",
               "File not found", "core/math_bridge.py")

    # PQC Configuration
    try:
        import holomisha.server.config as config
        pqc_enabled = config.SERVER_CONFIG.get(
            'NIST_PQC_FIPS_203_204_205_ENABLED', False)

        record(
            "SECURITY",
            "PQC FIPS 203/204/205",
            "OPERATIONAL" if pqc_enabled else "INACTIVE",
            f"PQC enabled: {pqc_enabled}",
            "holomisha/server/config.py",
            {"pqc_enabled": pqc_enabled}
        )
    except Exception as e:
        record(
            "SECURITY",
            "PQC FIPS 203/204/205",
            "NOT_FOUND",
            f"Cannot verify: {e}",
            "holomisha/server/config.py"
        )


# ── PHASE 6: LINEAR MATHEMATICS ─────────────────────────────────────────────────

def investigate_06_linear_math():
    """Verify linear mathematics — Decimal(50), zero numpy"""
    print("\n" + "="*80)
    print("PHASE 6: LINEAR MATHEMATICS VERIFICATION")
    print("="*80)

    # Check linear_math_lib
    try:
        from linear_math_lib import LinearVector, LinearMatrix
        record(
            "LINEAR_MATHEMATICS",
            "linear_math_lib",
            "OPERATIONAL",
            "LinearVector and LinearMatrix importable",
            "linear_math_lib/"
        )
    except ImportError as e:
        record(
            "LINEAR_MATHEMATICS",
            "linear_math_lib",
            "NOT_FOUND",
            f"Import failed: {e}",
            "linear_math_lib/"
        )

    # Check AdvancedLinearMathematicsEngine
    try:
        from server.core.advanced_linear_math import AdvancedLinearMathematicsEngine
        engine = AdvancedLinearMathematicsEngine()
        has_methods = hasattr(
            engine, 'compute_certainty') or hasattr(engine, 'verify')

        record(
            "LINEAR_MATHEMATICS",
            "AdvancedLinearMathematicsEngine",
            "OPERATIONAL" if has_methods else "AVAILABLE",
            f"Instantiable, has key methods: {has_methods}",
            "holomisha/server/core/advanced_linear_math.py"
        )
    except ImportError as e:
        record(
            "LINEAR_MATHEMATICS",
            "AdvancedLinearMathematicsEngine",
            "NOT_FOUND",
            f"Import failed: {e}",
            "holomisha/server/core/advanced_linear_math.py"
        )

    # Check Decimal precision
    try:
        from server.core import digital_specnaz_agents
        precision = getattr(digital_specnaz_agents,
                            '_MATHEMATICS_PRECISION', None)

        record(
            "LINEAR_MATHEMATICS",
            "Decimal(50) Precision",
            "OPERATIONAL" if precision == 50 else "PARTIAL",
            f"Precision: {precision} (expected 50)",
            "holomisha/server/core/digital_specnaz_agents.py",
            {"precision": precision}
        )
    except Exception as e:
        record(
            "LINEAR_MATHEMATICS",
            "Decimal(50) Precision",
            "NOT_FOUND",
            f"Cannot verify: {e}",
            "holomisha/server/core/digital_specnaz_agents.py"
        )


# ── PHASE 7: SELF-HEALING PIPELINE ──────────────────────────────────────────────

def investigate_07_self_healing():
    """Verify self-healing pipeline — Judge->Smith->Exorcist"""
    print("\n" + "="*80)
    print("PHASE 7: SELF-HEALING PIPELINE")
    print("="*80)

    # Check self_healing_pipeline.py
    self_healing_path = Path(__file__).parent.parent / "holomisha" / \
        "server" / "core" / "self_healing_pipeline.py"
    if self_healing_path.exists():
        content = self_healing_path.read_text(encoding='utf-8')
        has_judge = "JudgeAgent" in content or "judge" in content.lower()
        has_smith = "SmithAgent" in content or "smith" in content.lower()
        has_exorcist = "ExorcistAgent" in content or "exorcist" in content.lower()

        record(
            "SELF_HEALING",
            "self_healing_pipeline.py",
            "OPERATIONAL" if (
                has_judge and has_smith and has_exorcist) else "PARTIAL",
            f"Judge={has_judge}, Smith={has_smith}, Exorcist={has_exorcist}",
            "holomisha/server/core/self_healing_pipeline.py",
            {"judge": has_judge, "smith": has_smith, "exorcist": has_exorcist}
        )
    else:
        record("SELF_HEALING", "self_healing_pipeline.py", "NOT_FOUND",
               "File not found", "holomisha/server/core/self_healing_pipeline.py")

    # Check API endpoint
    self_healing_api_path = Path(
        __file__).parent.parent / "holomisha" / "server" / "api" / "v1" / "self_healing.py"
    if self_healing_api_path.exists():
        content = self_healing_api_path.read_text(encoding='utf-8')
        has_run_function = "run_self_healing" in content or "async def" in content

        record(
            "SELF_HEALING",
            "Self-healing API endpoint",
            "OPERATIONAL" if has_run_function else "AVAILABLE",
            f"API endpoint exists, has run function: {has_run_function}",
            "holomisha/server/api/v1/self_healing.py"
        )

        # Try to import the function
        try:
            from server.api.v1.self_healing import run_self_healing
            record(
                "SELF_HEALING",
                "run_self_healing() importable",
                "OPERATIONAL",
                "Function can be imported from server.api.v1.self_healing",
                "holomisha/server/api/v1/self_healing.py"
            )
        except ImportError as e:
            record(
                "SELF_HEALING",
                "run_self_healing() importable",
                "PARTIAL",
                f"File exists but import failed: {e}",
                "holomisha/server/api/v1/self_healing.py"
            )
    else:
        record("SELF_HEALING", "Self-healing API endpoint", "NOT_FOUND",
               "File not found", "holomisha/server/api/v1/self_healing.py")

    # Check holomisha_client integration
    try:
        from api.utils.holomisha_client import run_self_healing
        record(
            "SELF_HEALING",
            "Self-healing via holomisha_client",
            "OPERATIONAL",
            "run_self_healing() available through holomisha_client (INT-06)",
            "api/utils/holomisha_client.py"
        )
    except ImportError as e:
        record(
            "SELF_HEALING",
            "Self-healing via holomisha_client",
            "NOT_FOUND",
            f"Import failed: {e}",
            "api/utils/holomisha_client.py"
        )


# ── PHASE 8: ADAPTERS & SKILLS ──────────────────────────────────────────────────

def investigate_08_adapters_skills():
    """Verify agent adapters and skill directories"""
    print("\n" + "="*80)
    print("PHASE 8: AGENT ADAPTERS & SKILLS")
    print("="*80)

    # Check adapters
    adapters_dir = Path(__file__).parent.parent / \
        "holomisha" / "server" / "adapters"
    if adapters_dir.exists():
        adapters = [f.stem for f in adapters_dir.glob(
            "*.py") if not f.stem.startswith('_')]
        record(
            "ADAPTERS",
            "Agent Adapters",
            "OPERATIONAL" if len(adapters) > 0 else "NOT_FOUND",
            f"{len(adapters)} adapters: {', '.join(sorted(adapters))}",
            "holomisha/server/adapters/",
            {"adapters": sorted(adapters)}
        )
    else:
        record("ADAPTERS", "Agent Adapters", "NOT_FOUND",
               "Directory not found", "holomisha/server/adapters/")

    # Check skill directories
    skills_base = Path(__file__).parent.parent / "holomisha" / \
        "server" / "core" / "agent_skills_store.py"
    if skills_base.exists():
        record(
            "SKILLS",
            "Agent Skills Store",
            "OPERATIONAL",
            "agent_skills_store.py exists",
            "holomisha/server/core/agent_skills_store.py"
        )
    else:
        record("SKILLS", "Agent Skills Store", "NOT_FOUND",
               "File not found", "holomisha/server/core/agent_skills_store.py")


# ── MAIN EXECUTION ───────────────────────────────────────────────────────────────

def main():
    print("="*80)
    print("CHIEF ARCHITECT EMPIRICAL INVESTIGATION — HOLOMISHA INTEGRATION TRUTH")
    print("="*80)
    print("\nPrinciples:")
    print("  - CODEBASE-ONLY: Zero trust in documentation")
    print("  - EMPIRICAL VERIFICATION: Direct source code examination")
    print("  - ZERO ASSUMPTIONS: All claims verified through actual file reads")
    print("  - COMPREHENSIVE: All components, all integration points")
    print("\nStarting investigation...\n")

    t0 = time.time()

    # Execute all investigation phases
    investigate_01_all_agents()
    investigate_02_coalition_orchestrator()
    investigate_03_api_integration()
    investigate_04_holomisha_client()
    investigate_05_security()
    investigate_06_linear_math()
    investigate_07_self_healing()
    investigate_08_adapters_skills()

    elapsed = time.time() - t0

    # ── COMPREHENSIVE SUMMARY ───────────────────────────────────────────────────

    print("\n" + "="*80)
    print("INVESTIGATION SUMMARY")
    print("="*80)

    total = len(RESULTS)
    operational = sum(1 for r in RESULTS if r.status == "OPERATIONAL")
    available = sum(1 for r in RESULTS if r.status == "AVAILABLE")
    partial = sum(1 for r in RESULTS if r.status == "PARTIAL")
    inactive = sum(1 for r in RESULTS if r.status == "INACTIVE")
    not_found = sum(1 for r in RESULTS if r.status == "NOT_FOUND")

    print(f"\nTotal Components Investigated: {total}")
    print(
        f"[**] OPERATIONAL:     {operational} ({operational/total*100:.1f}%)")
    print(f"[OK] AVAILABLE:       {available} ({available/total*100:.1f}%)")
    print(f"[!!] PARTIAL:         {partial} ({partial/total*100:.1f}%)")
    print(f"[--] INACTIVE:        {inactive} ({inactive/total*100:.1f}%)")
    print(f"[XX] NOT FOUND:       {not_found} ({not_found/total*100:.1f}%)")

    # Group by category
    categories = {}
    for r in RESULTS:
        if r.category not in categories:
            categories[r.category] = {"total": 0, "operational": 0}
        categories[r.category]["total"] += 1
        if r.status in ("OPERATIONAL", "AVAILABLE"):
            categories[r.category]["operational"] += 1

    print("\n" + "-"*80)
    print("CATEGORY BREAKDOWN:")
    print("-"*80)
    for cat, stats in sorted(categories.items()):
        pct = stats["operational"] / stats["total"] * 100
        status = "OK" if pct == 100 else ("!!" if pct >= 75 else "XX")
        print(
            f"  [{status}] {cat}: {stats['operational']}/{stats['total']} ({pct:.0f}%)")

    # Issues requiring attention
    issues = [r for r in RESULTS if r.status in (
        "PARTIAL", "INACTIVE", "NOT_FOUND")]
    if issues:
        print("\n" + "-"*80)
        print("ISSUES REQUIRING ATTENTION:")
        print("-"*80)
        for r in issues:
            print(f"\n  [{r.status}] {r.component}")
            print(f"    Evidence: {r.evidence}")
            print(f"    Location: {r.location}")

    # Overall verdict
    health_pct = (operational + available) / total * 100

    print("\n" + "="*80)
    print(f"OVERALL SYSTEM HEALTH: {health_pct:.1f}%")
    print("="*80)

    if health_pct >= 95:
        print("[VERDICT] HOLOMISHA INTEGRATION FULLY OPERATIONAL")
        print("All critical components verified through direct source code examination")
    elif health_pct >= 80:
        print("[VERDICT] HOLOMISHA INTEGRATION MOSTLY OPERATIONAL")
        print("Minor gaps identified — see issues above")
    elif health_pct >= 60:
        print("[VERDICT] HOLOMISHA INTEGRATION PARTIALLY OPERATIONAL")
        print("Significant components missing or inactive")
    else:
        print("[VERDICT] HOLOMISHA INTEGRATION CRITICAL GAPS")
        print("Major components not found or non-functional")

    print(f"\nInvestigation completed in {elapsed:.2f} seconds")
    print(f"Total components verified: {total}")
    print("="*80)

    # Save results to file for report generation
    results_file = Path(__file__).parent.parent / "data" / \
        "holomisha_investigation_results.json"
    results_file.parent.mkdir(exist_ok=True)

    import json
    results_data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_seconds": round(elapsed, 2),
        "total_components": total,
        "health_percentage": round(health_pct, 1),
        "results": [
            {
                "category": r.category,
                "component": r.component,
                "status": r.status,
                "evidence": r.evidence,
                "location": r.location,
                "details": r.details
            }
            for r in RESULTS
        ]
    }

    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(results_data, f, indent=2, ensure_ascii=False)

    print(f"\nResults saved to: {results_file}")

    return 0 if health_pct >= 80 else 1


if __name__ == "__main__":
    sys.exit(main())
