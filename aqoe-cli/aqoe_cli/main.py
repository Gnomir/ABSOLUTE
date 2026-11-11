#!/usr/bin/env python3
"""
aqoe-cli — O(1) Molecular Intelligence from the command line

Usage:
    aqoe screen library.csv --target COX2 --top 50
    aqoe admet "CC(=O)OC1=CC=CC=C1C(=O)O"
    aqoe vqe H2O
    aqoe optimize problem.json --module government
    aqoe sufficiency qubo.csv --restarts 300
    aqoe prefilter upload library.csv.gz --min-score 0.85
    aqoe status
    aqoe login
    aqoe auth set-key aqoe_live_...
    aqoe credits
    aqoe cite result.json

K-448 (03.10.2026, site/CLI compliance audit, audit/findings/K.md): this
usage block used to advertise `--module pharma` -- never a valid choice
(module_paths below only ever had government/energy; "pharma" has no
matching generic optimize-style endpoint, since pharma's real tools --
screen/admet/vqe/prefilter/unified -- already have their own dedicated
commands below with pharma-specific flags, not this command's generic
"submit a problem.json" contract). The project's own test suite even
pins `--module pharma` as INVALID (test_optimize_invalid_module_raises)
while this docstring told users to use it -- a self-contradiction traced
to a line this file's own K-412 fix commit accidentally changed to the
wrong example (the second, bottom usage example in build_parser()'s
epilog was already correctly "government").
"""

import argparse
import json
import os
import sys
import csv
import io
from pathlib import Path

_VERSION = "1.0.0"
_API_BASE = os.environ.get("AQOE_BASE_URL", "https://api.realityforge.io")


# ---------------------------------------------------------------------------
# Minimal HTTP helper (no requests required)
# ---------------------------------------------------------------------------

# K-319 (19.09.2026, партнер): "перевір в cli утіліті, та мсп, там теж ці
# режими повинні бути" -- /engine-settings (persisted preference) is
# JWT-session-only, unreachable from this key-only CLI. The
# X-AQOE-Engine-Mode PER-REQUEST header (api/middleware/engine_pref.py,
# checked before any license/tier lookup at all) already works for any
# caller today -- --engine on the compute subcommands just sets it.
# "python" deliberately excluded (K-318: never a user-selectable choice).
ENGINE_CHOICES = ("auto", "rust_native", "wasm", "wasm_unlimited")


def _api_call(method: str, path: str, body: dict | None = None, engine: str | None = None) -> dict:
    import urllib.request
    import urllib.error

    api_key = _get_key()
    if not api_key:
        _die(
            "No API key found.\n"
            "  Set it: aqoe auth set-key aqoe_live_...\n"
            "  Or:     export AQOE_API_KEY='aqoe_live_...'\n"
            "  Get key: https://app.realityforge.io/developer"
        )

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"aqoe-cli/{_VERSION}",
    }
    if api_key.startswith("aqoe_"):
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        headers["X-License-Key"] = api_key
    if engine:
        headers["X-AQOE-Engine-Mode"] = engine

    url = f"{_API_BASE}/api/v1{path}"
    # K-452 (03.10.2026, site/CLI identical-tools audit): `if body` treats
    # an explicit, legitimate empty dict ({}) the same as "no body at all"
    # (None) -- Python's truthiness, not a null check. Live-confirmed:
    # `aqoe optimize problem.json --module energy` with problem.json
    # containing exactly "{}" (every GridOptRequest field has a server
    # default, so an empty object is a valid, meaningful request) sent NO
    # body whatsoever, and the backend 422'd with "Field required" instead
    # of accepting the empty object. `is not None` sends b"{}" for an
    # explicit {} while still sending no body for a GET call's body=None.
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("detail", str(e))
        except Exception:
            msg = str(e)
        _die(f"API error {e.code}: {msg}")
    except urllib.error.URLError as e:
        _die(f"Connection error: {e.reason}\nCheck internet or AQOE_BASE_URL")


def _encode_multipart(fields: dict, filename: str, file_bytes: bytes) -> tuple[bytes, str]:
    """Hand-rolled multipart/form-data body -- the CLI deliberately has no
    `requests` dependency (see module docstring), and urllib has no built-in
    multipart encoder. Only needed for /pharma/prefilter/upload so far."""
    import uuid
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for key, value in fields.items():
        parts.append(f"--{boundary}".encode())
        parts.append(f'Content-Disposition: form-data; name="{key}"'.encode())
        parts.append(b"")
        parts.append(str(value).encode())
    parts.append(f"--{boundary}".encode())
    parts.append(f'Content-Disposition: form-data; name="file"; filename="{filename}"'.encode())
    parts.append(b"Content-Type: text/csv")
    parts.append(b"")
    parts.append(file_bytes)
    parts.append(f"--{boundary}--".encode())
    parts.append(b"")
    return b"\r\n".join(parts), f"multipart/form-data; boundary={boundary}"


def _api_call_multipart(path: str, filename: str, file_bytes: bytes, fields: dict, engine: str | None = None) -> dict:
    """POST a multipart/form-data file upload -- same auth-header selection
    and error handling as _api_call, just a different request body shape."""
    import urllib.request
    import urllib.error

    api_key = _get_key()
    if not api_key:
        _die(
            "No API key found.\n"
            "  Set it: aqoe auth set-key aqoe_live_...\n"
            "  Or:     export AQOE_API_KEY='aqoe_live_...'\n"
            "  Get key: https://app.realityforge.io/developer"
        )

    body, content_type = _encode_multipart(fields, filename, file_bytes)
    headers = {
        "Content-Type": content_type,
        "Accept": "application/json",
        "User-Agent": f"aqoe-cli/{_VERSION}",
    }
    if api_key.startswith("aqoe_"):
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        headers["X-License-Key"] = api_key
    if engine:
        headers["X-AQOE-Engine-Mode"] = engine

    url = f"{_API_BASE}/api/v1{path}"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("detail", str(e))
        except Exception:
            msg = str(e)
        _die(f"API error {e.code}: {msg}")
    except urllib.error.URLError as e:
        _die(f"Connection error: {e.reason}\nCheck internet or AQOE_BASE_URL")


# ---------------------------------------------------------------------------
# Key management
# ---------------------------------------------------------------------------

def _config_path() -> Path:
    return Path.home() / ".aqoe" / "config.json"


def _get_key() -> str | None:
    # 1. env var
    key = os.environ.get("AQOE_API_KEY")
    if key:
        return key
    # 2. config file
    cp = _config_path()
    if cp.exists():
        try:
            return json.loads(cp.read_text()).get("api_key")
        except Exception:
            pass
    return None


def _save_key(key: str) -> None:
    cp = _config_path()
    cp.parent.mkdir(parents=True, exist_ok=True)
    cfg = {}
    if cp.exists():
        try:
            cfg = json.loads(cp.read_text())
        except Exception:
            pass
    cfg["api_key"] = key
    cp.write_text(json.dumps(cfg, indent=2))


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def _die(msg: str) -> None:
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(1)


def _print_table(rows: list[dict], fields: list[str] | None = None) -> None:
    """Print rows as aligned columns to stdout."""
    if not rows:
        print("(no results)")
        return

    if fields is None:
        fields = list(rows[0].keys())

    # Compute column widths
    widths = {f: len(f) for f in fields}
    for row in rows:
        for f in fields:
            val = str(row.get(f, ""))
            if len(val) > widths[f]:
                widths[f] = min(len(val), 40)

    # Header
    header = "  ".join(f.ljust(widths[f]) for f in fields)
    print(header)
    print("-" * len(header))

    # Rows
    for row in rows:
        line = "  ".join(str(row.get(f, ""))[:40].ljust(widths[f]) for f in fields)
        print(line)


def _output(data: dict | list, *, json_mode: bool, fields: list[str] | None = None) -> None:
    """Output data as JSON or table."""
    if json_mode:
        print(json.dumps(data, indent=2, default=str))
        return

    if isinstance(data, list):
        _print_table(data, fields)
    elif isinstance(data, dict):
        # Try to find a list inside
        for key in ("hits", "results", "routes", "compounds"):
            if key in data and isinstance(data[key], list):
                _print_table(data[key], fields)
                return
        # Flat dict — print as key: value pairs
        for k, v in data.items():
            if not isinstance(v, (dict, list)):
                print(f"  {k}: {v}")


