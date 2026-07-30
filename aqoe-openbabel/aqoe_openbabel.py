"""
AQOE OpenBabel REST adapter.

OpenBabel is an open-source chemical format conversion toolkit.
This adapter interfaces with an OpenBabel HTTP service to convert
AQOE-screened SMILES into standard lab formats: SDF, MOL2, InChI,
canonical SMILES, CML — ready for upload to CDS or docking tools.

Pipeline: AQOE screen → convert top hits → output in target format(s)

OpenBabel HTTP service API: http://your-openbabel-server/api/v1
Auth: X-API-Key (optional — for secured deployments)
Requires: openbabel-server or compatible OpenBabel HTTP wrapper (Python 3.8+)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_HERE = Path(__file__).parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from aqoe_http import HttpFunc, _default_http

_API = "/api/v1"

_SUPPORTED_FORMATS = frozenset({"sdf", "mol2", "inchi", "smiles", "cml", "pdb"})


class OpenBabelClient:
    """
    REST client for OpenBabel HTTP conversion service.

    Args:
        base_url:  OpenBabel server URL (default: http://localhost:5000)
        api_key:   X-API-Key for secured deployments (env: OPENBABEL_API_KEY)
        http_fn:   Injectable transport for testing
    """

    def __init__(
        self,
        base_url: str = "http://localhost:5000",
        api_key: str = "",
        http_fn: Optional[HttpFunc] = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._key = api_key or os.environ.get("OPENBABEL_API_KEY", "")
        self._http = http_fn or _default_http

    def _url(self, path: str) -> str:
        return f"{self._base}{_API}{path}"

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._key:
            h["X-API-Key"] = self._key
        return h

    # ── public API ────────────────────────────────────────────────────────────

    def health(self) -> bool:
        """Return True if OpenBabel server is reachable."""
        try:
            st, body = self._http(
                "GET", self._url("/health"), self._headers(), ""
            )
            if st != 200:
                return False
            return json.loads(body).get("status") == "ok"
        except Exception:
            return False

    def convert(
        self,
        structure: str,
        input_fmt: str,
        output_fmt: str,
    ) -> str:
        """
        Convert a single structure between formats.

        Args:
            structure:  Input structure string (SMILES, SDF block, InChI, etc.)
            input_fmt:  Source format — "smiles", "sdf", "mol2", "inchi", etc.
            output_fmt: Target format — "sdf", "mol2", "inchi", "smiles", etc.

        Returns:
            Converted structure string. Raises RuntimeError on failure.
        """
        payload = json.dumps({
            "structure": structure,
            "input_format": input_fmt,
            "output_format": output_fmt,
        })
        st, body = self._http("POST", self._url("/convert"), self._headers(), payload)
        if st != 200:
            raise RuntimeError(
                f"OpenBabel convert failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("result", "")

    def batch_convert(
        self,
        structures: List[str],
        input_fmt: str,
        output_fmt: str,
    ) -> List[str]:
        """
        Convert a list of structures in one request.
        Returns list of converted strings (same length as input; empty string on per-item failure).
        """
        if not structures:
            return []
        payload = json.dumps({
            "structures": structures,
            "input_format": input_fmt,
            "output_format": output_fmt,
        })
        st, body = self._http("POST", self._url("/batch"), self._headers(), payload)
        if st != 200:
            raise RuntimeError(
                f"OpenBabel batch convert failed: HTTP {st} — {body[:300]}"
            )
        return json.loads(body).get("results", [])

    # ── convenience wrappers ──────────────────────────────────────────────────

    def smiles_to_sdf(self, smiles_list: List[str]) -> str:
        """Convert a list of SMILES to a concatenated SDF string."""
        results = self.batch_convert(smiles_list, "smiles", "sdf")
        return "\n".join(r for r in results if r)

    def smiles_to_inchi(self, smiles: str) -> str:
        """Convert a single SMILES to InChI."""
        return self.convert(smiles, "smiles", "inchi")

    def smiles_to_mol2(self, smiles_list: List[str]) -> str:
        """Convert a list of SMILES to a concatenated MOL2 string."""
        results = self.batch_convert(smiles_list, "smiles", "mol2")
        return "\n".join(r for r in results if r)

    def sdf_to_smiles(self, sdf_content: str) -> List[str]:
        """Extract SMILES from an SDF block. Returns list of SMILES strings."""
        result = self.convert(sdf_content, "sdf", "smiles")
        return [s.strip() for s in result.splitlines() if s.strip()]

    def batch_to_inchi(self, smiles_list: List[str]) -> List[str]:
        """Convert a list of SMILES to InChI strings."""
        return self.batch_convert(smiles_list, "smiles", "inchi")
