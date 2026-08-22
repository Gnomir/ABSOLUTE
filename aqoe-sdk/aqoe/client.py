"""AqoeClient — main class for power users who need fine-grained control."""

from __future__ import annotations
import os
import json
import csv
import io
import time
from pathlib import Path
from typing import Any

from aqoe.auth import resolve_api_key
from aqoe._http import HttpTransport
from aqoe.result import AqoeResult
from aqoe.exceptions import AqoeError, InvalidInputError
from aqoe.developer import DeveloperKeysModule
from aqoe.modules import PharmaModule

_DEFAULT_BASE_URL = "https://api.realityforge.io"


class AqoeClient:
    """AQOE API client.

    Typically you use module-level functions (aqoe.screen, aqoe.admet, ...)
    which use a shared default client. Use AqoeClient directly when you need:
    - Multiple API keys in the same script
    - Custom base_url (on-premise deployment)
    - Custom timeout

    Example:
        client = aqoe.Client(api_key="aqoe_live_...")
        hits = client.screen("library.csv", target="COX2")
        admet = client.admet("CC(=O)OC1=CC=CC=C1C(=O)O")
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: int = 30,
    ):
        resolved_key = resolve_api_key(api_key)
        if resolved_key is None:
            import warnings
            warnings.warn(
                "No AQOE API key found. Set AQOE_API_KEY environment variable "
                "or pass api_key='aqoe_live_...' \n"
                "Get your key at: https://app.realityforge.io/developer",
                stacklevel=3,
            )
        self._http = HttpTransport(
            api_key=resolved_key,
            base_url=base_url or _DEFAULT_BASE_URL,
            timeout=timeout,
        )
        self.developer = DeveloperKeysModule(self._http)
        # 2026-08-22: wired in after K-66 fixed 6 real response-parsing
        # bugs in PharmaModule/models.py -- this typed API (fold_protein,
        # physchem, export, the real ab-initio VQE pipeline) previously
        # existed in the package but was never reachable from the public
        # client at all (client.pharma raised AttributeError). The
        # simpler client.screen()/.admet()/.vqe() methods above remain
        # unchanged and still work exactly as before; this adds a richer,
        # separate surface for callers who need typed dataclass results
        # or the endpoints those simple methods don't cover.
        self.pharma = PharmaModule(self._http)

    # ------------------------------------------------------------------
    # Pharma
    # ------------------------------------------------------------------

    def screen(
        self,
        compounds,
        *,
        target: str = "unknown",
        top: int = 50,
        lipinski: bool = True,
    ) -> AqoeResult:
        """Screen compounds against a protein target.

        Args:
            compounds: SMILES list, DataFrame, or CSV/SDF path
            target:    Protein target (e.g. "COX2", "EGFR")
            top:       Max hits to return
            lipinski:  Pre-filter by Lipinski's Rule of Five
        """
        smiles_list, n = self._resolve_compounds(compounds)

        # /pharma/screen-smiles accepts raw SMILES and computes descriptors server-side
        body = {
            "compounds": smiles_list,
            "target_protein": target,
            "top_hits": top,
            "apply_lipinski_filter": lipinski,
        }

        raw = self._http.post("/pharma/screen-smiles", body)
        return AqoeResult(raw, endpoint="pharma/screen")

    def admet(self, smiles: str) -> AqoeResult:
        """Full classified ADMET profile for a molecule."""
        if not isinstance(smiles, str) or not smiles.strip():
            raise InvalidInputError("smiles must be a non-empty string")

        body = {
            "smiles": smiles.strip(),
            "name": "compound",
        }

        # /pharma/admet-smiles accepts raw SMILES and returns a flat dict
        raw = self._http.post("/pharma/admet-smiles", body)

        # Fix key: API uses "improvement_suggestions"; expose as both for convenience
        if "improvement_suggestions" in raw and "suggestions" not in raw:
            raw["suggestions"] = raw["improvement_suggestions"]

        return AqoeResult(raw, endpoint="pharma/admet")

    def vqe(self, molecule: str, *, basis: str = "sto-3g") -> AqoeResult:
        """VQE ground-state energy and HOMO-LUMO gap."""
        body = {
            "operation": "vqe_compute",
            "molecule": molecule,
            "basis_set": basis,
        }
        raw = self._http.post("/chemistry", body)
        result = raw.get("result", raw)
        merged = {**raw, **result}
        return AqoeResult(merged, endpoint="chemistry/vqe")

    def bond_analysis(self, molecule: str) -> AqoeResult:
        """Bond length, dissociation energy, bond order, and hybridization."""
        body = {"operation": "bond_analysis", "molecule": molecule}
        raw = self._http.post("/chemistry", body)
        result = raw.get("result", raw)
        merged = {**raw, **result}
        return AqoeResult(merged, endpoint="chemistry/bond")

    def mol_properties(self, molecule: str) -> AqoeResult:
        """Molecular properties: formula, MW, electronegativity, HOMO-LUMO."""
        body = {"operation": "mol_properties", "molecule": molecule}
        raw = self._http.post("/chemistry", body)
        result = raw.get("result", raw)
        merged = {**raw, **result}
        return AqoeResult(merged, endpoint="chemistry/mol_properties")

    # ------------------------------------------------------------------
    # Optimization
    # ------------------------------------------------------------------

    def optimize(self, problem: dict, *, module: str = "logistics") -> AqoeResult:
        """O(1) amplitude optimization.

        module: "logistics" | "finance" | "government" | "energy"
        """
        module_map = {
            "logistics": "/logistics/route",
            "finance": "/finance/portfolio",
            "government": "/government/budget",
            "energy": "/energy/optimize",
        }
        path = module_map.get(module)
        if path is None:
            raise InvalidInputError(
                f"Unknown module '{module}'. Valid: {list(module_map)}"
            )
        raw = self._http.post(path, problem)
        return AqoeResult(raw, endpoint=f"{module}/optimize")

    def route(self, locations: list, *, n_vehicles: int = 1, **kwargs) -> AqoeResult:
        """Vehicle route optimization (VRP/VRPTW)."""
        body = {
            "locations": locations,
            "n_vehicles": n_vehicles,
            "n_locations": len(locations),
            **kwargs,
        }
        raw = self._http.post("/logistics/route", body)
        return AqoeResult(raw, endpoint="logistics/route")

    def var(
        self,
        positions: list,
        *,
        portfolio_value: float,
        confidence_levels: list | None = None,
        horizon_days: int = 1,
        **kwargs,
    ) -> AqoeResult:
        """Monte Carlo Value at Risk with Cornish-Fisher correction."""
        body = {
            "positions": positions,
            "portfolio_value": portfolio_value,
            "confidence_levels": confidence_levels or [0.95, 0.99],
            "horizon_days": horizon_days,
            **kwargs,
        }
        raw = self._http.post("/finance/var", body)
        return AqoeResult(raw, endpoint="finance/var")

    # ------------------------------------------------------------------
    # EU AI Act certification (INT-06 / D-01)
    # ------------------------------------------------------------------

    def certify(
        self,
        param_budget: int,
        *,
        task_type: str = "nlp",
        target: str = "balanced",
        eu_ai_act_compliance: bool = True,
        latency_ms: float | None = None,
        memory_gb: float | None = None,
        n_gpus_classical_ref: int | None = None,
    ) -> AqoeResult:
        """EU AI Act certified NAS — O(1) Pareto search + O(√N) formal verification.

        Args:
            param_budget: Max parameters (1_000 to 10**15, required)
            task_type:    "nlp" | "vision" | "multimodal" | "rl" | "tabular"
            target:       "accuracy" | "efficiency" | "balanced"
            eu_ai_act_compliance: Attach EU AI Act Art.9 + Art.72 certificate
            latency_ms:   Optional latency constraint (ms)
            memory_gb:    Optional memory constraint (GB)
            n_gpus_classical_ref: GPU count for CO2 comparison (optional)

        Returns:
            AqoeResult with .certificate containing the EU AI Act cert hash.
        """
        if param_budget < 1_000:
            raise InvalidInputError("param_budget must be ≥ 1_000")

        body: dict = {
            "task_type": task_type,
            "param_budget": param_budget,
            "target": target,
            "eu_ai_act_compliance": eu_ai_act_compliance,
        }
        if latency_ms is not None:
            body["latency_ms"] = latency_ms
        if memory_gb is not None:
            body["memory_gb"] = memory_gb
        if n_gpus_classical_ref is not None:
            body["n_gpus_classical_ref"] = n_gpus_classical_ref

        raw = self._http.post("/synergy/certified-nas", body)
        return AqoeResult(raw, endpoint="synergy/certify")

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------

    def health(self) -> dict:
        """Check API connectivity and engine status."""
        try:
            t0 = time.monotonic()
            raw = self._http.get_direct("/health")
            latency_ms = round((time.monotonic() - t0) * 1000, 1)
            return {
                "status": raw.get("status", "ok"),
                "engine": raw.get("quantum_engine", raw.get("engine", "unknown")),
                "version": raw.get("version", "1.0.0"),
                "latency_ms": latency_ms,
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}

    def credits(self) -> dict:
        """Check credit balance and usage."""
        raw = self._http.get("/billing/credits/balance")
        return raw

    def benchmark(self) -> AqoeResult:
        """Run a quick benchmark to verify connectivity and performance."""
        raw = self._http.get("/benchmark/quick")
        return AqoeResult(raw, endpoint="benchmark")

    # ------------------------------------------------------------------
    # Input resolution
    # ------------------------------------------------------------------

    def _resolve_compounds(self, compounds) -> tuple[list[str], int]:
        """Accept SMILES list, DataFrame, CSV path, or SDF path.

        Returns (smiles_list, count).
        """
        if isinstance(compounds, (str, Path)):
            return self._load_from_file(str(compounds))

        # pandas DataFrame
        if hasattr(compounds, "iloc"):
            if "smiles" in compounds.columns:
                smiles = compounds["smiles"].dropna().tolist()
            elif "SMILES" in compounds.columns:
                smiles = compounds["SMILES"].dropna().tolist()
            else:
                raise InvalidInputError(
                    "DataFrame must have a 'smiles' or 'SMILES' column"
                )
            return smiles, len(smiles)

        # Plain list
        if isinstance(compounds, (list, tuple)):
            smiles = [str(s).strip() for s in compounds if str(s).strip()]
            return smiles, len(smiles)

        raise InvalidInputError(
            "compounds must be a SMILES list, pandas DataFrame, or path to .csv/.sdf file"
        )

    def _load_from_file(self, path: str) -> tuple[list[str], int]:
        """Load SMILES from CSV or SDF file."""
        p = Path(path)
        if not p.exists():
            raise InvalidInputError(f"File not found: {path}")

        suffix = p.suffix.lower()

        if suffix in (".sdf", ".mol"):
            return self._parse_sdf(p)

        # CSV / TSV
        sep = "\t" if suffix == ".tsv" else ","
        smiles = []
        with open(p, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f, delimiter=sep)
            col = None
            for row in reader:
                if col is None:
                    # Find SMILES column
                    for candidate in ("smiles", "SMILES", "Smiles", "canonical_smiles"):
                        if candidate in row:
                            col = candidate
                            break
                    if col is None:
                        # Use first column
                        col = list(row.keys())[0]
                val = row.get(col, "").strip()
                if val:
                    smiles.append(val)

        if not smiles:
            raise InvalidInputError(f"No SMILES found in {path}. Expected a 'smiles' column.")

        return smiles, len(smiles)

    def _parse_sdf(self, path: Path) -> tuple[list[str], int]:
        """Parse SMILES from SDF V2000/V3000 (basic parser, no rdkit required)."""
        text = path.read_text(encoding="utf-8", errors="replace")
        smiles_list = []
        current_name = None

        for line in text.splitlines():
            line = line.strip()
            if line == "$$$$":
                current_name = None
            elif line.startswith("> <SMILES>") or line.startswith("> <smiles>"):
                pass
            elif current_name == "smiles_field":
                if line and not line.startswith(">"):
                    smiles_list.append(line)
                    current_name = None
            elif "<SMILES>" in line or "<smiles>" in line:
                current_name = "smiles_field"

        if not smiles_list:
            raise InvalidInputError(
                f"No SMILES found in SDF file {path}. "
                "SDF must contain a <SMILES> property field. "
                "Convert using RDKit: Chem.MolToSmiles(mol)"
            )

        return smiles_list, len(smiles_list)
