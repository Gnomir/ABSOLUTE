"""
Example 4: O(1) Optimization — Logistics, Finance, and Government
==================================================================

Demonstrates the three main optimization modules: route optimization (VRP),
portfolio VaR (Monte Carlo + Cornish-Fisher), and vehicle routing.

Run:
    python 04_optimization.py
"""

import aqoe

# ---------------------------------------------------------------------------
# Example 4a: Vehicle Route Optimization (VRP)
# ---------------------------------------------------------------------------

print("=" * 60)
print("4a. Vehicle Route Optimization")
print("=" * 60)

locations = [
    {"id": "depot",   "lat": 50.450, "lon": 30.520},
    {"id": "stop_A",  "lat": 50.467, "lon": 30.553},
    {"id": "stop_B",  "lat": 50.441, "lon": 30.582},
    {"id": "stop_C",  "lat": 50.493, "lon": 30.511},
    {"id": "stop_D",  "lat": 50.458, "lon": 30.497},
]

try:
    result = aqoe.route(locations, n_vehicles=2)
    print(f"Vehicles:         {result.get('n_vehicles', 2)}")
    print(f"Total distance:   {result.get('total_distance_km', '—')} km")
    print(f"Certificate:      {result.certificate}")
    print()
    print(result.cite())
except Exception as e:
    print(f"Route optimization: {e}")

# ---------------------------------------------------------------------------
# Example 4b: Monte Carlo VaR — Portfolio Risk
# ---------------------------------------------------------------------------

print()
print("=" * 60)
print("4b. Portfolio Value at Risk (Monte Carlo + Cornish-Fisher)")
print("=" * 60)

positions = [
    {"symbol": "AAPL", "weight_pct": 30, "annual_vol_pct": 28.5,
     "skewness": -0.4, "excess_kurtosis": 1.8},
    {"symbol": "NVDA", "weight_pct": 25, "annual_vol_pct": 52.0,
     "skewness": -0.6, "excess_kurtosis": 3.2},
    {"symbol": "MSFT", "weight_pct": 25, "annual_vol_pct": 22.0,
     "skewness": -0.2, "excess_kurtosis": 0.9},
    {"symbol": "TSLA", "weight_pct": 20, "annual_vol_pct": 68.0,
     "skewness": -0.8, "excess_kurtosis": 4.1},
]

try:
    result = aqoe.var(
        positions,
        portfolio_value=1_000_000,
        confidence_levels=[0.95, 0.99],
        horizon_days=1,
    )
    print(f"Portfolio value:  $1,000,000")
    print(f"VaR 95% (1-day):  ${result.get('var_95_usd', '—'):,.0f}" if isinstance(
          result.get('var_95_usd'), (int, float)) else f"VaR 95%: {result.get('var_95_usd', '—')}")
    print(f"VaR 99% (1-day):  ${result.get('var_99_usd', '—'):,.0f}" if isinstance(
          result.get('var_99_usd'), (int, float)) else f"VaR 99%: {result.get('var_99_usd', '—')}")
    print(f"CVaR 99%:         ${result.get('cvar_99_usd', '—'):,.0f}" if isinstance(
          result.get('cvar_99_usd'), (int, float)) else f"CVaR 99%: {result.get('cvar_99_usd', '—')}")
    print(f"Certificate:      {result.certificate}")
except Exception as e:
    print(f"VaR calculation: {e}")

# ---------------------------------------------------------------------------
# Example 4c: General optimization (logistics module)
# ---------------------------------------------------------------------------

print()
print("=" * 60)
print("4c. General Optimization (logistics)")
print("=" * 60)

problem = {
    "locations": [
        {"lat": 50.450, "lon": 30.520, "name": "Kyiv Depot"},
        {"lat": 49.990, "lon": 36.230, "name": "Kharkiv"},
        {"lat": 46.980, "lon": 31.990, "name": "Mykolaiv"},
        {"lat": 50.620, "lon": 26.250, "name": "Rivne"},
    ],
    "n_vehicles": 2,
    "n_locations": 4,
}

try:
    result = aqoe.optimize(problem, module="logistics")
    print(f"Optimized routes: {result.get('n_routes', '—')}")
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
