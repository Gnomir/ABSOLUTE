"""
Example 4: O(1) Optimization — Government
==========================================

Demonstrates the general-purpose optimize() call against the government
budget-allocation module (COFOG/DEA/EGDI KPI + EU Dir.2014/24 Procurement).

(Logistics/Finance optimization modules removed -- K-412, medicine/pharma-
only scope.)

Run:
    python 04_optimization.py
"""

import aqoe

print("=" * 60)
print("4. General Optimization (government)")
print("=" * 60)

problem = {
    "departments": [
        {"name": "Health", "current_budget": 5_000_000, "priority_score": 0.9},
        {"name": "Education", "current_budget": 3_000_000, "priority_score": 0.8},
    ],
    "total_budget": 8_000_000,
}

try:
    result = aqoe.optimize(problem, module="government")
    print(f"Engine:           {result.get('quantum_engine', '—')}")
    print(f"Amplitude:        {result.get('amplitude', '—')}")
    print(f"Certificate:      {result.certificate}")
except Exception as e:
    print(f"Optimization: {e}")

print()
print("=" * 60)
print("For your paper:")
print("=" * 60)
# AqoeResult always has cite() — works even on error results
r = aqoe.AqoeResult(
    {"certificate_hash": "sha256:example", "quantum_engine": "rust_native"},
    endpoint="optimization"
)
print(r.cite())
print()
print(r.methods_text())
