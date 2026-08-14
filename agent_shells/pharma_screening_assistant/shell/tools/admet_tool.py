"""Tool: predict the ADMET profile of a single compound.

Wraps the platform's PUBLIC POST /api/v1/pharma/admet-smiles endpoint.
"""
from __future__ import annotations

from typing import Any, Dict

from .http_transport import PublicApiClient

TOOL_SCHEMA: Dict[str, Any] = {
    "name": "predict_admet",
    "description": (
        "Predict the ADMET profile (absorption, distribution, metabolism, "
        "excretion, toxicity) for a single compound given as a SMILES "
        "string. Returns bioavailability, BBB penetration, hERG/CYP3A4/"
        "hepatotoxicity risk, and improvement suggestions."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "smiles": {"type": "string", "description": "SMILES string of the compound"},
        },
        "required": ["smiles"],
    },
}


def run(client: PublicApiClient, smiles: str) -> Dict[str, Any]:
    return client.post("/api/v1/pharma/admet-smiles", {"smiles": smiles})
