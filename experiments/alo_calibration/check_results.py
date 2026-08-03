"""Quick check of latest QOBLIB benchmark results + baseline comparison."""
import json
import glob
import os

results_dir = os.path.join(os.path.dirname(__file__), "results")
files = sorted(glob.glob(os.path.join(results_dir, "qoblib_2026_*.json")))
latest = files[-1]
print(f"Latest results: {os.path.basename(latest)}\n")

data = json.load(open(latest))

# Load baseline if available
baseline_path = os.path.join(results_dir, "qoblib_2026_20260726_215150.json")
baseline = json.load(open(baseline_path)) if os.path.exists(baseline_path) else None

# Portfolio
print("=" * 60)
print("PORTFOLIO (n=100, K=15)")
print("=" * 60)
for r in data.get("portfolio_100", []):
    sel = r.get("assets_selected", "?")
    feas = r.get("feasible", "?")
    print(f"  {r['solver']:28s} K={sel:>2} feasible={feas}")

# Network
print("\n" + "=" * 60)
print("NETWORK DESIGN (n=15, budget=30)")
print("=" * 60)
for r in data.get("network_15", []):
    edges = r.get("edges_built", "?")
    deg = r.get("avg_degree", 0)
    cost = r.get("cost", 0)
    print(f"  {r['solver']:28s} edges={edges:>3}  avg_deg={deg:.2f}  cost={cost:.1f}")

# LABS
print("\n" + "=" * 60)
print("LABS (n=16, k_max=15)")
print("=" * 60)
for r in data.get("labs_16", data.get("labs_64", data.get("labs_32", []))):
    merit = r.get("merit_factor", 0)
    print(f"  {r['solver']:28s} F={merit:.4f}")

# Baseline comparison
if baseline:
    print("\n" + "=" * 60)
    print("BASELINE COMPARISON (Before vs After)")
    print("=" * 60)
    
    # Portfolio
    print("\nPortfolio K_selected:")
    old_port = baseline.get("portfolio_100", [])
    new_port = data.get("portfolio_100", [])
    for o, n in zip(old_port, new_port):
        status = "FIXED" if n.get("feasible") and not o.get("feasible") else ""
        print(f"  {o['solver']:25s} {o['assets_selected']:>2} -> {n['assets_selected']:>2} {status}")
    
    # Network
    print("\nNetwork edges_built:")
    old_net = baseline.get("network_15", [])
    new_net = data.get("network_15", [])
    for o, n in zip(old_net, new_net):
        print(f"  {o['solver']:25s} {o['edges_built']:>3} -> {n['edges_built']:>3}")
    
    # LABS
    print("\nLABS merit_factor:")
    old_labs = baseline.get("labs_64", [])
    new_labs = data.get("labs_16", [])
    for o, n in zip(old_labs, new_labs):
        print(f"  {o['solver']:25s} {o['merit_factor']:.4f} -> {n['merit_factor']:.4f}")
