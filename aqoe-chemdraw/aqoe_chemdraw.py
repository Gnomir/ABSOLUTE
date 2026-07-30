"""
AQOE → PerkinElmer ChemDraw Direct REST adapter.

ChemDraw Direct enriches AQOE hits with:
  - Canonical SMILES (standardised)
  - InChI + InChIKey (registry identifiers)
  - Molecular formula, exact mass, MW
  - Structure image URL (PNG/SVG for reports)

ChemDraw Direct REST API: https://chemdrawdirect.perkinelmer.cloud/rest
  OR local:               http://localhost:8080/chemdrawdirect/api/v1

Auth: Optional API key header `X-CDD-Token` for cloud deployment;
      no auth required for on-premises installation.
"""
from __future__ import annotations

import json
import sys
from typing import Callable, Dict, List, Optional, Tuple

HttpFunc = Callable[[str, str, Dict[str, str], str], Tuple[int, str]]

_CD_API = "/chemdrawdirect/api/v1"


# ── ChemDraw Direct client ────────────────────────────────────────────────────

class ChemDrawClient:
    """Thin REST wrapper for ChemDraw Direct."""

    def __init__(
        self,
        base_url: str           = "http://localhost:8080",
        api_key:  str           = "",
        http_fn:  Optional[HttpFunc] = None,
    ):
        self._base = base_url.rstrip("/")
        self._hdrs: Dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            self._hdrs["X-CDD-Token"] = api_key
        from aqoe_http import _default_http
        self._http = http_fn or _default_http

    # ── SMILES helpers ────────────────────────────────────────────────────────

    def canonicalize_smiles(self, smiles: str) -> str:
        """Return canonical SMILES (ChemDraw standardisation)."""
        payload = json.dumps({"input": smiles, "inputFormat": "smiles",
                              "outputFormat": "smiles"})
        st, body = self._http("POST", self._base + _CD_API + "/convert",
                              self._hdrs, payload)
        if st != 200:
            raise ValueError(f"ChemDraw canonicalize error {st}: {body[:200]}")
        return json.loads(body).get("output", smiles)

    def smiles_to_inchi(self, smiles: str) -> Dict[str, str]:
        """Return {'inchi': ..., 'inchikey': ...} for the given SMILES."""
        payload = json.dumps({"smiles": smiles})
        st, body = self._http("POST", self._base + _CD_API + "/inchi",
                              self._hdrs, payload)
        if st != 200:
            raise ValueError(f"ChemDraw InChI error {st}: {body[:200]}")
        data = json.loads(body)
        return {
            "inchi":    data.get("inchi",    ""),
            "inchikey": data.get("inchikey", ""),
        }

    def calculate_properties(self, smiles: str) -> Dict[str, object]:
        """Return molecular properties: mw, exact_mass, mf, hbd, hba, tpsa, rotbonds."""
        payload = json.dumps({"smiles": smiles})
        st, body = self._http("POST", self._base + _CD_API + "/properties",
                              self._hdrs, payload)
        if st != 200:
            raise ValueError(f"ChemDraw properties error {st}: {body[:200]}")
        return json.loads(body)

    def convert(self, structure: str, from_format: str, to_format: str) -> str:
        """Convert between structure formats (smiles/mol/cdxml/rxn/inchi)."""
        payload = json.dumps({"input": structure,
                              "inputFormat":  from_format,
                              "outputFormat": to_format})
        st, body = self._http("POST", self._base + _CD_API + "/convert",
                              self._hdrs, payload)
        if st != 200:
            raise ValueError(f"ChemDraw convert error {st}: {body[:200]}")
        return json.loads(body).get("output", "")

    def generate_image(
        self,
        smiles:  str,
        fmt:     str = "png",
        width:   int = 300,
        height:  int = 200,
    ) -> str:
        """Return image as base64-encoded string (png or svg)."""
        payload = json.dumps({"smiles": smiles, "format": fmt,
                              "width": width, "height": height})
        st, body = self._http("POST", self._base + _CD_API + "/image",
                              self._hdrs, payload)
        if st != 200:
            raise ValueError(f"ChemDraw image error {st}: {body[:200]}")
        return json.loads(body).get("image", "")


# ── high-level enrichment function ───────────────────────────────────────────

def enrich_with_chemdraw(
    compounds: List[Dict],   # [{"smiles": str, "name": str, ...}]
    base_url:  str           = "http://localhost:8080",
    api_key:   str           = "",
    http_fn:   Optional[HttpFunc] = None,
    log_fn                   = None,
) -> List[Dict]:
    """
    Enrich compound dicts with ChemDraw-calculated fields:
      canonical_smiles, inchi, inchikey, cd_mw, cd_exact_mass, cd_mf

    Returns new list of enriched dicts (originals unchanged).
    Compounds where ChemDraw fails get empty strings for CD fields.
    """
    def _log(msg: str) -> None:
        (log_fn or (lambda m: print(m, file=sys.stderr)))(msg)

    if not compounds:
        raise ValueError("compounds list is empty")

    client  = ChemDrawClient(base_url=base_url, api_key=api_key, http_fn=http_fn)
    results = []
    ok = 0

    for cpd in compounds:
        smi = cpd.get("smiles", "")
        enriched = dict(cpd)
        if not smi.strip():
            enriched.update({"canonical_smiles": "", "inchi": "",
                             "inchikey": "", "cd_mw": "", "cd_exact_mass": "", "cd_mf": ""})
            results.append(enriched)
            continue
        try:
            canon = client.canonicalize_smiles(smi)
            inchi_data = client.smiles_to_inchi(smi)
            props = client.calculate_properties(smi)
            enriched["canonical_smiles"] = canon
            enriched["inchi"]            = inchi_data.get("inchi",    "")
            enriched["inchikey"]         = inchi_data.get("inchikey", "")
            enriched["cd_mw"]            = props.get("mw",         "")
            enriched["cd_exact_mass"]    = props.get("exact_mass", "")
            enriched["cd_mf"]            = props.get("mf",         "")
            ok += 1
        except Exception as exc:
            enriched.update({"canonical_smiles": "", "inchi": "",
                             "inchikey": "", "cd_mw": "", "cd_exact_mass": "",
                             "cd_mf": "", "cd_error": str(exc)})
        results.append(enriched)

    _log(f"[chemdraw] enriched {ok}/{len(compounds)} compounds")
    return results


# ── CLI ────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse, csv, os

    p = argparse.ArgumentParser(description="Enrich AQOE hits with ChemDraw properties")
    p.add_argument("--input",    required=True,  help="CSV with smiles column")
    p.add_argument("--output",   required=True,  help="Output CSV with CD_ columns added")
    p.add_argument("--base-url", default=os.environ.get("CD_BASE_URL", "http://localhost:8080"))
    p.add_argument("--api-key",  default=os.environ.get("CD_API_KEY",  ""))
    args = p.parse_args()

    with open(args.input, newline="", encoding="utf-8") as f:
        compounds = list(csv.DictReader(f))

    enriched = enrich_with_chemdraw(
        compounds=compounds, base_url=args.base_url, api_key=args.api_key,
        log_fn=lambda m: print(m),
    )
    if enriched:
        with open(args.output, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(enriched[0].keys()))
            writer.writeheader()
            writer.writerows(enriched)
    print(f"Enriched {len(enriched)} compounds → {args.output}")


if __name__ == "__main__":
    _cli()