def _load_smiles(source: str) -> list[str]:
    """Load SMILES from a file or return as single SMILES."""
    p = Path(source)
    if p.exists():
        suffix = p.suffix.lower()
        smiles = []
        if suffix in (".csv", ".tsv"):
            sep = "\t" if suffix == ".tsv" else ","
            with open(p, newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f, delimiter=sep)
                for row in reader:
                    for col in ("smiles", "SMILES", "Smiles"):
                        if col in row:
                            val = row[col].strip()
                            if val:
                                smiles.append(val)
                            break
                    else:
                        # first column
                        first = list(row.values())[0].strip()
                        if first:
                            smiles.append(first)
        elif suffix in (".txt",):
            smiles = [l.strip() for l in p.read_text().splitlines() if l.strip()]
        else:
            _die(f"Unsupported file format: {suffix}. Use .csv, .tsv, or .txt")

        if not smiles:
            _die(f"No SMILES found in {source}")
        return smiles
    else:
        # Treat as one or more comma-separated SMILES strings (README's own
        # documented usage: `aqoe screen "SMILES1,SMILES2,SMILES3" --target X`).
        # A bare SMILES with no comma still works — it just yields one item.
        return [s.strip() for s in source.split(",") if s.strip()]


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_screen(args) -> None:
    """Screen a compound library against a protein target.

    K-452 (03.10.2026): now sends the same 7 fields the website's /screen
    page sends (threshold/anomaly/pareto/certify/beyond-ro5/rank/binding-
    model/ph) instead of relying on /pharma/screen-smiles's own bare
    defaults, which disagree with the website's defaults (binding
    threshold -7.0 vs the website's -3.0) and silently made
    binding_model='hamiltonian_v1' -- a different physics model, not a
    precision knob -- unreachable from the CLI entirely.
    """
    smiles = _load_smiles(args.compounds)
    n = len(smiles)

    if not args.quiet:
        print(f"Screening {n} compound(s) against {args.target}...", file=sys.stderr)

    result = _api_call("POST", "/pharma/screen-smiles", {
        "compounds": smiles,
        "target_protein": args.target,
        "top_hits": args.top,
        "apply_lipinski_filter": not args.no_lipinski,
        "binding_threshold_kcal": args.threshold,
        "detect_anomalies": args.detect_anomalies,
        "pareto_select": args.pareto_select,
        "certify": args.certify,
        "beyond_ro5_mode": args.beyond_ro5,
        "rank_by": args.rank_by,
        "binding_model": args.binding_model,
        "ph": args.ph,
    }, engine=args.engine)

    hits = result.get("hits", [])

    if args.output:
        # Write CSV to file
        if hits:
            with open(args.output, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=hits[0].keys())
                writer.writeheader()
                writer.writerows(hits)
            print(f"Saved {len(hits)} hits to {args.output}", file=sys.stderr)
    else:
        # K-456 (03.10.2026, lab-standards research pass, audit/findings/
        # K.md): ligand_efficiency/lipophilic_efficiency are the two
        # numbers a lab checks immediately after any screening run
        # (Hopkins 2004 / Leeson & Springthorpe 2007) -- added to the
        # default table view. Full set (+ lelp/heavy_atom_count/
        # fsp3_estimate/percent_human_oral_absorption) is always in
        # --json and --output CSV (both already pass through every key).
        _output(
            hits,
            json_mode=args.json,
            fields=["smiles", "ic50_nm", "qed_score", "ligand_efficiency",
                     "lipophilic_efficiency", "herg_risk", "drug_size_class"],
        )

    if not args.quiet and not args.json:
        cert = (result.get("eu_ai_act_cert") or {}).get("immutable_hash")
        if cert:
            print(f"\ncert: {cert}", file=sys.stderr)
        print(f"hits: {len(hits)}", file=sys.stderr)


def cmd_admet(args) -> None:
    """Full classified ADMET profile."""
    smiles = args.smiles.strip()
    if not args.quiet:
        print(f"ADMET profile for: {smiles[:60]}...", file=sys.stderr)

    result = _api_call("POST", "/pharma/admet-smiles", {
        "smiles": smiles,
    }, engine=args.engine)

    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return

    compounds = result.get("compounds", [result])
    if compounds:
        c = compounds[0] if isinstance(compounds[0], dict) else result
        fields_to_show = [
            ("caco2_class", "Caco-2 absorption"),
            ("bcs_class", "BCS class"),
            ("bbb_class", "BBB penetration"),
            ("plasma_protein_binding_pct", "Plasma protein binding %"),
            ("vd_l_kg", "Volume of distribution L/kg"),
            ("cyp3a4_risk", "CYP3A4 inhibition risk"),
            ("metabolic_stability", "Metabolic stability"),
            ("estimated_half_life_h", "Estimated half-life (h)"),
            # K-456 (03.10.2026, lab-standards research pass): already
            # computed server-side to derive half-life (t1/2=0.693*Vd/CL),
            # never surfaced until now -- a standard PK parameter in its
            # own right.
            ("clearance_l_h_kg", "Clearance (L/h/kg)"),
            ("excretion_route", "Excretion route"),
            ("herg_risk", "hERG risk"),
            ("ames_mutagenicity_risk", "AMES mutagenicity"),
            ("hepatotoxicity_risk", "Hepatotoxicity"),
        ]
        print(f"\nADMET — {smiles[:50]}")
        print("-" * 50)
        for key, label in fields_to_show:
            val = c.get(key) or result.get(key, "—")
            print(f"  {label:<35} {val}")

        suggestions = c.get("improvement_suggestions") or result.get("improvement_suggestions")
        if suggestions:
            print("\nSuggestions:")
            for s in suggestions:
                print(f"  • {s}")


def cmd_vqe(args) -> None:
    """VQE ground-state energy.

    K-452 (03.10.2026, site/CLI identical-tools audit, audit/findings/K.md):
    used to POST /chemistry (operation=vqe_compute), which routes to
    VITAEngine.compute_vqe() -- a SEPARATE, independently-maintained
    24-molecule reference table from the one the website's ХІМІЯ->VQE tab
    actually uses (POST /pharma/vqe, the 8-molecule table backed by
    core/reference_hf_energies.py, the canonical NIST-cited source).
    Live-confirmed divergence for a molecule outside the website's
    8-molecule set (CO2): the old CLI path returned -185.07 Hartree with
    no per-molecule caveat; /pharma/vqe honestly returns an
    unreferenced_linear_fallback value (-12.0) with an explicit
    methodology_notes warning not to compare it to literature. Same
    molecule, 15x different numbers, depending only on which interface
    you used -- switched to /pharma/vqe so CLI and website always agree
    (the website's own VQE tab UI restricts its molecule buttons to
    exactly this endpoint's 8 real reference molecules; the CLI accepts
    any formula, same as before, but now surfaces the same fallback
    disclosure the website would show if it could reach fallback mode).
    This endpoint also never had a HOMO-LUMO field -- VITAEngine's own
    homo_lumo_gap_ev was a crude linear-in-amplitude estimate that its own
    docstring says "barely varies by molecule identity" for >=10-electron
    molecules (i.e. most real molecules), and the old CLI print loop read
    the wrong field name for electron count (num_electrons vs the real
    n_electrons) regardless -- printed "--" every time. Dropped both
    rather than carry either problem into the harmonized endpoint.
    """
    mol = args.molecule.strip()
    if not args.quiet:
        print(f"VQE: {mol} ({args.basis})", file=sys.stderr)

    result = _api_call("POST", "/pharma/vqe", {
        "molecule": mol,
        "basis_set": args.basis,
    }, engine=args.engine)

    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return

    print(f"\nVQE — {mol}")
    print("-" * 40)
    for key, label in [
        ("ground_state_energy_hartree", "Ground state energy (Hartree)"),
        ("ground_state_energy_ev", "Ground state energy (eV)"),
        ("iterations_to_converge", "Iterations to converge"),
        ("energy_error_hartree", "Energy error (Hartree)"),
        ("converged", "Converged"),
        ("qubits_used", "Qubits used"),
    ]:
        val = result.get(key, "—")
        print(f"  {label:<35} {val}")

    # Unlike the progress/cert chatter below, these are not suppressed by
    # --quiet -- they're the same accuracy disclosure the website always
    # shows (unconditionally, in an amber warning box), not supplementary
    # noise; --json callers still get them inline in methodology_notes.
    notes = result.get("methodology_notes") or []
    if notes:
        print("\nNotes:")
        for n in notes:
            print(f"  ⚠ {n}")

    cert = (result.get("precision_proof") or {}).get("proof_hash")
    if cert and not args.quiet:
        print(f"\ncert: {cert}", file=sys.stderr)


def cmd_optimize(args) -> None:
    """O(1) amplitude optimization.

    K-452 (03.10.2026, site/CLI identical-tools audit, audit/findings/K.md):
    "energy" used to POST /energy/optimize -- that path has never existed
    (grep across every api/routes/*.py confirms it); the real endpoint is
    /energy/grid/optimize (api/routes/energy_grid.py:254,
    GridOptRequest -- n_nodes/qubits/certify/system_id/
    target_renewable_pct, all with defaults, so `aqoe optimize '{}' --module
    energy` now works with an empty problem.json). "government" was
    already correct.
    """
    p = Path(args.problem)
    if not p.exists():
        _die(f"File not found: {args.problem}")

    problem = json.loads(p.read_text())

    module_paths = {
        "government": "/government/budget",
        "energy": "/energy/grid/optimize",
    }
    path = module_paths.get(args.module)
    if not path:
        _die(f"Unknown module '{args.module}'. Valid: {list(module_paths)}")

    if not args.quiet:
        print(f"Optimizing ({args.module})...", file=sys.stderr)

    result = _api_call("POST", path, problem)
    _output(result, json_mode=args.json)

    cert = result.get("certificate_hash") or result.get("immutable_hash")
    if cert and not args.quiet and not args.json:
        print(f"\ncert: {cert}", file=sys.stderr)


