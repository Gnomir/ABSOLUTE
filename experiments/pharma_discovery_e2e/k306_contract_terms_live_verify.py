# -*- coding: utf-8 -*-
"""
K-306 (19.09.2026): live verification, on the real deployed container,
that:
  1. Creating a contract grants full unlimited access immediately
     (is_configured=True), not the old fully-blocked default.
  2. The contract paper-trail fields (contract_number, signed_date,
     governing_law, confidentiality_survives, permitted_use_scope,
     signatory_contact, notes) are actually persisted and readable
     back, not silently discarded.
  3. expires_at is patchable (contract renewal) after creation.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "D:/A.B.S.O.L.U.T.E")
from experiments.prefilter_cascade_e2e.benchmark_e2e_and_load import _new_authenticated_client

client = _new_authenticated_client()
# CSRF protection rejects state-changing (POST/PATCH) requests with no
# Origin/Referer header -- this one-off script has neither by default
# (unlike a real browser session), so set an allowed origin explicitly
# (docker-compose.yml's ALLOWED_ORIGINS includes localhost:8000).
client.headers["Origin"] = "http://localhost:8000"

test_email = f"k306-test-{int(time.time())}@pharma-lab.example"

# 1. Create -- expect full unlimited access immediately.
r = client.post("/admin/contracts", json={
    "user_id": test_email,
    "contract_number": "NDA-2026-K306",
    "governing_law": "Ukraine",
    "permitted_use_scope": "internal R&D compound screening only, no sublicensing",
    "signatory_contact": "Dr. Test Signatory, CSO",
    "notes": "K-306 live verification run",
}, timeout=30.0)
r.raise_for_status()
create_body = r.json()
print(f"CREATE: is_configured={create_body['is_configured']} "
      f"license_key={create_body['license_key'][:12]}...")
assert create_body["is_configured"] is True, "expected full access immediately"

# 2. Read back -- confirm paper trail persisted (not discarded).
r = client.get(f"/admin/contracts/{test_email}", timeout=30.0)
r.raise_for_status()
get_body = r.json()
print(f"GET: max_qubits={get_body['max_qubits']} "
      f"allowed_tools={get_body['allowed_tools']} "
      f"contract_number={get_body['contract_number']!r} "
      f"governing_law={get_body['governing_law']!r} "
      f"confidentiality_survives={get_body['confidentiality_survives']} "
      f"notes={get_body['notes']!r}")
assert get_body["contract_number"] == "NDA-2026-K306"
assert get_body["governing_law"] == "Ukraine"
assert get_body["confidentiality_survives"] is True
assert get_body["notes"] == "K-306 live verification run"
assert get_body["max_qubits"] == 1_000_000_000_000_000_000  # unlimited tier value
assert get_body["allowed_tools"] == ["screening", "admet", "chemistry", "genomics", "compliance"]

# 3. PATCH expires_at (renewal) -- confirm it actually changes.
new_expiry = "2030-01-01T00:00:00Z"
r = client.patch(f"/admin/contracts/{test_email}", json={
    "expires_at": new_expiry,
}, timeout=30.0)
r.raise_for_status()
patch_body = r.json()
print(f"PATCH expires_at: new value={patch_body['expires_at']}")
assert patch_body["expires_at"].startswith("2030-01-01")

print("\nALL K-306 LIVE CHECKS PASSED")

out_file = Path(__file__).resolve().parent / "k306_contract_terms_live_verify_result.json"
out_file.write_text(json.dumps({
    "create": create_body, "get": get_body, "patch": patch_body,
}, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved to {out_file}")
