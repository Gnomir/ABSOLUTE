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
from typing import Any, Dict, List, Optional

from core.smiles_validation import is_valid_smiles as _is_valid_smiles

_VALID_PROVIDERS = {"strateos", "emerald"}
# Public alias -- api/routes/synthesis.py's BYOK credential endpoints
# (K-197, 01.09.2026) validate against this rather than duplicating the set.
SUPPORTED_SYNTHESIS_PROVIDERS = _VALID_PROVIDERS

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
    from. Candidates without a real, non-empty, CHEMICALLY VALID SMILES are
    excluded and counted (never silently dropped) -- the same discipline
    already applied to plate_layout's "Requires REAL SMILES strings" guard
    in api/utils/lab_agent.py.

    K-432 (30.09.2026, site-wide adversarial-input audit): before this fix,
    only emptiness was checked -- a SMILES-shaped but chemically impossible
    string (e.g. "CC(C)(C)(C)(C)(C)(C)", a carbon with 7 substituents) was
    accepted straight into the downloadable worklist. Higher-stakes than the
    same gap elsewhere (K-427/pharma_sdf.py) since this artifact is meant
    for a REAL physical synthesis lab handoff, not just an on-screen result.
    """
    if provider not in _VALID_PROVIDERS:
        raise ValueError(f"provider must be one of {sorted(_VALID_PROVIDERS)}, got {provider!r}")

    rows: List[Dict[str, Any]] = []
    n_skipped = 0
    now = datetime.now(timezone.utc).isoformat()

    for i, c in enumerate(candidates):
        smiles = (c.get("smiles") or "").strip()
        if not smiles or not _is_valid_smiles(smiles):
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


async def _try_submit_synthesis_order(
    provider: str,
    worklist_rows: List[Dict[str, Any]],
    byok_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Best-effort, always-safe attempt to hand a worklist to a real
    provider. Mirrors _try_anchor_receipt()'s contract: never raises, every
    outcome (not configured, provider unknown) is a disclosed dict.

    K-197 (01.09.2026, audit/findings/K.md): `byok_key` is the caller's own
    decrypted Strateos/Emerald credential (api/utils/synthesis_credentials.py),
    looked up by api/routes/synthesis.py BEFORE this call -- this function
    itself never touches the credential store or decryption, it only
    receives an already-resolved plaintext key or None. Precedence: the
    caller's own key first, then the platform-wide env var ("Якщо не має
    то апі наше" -- partner, 01.09.2026), then not-configured.

    In this deployment there is no real Strateos/Emerald HTTP client to
    call -- see module docstring -- so this ALWAYS returns submitted=False
    regardless of credential_source, exactly as before this change. What's
    new is which key (if any) is honestly named in `credential_source`, so
    a caller who registered their own key sees that reflected, rather than
    an identical message to someone with no credential configured at all.
    """
    if provider not in _VALID_PROVIDERS:
        return {"submitted": False, "reason": f"unknown provider '{provider}'",
                "credential_source": None}

    env_var = _PROVIDER_ENV_VARS[provider]
    if byok_key:
        credential_source = "byok"
    elif os.environ.get(env_var):
        credential_source = "platform_default"
    else:
        return {
            "submitted": False,
            "reason": f"{provider} API not configured — no BYOK key registered "
                      f"for this account (POST /pharma/synthesis/credentials) "
                      f"and the platform default ({env_var}) is not set in "
                      f"this deployment; no real client implemented -- see "
                      f"core/synthesis_executor.py module docstring",
            "credential_source": None,
        }

    # A key is present (the account's own, or the platform default), but no
    # real client exists to use it with in this build (see module docstring:
    # no verified public contract to target for either provider). Disclose
    # that honestly rather than fabricate a submission.
    return {
        "submitted": False,
        "reason": f"A {credential_source.replace('_', ' ')} {provider} API key "
                  f"is configured, but no real {provider} API client is "
                  f"implemented in this deployment yet",
        "credential_source": credential_source,
    }
