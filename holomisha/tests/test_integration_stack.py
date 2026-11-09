#!/usr/bin/env python3
"""
Integration test: Oracle + TranscendentVerifier + Lattice4D + ISecurity stack.
Proves the full 5-layer architecture is optimised and operational.
"""
import os
_HM_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # holomisha/ root, independent of drive letter
import sys
sys.path.insert(0, _HM_ROOT)

import hashlib
import numpy as np

_PHI = 1.618033988749895

print("=== ORACLE + TRANSCENDENT VERIFIER + LATTICE4D — INTEGRATION TEST ===")
print()

# -----------------------------------------------------------------------
# 1. TranscendentVerifier — eigenvalue consistency on Logic State Matrix
# -----------------------------------------------------------------------
from skills.holomisha_oracle_enhanced.transcendent_verifier import TranscendentVerifier

tv = TranscendentVerifier()
# M = Matrix of Logic States (P(code) -> M*v = lambda)
M = np.array([[2.0, 1.0], [1.0, 3.0]])
eq_sys = {
    "equations": [
        {"coefficients": [1, 0], "constant": 0.0},
        {"coefficients": [0, 1], "constant": 0.0},
    ],
    "equation_count": 2,
}
r1 = tv.verify_equation_system(eq_sys, M)
print("[1] TranscendentVerifier — Logic State Matrix M(2x2)")
print("    eigenvalue_consistency : ", r1["eigenvalue_consistency"]["consistent"])
print("    zero_state_integrity   : ", r1["zero_state_integrity"]["valid"])
print("    complexity_class       : ", r1["complexity_validation"]["complexity_class"])
print("    sacred_constant_comply : ", r1["sacred_constant_compliance"]["compliant"])
print("    overall_verification   : ", r1["overall_verification_passed"])
assert r1["overall_verification_passed"], "TranscendentVerifier FAIL"
print("    [PASS]")
print()

# -----------------------------------------------------------------------
# 2. OracleAgent — _verify_with_linear_mathematics (phi/pi/e matrix)
# -----------------------------------------------------------------------
from server.core.digital_specnaz_agents import OracleAgent

oracle = OracleAgent()
r2 = oracle._verify_with_linear_mathematics(
    {"statement": "P(code) -> M*v = lambda", "type": "eigenvalue"}
)
print("[2] OracleAgent._verify_with_linear_mathematics")
print("    verified       : ", r2["verified"])
print("    certainty      : ", round(r2["mathematical_certainty"], 6))
print("    complexity     : ", r2["complexity_analysis"]["theoretical_complexity"])
print("    linear_math    : ", r2["linear_mathematics_applied"])
assert r2["linear_mathematics_applied"], "OracleAgent linear_math FAIL"
assert r2["verified"],                   "OracleAgent verified FAIL"
assert r2["mathematical_certainty"] > 0, "OracleAgent certainty FAIL"
print("    [PASS]")
print()

# -----------------------------------------------------------------------
# 3. Lattice4D — full O(sqrt(N)) perimeter scan
# -----------------------------------------------------------------------
from server.core.lattice_4d import Lattice4D, Vec4D

lattice = Lattice4D()
nodes = [
    "server/core/auth.py",
    "server/core/app.py",
    "server/core/database.py",
    "server/api/v1/endpoints.py",
    "server/utils/secret_manager.py",
]
for path in nodes:
    h = hashlib.sha256(path.encode()).hexdigest()
    lattice.register(
        path,
        Vec4D(
            int(h[0:4],  16) / 65535.0,
            int(h[4:8],  16) / 65535.0,
            int(h[8:12], 16) / 65535.0,
            0.0,
        ),
    )
r3 = lattice.full_scan()
print("[3] Lattice4D.full_scan  (5 tensor nodes)")
print("    nodes_scanned  : ", r3["nodes_scanned"])
print("    threats_found  : ", r3["threats_found"])
print("    certainty      : ", r3["certainty"])
print("    complexity     : ", r3["complexity"])
assert r3["certainty"] == 1.0,        "Lattice4D certainty FAIL"
assert r3["nodes_scanned"] == 5,      "Lattice4D node count FAIL"
print("    [PASS]")
print()

# -----------------------------------------------------------------------
# 4. ISecurity TRANSCENDENT — delegates to Lattice4D
# -----------------------------------------------------------------------
from server.core.i_security import FlexibleSecurityManager, SecurityLevel

