"""Smoke test for MCP tool dispatchers — uses correct request bodies."""
import asyncio
import sys
sys.path.insert(0, "D:/A.B.S.O.L.U.T.E/mcp_server")
import _api as api
import _pubchem as pubchem


async def test():
    results = {}

    try:
        r = await api.post("/optimize", {
            "engine": "general",
            "qubit_count": 100,
            "locations": [[0.5, 0.5]],
        })
        results["aqoe_compute"] = "OK engine=" + str(r.get("engine", "?")) + " amp=" + str(r.get("result", {}).get("amplitude", "?"))
    except Exception as e:
        results["aqoe_compute"] = "FAIL " + str(e)[:100]

    try:
        mols = await pubchem.search_by_name("aspirin", limit=2)
        name = mols[0].get("name", "?") if mols else "?"
        results["pubchem_search"] = f"OK found={len(mols)} name={name}"
    except Exception as e:
        results["pubchem_search"] = "FAIL " + str(e)[:100]

    try:
        r = await api.post("/pharma-chem/analyze", {
            "molecule": {"formula": "C13H18O2"},
            "run_admet": True,
            "certify": False,
        })
        results["vqe_calculate"] = "OK keys=" + str(list(r.keys()))
    except Exception as e:
        results["vqe_calculate"] = "FAIL " + str(e)[:100]

    try:
        r = await api.post("/logistics/route", {
            "locations": [{"lat": 50.45, "lon": 30.52}, {"lat": 49.99, "lon": 36.23}],
            "num_vehicles": 1,
        })
        results["optimize_logistics"] = "OK dist=" + str(r.get("total_distance_km", "?")) + "km"
    except Exception as e:
        results["optimize_logistics"] = "FAIL " + str(e)[:100]

    try:
        assets = [
            {"symbol": "BTC", "expected_return_pct": 45.0, "volatility_pct": 80.0},
            {"symbol": "ETH", "expected_return_pct": 35.0, "volatility_pct": 70.0},
        ]
        r = await api.post("/finance/portfolio", {"assets": assets, "budget": 10000.0})
        results["optimize_finance"] = "OK sharpe=" + str(r.get("sharpe_ratio", "?"))
    except Exception as e:
        results["optimize_finance"] = "FAIL " + str(e)[:100]

    try:
        r = await api.get("/benchmark/specs")
        results["aqoe_benchmark"] = "OK keys=" + str(list(r.keys())[:4])
    except Exception as e:
        results["aqoe_benchmark"] = "FAIL " + str(e)[:100]

    try:
        r = await api.post("/synergy/verify-architecture", {
            "amplitude": 0.95,
            "architecture": {"type": "grover_o1", "qubits": 100},
            "task_type": "optimization",
        })
        results["holomisha_verify"] = "OK transport=" + str(r.get("transport", r.get("status", "?")))
    except Exception as e:
        results["holomisha_verify"] = "FAIL " + str(e)[:100]

    passed = sum(1 for v in results.values() if v.startswith("OK"))
    for k, v in results.items():
        icon = "V" if v.startswith("OK") else "X"
        print(f"[{icon}] {k}: {v}")
    print(f"\n{passed}/{len(results)} tools working")


if __name__ == "__main__":
    asyncio.run(test())