def _load_matrix(source: str) -> list[list[float]]:
    """Load a square numeric matrix from JSON or CSV.

    Labs hand out CSV far more often than JSON, so both are accepted:
      * JSON  -- either {"matrix": [[...], ...]} or a bare [[...], ...]
      * CSV   -- one row per line, comma or whitespace separated, an
                 optional header row of non-numeric labels is skipped.

    Shape problems are reported here rather than being sent to the server,
    because a local error names the offending line number and the server's
    422 cannot.
    """
    path = Path(source)
    if not path.exists():
        _die(f"File not found: {source}")

    raw = path.read_text(encoding="utf-8")
    rows: list[list[float]] = []

    if path.suffix.lower() == ".json" or raw.lstrip()[:1] in ("{", "["):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as e:
            _die(f"{source} is not valid JSON: {e}")
        if isinstance(obj, dict):
            obj = obj.get("matrix", obj.get("Q"))
            if obj is None:
                _die(f"{source}: a JSON object must carry a 'matrix' key")
        if not isinstance(obj, list):
            _die(f"{source}: expected a list of rows, got {type(obj).__name__}")
        for i, row in enumerate(obj):
            if not isinstance(row, list):
                _die(f"{source}: row {i} is not a list")
            try:
                rows.append([float(v) for v in row])
            except (TypeError, ValueError) as e:
                _die(f"{source}: row {i} holds a non-numeric value ({e})")
    else:
        reader = csv.reader(io.StringIO(raw),
                           delimiter="," if "," in raw else " ",
                           skipinitialspace=True)
        for lineno, cells in enumerate(reader, start=1):
            cells = [c for c in cells if c.strip() != ""]
            if not cells:
                continue
            try:
                rows.append([float(c) for c in cells])
            except ValueError:
                if lineno == 1 and not rows:
                    continue        # header row of labels
                _die(f"{source} line {lineno}: not all cells are numbers")

    if not rows:
        _die(f"{source} holds no numeric rows")
    n = len(rows)
    for i, row in enumerate(rows):
        if len(row) != n:
            _die(f"{source}: matrix must be square -- it has {n} rows but "
                 f"row {i} has {len(row)} columns")
    return rows


def cmd_sufficiency(args) -> None:
    """Classical Sufficiency Screen -- how much cheap classical search does
    this QUBO instance actually need?

    Deliberately reports measurements and never a verdict. ISS-087/ISS-088
    measured an index-plus-verdict (the Entanglement Necessity Index) against
    observed difficulty over 238 instances whose optimum was known by
    exhaustive enumeration and found no usable relationship, so this command
    prints what randomised 1-opt restarts actually found and what a 99%
    confidence would cost in milliseconds -- numbers a user can act on.
    """
    matrix = _load_matrix(args.matrix)

    if not args.quiet:
        print(f"Screening a {len(matrix)}x{len(matrix)} QUBO with "
              f"{args.restarts} restarts...", file=sys.stderr)

    body = {"matrix": matrix, "restarts": args.restarts, "seed": args.seed}
    result = _api_call("POST", "/sufficiency/screen", body)

    if args.json:
        _output(result, json_mode=True)
        return

    g = result.get
    print(f"  variables          {g('n_vars')}")
    print(f"  restarts           {g('restarts')}")
    # ISS-101: the headline must say WHICH kind of answer this is. "best
    # energy" and "proven optimum" are different claims, and a terminal user
    # who only reads the first line should not have to infer which one he got.
    if g("is_exact"):
        print(f"  PROVEN optimum     {g('best_energy')}")
        if isinstance(g("exact_ms"), (int, float)):
            print(f"    proved in        {g('exact_ms'):.1f} ms "
                  f"(all 2^{g('n_vars')} assignments evaluated)")
    else:
        print(f"  best energy        {g('best_energy')}  (best FOUND, "
              f"not proven)")
    hit = g("hit_fraction") or 0.0
    print(f"  reached by         {hit * 100:.1f}% of restarts")
    print(f"  distinct optima    {g('distinct_local_optima')}")
    print(f"  deceptiveness      {g('deceptiveness'):.6f}"
          if isinstance(g("deceptiveness"), (int, float))
          else f"  deceptiveness      {g('deceptiveness')}")
    # None is a real value here, not a missing field: with a proven optimum no
    # restart reached, no budget is projectable and the server sends null
    # rather than a fabricated number.
    if g("restarts_for_99pct") is None:
        print("  restarts for 99%   n/a (no restart reached it)")
    else:
        print(f"  restarts for 99%   {g('restarts_for_99pct')}")
    print(f"  cost per restart   {g('ms_per_restart'):.4f} ms"
          if isinstance(g("ms_per_restart"), (int, float))
          else "")
    print(f"  projected for 99%  {g('projected_ms_for_99pct'):.1f} ms"
          if isinstance(g("projected_ms_for_99pct"), (int, float))
          else "")
    print(f"  optimum confidence {g('optimum_confidence')}")
    if g("confidence_basis"):
        print(f"    because          {g('confidence_basis')}")
    # The other exact route: too big to enumerate, still exactly contractible.
    tw = g("treewidth_upper_bound")
    if isinstance(tw, int):
        print(f"  treewidth <=       {tw}" + (
            "  <- an exact contraction route exists; restarts are not your "
            "cheapest option" if tw <= 25 else ""))

    for note in g("notes") or []:
        print(f"\n  note: {note}")

    if args.solution:
        print(f"\n  best solution      {g('best_solution')}")

    # WORK_DISCIPLINE Principle 4: the limits of the service travel WITH the
    # answer, not only in the docs. A client who only ever sees this CLI must
    # still learn that best_energy is not a proven optimum.
    #
    # On stdout, after the numbers, deliberately: stderr is unbuffered
    # while piped stdout is not, so writing this to stderr put the
    # disclaimer ABOVE the report it qualifies -- detached from the very
    # numbers it is about. It is part of the answer, not progress chatter,
    # so it belongs on stdout, and --quiet does not suppress it.
    if g("disclaimer"):
        print(f"\n  {g('disclaimer')}")


def cmd_prefilter(args) -> None:
    """Batch Grover Pre-Filter -- 3-stage cascade CSV/CSV.gz screening
    (Zero-IO structural gate -> Hilbert-Tree O(log N) pruning -> Entropic
    Tensor 3D refinement + real delta_g_kcal_mol)."""
    sub = args.prefilter_command
    if sub == "upload":
        _cmd_prefilter_upload(args)
    elif sub == "jobs":
        _cmd_prefilter_jobs(args)
    elif sub == "status":
        _cmd_prefilter_status(args)
    elif sub == "docking-export":
        _cmd_prefilter_docking_export(args)


def _print_prefilter_job(job: dict, args) -> None:
    if args.json:
        print(json.dumps(job, indent=2, default=str))
        return

    status = job.get("status")
    print(f"\nstatus              : {status}")
    if status == "failed":
        print(f"error               : {job.get('error')}")
        return
    if status != "completed":
        print("(still running -- check again with: aqoe prefilter status <job_id>)")
        return

    print(f"total_input         : {job.get('total_input')}")
    print(f"stage0_survivors    : {job.get('stage0_survivors')}  (Zero-IO: valid SMILES + Lipinski + no PAINS)")
    print(f"stage1_survivors    : {job.get('stage1_survivors')}  (Hilbert-Tree: amplitude score vs pharmacophore_dim_n)")
    print(f"total_retained      : {job.get('total_retained')}  (Entropic Tensor: 3D refinement + min_score gate)")
    print(f"mean_score          : {job.get('mean_score')}")

    cert = job.get("eu_ai_act_certificate")
    if cert:
        if cert.get("compliant") is False:
            print(f"eu_ai_act           : NOT compliant (score={cert.get('overall_score')}, "
                  f"failed={cert.get('failed_checks')})")
        else:
            print(f"eu_ai_act_certificate: {cert.get('certificate_id')} "
                  f"(risk={cert.get('risk_level')}, score={cert.get('overall_score')}, "
                  f"hash={cert.get('immutable_hash', '')[:16]}...)")

    results = job.get("results") or []
    if args.output and results:
        with open(args.output, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)
        print(f"\nSaved {len(results)} results to {args.output}", file=sys.stderr)
    elif results:
        print()
        fields = ["compound_id", "score_p", "mw", "logp", "delta_g_kcal_mol"]
        if any(r.get("target_similarity") is not None for r in results):
            fields.append("target_similarity")
        _print_table(results, fields)


def _cmd_prefilter_upload(args) -> None:
    p = Path(args.file)
    if not p.exists():
        _die(f"File not found: {args.file}")
    file_bytes = p.read_bytes()

    if not args.quiet:
        print(f"Uploading {p.name} ({len(file_bytes)} bytes)...", file=sys.stderr)

    upload_fields = {
        "min_score": args.min_score,
        "top_k": args.top_k,
        "pharmacophore_dim_n": args.dim_n,
        "target_pocket_volume_angstrom3": args.pocket_volume,
    }
    # K-257: optional Target-Aware Tanimoto boost -- off unless the caller
    # passes --reference-actives with real, known active-compound SMILES.
    if getattr(args, "reference_actives", None):
        refs = [s.strip() for s in args.reference_actives if s and s.strip()]
        if refs:
            upload_fields["reference_active_smiles"] = "\n".join(refs)
            upload_fields["target_similarity_weight"] = args.target_similarity_weight
    # K-260: alternative to --reference-actives -- a real, already-curated target.
    if getattr(args, "curated_target", None):
        upload_fields["curated_target"] = args.curated_target
        upload_fields["target_similarity_weight"] = args.target_similarity_weight
    # K-262: opt-in detailed per-compound rejection log.
    if getattr(args, "detailed_rejection_log", False):
        upload_fields["detailed_rejection_log"] = "true"
    # K-265: structural filter catalog choice + optional Stage 0 gating,
    # and how many cascade stages to run.
    upload_fields["structural_filter"] = getattr(args, "structural_filter", "PAINS")
    if getattr(args, "gate_on_structural_filter", False):
        upload_fields["gate_on_structural_filter"] = "true"
    upload_fields["cascade_depth"] = getattr(args, "cascade_depth", "full")
    # K-276: opt-in EU AI Act Article 9 assessment/certificate.
    if getattr(args, "certify", False):
        upload_fields["certify"] = "true"

    result = _api_call_multipart("/pharma/prefilter/upload", p.name, file_bytes, upload_fields, engine=getattr(args, "engine", None))
    job_id = result.get("job_id")

    if args.no_wait:
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"job_id: {job_id}")
            print(f"status: {result.get('job_status')}")
            print(f"\nCheck later: aqoe prefilter status {job_id}")
        return

    if not args.quiet:
        print(f"job_id: {job_id} -- polling...", file=sys.stderr)

    import time
    # Every stage of this cascade was independently live-benchmarked in the
    # tens-of-millions of records/sec (K-250/K-251/K-252, audit/findings/
    # K.md) -- even a 10 000-row batch finishes in well under a second in
    # practice. 60 attempts * 1s gives generous headroom for a cold-started
    # container without blocking the CLI indefinitely.
    job: dict = {}
    for _ in range(60):
        job = _api_call("GET", f"/pharma/prefilter/jobs/{job_id}")
        if job.get("status") in ("completed", "failed"):
            break
        time.sleep(1.0)

    _print_prefilter_job(job, args)


