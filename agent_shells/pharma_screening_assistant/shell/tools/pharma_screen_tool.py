"""Tool: screen a compound library against a target.

Wraps the platform's PUBLIC POST /api/v1/pharma/screen-smiles endpoint --
the exact same endpoint the aqoe-* lab-integration packages call (see
aqoe-cdd/aqoe_http.py::screen). This tool never computes anything itself;
it is a thin, auditable HTTP call, so the request URL/payload are exactly
what a test can assert on (see tests/test_tools.py).
"""
from __future__ import annotations

from typing import Any, Dict, List

from .http_transport import PublicApiClient

TOOL_SCHEMA: Dict[str, Any] = {
    "name": "screen_compounds",
    "description": (
        "Screen a list of compounds (SMILES strings) against a named "
        "target protein. Returns ranked hits with binding energy, "
        "IC50/pIC50, QED, drug-likeness class, and PAINS alerts."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "compounds": {
                "type": "array",
                "items": {"type": "string"},
                "description": "SMILES strings of candidate compounds",
            },
            "target_protein": {
                "type": "string",
                "description": "Target name, e.g. 'EGFR', 'SARS-CoV-2 Mpro'",
            },
            "top_hits": {
                "type": "integer",
                "description": "How many top-ranked hits to return",
                "default": 50,
            },
        },
        "required": ["compounds", "target_protein"],
    },
}


def run(client: PublicApiClient, compounds: List[str], target_protein: str,
        top_hits: int = 50) -> Dict[str, Any]:
    payload = {"compounds": compounds, "target_protein": target_protein, "top_hits": top_hits}
    return client.post("/api/v1/pharma/screen-smiles", payload)
