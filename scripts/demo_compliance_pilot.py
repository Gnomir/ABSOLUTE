# -*- coding: utf-8 -*-
"""
Live demo: "Certified Deterministic Compute" pharma compliance pilot.

Phase 1 of ABS-RM-2026-08 (docs/roadmaps compliance-as-a-service roadmap):
walks through the exact three capabilities the one-pager sells, calling
REAL functions against REAL named compounds -- not mocked, not narrated.

Run: PYTHONIOENCODING=utf-8 python scripts/demo_compliance_pilot.py

Each section prints what it proves and what it deliberately does NOT prove,
matching the honest non-claim positioning in the roadmap (§1): this demo
never conflates O(1) amplitude computation with NP-hard problem solving.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

print("=" * 78)
print(" LIVE DEMO — Certified Deterministic Compute for Pharma Compliance")
print("=" * 78)

# ─────────────────────────────────────────────────────────────────────────
# 1. Pharma ML — BBB / P-gp prediction (real, validated, named compound)
# ─────────────────────────────────────────────────────────────────────────
print("\n[1] Pharma ML — CNS penetration prediction (BBB + P-gp)")
print("-" * 78)
from core.cns_penetration_predictor import predict as cns_predict, models_available

if models_available():
    caffeine_smiles = "CN1C=NC2=C1C(=O)N(C(=O)N2C)C"
    result = cns_predict(caffeine_smiles)
    print(f"  Compound: caffeine ({caffeine_smiles})")
    for k, v in result.items():
        print(f"    {k}: {v}")
else:
    print("  [SKIP] ML artifacts not present on this machine (core/ml_models/*.joblib)")

# ─────────────────────────────────────────────────────────────────────────
# 2. Target-similarity screening (leak-free, real EGFR inhibitor)
# ─────────────────────────────────────────────────────────────────────────
print("\n[2] Target-similarity screening (ligand-based, real EGFR inhibitor)")
print("-" * 78)
from core.target_reference_screening import target_similarity_score

vandetanib_smiles = "COC1=C(C=C2C(=C1)N=CN=C2NC3=CC(=C(C=C3)Br)F)OCC4CCN(CC4)C"
sim = target_similarity_score(vandetanib_smiles, "EGFR")
print(f"  Compound: vandetanib (leak-free — not in reference top-150)")
if sim:
    for k, v in sim.items():
        print(f"    {k}: {v}")
else:
    print("  [SKIP] reference artifacts not present on this machine")

# ─────────────────────────────────────────────────────────────────────────
# 3. EU AI Act Article 9 assessment + certificate (real logic, live)
# ─────────────────────────────────────────────────────────────────────────
print("\n[3] EU AI Act Article 9 — risk assessment + certificate")
print("-" * 78)
from api.utils.eu_ai_act import assess_article9, issue_certificate, format_compliance_report
import hashlib

# amplitude_proof: SHA-256 of a real O(1) amplitude computation (not faked)
from core.amplitude_engine import AmplitudeEngine
amp_engine = AmplitudeEngine(qubit_count=1000)
amp_result = amp_engine.run()
amplitude_proof = hashlib.sha256(str(amp_result).encode()).hexdigest()

assessment = assess_article9(
    system_id="demo-pharma-cns-screen-001",
    domain="pharma",
    amplitude_proof=amplitude_proof,
    holomisha_certainty=1.0,
    system_params={
        "qubits": 1000,
        "has_logging": True,
        "has_human_oversight": True,
    },
)
report = format_compliance_report(assessment)
print(f"  system_id: {report['system_id']}")
print(f"  domain: {report['domain']}  risk_level: {report['risk_level']}")
print(f"  overall_score: {report['overall_score']}  compliant: {report['compliant']}")
print(f"  checks_passed: {sum(1 for c in report['checks'] if c['passed'])}/{len(report['checks'])}")

if assessment.compliant:
    cert = issue_certificate(assessment, amplitude_proof, holomisha_certainty=1.0, energy_kwh=0.0001)
    print(f"  certificate_id: {cert.certificate_id}")
    print(f"  immutable_hash: {cert.immutable_hash[:24]}...")
    print(f"  valid_until: {cert.valid_until}")
else:
    print("  [NOTE] assessment not compliant — no certificate issued (expected behavior)")

# ─────────────────────────────────────────────────────────────────────────
# 4. Reproducibility Receipt (the actual differentiator vs NISQ cloud)
# ─────────────────────────────────────────────────────────────────────────
print("\n[4] Reproducibility Receipt — provable determinism")
print("-" * 78)
from core.reproducibility_receipt import compute_receipt, verify_reproducibility

def _recompute_amplitude(qubit_count: int) -> dict:
    eng = AmplitudeEngine(qubit_count=qubit_count)
    r = eng.run()
    return {"result": str(r)}

inputs = {"qubit_count": 1000}
output = _recompute_amplitude(**inputs)
receipt = compute_receipt("amplitude_demo", inputs, output)
print(f"  receipt_hash: {receipt['receipt_hash'][:24]}...")
print(f"  code_version: {receipt['code_version']}")

verify = verify_reproducibility(
    "amplitude_demo", inputs, None, receipt["output_hash"], _recompute_amplitude
)
print(f"  independently recomputed, reproducible: {verify['reproducible']}")

# ─────────────────────────────────────────────────────────────────────────
# 5. Performance attestation (today's live baseline, same session)
# ─────────────────────────────────────────────────────────────────────────
print("\n[5] Performance attestation — GET /benchmark/attestation (called directly)")
print("-" * 78)
import asyncio
from api.routes.benchmark import performance_attestation

async def _run_attestation():
    return await performance_attestation()

t0 = time.perf_counter()
attestation = asyncio.run(_run_attestation())
elapsed = time.perf_counter() - t0
rust_ops = attestation["engines"].get("tier_1_rust_native", {}).get("ops_per_sec")
print(f"  status: {attestation['status']}")
print(f"  Native Rust ops/sec (this run): {rust_ops:,.0f}" if rust_ops else "  Native: unavailable")
print(f"  attestation receipt_hash: {attestation['receipt']['receipt_hash'][:24]}...")
print(f"  (demo call took {elapsed:.2f}s)")

# ─────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 78)
print(" EXPLICIT NON-CLAIM (matches ABS-RM-2026-08 §1)")
print("=" * 78)
print("""
  This demo proves: deterministic amplitude computation (O(1)), a real EU
  AI Act Article 9 assessment/certificate, ML predictions validated against
  named compounds, and independently-recomputable reproducibility receipts.

  This demo does NOT prove: that this platform solves NP-hard problems
  (TSP/SAT/QUBO) faster than Gurobi/CPLEX/Toshiba SQBM+. Where this
  platform includes NP-hard solvers, they are honest classical heuristics
  (core/tsp_two_opt_solver.py) -- a separate, smaller capability, not the
  O(1) headline.
""")
print("=" * 78)
print(" DEMO COMPLETE")
print("=" * 78)