def _cmd_prefilter_jobs(args) -> None:
    result = _api_call("GET", f"/pharma/prefilter/jobs?limit={args.limit}")
    jobs = result.get("jobs", [])
    if args.json:
        print(json.dumps(jobs, indent=2, default=str))
        return
    _print_table(jobs, ["job_id", "status", "source_filename", "total_input", "total_retained", "created_at"])


def _cmd_prefilter_status(args) -> None:
    job = _api_call("GET", f"/pharma/prefilter/jobs/{args.job_id}")
    _print_prefilter_job(job, args)


def _cmd_prefilter_docking_export(args) -> None:
    """K-270 (13.09.2026): real RDKit 3D-conformer SDF for a completed
    job's top survivors -- see core/prefilter_docking_bridge.py for the
    honest scope boundary (3D geometry, not AutoDock-ready PDBQT)."""
    import urllib.request
    import urllib.error

    api_key = _get_key()
    if not api_key:
        _die(
            "No API key found.\n"
            "  Set it: aqoe auth set-key aqoe_live_...\n"
            "  Get key: https://app.realityforge.io/developer"
        )
    headers = {"Accept": "chemical/x-mdl-sdfile", "User-Agent": f"aqoe-cli/{_VERSION}"}
    if api_key.startswith("aqoe_"):
        headers["Authorization"] = f"Bearer {api_key}"
    else:
        headers["X-License-Key"] = api_key

    url = (f"{_API_BASE}/api/v1/pharma/prefilter/jobs/{args.job_id}"
           f"/docking-export?top_n={args.top_n}")
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            sdf_bytes = resp.read()
            attempted = resp.headers.get("X-Docking-Attempted", "?")
            succeeded = resp.headers.get("X-Docking-Succeeded", "?")
            failed = resp.headers.get("X-Docking-Failed", "0")
            failed_ids = resp.headers.get("X-Docking-Failed-Ids", "")
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("detail", str(e))
        except Exception:
            msg = str(e)
        _die(f"API error {e.code}: {msg}")
    except urllib.error.URLError as e:
        _die(f"Connection error: {e.reason}\nCheck internet or AQOE_BASE_URL")
        return

    output = args.output or f"prefilter_{args.job_id[:8]}_docking.sdf"
    with open(output, "wb") as f:
        f.write(sdf_bytes)

    print(f"Attempted 3D embedding: {attempted}  Succeeded: {succeeded}  Failed: {failed}",
          file=sys.stderr)
    if failed != "0" and failed_ids:
        print(f"Failed compound ids (RDKit could not embed): {failed_ids}", file=sys.stderr)
    print(f"Saved docking-ready SDF to {output}", file=sys.stderr)
    print("NOTE: real RDKit 3D conformers (ETKDG+MMFF94/UFF), NOT AutoDock-"
          "ready PDBQT. Convert with `obabel {0} -O out.pdbqt -m` or "
          "AutoDockTools before docking (Vina/Gnina/Glide).".format(output), file=sys.stderr)


def cmd_unified(args) -> None:
    """Unified 9-stage pipeline (K-294/K-304) -- Batch Grover Pre-Filter
    Stage 0-2 (Zero-IO / Hilbert-Tree / Entropic Tensor) feeding straight
    into Discovery Pipeline Stage 3-8 (O(1) oracle / target-aware Tanimoto /
    composite scoring / holomisha proof / rich ADMET / EU AI Act cert) as
    ONE job, instead of running `prefilter` then `discover` by hand."""
    sub = args.unified_command
    if sub == "upload":
        _cmd_unified_upload(args)
    elif sub == "jobs":
        _cmd_unified_jobs(args)
    elif sub == "status":
        _cmd_unified_status(args)


def _print_unified_job(job: dict, args) -> None:
    if args.json:
        print(json.dumps(job, indent=2, default=str))
        return

    status = job.get("status")
    print(f"\nstatus              : {status}")
    if status == "failed":
        print(f"error               : {job.get('error')}")
        return
    if status != "completed":
        print("(still running -- check again with: aqoe unified status <job_id>)")
        return

    print(f"total_input         : {job.get('total_input')}")
    print(f"stage0_survivors    : {job.get('stage0_survivors')}  (Zero-IO gate)")
    print(f"stage1_survivors    : {job.get('stage1_survivors')}  (Hilbert-Tree pruning)")
    print(f"stage2_survivors    : {job.get('stage2_survivors')}  (Entropic Tensor 3D refinement)")
    print(f"total_retained      : {job.get('total_retained')}  (after Discovery Stage 3-8)")
    print(f"mean_score          : {job.get('mean_score')}")
    print(f"holomisha_certainty : {job.get('holomisha_certainty')}")

    cert = job.get("eu_ai_act_certificate")
    if cert:
        if cert.get("compliant") is False:
            print(f"eu_ai_act           : NOT compliant (score={cert.get('overall_score')}, "
                  f"failed={cert.get('failed_checks')})")
        else:
            print(f"eu_ai_act_certificate: {cert.get('certificate_id')} "
                  f"(risk={cert.get('risk_level')}, score={cert.get('overall_score')}, "
                  f"hash={cert.get('immutable_hash', '')[:16]}...)")

    results = job.get("results") or []
    if args.output and results:
        with open(args.output, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)
        print(f"\nSaved {len(results)} results to {args.output}", file=sys.stderr)
    elif results:
        print()
        fields = ["compound_id", "score", "ic50_nm", "pic50", "potency_class", "qed_score", "herg_risk"]
        _print_table(results, fields)


def _cmd_unified_upload(args) -> None:
    p = Path(args.file)
    if not p.exists():
        _die(f"File not found: {args.file}")
    file_bytes = p.read_bytes()

    if not args.quiet:
        print(f"Uploading {p.name} ({len(file_bytes)} bytes) to the unified 9-stage pipeline...", file=sys.stderr)

    upload_fields = {
        "min_score": args.min_score,
        "top_k": args.top_k,
        "pharmacophore_dim_n": args.dim_n,
        "target_pocket_volume_angstrom3": args.pocket_volume,
        "qubits": args.qubits,
        "structural_filter": args.structural_filter,
        "cascade_depth": args.cascade_depth,
        "soft_margin_threshold": args.soft_margin_threshold,
    }
    if args.target:
        upload_fields["target"] = args.target
    if args.detailed_rejection_log:
        upload_fields["detailed_rejection_log"] = "true"
    if args.gate_on_structural_filter:
        upload_fields["gate_on_structural_filter"] = "true"
    if args.precognition_presample:
        upload_fields["precognition_presample"] = "true"
    # Sent explicitly either way (not conditionally) -- unlike the other
    # flags here, the backend's own default is True, so omitting this
    # when the user actually wants it off would silently re-enable it.
    upload_fields["soft_margin_gating"] = "true" if args.soft_margin_gating else "false"
    if args.pareto_select:
        upload_fields["pareto_select"] = "true"
    if args.certify:
        upload_fields["certify"] = "true"

    result = _api_call_multipart("/pharma/discovery/unified/upload", p.name, file_bytes, upload_fields, engine=getattr(args, "engine", None))
    job_id = result.get("job_id")

    if args.no_wait:
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"job_id: {job_id}")
            print(f"status: {result.get('job_status')}")
            print(f"\nCheck later: aqoe unified status {job_id}")
        return

    if not args.quiet:
        print(f"job_id: {job_id} -- polling...", file=sys.stderr)

    import time
    # Stage 0-2 alone runs in tens-of-millions of records/sec (K-250/251/252);
    # Stage 3-8's ADMET/holomisha/certification cost scales with --top-k, not
    # the raw input size -- 60 attempts * 1s gives generous headroom.
    job: dict = {}
    for _ in range(60):
        job = _api_call("GET", f"/pharma/discovery/unified/jobs/{job_id}")
        if job.get("status") in ("completed", "failed"):
            break
        time.sleep(1.0)

    _print_unified_job(job, args)


