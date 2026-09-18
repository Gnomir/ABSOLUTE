# -*- coding: utf-8 -*-
"""
K-308 (19.09.2026): live verification of the zero-registration guest
purchase flow on the real deployed container -- deliberately NO login,
NO X-License-Key, NO CSRF token, NO prior session at all (a genuine
first-time visitor's exact starting state).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

client = httpx.Client(base_url="http://localhost:8000/api/v1", timeout=30.0)

# 1. Public catalog -- must work with zero auth of any kind.
r = client.get("/services/catalog")
r.raise_for_status()
catalog = r.json()
print(f"CATALOG: {len(catalog['packages'])} packages")
for p in catalog["packages"]:
    print(f"  {p['id']}: {p['name']} -- ${p['price_usd']} for {p['credits']} credits")

# 2. Guest purchase -- brand-new email, no account, no auth headers at all.
test_email = f"k308-guest-{int(time.time())}@pharma-lab.example"
r = client.post("/services/guest-purchase", json={
    "email": test_email,
    "package_id": "svc_screening_cert",
})
r.raise_for_status()
purchase = r.json()
print(f"\nPURCHASE: new_account={purchase['new_account']} "
      f"credits_added={purchase['credits_added']} "
      f"new_balance={purchase['new_balance']} mode={purchase['mode']}")
assert purchase["new_account"] is True

# 3. Second purchase, SAME email -- must NOT re-register, just top up.
r = client.post("/services/guest-purchase", json={
    "email": test_email,
    "package_id": "svc_admet",
})
r.raise_for_status()
purchase2 = r.json()
print(f"SECOND PURCHASE (same email): new_account={purchase2['new_account']} "
      f"new_balance={purchase2['new_balance']}")
assert purchase2["new_account"] is False
assert purchase2["new_balance"] > purchase["new_balance"]

print("\nALL K-308 LIVE CHECKS PASSED (genuinely zero-auth requests)")

out_file = Path(__file__).resolve().parent / "k308_guest_purchase_live_verify_result.json"
out_file.write_text(json.dumps({
    "catalog": catalog, "purchase_1": purchase, "purchase_2": purchase2,
}, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved to {out_file}")
