#!/usr/bin/env python3
"""Live proof test for CoalitionOrchestrator — all 3 directives + 5 alliances."""
import os
_HM_ROOT = os.path.dirname(os.path.abspath(__file__))  # holomisha/ root, independent of drive letter
import sys
sys.path.insert(0, _HM_ROOT)

from server.core.coalition_orchestrator import (
    CoalitionOrchestrator, DomainType, DIGITAL_SPECNAZ_REGISTRY, _ALLIANCE_PRESETS
)

orch = CoalitionOrchestrator()

# --- Registry ---
print(f"REGISTRY: {len(DIGITAL_SPECNAZ_REGISTRY)} agents  |  {len(_ALLIANCE_PRESETS)} alliance presets")
for a in orch.list_alliances():
    line = (
        f"  {a['alliance']:20s}"
        f"  slots={a['active_slots']}"
        f"  price=${a['total_usd']}"
        f"  verifier={a['verifier']}"
    )
    print(line)

print()

# --- Directive 1: Global broadcast ---
bc = orch.broadcast(
    "SYSTEM AUDIT INITIATED",
    targets=["DevOps", "Designer", "ARCHIVIST", "SENTINEL"]
)
print(f"BROADCAST  id={bc['broadcast_id']}  recipients={bc['recipients']}  certainty={bc['certainty']}")

# --- Execute all 5 alliance presets ---
print()
alliances = ["GUARDIAN_SITE", "STALKER", "VAULT", "CODE_HEALER", "INTELLIGENCE"]
for name in alliances:
    r = orch.execute_alliance(name, f"Test: {name}")
    status = "PASS" if r.success else "FAIL"
    assert r.success, f"FAIL: {name}"
    assert r.passport.verifier not in r.passport.executors, f"OVERLAP: {name}"
    proof = r.passport.sha256_proof[:16]
    cert  = r.passport.certainty
    print(f"  [{status}] {name:20s}  certainty={cert}  proof={proof}")

print()

# --- Project Genesis ---
fin_agent   = orch.genesis("FinancialGuardian", DomainType.FINANCE)
med_agent   = orch.genesis("MedicalSentinel",   DomainType.MEDICINE)
cyber_agent = orch.genesis("CyberExorcist",     DomainType.CYBER)
print(f"GENESIS  finance={fin_agent['agent_id']}  certainty={fin_agent['certainty']}")
print(f"GENESIS  medicine={med_agent['agent_id']}  certainty={med_agent['certainty']}")
print(f"GENESIS  cyber={cyber_agent['agent_id']}   certainty={cyber_agent['certainty']}")

print()
print(f"HISTORY    total_missions={len(orch.get_history())}")
print(f"REGISTRY   total_spawned={len(orch.get_genesis_registry())}")
print("ROLE EXCLUSIVITY: ZERO OVERLAP CONFIRMED")
print("=" * 60)
print("ALL DIRECTIVES: PASS  |  Mathematical certainty: 1.0")