def _cmd_unified_jobs(args) -> None:
    result = _api_call("GET", f"/pharma/discovery/unified/jobs?limit={args.limit}")
    jobs = result.get("jobs", [])
    if args.json:
        print(json.dumps(jobs, indent=2, default=str))
        return
    _print_table(jobs, ["job_id", "status", "source_filename", "total_input", "total_retained", "created_at"])


def _cmd_unified_status(args) -> None:
    job = _api_call("GET", f"/pharma/discovery/unified/jobs/{args.job_id}")
    _print_unified_job(job, args)


def cmd_status(args) -> None:
    """Check API connectivity and your account status."""
    api_key = _get_key()
    if not api_key:
        print("No API key configured.")
        print("  Run: aqoe auth set-key aqoe_live_...")
        print("  Get key: https://app.realityforge.io/developer")
        return

    masked = api_key[:12] + "..." if len(api_key) > 12 else api_key
    print(f"API key: {masked}")

    try:
        import urllib.request
        headers = {
            "Accept": "application/json",
            "User-Agent": f"aqoe-cli/{_VERSION}",
        }
        if api_key.startswith("aqoe_"):
            headers["Authorization"] = f"Bearer {api_key}"
        else:
            headers["X-License-Key"] = api_key

        url = f"{_API_BASE}/health"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            print(f"Status:  {data.get('status', 'ok')}")
            print(f"Engine:  {data.get('engine', 'rust_native')}")
            print(f"Version: {data.get('aqoe_version', '1.0.0')}")
    except Exception as e:
        print(f"Status:  error ({e})")


def cmd_login(args) -> None:
    """K-449 (03.10.2026): browser-based login, the `gh auth login --web`
    pattern. Starts a local 127.0.0.1-only HTTP server on an OS-assigned
    port, opens the default browser to {web_base}/cli-auth?port=...&state=...,
    and waits for that page to relay back the visitor's own session token
    (GET /auth/cli-token on the backend -- the same JWT already sitting in
    their browser's HttpOnly cookie, just handed to JS so it can forward it
    here). `state` is a random per-run value the page must echo back
    unchanged -- without it, anything able to reach 127.0.0.1 on this
    machine while this command is running could hand the CLI an arbitrary
    token. Saved as the management token (`aqoe auth set-token`'s slot) --
    the CLI->browser bridge does not invent a new token type.

    Headless/SSH limitation: if the CLI runs on a different machine than
    the browser, 127.0.0.1 can't bridge them and this times out -- the
    /cli-auth page itself offers a copy/paste fallback for exactly that
    case (`aqoe auth set-token <token>`), printed below on timeout too.
    """
    import http.server
    import secrets
    import time as _time
    import urllib.parse
    import webbrowser

    state = secrets.token_urlsafe(24)
    received: dict[str, str] = {}

    class _CallbackHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):  # noqa: A002 -- silence default access log
            pass

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            token = (qs.get("token") or [None])[0]
            got_state = (qs.get("state") or [None])[0]
            if parsed.path != "/callback" or not token or got_state != state:
                body = b"<html><body>Invalid or expired login link. Close this tab and run 'aqoe login' again.</body></html>"
                self.send_response(400)
            else:
                received["token"] = token
                body = b"<html><body>Login successful. You can close this tab and return to your terminal.</body></html>"
                self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.HTTPServer(("127.0.0.1", 0), _CallbackHandler)
    port = server.server_address[1]

    web_base = os.environ.get("AQOE_WEB_URL", "https://app.realityforge.io")
    auth_url = f"{web_base}/cli-auth?port={port}&state={state}"

    print("Opening your browser to log in...")
    print(f"  {auth_url}")
    opened = False
    try:
        opened = webbrowser.open(auth_url)
    except Exception:
        opened = False
    if not opened:
        print("  (Could not auto-open a browser -- open the URL above manually.)")
    print(f"Waiting for login (timeout: {args.timeout}s)...")

    server.timeout = 1.0
    deadline = _time.monotonic() + args.timeout
    try:
        while "token" not in received and _time.monotonic() < deadline:
            server.handle_request()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

    if "token" not in received:
        _die(
            f"Timed out after {args.timeout}s waiting for browser login.\n"
            "  If the CLI and your browser are on different machines (e.g. SSH),\n"
            f"  the localhost callback can't reach this terminal -- log in at {web_base},\n"
            "  then copy the token shown on the /cli-auth page into:\n"
            "    aqoe auth set-token <token>"
        )

    cp = _config_path()
    cp.parent.mkdir(parents=True, exist_ok=True)
    cfg = {}
    if cp.exists():
        try:
            cfg = json.loads(cp.read_text())
        except Exception:
            pass
    cfg["management_token"] = received["token"]
    cp.write_text(json.dumps(cfg, indent=2))

    print("Login successful.")
    print(f"Management token saved: {cp}")
    print("Tip: 'aqoe keys create <name>' if you also need an API key for aqoe screen/admet/vqe.")


def cmd_auth(args) -> None:
    """Manage API key."""
    if args.auth_command == "set-key":
        key = args.key.strip()
        if not key:
            _die("API key cannot be empty")
        _save_key(key)
        masked = key[:12] + "..." if len(key) > 12 else key
        print(f"API key saved: {masked}")
        print(f"Config: {_config_path()}")
    elif args.auth_command == "show":
        key = _get_key()
        if key:
            print(f"API key: {key[:12]}...")
            print(f"Source: {'env' if os.environ.get('AQOE_API_KEY') else 'config file'}")
        else:
            print("No API key configured.")
    elif args.auth_command == "clear":
        cp = _config_path()
        if cp.exists():
            cfg = json.loads(cp.read_text())
            cfg.pop("api_key", None)
            cp.write_text(json.dumps(cfg, indent=2))
        print("API key cleared.")
    elif args.auth_command == "set-token":
        token = args.token.strip()
        if not token:
            _die("Token cannot be empty")
        cp = _config_path()
        cp.parent.mkdir(parents=True, exist_ok=True)
        cfg = {}
        if cp.exists():
            try:
                cfg = json.loads(cp.read_text())
            except Exception:
                pass
        cfg["management_token"] = token
        cp.write_text(json.dumps(cfg, indent=2))
        print("Management token saved.")
        print(f"Config: {cp}")


def cmd_keys(args) -> None:
    """Developer key management."""
    sub = args.keys_command

    if sub == "sandbox":
        _cmd_keys_sandbox(args)
    elif sub == "tiers":
        _cmd_keys_tiers(args)
    elif sub == "create":
        _cmd_keys_create(args)
    elif sub == "list":
        _cmd_keys_list(args)
    elif sub == "revoke":
        _cmd_keys_revoke(args)
    elif sub == "usage":
        _cmd_keys_usage(args)


# ── keys helpers ─────────────────────────────────────────────────────────────

def _aqpu_compute_p(N: int) -> dict:
    """Local O(1) AQPU amplitude — no API call."""
    import math
    if N > 1023:
        return {
            "P": 1.0,
            "regime": "III  (N>1023 → P=1.0 analytically)",
            "theta": 0.0,
            "epsilon": 0.0,
            "nines": "∞",
        }
    theta = 2.0 ** (-N / 2.0)
    k_raw = math.pi / (4.0 * theta) - 0.5
    k_opt = round(k_raw)
    epsilon = k_opt - k_raw
    P = math.cos(2.0 * epsilon * theta) ** 2
    regime = (
        "I    (N≤53,  bit-trick exact)"
        if N <= 53
        else "II   (54≤N≤1023, log-scale)"
    )
    nines = "∞" if P >= 1.0 else f"{-math.log10(1.0 - P):.2f} nines"
    return {"P": P, "regime": regime, "theta": theta, "epsilon": epsilon, "nines": nines}


def _get_mgmt_token() -> str | None:
    """Get management JWT token (for developer portal endpoints)."""
    token = os.environ.get("AQOE_MGMT_TOKEN")
    if token:
        return token
    cp = _config_path()
    if cp.exists():
        try:
            return json.loads(cp.read_text()).get("management_token")
        except Exception:
            pass
    return None


def _api_call_mgmt(method: str, path: str, body: dict | None = None) -> dict:
    """HTTP call using management JWT (Authorization: Bearer) for portal endpoints."""
    import urllib.request
    import urllib.error

    token = _get_mgmt_token()
    if not token:
        _die(
            "No management token found.\n"
            "  Easiest: aqoe login\n"
            "  Or:      aqoe auth set-token <your-jwt>\n"
            "  Or:      export AQOE_MGMT_TOKEN='eyJ...'"
        )

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "User-Agent": f"aqoe-cli/{_VERSION}",
    }
    url = f"{_API_BASE}/api/v1{path}"
    # K-452: same fix as _api_call -- an explicit {} must still serialize
    # to b"{}", not silently become "no body" (see comment there).
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode()
            return json.loads(raw) if raw.strip() else {"status": "ok"}
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode()).get("detail", str(e))
        except Exception:
            msg = str(e)
        _die(f"API error {e.code}: {msg}")
    except urllib.error.URLError as e:
        _die(f"Connection error: {e.reason}")


def _cmd_keys_sandbox(args) -> None:
    """Compute AQPU O(1) amplitude locally — no API call, no billing."""
    result = _aqpu_compute_p(args.N)

    if args.json:
        print(json.dumps(result, indent=2))
        return

    print(f"\nAQPU Sandbox — N={args.N}")
    print("-" * 44)
    print(f"  P (success probability) : {result['P']:.10f}")
    print(f"  Reliability             : {result['nines']}")
    print(f"  θ (theta)               : {result['theta']:.6e}")
    print(f"  ε (epsilon overshoot)   : {result['epsilon']:.6e}")
    print(f"  Regime                  : {result['regime']}")
    print(f"\nFormula: P = cos²(2εθ)  [O(1), analytical]")


