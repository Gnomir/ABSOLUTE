"""
A.B.S.O.L.U.T.E. -- Synthesis Executor (STUB)

Closes the loop between computational screening (Discovery/Library, real
compounds) and physical synthesis at a cloud robotic lab: takes a list of
candidate compounds, builds a portable worklist file, and tracks a job the
caller can poll. Deliberately labeled and built as a STUB, not a real
Strateos/Emerald Cloud Lab client -- see the rationale below.

Why this is a stub, and stays one until real credentials/a real contract
exist: `Strateos` was already raised once in this project as a rejected,
fabricated example component (a partner-proposed EU AI Act evidence-schema
payload cited "Strateos wet-lab" among invented infrastructure that had no
real code behind it -- see audit/findings/K.md K-16 and
docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md). Building a fake
"real-looking" API client here would repeat exactly that mistake. Separately,
neither Strateos (Autoprotocol -- a JSON protocol built around package/
container references, not a simple per-compound list) nor Emerald Cloud Lab
(Symbolic Lab Language, a Mathematica-based DSL) has a publicly verifiable
"submit this list of compounds" REST contract to honestly target. So
`_try_submit_synthesis_order()` mirrors
api/routes/pharma_discovery.py::_try_anchor_receipt() exactly: it always
discloses `submitted: False` with a reason in this deployment, the same way
blockchain anchoring honestly discloses `anchored: False` when unconfigured
-- never a fabricated success.

What IS real here: `generate_worklist()` produces an actual, usable file a
researcher can hand off manually into their own Strateos/Emerald portal (or
that a future real integration can build on), and the job record/status
polling around it is a genuine, working local system -- not a no-op.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List

_VALID_PROVIDERS = {"strateos", "emerald"}

# No verified public API contract for either provider exists (see module
# docstring) -- these env vars are honest hook points for a FUTURE real
# integration, not something this build ever reads a working client from.
# Absent by default; presence alone does not change behavior below, since
# no HTTP client exists yet to use them with.
_PROVIDER_ENV_VARS = {
    "strateos": "STRATEOS_API_KEY",
    "emerald": "EMERALD_API_KEY",
}


def generate_worklist(candidates: List[Dict[str, Any]], provider: str) -> Dict[str, Any]:
    """Build a provider-agnostic worklist from candidate compounds.

    NOT Strateos Autoprotocol JSON, NOT Emerald SLL -- a generic, portable
    row-per-compound format meant for manual handoff into the provider's own
    portal, or as the payload a future real integration would translate
    from. Candidates without a real, non-empty SMILES are excluded and
    counted (never silently dropped) -- the same discipline already applied
    to plate_layout's "Requires REAL SMILES strings" guard in
    api/utils/lab_agent.py.
    """
    if provider not in _VALID_PROVIDERS:
        raise ValueError(f"provider must be one of {sorted(_VALID_PROVIDERS)}, got {provider!r}")

    rows: List[Dict[str, Any]] = []
    n_skipped = 0
    now = datetime.now(timezone.utc).isoformat()

    for i, c in enumerate(candidates):
        smiles = (c.get("smiles") or "").strip()
        if not smiles:
            n_skipped += 1
            continue
        rows.append({
            "sample_id": f"w{i}",
            "compound_id": c.get("compound_id") or c.get("id") or f"c{i}",
            "name": c.get("name") or c.get("compound_id") or c.get("id") or f"compound_{i}",
            "smiles": smiles,
            "quantity_mg": c.get("quantity_mg"),
            "priority": c.get("priority") or "normal",
            "protocol_reference": c.get("protocol_reference"),
            "requested_at": now,
        })

    return {
        "provider": provider,
        "rows": rows,
        "n_entries": len(rows),
        "n_skipped_no_smiles": n_skipped,
    }


async def _try_submit_synthesis_order(provider: str, worklist_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Best-effort, always-safe attempt to hand a worklist to a real
    provider. Mirrors _try_anchor_receipt()'s contract: never raises, every
    outcome (not configured, provider unknown) is a disclosed dict.

    In this deployment there is no real Strateos/Emerald HTTP client to
    call -- see module docstring -- so this always returns submitted=False.
    The env-var check exists as an honest hook point: even if a key were
    set, this build still has no client code to use it with, and says so.
    """
    if provider not in _VALID_PROVIDERS:
        return {"submitted": False, "reason": f"unknown provider '{provider}'"}

    env_var = _PROVIDER_ENV_VARS[provider]
    if not os.environ.get(env_var):
        return {
            "submitted": False,
            "reason": f"{provider} API not configured in this deployment "
                      f"({env_var} not set; no real client implemented -- "
                      f"see core/synthesis_executor.py module docstring)",
        }

    # A key is present, but no real client exists to use it with in this
    # build (see module docstring: no verified public contract to target
    # for either provider). Disclose that honestly rather than fabricate a
    # submission.
    return {
        "submitted": False,
        "reason": f"{env_var} is set, but no real {provider} API client is "
                  f"implemented in this deployment yet",
    }
