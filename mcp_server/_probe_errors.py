"""Show exact error bodies for each failing endpoint."""
import asyncio
import httpx
import json

H = {"X-License-Key": "UNLIMITED-TEST-KEY-DEV"}
BASE = "http://localhost:8000/api/v1"


async def probe():
    async with httpx.AsyncClient() as c:

        # 1. optimize
        r = await c.post(f"{BASE}/optimize",
            json={"engine": "general", "qubit_count": 100,
                  "locations": [[0.5, 0.5]]},
            headers=H)
        print("=== /optimize ===", r.status_code)
        print(json.dumps(r.json(), indent=2)[:400])

        # 2. pharma-chem/analyze
        r = await c.post(f"{BASE}/pharma-chem/analyze",
            json={"molecule": {"formula": "C13H18O2"}, "run_admet": True},
            headers=H)
        print("\n=== /pharma-chem/analyze ===", r.status_code)
        d = r.json()
        if r.status_code != 200:
            print(json.dumps(d, indent=2)[:400])
        else:
            print("OK keys:", list(d.keys()))

        # 3. synergy/verify-architecture
        r = await c.post(f"{BASE}/synergy/verify-architecture",
            json={"amplitude": 0.95,
                  "architecture": {"type": "grover_o1", "qubits": 100},
                  "task_type": "optimization"},
            headers=H)
        print("\n=== /synergy/verify-architecture ===", r.status_code)
        d = r.json()
        if r.status_code != 200:
            print(json.dumps(d, indent=2)[:400])
        else:
            print("OK verified=", d.get("verified"))

asyncio.run(probe())