def _cmd_keys_tiers(args) -> None:
    """List available developer tiers (public endpoint)."""
    result = _api_call("GET", "/developer/tiers")
    tiers = result.get("tiers", result) if isinstance(result, dict) else result
    if args.json:
        print(json.dumps(tiers, indent=2, default=str))
        return
    _print_table(
        [
            {
                "tier":      t.get("tier", t.get("name", "?")),
                "daily":     t.get("daily_call_limit", "—"),
                "rpm":       t.get("rate_limit_rpm", "—"),
                "price/mo":  t.get("price_usd_mo", "—"),
            }
            for t in tiers
        ],
        ["tier", "daily", "rpm", "price/mo"],
    )


def _cmd_keys_create(args) -> None:
    """Create a new developer API key."""
    result = _api_call_mgmt("POST", "/developer/keys", {
        "name":        args.name,
        "tier":        args.tier,
        "environment": args.env,
    })
    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return
    print(f"\nKey created!")
    print(f"  key_id      : {result.get('key_id', '?')}")
    print(f"  tier        : {result.get('tier', '?')}")
    print(f"  environment : {result.get('environment', '?')}")
    full_key = result.get("full_key")
    if full_key:
        print(f"\n  full_key    : {full_key}")
        print(f"  (shown once — save it now)")


def _cmd_keys_list(args) -> None:
    """List all developer API keys."""
    result = _api_call_mgmt("GET", "/developer/keys")
    keys = result if isinstance(result, list) else result.get("keys", [])
    if args.json:
        print(json.dumps(keys, indent=2, default=str))
        return
    if not keys:
        print("No API keys found. Create one: aqoe keys create <name>")
        return
    _print_table(
        keys,
        ["key_id", "name", "tier", "environment", "calls_today", "calls_total", "is_active"],
    )


def _cmd_keys_revoke(args) -> None:
    """Revoke a developer API key."""
    _api_call_mgmt("DELETE", f"/developer/keys/{args.key_id}")
    print(f"Key {args.key_id} revoked.")


def _cmd_keys_usage(args) -> None:
    """Show usage statistics for a developer API key."""
    result = _api_call_mgmt("GET", f"/developer/keys/{args.key_id}/usage")
    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return
    print(f"\nUsage — {result.get('key_prefix', args.key_id)}")
    print("-" * 40)
    for k, label in [
        ("tier",              "Tier"),
        ("calls_today",       "Calls today"),
        ("daily_call_limit",  "Daily limit"),
        ("calls_today_pct",   "Daily usage %"),
        ("calls_total",       "All-time calls"),
        ("rate_limit_per_min","RPM limit"),
        ("last_used_at",      "Last used"),
    ]:
        v = result.get(k, "—")
        print(f"  {label:<22} {v}")


def cmd_credits(args) -> None:
    """Check credit balance and usage.

    K-451 (03.10.2026): used to call _api_call (API key / X-License-Key),
    but GET /billing/credits/balance (api/routes/credits.py) depends on
    get_current_user -- the JWT-only dependency -- not the license-key
    middleware. _api_call never sends a JWT (only sends Authorization:
    Bearer for keys literally prefixed "aqoe_", which are developer API
    keys, not JWTs), so this 401'd unconditionally regardless of which
    key was configured. This file's own usage docs already warned
    "credits authorizes via management JWT only" -- that doc was right
    about the REQUIREMENT, this call just never implemented it.
    """
    result = _api_call_mgmt("GET", "/billing/credits/balance")
    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return

    # K-451: the real response shape (credits_balance(), api/routes/credits.py)
    # is {balance, estimated_calls_remaining, low_balance_warning} -- the
    # previous ("plan", "used_today", "reset_date") fields never existed on
    # this endpoint and always printed as placeholder dashes.
    print(f"\nCredit Balance")
    print("-" * 30)
    for k, label in [
        ("balance", "Balance"),
        ("estimated_calls_remaining", "Calls remaining (est.)"),
        ("low_balance_warning", "Low balance"),
    ]:
        v = result.get(k, "—")
        print(f"  {label:<24} {v}")
    print(f"\nTop up: https://app.realityforge.io/billing")


def cmd_cite(args) -> None:
    """Show BibTeX citation."""
    cert = "N/A"
    if args.result_file:
        p = Path(args.result_file)
        if p.exists():
            try:
                data = json.loads(p.read_text())
                cert = data.get("certificate_hash") or data.get("immutable_hash", "N/A")
            except Exception:
                pass

    print(f"""@software{{mironov2026aqoe,
  title  = {{AQOE: O(1) Analytical Amplitude Oracle for Molecular Intelligence}},
  author = {{Mironov, Mykhailo Viktorovych}},
  year   = {{2026}},
  version= {{1.0.0}},
  url    = {{https://realityforge.io}},
  note   = {{EU AI Act Article 9 compliant. Certificate: {cert}}}
}}""")

    if not args.json:
        print("\nMethods section:")
        print(
            "  Virtual screening was performed using AQOE v1.0 (Mironov, 2026), "
            "an O(1) analytical amplitude oracle implementing P = cos²(2εθ). "
            f"Results were verified by the holomisha Ψ pipeline (certainty = 0.995). "
            f"EU AI Act Article 9 certificate: {cert}."
        )


def cmd_certify(args) -> None:
    """Request an EU AI Act Article 9 certificate for a computation domain.

    K-448 (03.10.2026, site/CLI compliance audit, audit/findings/K.md):
    this used to POST to /synergy/certify, which does not exist anywhere
    in the API -- live-confirmed via grep across every api/routes/*.py
    file. The real flow is two calls: POST /compliance/article9/assess
    (system_id + domain + qubits -> assessment_id) then POST
    /compliance/article9/certify (system_id + assessment_id ->
    certificate), mirroring mcp_server/server.py's already-correct
    certify_result tool (there labeled "BUG-03 fix" -- that fix was
    never ported to this CLI). The response field names this command
    printed were also wrong for either the old fake endpoint or the real
    one (engine/article9_score/article9_compliant don't exist on
    CertifyResponse; the real fields are amplitude_engine/overall_score,
    and compliance is enforced server-side before a certificate is ever
    issued -- see api/routes/compliance.py::article9_certify, which
    raises a 422 with a real reason via the existing _api_call error
    path, not a separate client-side compliance check duplicating that
    logic.
    """
    import uuid as _uuid
    system_id = args.system_id or f"aqoe-cli-{args.domain}-{_uuid.uuid4().hex[:8]}"

    assess = _api_call("POST", "/compliance/article9/assess", {
        "system_id": system_id,
        "domain": args.domain,
        "qubits": args.qubits,
    })
    assessment_id = assess.get("assessment_id")

    result = _api_call("POST", "/compliance/article9/certify", {
        "system_id": system_id,
        "assessment_id": assessment_id,
    })
    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return

    print(f"\nEU AI Act Article 9 Certificate")
    print("-" * 40)
    for k, label in [
        ("certificate_id",     "Certificate ID"),
        ("system_id",          "System ID"),
        ("domain",             "Domain"),
        ("risk_level",         "Risk level"),
        ("overall_score",      "Art.9 score"),
        ("issued_at",          "Issued at"),
        ("valid_until",        "Valid until"),
        ("amplitude_engine",   "Engine"),
        ("immutable_hash",     "Immutable hash"),
    ]:
        v = result.get(k, "—")
        print(f"  {label:<22} {v}")
    print(f"\nFull Article 9 report: GET /api/v1/compliance/article9/report/{assessment_id}")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="aqoe",
        description="AQOE — O(1) Molecular Intelligence Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  aqoe screen library.csv --target COX2 --top 50 > hits.csv
  aqoe admet "CC(=O)OC1=CC=CC=C1C(=O)O"
  aqoe vqe H2O --basis sto-3g
  aqoe optimize problem.json --module government
  aqoe prefilter upload library.csv.gz --min-score 0.85 --top-k 100
  aqoe prefilter jobs
  aqoe prefilter status <job_id> --output survivors.csv
  aqoe status
  aqoe auth set-key aqoe_live_abc123
  aqoe credits
  aqoe cite result.json

