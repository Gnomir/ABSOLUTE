#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
aqoe_magic.py — IPython magic commands for AQOE O(1) Engine
Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA

Load in a notebook:
    %load_ext aqoe_jupyter
    %aqoe_connect --base_url http://localhost:8000 --api_key aqoe_live_xxx
    %aqoe_compute --qubits 1000 --target 1.0
    %%aqoe_screen --target_protein EGFR
    CC1=CC=CC=C1
"""
import json
import sys

try:
    from IPython.core.magic import Magics, magics_class, line_magic, cell_magic
    from IPython.core.magic_arguments import magic_arguments, argument, parse_argstring
    _IPYTHON_AVAILABLE = True
except ImportError:
    _IPYTHON_AVAILABLE = False
    Magics = object
    def magics_class(cls): return cls
    def line_magic(fn): return fn
    def cell_magic(fn): return fn
    def magic_arguments(): return lambda fn: fn
    def argument(*a, **kw): return lambda fn: fn
    def parse_argstring(fn, line): return None

_AQOE_ENDPOINT   = "/api/v1"
_DEFAULT_BASE_URL = "http://localhost:8000"
_DEFAULT_API_KEY  = ""


def _headers(api_key: str) -> dict:
    if api_key.startswith("aqoe_"):
        return {"Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"}
    return {"X-License-Key": api_key,
            "Content-Type": "application/json"}


def _request(base_url: str, api_key: str, method: str, path: str, body: str = ""):
    try:
        import requests as _req
    except ImportError:
        return 0, "ERROR: requests not installed. Run: pip install requests"
    url = base_url.rstrip("/") + _AQOE_ENDPOINT + path
    h   = _headers(api_key)
    try:
        if method == "GET":
            r = _req.get(url, headers=h, timeout=30)
        else:
            r = _req.post(url, headers=h, data=body.encode(), timeout=30)
        return r.status_code, r.text
    except Exception as e:
        return 0, str(e)


@magics_class
class AqoeMagics(Magics):
    """AQOE IPython magics — O(1) engine commands for Jupyter."""

    def __init__(self, shell):
        super().__init__(shell)
        self._base_url = _DEFAULT_BASE_URL
        self._api_key  = _DEFAULT_API_KEY

    # ── %aqoe_connect ─────────────────────────────────────────────────────────

    @magic_arguments()
    @argument("--base_url", default=_DEFAULT_BASE_URL, help="AQOE API base URL")
    @argument("--api_key",  default="",                help="API key (aqoe_live_* or license key)")
    @line_magic
    def aqoe_connect(self, line):
        """Connect to AQOE API server and verify health."""
        args = parse_argstring(self.aqoe_connect, line)
        self._base_url = args.base_url
        self._api_key  = args.api_key
        status, text = _request(self._base_url, self._api_key, "GET", "/health")
        if status == 200:
            print(f"[AQOE] Connected to {self._base_url} — {status} OK")
        else:
            print(f"[AQOE] Warning: {self._base_url} returned {status}")

    # ── %aqoe_compute ─────────────────────────────────────────────────────────

    @magic_arguments()
    @argument("--qubits", type=int,   default=1000, help="Dimensionality parameter (1–5B)")
    @argument("--target", type=float, default=1.0,  help="Target probability (0–1)")
    @line_magic
    def aqoe_compute(self, line):
        """Compute O(1) amplitude for given qubits. Returns result dict."""
        args   = parse_argstring(self.aqoe_compute, line)
        body   = json.dumps({"qubits": args.qubits, "target": args.target})
        status, text = _request(self._base_url, self._api_key, "POST", "/optimize", body)
        if status != 200:
            print(f"[AQOE] Error {status}: {text}")
            return None
        data = json.loads(text)
        try:
            from IPython.display import display
            import pandas as pd
            df = pd.DataFrame([{
                "qubits":         args.qubits,
                "probability":    data.get("probability"),
                "engine":         data.get("engine", "unknown"),
                "computation_ms": data.get("computation_ms"),
            }])
            display(df)
        except ImportError:
            print(json.dumps(data, indent=2))
        return data

    # ── %%aqoe_screen ─────────────────────────────────────────────────────────

    @magic_arguments()
    @argument("--target_protein", default="EGFR", help="Target protein (EGFR, BCR-ABL, VEGFR2…)")
    @argument("--top_hits",       type=int, default=10, help="Number of top hits")
    @cell_magic
    def aqoe_screen(self, line, cell):
        """Screen SMILES (one per line in cell) against a protein target via
        the real /pharma/screen-smiles pharmacophore/ADMET pipeline."""
        args        = parse_argstring(self.aqoe_screen, line)
        smiles_list = [s.strip() for s in cell.strip().splitlines() if s.strip()]
        if not smiles_list:
            print("[AQOE] No SMILES found in cell.")
            return None
        return screen_smiles_core(
            self._base_url, self._api_key,
            args.target_protein, args.top_hits, smiles_list,
        )

    # ── %aqoe_benchmark ───────────────────────────────────────────────────────

    @line_magic
    def aqoe_benchmark(self, line):
        """Run AQOE quick benchmark and display engine throughput table."""
        status, text = _request(self._base_url, self._api_key, "GET", "/benchmark/quick")
        if status != 200:
            print(f"[AQOE] Benchmark error {status}: {text}")
            return None
        data = json.loads(text)
        try:
            from IPython.display import display
            import pandas as pd
            df = pd.DataFrame(list(data.items()), columns=["metric", "value"])
            display(df)
        except ImportError:
            print(json.dumps(data, indent=2))
        return data

    # ── %aqoe_certify ─────────────────────────────────────────────────────────

    @magic_arguments()
    @argument("--param_budget", type=int, default=1_000_000,
              help="Model parameter budget (must be >= 1000)")
    @argument("--task_type",  default="nlp",      help="Task type (nlp/cv/tabular)")
    @argument("--target",     default="balanced", help="Optimization target")
    @line_magic
    def aqoe_certify(self, line):
        """Run EU AI Act certified NAS via AQOE Synergy pipeline."""
        args = parse_argstring(self.aqoe_certify, line)
        if args.param_budget < 1000:
            print(f"[AQOE] Error: param_budget must be >= 1000 (got {args.param_budget})")
            return None
        body = json.dumps({
            "param_budget":         args.param_budget,
            "task_type":            args.task_type,
            "target":               args.target,
            "eu_ai_act_compliance": True,
        })
        status, text = _request(self._base_url, self._api_key, "POST",
                                 "/synergy/certified-nas", body)
        if status != 200:
            print(f"[AQOE] Certify error {status}: {text}")
            return None
        data = json.loads(text)
        try:
            from IPython.display import display
            import pandas as pd
            df = pd.DataFrame(list(data.items()), columns=["field", "value"])
            display(df)
        except ImportError:
            print(json.dumps(data, indent=2))
        return data

    # ── %aqoe_cite ────────────────────────────────────────────────────────────

    @line_magic
    def aqoe_cite(self, line):
        """Print BibTeX citation for A.B.S.O.L.U.T.E. / AQOE."""
        print("""@misc{mironov2026absolute,
  author    = {Mironov, Mykhailo Viktorovych},
  title     = {{A.B.S.O.L.U.T.E.: O(1) Analytical Amplitude Amplification
                Without Quantum Hardware}},
  year      = {2026},
  note      = {RealityForge {\\Omega}-7 MAXIMA. AQOE API v1.0.
               \\url{https://realityforge.ai/aqoe}},
}""")


# ── testable core (no IPython dependency) ───────────────────────────────────
#
# 2026-08-22 fix: aqoe_screen used to never call /pharma/screen-smiles at
# all -- it faked a "screen" by calling the unrelated /optimize endpoint
# once per compound with a fake "MW proxy = len(smiles)*3" input, and
# displayed the resulting Grover amplitude (saturates near 1.0 platform-
# wide) as "aqoe_score". Real binding/potency/toxicity data was never
# fetched at all. Same bug class as K-55 (aqoe-galaxy) and K-56
# (aqoe-nextflow), but worse: those at least called the real endpoint
# before discarding its response. Extracted from the magic method into a
# standalone function -- without IPython installed, magic_arguments()'s
# fallback stub makes parse_argstring() return None, so the magic method
# itself can't be exercised in this repo's test environment; this function
# can, with a plain injected request_fn.
def screen_smiles_core(base_url, api_key, target_protein, top_hits, smiles_list,
                        request_fn=_request):
    body = json.dumps({
        "compounds": smiles_list,
        "target_protein": target_protein,
        "top_hits": top_hits,
    })
    status, text = request_fn(base_url, api_key, "POST", "/pharma/screen-smiles", body)
    if status != 200:
        print(f"[AQOE] Screen error {status}: {text}")
        return None

    data = json.loads(text)
    rows = []
    for hit in data.get("hits", []):
        rows.append({
            "smiles": hit.get("smiles", ""),
            "aqoe_score": hit.get("candidate_score", 0.0),
            "binding_energy_kcal_mol": hit.get("binding_energy_kcal_mol", 0.0),
            "pic50": hit.get("pic50", 0.0),
            "herg_risk": hit.get("herg_risk", ""),
        })
    for i, r in enumerate(rows, 1):
        r["rank"] = i

    try:
        from IPython.display import display
        import pandas as pd
        df = pd.DataFrame(rows)[["rank", "smiles", "aqoe_score",
                                  "binding_energy_kcal_mol", "pic50", "herg_risk"]]
        display(df.style.background_gradient(subset=["aqoe_score"], cmap="YlOrRd"))
    except ImportError:
        for r in rows:
            print(f"{r['rank']:>3}  {r['aqoe_score']:.6f}  {r['smiles']}")
    return rows


def load_ipython_extension(ipython):
    """Register AQOE magic commands with the running IPython instance."""
    ipython.register_magics(AqoeMagics)