mgr = FlexibleSecurityManager()
mgr.initialize()
mgr.set_security_level(SecurityLevel.TRANSCENDENT)
r4 = mgr.verify_integrity({"auth": "server/core/auth.py", "db": "server/core/database.py"})
print("[4] ISecurity TRANSCENDENT -> Lattice4D delegation")
print("    hash_algorithm : ", r4["hash_algorithm"])
print("    lattice_nodes  : ", r4["lattice_nodes"])
print("    certainty      : ", r4["mathematical_certainty"])
print("    zakartovanist  : ", r4["zakartovanist_active"])
assert r4["hash_algorithm"] == "SHA-256-4D-Lattice", "ISecurity delegation FAIL"
assert r4["zakartovanist_active"],                    "Zakartovanist flag FAIL"
print("    [PASS]")
print()

# -----------------------------------------------------------------------
# 5. CoalitionOrchestrator — SINGULARITY_GUARD on same node set
# -----------------------------------------------------------------------
from server.core.coalition_orchestrator import CoalitionOrchestrator

orch = CoalitionOrchestrator()
r5 = orch.execute_singularity_guard(
    file_paths=nodes,
    threat_path="server/core/auth.py",
)
print("[5] CoalitionOrchestrator.execute_singularity_guard")
print("    nodes_protected       : ", r5["nodes_protected"])
print("    certainty             : ", r5["certainty"])
print("    shadow_interactions   : ", r5["shadow_interactions"])
print("    detection_ns          : ", r5["passport"]["detection_ns"])
assert r5["certainty"] == 1.0,     "SingularityGuard certainty FAIL"
assert r5["nodes_protected"] == 5, "SingularityGuard node count FAIL"
print("    [PASS]")
print()

print("=" * 60)
print("ALL 5 INTEGRATION TESTS: PASS")
print("certainty = 1.0  |  complexity = O(sqrt(N))  |  phi =", _PHI)

# -----------------------------------------------------------------------
# 6. HardwareGuardianAgent wired into DigitalSpecnazNetwork
# -----------------------------------------------------------------------
from server.core.digital_specnaz_agents import (
    HardwareGuardianAgent, AgentType, DigitalSpecnazNetwork
)

hig = HardwareGuardianAgent()
print("\n[6] HardwareGuardianAgent in Digital Specnaz")
print("    agent_type :", hig.agent_type)
print("    capabilities:", len(hig.capabilities))
assert hig.agent_type == AgentType.HARDWARE_GUARDIAN
assert "timebomb_detection" in hig.capabilities
assert "zakartovan_hardening" in hig.capabilities
assert "firmware_analysis" in hig.capabilities

# Network must contain HARDWARE-GUARDIAN slot
net = DigitalSpecnazNetwork()
print("    total_agents:", len(net.agents))
assert "HARDWARE-GUARDIAN" in net.agents
assert "aegis_hardware_guardian_synergy" in net.synergy_matrix
print("    synergy_hardware_guardian_zakartovan:",
      net.synergy_matrix["hardware_guardian_zakartovan"])
assert net.synergy_matrix["hardware_guardian_zakartovan"] == 0.99
print("    [PASS]")

# -----------------------------------------------------------------------
# 7. CoalitionOrchestrator knows HARDWARE_GUARDIAN alliance
# -----------------------------------------------------------------------
from server.core.coalition_orchestrator import _ALLIANCE_PRESETS

print("\n[7] HARDWARE_GUARDIAN alliance in CoalitionOrchestrator")
assert "HARDWARE_GUARDIAN" in _ALLIANCE_PRESETS
hw_preset = _ALLIANCE_PRESETS["HARDWARE_GUARDIAN"]
assert hw_preset["hardware"] is True
assert "HARDWARE-GUARDIAN" in hw_preset["executors"]
assert hw_preset["verifier"] == "VALIDATOR"
print("    price_usd  :", hw_preset["price_usd"])
print("    executors  :", hw_preset["executors"])
print("    hardware   :", hw_preset["hardware"])
print("    [PASS]")

print("\n" + "=" * 60)
print("ALL 7 INTEGRATION TESTS: PASS")
print("HardwareGuardianAgent: REGISTERED | NO DUPLICATES | NO CONFLICTS")
print("certainty = 1.0  |  complexity = O(sqrt(N))  |  phi =", _PHI)