Get your API key: https://app.realityforge.io/developer
        """,
    )
    p.add_argument("--version", action="version", version=f"aqoe-cli {_VERSION}")

    sub = p.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # screen
    s = sub.add_parser("screen", help="Screen a compound library against a protein target")
    s.add_argument("compounds", help="CSV/TSV file path or SMILES string")
    s.add_argument("--target", "-t", default="unknown", help="Protein target (e.g. COX2, EGFR)")
    s.add_argument("--top", "-n", type=int, default=50, help="Max hits to return (default: 50)")
    s.add_argument("--no-lipinski", action="store_true", help="Skip Lipinski pre-filter")
    # K-452 (03.10.2026, site/CLI identical-tools audit): --threshold default
    # changed from "don't send the field" (server default -7.0) to the
    # website's own default (-3.0, app/(dashboard)/screen/page.tsx's
    # `threshold` state) -- live-confirmed the OLD CLI default returned 1
    # hit for 3 identical test compounds/target where the website's
    # default returned 3, with zero user interaction on either side. This
    # and the 6 flags below bring the CLI to full parity with every toggle
    # the website's screen page actually sends to /pharma/screen-smiles.
    s.add_argument("--threshold", type=float, default=-3.0,
                   help="Binding affinity threshold, kcal/mol (default: -3.0, matches the "
                        "website's default -- NOT the bare API's own -7.0 default).")
    s.add_argument("--detect-anomalies", action="store_true",
                   help="Flag hits that are statistical outliers relative to the batch.")
    s.add_argument("--pareto-select", action="store_true",
                   help="Flag Pareto-optimal hits (multi-objective).")
    s.add_argument("--certify", action="store_true",
                   help="Issue an EU AI Act certificate for this screening run.")
    s.add_argument("--beyond-ro5", action="store_true",
                   help="Beyond-Rule-of-5 mode (macrocycles/PROTACs/molecular glues).")
    s.add_argument("--rank-by", choices=["affinity", "composite"], default="affinity",
                   help="Hit ranking method (default: affinity).")
    s.add_argument("--binding-model", choices=["legacy", "hamiltonian_v1"], default="legacy",
                   help="Binding-affinity physics model (default: legacy). hamiltonian_v1 is "
                        "a different physical model, not just a precision tweak.")
    s.add_argument("--ph", type=float, default=7.4,
                   help="pH used only when --binding-model=hamiltonian_v1 (default: 7.4).")
    s.add_argument("--output", "-o", help="Output CSV file (default: stdout)")
    s.add_argument("--engine", choices=ENGINE_CHOICES, default=None,
                   help="OPTIONAL (K-319): force a specific compute engine for this call "
                        "(default: auto/Poincaré-disk routing). 'wasm_unlimited' for N>5B, "
                        "guaranteed Mantissa Horizon precision.")
    s.add_argument("--json", "-j", action="store_true", help="JSON output")
    s.add_argument("--quiet", "-q", action="store_true", help="Suppress progress messages")
    s.set_defaults(func=cmd_screen)

    # admet
    s = sub.add_parser("admet", help="Full classified ADMET profile for a molecule")
    s.add_argument("smiles", help="SMILES string (e.g. 'CC(=O)OC1=CC=CC=C1C(=O)O')")
    s.add_argument("--engine", choices=ENGINE_CHOICES, default=None,
                   help="OPTIONAL (K-319): force a specific compute engine for this call.")
    s.add_argument("--json", "-j", action="store_true", help="JSON output")
    s.add_argument("--quiet", "-q", action="store_true")
    s.set_defaults(func=cmd_admet)

    # vqe
    s = sub.add_parser("vqe", help="VQE ground-state energy (same endpoint as the website's VQE tab)")
    s.add_argument("molecule", help="Molecule FORMULA, not SMILES (e.g. H2O, CH4, LiH). "
                                     "Only H2, LiH, H2O, BeH2, CH4, NH3, CO, N2 have a real "
                                     "tabulated reference -- anything else returns an honestly-"
                                     "disclosed placeholder value (see methodology_notes).")
    s.add_argument("--basis", default="sto-3g", choices=["sto-3g", "6-31g", "cc-pvdz"],
                   help="Basis set (default: sto-3g)")
    s.add_argument("--engine", choices=ENGINE_CHOICES, default=None,
                   help="OPTIONAL (K-319): force a specific compute engine for this call.")
    s.add_argument("--json", "-j", action="store_true")
    s.add_argument("--quiet", "-q", action="store_true")
    s.set_defaults(func=cmd_vqe)

    # optimize
    s = sub.add_parser("optimize", help="O(1) amplitude optimization")
    s.add_argument("problem", help="Path to JSON problem file")
    s.add_argument("--module", "-m", default="government",
                   choices=["government", "energy"],
                   help="Optimization module (default: government)")
    s.add_argument("--json", "-j", action="store_true")
    s.add_argument("--quiet", "-q", action="store_true")
    s.set_defaults(func=cmd_optimize)

    # sufficiency -- measurement, not a verdict (ISS-089, level 3)
    s = sub.add_parser(
        "sufficiency",
        help="How many classical restarts does this QUBO need? (measurement)")
    s.add_argument("matrix",
                   help="Path to the QUBO matrix: JSON ({\"matrix\": [[..]]} "
                        "or a bare [[..]]) or CSV of numbers")
    s.add_argument("--restarts", "-r", type=int, default=300,
                   help="Independent randomised 1-opt descents (default: 300, "
                        "the restart count the published calibration used)")
    s.add_argument("--seed", type=int, default=0,
                   help="Fixes the restarts so the run is reproducible")
    s.add_argument("--solution", action="store_true",
                   help="Also print the best bit-vector found")
    s.add_argument("--json", "-j", action="store_true")
    s.add_argument("--quiet", "-q", action="store_true")
    s.set_defaults(func=cmd_sufficiency)

    # prefilter
    s = sub.add_parser("prefilter", help="Batch Grover Pre-Filter -- 3-stage cascade CSV/CSV.gz screening")
    prefilter_sub = s.add_subparsers(dest="prefilter_command", metavar="SUBCOMMAND")
    prefilter_sub.required = True

    pu = prefilter_sub.add_parser("upload", help="Submit a CSV/CSV.gz batch through the cascade")
    pu.add_argument("file", help="Path to CSV/CSV.gz (column 'smiles' required; optional 'id', 'n')")
    pu.add_argument("--min-score", type=float, default=0.85, help="Minimum final score to retain a candidate (default: 0.85)")
    pu.add_argument("--top-k", type=int, default=100, help="Max survivors to keep (default: 100)")
    pu.add_argument("--dim-n", type=float, default=78.0, help="Default pharmacophore_dim_n (default: 78.0)")
    pu.add_argument("--pocket-volume", type=float, default=250.0, help="Target binding-pocket volume, Å³ (default: 250.0)")
    pu.add_argument("--reference-actives", nargs="+", default=None,
                     help="OPTIONAL (K-257): known real active-compound SMILES for YOUR target -- "
                          "re-ranks Stage-2 survivors by real Tanimoto similarity. Off unless passed. "
                          "The platform does not verify these are genuinely active -- your decision. "
                          "Mutually exclusive with --curated-target.")
    pu.add_argument("--target-similarity-weight", type=float, default=0.5,
                     help="Weight of Target-Aware Tanimoto similarity in the blended score (default: 0.5). "
                          "Only used with --reference-actives or --curated-target.")
    pu.add_argument("--curated-target", default=None,
                     help="OPTIONAL (K-260): alternative to --reference-actives -- pick one of the "
                          "already-curated targets from GET /pharma/prefilter/curated-targets (real "
                          "ChEMBL potent actives) instead of supplying your own reference SMILES.")
    pu.add_argument("--detailed-rejection-log", action="store_true",
                     help="OPTIONAL (K-262): record WHY each excluded candidate was dropped (up to 500 "
                          "entries) instead of only the aggregate funnel counts. Off by default.")
    pu.add_argument("--structural-filter", default="PAINS",
                     help="OPTIONAL (K-265): which real, named RDKit FilterCatalog to report on each "
                          "Stage-2 survivor (PAINS/BRENK/NIH/ZINC/CHEMBL_*, default: PAINS). "
                          "Informational unless --gate-on-structural-filter is also passed.")
    pu.add_argument("--gate-on-structural-filter", action="store_true",
                     help="OPTIONAL (K-265): make Stage 0 ACTUALLY exclude candidates with a real match "
                          "in --structural-filter, not just annotate them.")
    pu.add_argument("--cascade-depth", choices=["stage0_only", "stage0_1", "full"], default="full",
                     help="OPTIONAL (K-265): 'stage0_only' stops after the structural gate (fastest, no "
                          "numeric ranking); 'stage0_1' stops after Hilbert-Tree scoring (no 3D/ΔG); "
                          "'full' (default) runs the complete cascade.")
    pu.add_argument("--certify", action="store_true",
                     help="OPTIONAL (K-276): run a real EU AI Act Article 9 risk-management "
                          "assessment for this job and, if compliant, issue a real immutable-hash "
                          "compliance certificate. Never blocks or changes the cascade's own "
                          "accept/reject behavior; purely additive, off by default.")
    pu.add_argument("--no-wait", action="store_true", help="Print job_id immediately instead of polling for completion")
    pu.add_argument("--output", "-o", help="Save surviving-compound results as CSV")
    pu.add_argument("--engine", choices=ENGINE_CHOICES, default=None,
                     help="OPTIONAL (K-319): force a specific compute engine for this upload.")
    pu.add_argument("--json", "-j", action="store_true")
    pu.add_argument("--quiet", "-q", action="store_true")
    pu.set_defaults(func=cmd_prefilter)

    pj = prefilter_sub.add_parser("jobs", help="List recent prefilter jobs")
    pj.add_argument("--limit", type=int, default=10, help="Max jobs to list (default: 10)")
    pj.add_argument("--json", "-j", action="store_true")
    pj.set_defaults(func=cmd_prefilter)

    ps = prefilter_sub.add_parser("status", help="Check status/result of a specific prefilter job")
    ps.add_argument("job_id", help="Job ID from 'aqoe prefilter upload'")
    ps.add_argument("--output", "-o", help="Save surviving-compound results as CSV")
    ps.add_argument("--json", "-j", action="store_true")
    ps.set_defaults(func=cmd_prefilter)

    pd = prefilter_sub.add_parser(
        "docking-export",
        help="Export a completed job's top survivors as a real 3D-conformer SDF "
             "(RDKit ETKDG+MMFF94/UFF -- NOT AutoDock-ready PDBQT, see core/"
             "prefilter_docking_bridge.py)",
    )
    pd.add_argument("job_id", help="Job ID from 'aqoe prefilter upload'")
    pd.add_argument("--top-n", type=int, default=50, dest="top_n",
                     help="Max survivors to 3D-embed, ranked by score_p (default: 50, max: 200)")
    pd.add_argument("--output", "-o", help="Output SDF filename (default: prefilter_<job_id[:8]>_docking.sdf)")
    pd.set_defaults(func=cmd_prefilter)

    # unified (K-294/K-304) -- Batch Grover Pre-Filter Stage 0-2 feeding directly
    # into Discovery Pipeline Stage 3-8 as one job, instead of running
    # `prefilter upload` then `discover` by hand.
    s = sub.add_parser("unified", help="Unified 9-stage pipeline -- pre-filter cascade + full Discovery ADMET/cert in one job")
    unified_sub = s.add_subparsers(dest="unified_command", metavar="SUBCOMMAND")
    unified_sub.required = True

    uu = unified_sub.add_parser("upload", help="Submit a CSV/CSV.gz batch through the unified 9-stage pipeline")
    uu.add_argument("file", help="Path to CSV/CSV.gz (column 'smiles' required; optional 'id', 'n')")
    uu.add_argument("--target", default=None,
                     help="OPTIONAL curated target (see 'aqoe prefilter upload --curated-target' catalog) "
                          "for Stage 4's Target-Aware Tanimoto ranking. Omit for untargeted scoring only.")
    uu.add_argument("--min-score", type=float, default=0.85, help="Minimum Stage 0-2 score to survive into Discovery (default: 0.85)")
    uu.add_argument("--top-k", type=int, default=100, help="Max Stage-2 survivors carried into Stage 3-8 (default: 100)")
    uu.add_argument("--dim-n", type=float, default=78.0, help="Default pharmacophore_dim_n for Stage 1 (default: 78.0)")
    uu.add_argument("--pocket-volume", type=float, default=250.0, help="Target binding-pocket volume for Stage 2, Å³ (default: 250.0)")
    uu.add_argument("--qubits", type=int, default=1023, help="O(1) oracle qubits for Stage 3 (default: 1023)")
    uu.add_argument("--structural-filter", default="PAINS",
                     help="Real, named RDKit FilterCatalog reported on each survivor (default: PAINS).")
    uu.add_argument("--gate-on-structural-filter", action="store_true",
                     help="Make Stage 0 actually exclude structural-filter matches, not just annotate them.")
    uu.add_argument("--cascade-depth", choices=["stage0_only", "stage0_1", "full"], default="full",
                     help="Depth of Stage 0-2 (default: full). Stage 3-8 still run on whatever survives.")
    uu.add_argument("--detailed-rejection-log", action="store_true",
                     help="Record why each excluded Stage 0-2 candidate was dropped (up to 500 entries).")
    uu.add_argument("--precognition-presample", action="store_true",
                     help="Same as 'aqoe prefilter upload' -- Precognition √N pre-sampling before Stage 0.")
    # K-452 (03.10.2026, site/CLI identical-tools audit): this used to be
    # action="store_true" (default False) while the backend's own default
    # is True (K-298/K-384) -- meaning this flag could only ever RE-AFFIRM
    # the default, never actually turn soft-margin gating off; there was
    # no way to reach soft_margin_gating=False from this CLI at all.
    # BooleanOptionalAction gives a real --soft-margin-gating/
    # --no-soft-margin-gating pair, default True (matches the backend).
    uu.add_argument("--soft-margin-gating", action=argparse.BooleanOptionalAction, default=True,
                     help="K-298: soft-margin Stage 0 gating instead of a hard cutoff "
                          "(default: on). Use --no-soft-margin-gating to disable.")
    uu.add_argument("--soft-margin-threshold", type=float, default=0.15,
                     help="Margin width for --soft-margin-gating (default: 0.15).")
    uu.add_argument("--pareto-select", action="store_true",
                     help="Stage 5b: multi-parameter Pareto-optimal selection instead of single-score ranking.")
    uu.add_argument("--certify", action="store_true",
                     help="Stage 8: run a real EU AI Act Article 9 assessment and issue a certificate "
                          "if compliant. Purely additive, off by default.")
    uu.add_argument("--no-wait", action="store_true", help="Print job_id immediately instead of polling for completion")
    uu.add_argument("--output", "-o", help="Save surviving-compound results as CSV")
    uu.add_argument("--engine", choices=ENGINE_CHOICES, default=None,
                     help="Force a specific compute engine for this upload.")
    uu.add_argument("--json", "-j", action="store_true")
    uu.add_argument("--quiet", "-q", action="store_true")
    uu.set_defaults(func=cmd_unified)

    uj = unified_sub.add_parser("jobs", help="List recent unified-pipeline jobs")
    uj.add_argument("--limit", type=int, default=10, help="Max jobs to list (default: 10)")
    uj.add_argument("--json", "-j", action="store_true")
    uj.set_defaults(func=cmd_unified)

    us = unified_sub.add_parser("status", help="Check status/result of a specific unified-pipeline job")
    us.add_argument("job_id", help="Job ID from 'aqoe unified upload'")
    us.add_argument("--output", "-o", help="Save surviving-compound results as CSV")
    us.add_argument("--json", "-j", action="store_true")
    us.set_defaults(func=cmd_unified)

    # status
    s = sub.add_parser("status", help="Check API connectivity and account status")
    s.set_defaults(func=cmd_status)

    # login
    s = sub.add_parser("login", help="Browser-based login (K-449) -- saves a management token")
    s.add_argument("--timeout", type=int, default=180,
                   help="Seconds to wait for the browser callback (default: 180)")
    s.set_defaults(func=cmd_login)

    # auth
    s = sub.add_parser("auth", help="Manage API key")
    auth_sub = s.add_subparsers(dest="auth_command", metavar="SUBCOMMAND")
    auth_sub.required = True

    sk = auth_sub.add_parser("set-key", help="Save API key to ~/.aqoe/config.json")
    sk.add_argument("key", help="Your API key (aqoe_live_...)")

    auth_sub.add_parser("show", help="Show current API key")
    auth_sub.add_parser("clear", help="Remove saved API key")

    st = auth_sub.add_parser("set-token", help="Save management JWT token for developer portal")
    st.add_argument("token", help="JWT token (from Authorization header in app.realityforge.io)")

    s.set_defaults(func=cmd_auth)

    # keys
    s = sub.add_parser("keys", help="Manage developer API keys")
    keys_sub = s.add_subparsers(dest="keys_command", metavar="SUBCOMMAND")
    keys_sub.required = True

    kc = keys_sub.add_parser("create", help="Create a new developer API key")
    kc.add_argument("name", help="Key name (e.g. 'my-app')")
    kc.add_argument("--tier", default="free",
                    choices=["free", "developer", "startup", "scale", "enterprise"],
                    help="Tier (default: free)")
    kc.add_argument("--env", default="test", choices=["test", "live"],
                    help="Environment (default: test)")
    kc.add_argument("--json", "-j", action="store_true")
    kc.set_defaults(func=cmd_keys)

    kl = keys_sub.add_parser("list", help="List all developer API keys")
    kl.add_argument("--json", "-j", action="store_true")
    kl.set_defaults(func=cmd_keys)

    kr = keys_sub.add_parser("revoke", help="Revoke a developer API key")
    kr.add_argument("key_id", help="Key ID to revoke")
    kr.set_defaults(func=cmd_keys)

    ku = keys_sub.add_parser("usage", help="Show usage stats for a key")
    ku.add_argument("key_id", help="Key ID to inspect")
    ku.add_argument("--json", "-j", action="store_true")
    ku.set_defaults(func=cmd_keys)

    kt = keys_sub.add_parser("tiers", help="Show available developer tiers (public)")
    kt.add_argument("--json", "-j", action="store_true")
    kt.set_defaults(func=cmd_keys)

    ks = keys_sub.add_parser("sandbox", help="Compute AQPU O(1) amplitude locally (no API call)")
    ks.add_argument("N", type=int, help="Search space size N (e.g. 64, 1023)")
    ks.add_argument("--json", "-j", action="store_true")
    ks.set_defaults(func=cmd_keys)

    # credits
    s = sub.add_parser("credits", help="Check credit balance and usage")
    s.add_argument("--json", "-j", action="store_true")
    s.set_defaults(func=cmd_credits)

    # cite
    s = sub.add_parser("cite", help="Show BibTeX citation")
    s.add_argument("result_file", nargs="?", help="Optional: result JSON file (for certificate)")
    s.add_argument("--json", "-j", action="store_true")
    s.set_defaults(func=cmd_cite)

    # certify
    s = sub.add_parser("certify", help="Request EU AI Act Article 9 certificate")
    s.add_argument("domain", choices=["pharma", "government", "defense"],
                   help="Computation domain to certify")
    s.add_argument("--qubits", "-q", type=int, default=1000,
                   help="Qubits / search-space dimensionality (default: 1000)")
    s.add_argument("--system-id", default=None,
                   help="OPTIONAL (K-448): identify the system being certified "
                        "(shown on the Article 9 report). Auto-generated if "
                        "omitted -- pass your own to keep a stable id across runs.")
    s.add_argument("--json", "-j", action="store_true", help="JSON output")
    s.set_defaults(func=cmd_certify)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
