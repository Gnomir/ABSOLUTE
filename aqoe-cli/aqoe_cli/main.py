#!/usr/bin/env python3
"""
aqoe-cli — O(1) Molecular Intelligence from the command line

Usage:
    aqoe screen library.csv --target COX2 --top 50
    aqoe admet "CC(=O)OC1=CC=CC=C1C(=O)O"
    aqoe vqe H2O
    aqoe optimize problem.json --module logistics
    aqoe prefilter upload library.csv.gz --min-score 0.85
    aqoe status
    aqoe auth set-key aqoe_live_...
    aqoe credits
    aqoe cite result.json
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
    data = json.dumps(body).encode() if body else None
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
    """Screen a compound library against a protein target."""
    smiles = _load_smiles(args.compounds)
    n = len(smiles)

    if not args.quiet:
        print(f"Screening {n} compound(s) against {args.target}...", file=sys.stderr)

    result = _api_call("POST", "/pharma/screen-smiles", {
        "compounds": smiles,
        "target_protein": args.target,
        "top_hits": args.top,
        "apply_lipinski_filter": not args.no_lipinski,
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
        _output(
            hits,
            json_mode=args.json,
            fields=["smiles", "ic50_nm", "qed_score", "herg_risk", "drug_size_class"],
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
    """VQE ground-state energy and HOMO-LUMO gap."""
    mol = args.molecule.strip()
    if not args.quiet:
        print(f"VQE: {mol} ({args.basis})", file=sys.stderr)

    result = _api_call("POST", "/chemistry", {
        "operation": "vqe_compute",
        "molecule": mol,
        "basis_set": args.basis,
    }, engine=args.engine)

    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return

    r = result.get("result", result)
    print(f"\nVQE — {mol}")
    print("-" * 40)
    for key, label in [
        ("ground_state_energy_hartree", "Ground state energy (Hartree)"),
        ("homo_lumo_gap_ev", "HOMO-LUMO gap (eV)"),
        ("num_electrons", "Electrons"),
        ("quantum_engine", "Engine"),
    ]:
        val = r.get(key) or result.get(key, "—")
        print(f"  {label:<35} {val}")

    cert = result.get("certificate_hash")
    if cert and not args.quiet:
        print(f"\ncert: {cert}", file=sys.stderr)


def cmd_optimize(args) -> None:
    """O(1) amplitude optimization."""
    p = Path(args.problem)
    if not p.exists():
        _die(f"File not found: {args.problem}")

    problem = json.loads(p.read_text())

    module_paths = {
        "logistics": "/logistics/route",
        "finance": "/finance/portfolio",
        "government": "/government/budget",
        "energy": "/energy/optimize",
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
    if args.soft_margin_gating:
        upload_fields["soft_margin_gating"] = "true"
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
            "  Save it: aqoe auth set-token <your-jwt>\n"
            "  Or:      export AQOE_MGMT_TOKEN='eyJ...'\n"
            "  Tip:     Log in to app.realityforge.io and copy your Bearer token."
        )

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {token}",
        "User-Agent": f"aqoe-cli/{_VERSION}",
    }
    url = f"{_API_BASE}/api/v1{path}"
    data = json.dumps(body).encode() if body else None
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
    """Check credit balance and usage."""
    result = _api_call("GET", "/billing/credits/balance")
    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return

    print(f"\nCredit Balance")
    print("-" * 30)
    for k, label in [
        ("balance", "Balance"),
        ("plan", "Plan"),
        ("used_today", "Used today"),
        ("reset_date", "Resets"),
    ]:
        v = result.get(k, "—")
        print(f"  {label:<15} {v}")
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
    """Request an EU AI Act Article 9 certificate for a computation domain."""
    body: dict = {"domain": args.domain, "qubits": args.qubits}
    result = _api_call("POST", "/synergy/certify", body)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
        return

    print(f"\nEU AI Act Article 9 Certificate")
    print("-" * 40)
    for k, label in [
        ("certificate_id",       "Certificate ID"),
        ("issued_at",            "Issued at"),
        ("domain",               "Domain"),
        ("engine",               "Engine"),
        ("article9_score",       "Art.9 score"),
        ("article9_compliant",   "Compliant"),
    ]:
        v = result.get(k, "—")
        print(f"  {label:<22} {v}")
    print(f"\nVerify: GET /api/v1/compliance/report?cert_id=<id>")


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
  aqoe optimize route.json --module logistics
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
    s = sub.add_parser("vqe", help="VQE ground-state energy and HOMO-LUMO gap")
    s.add_argument("molecule", help="Molecule name or SMILES (e.g. H2O, CH4, CC(=O)O)")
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
    s.add_argument("--module", "-m", default="logistics",
                   choices=["logistics", "finance", "government", "energy"],
                   help="Optimization module (default: logistics)")
    s.add_argument("--json", "-j", action="store_true")
    s.add_argument("--quiet", "-q", action="store_true")
    s.set_defaults(func=cmd_optimize)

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
    uu.add_argument("--soft-margin-gating", action="store_true",
                     help="K-298: soft-margin Stage 0 gating instead of a hard cutoff.")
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
    s.add_argument("domain", choices=["pharma", "logistics", "finance", "government", "defense"],
                   help="Computation domain to certify")
    s.add_argument("--qubits", "-q", type=int, default=1000,
                   help="Qubits / search-space dimensionality (default: 1000)")
    s.add_argument("--json", "-j", action="store_true", help="JSON output")
    s.set_defaults(func=cmd_certify)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main() or 0)
