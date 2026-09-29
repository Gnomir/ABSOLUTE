"""
Pharma SDF Integration — A.B.S.O.L.U.T.E. Lab Workflow Bridge

Endpoints:
  POST /pharma/screen/sdf   — Upload SDF file → enriched SDF/CSV/JSON
  POST /pharma/admet/sdf    — Upload SDF file → ADMET predictions SDF/CSV/JSON
  GET  /pharma/sdf/capabilities

Designed for lab integration: accept native SDF format (Schrödinger, ChemDraw,
KNIME, OpenBabel, PubChem exports) without requiring format conversion on the
client side.

Author: Inventor Mironov Mykhailo Viktorovych
"""

import csv
import io
import re
import time
import logging
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse

from api.utils.org_manager import resolve_account_id
from api.routes._engine_shared import _check_domain_license_or_credit
from core.smiles_validation import is_valid_smiles as _is_valid_smiles

logger = logging.getLogger(__name__)
router = APIRouter()

_MAX_SDF_BYTES = 50 * 1024 * 1024  # 50 MB
_MAX_MOLECULES = 100_000

# Same convention already used in core/budget_hit_selector.py and
# core/pareto_hit_selector.py — kept consistent rather than inventing a
# fourth risk scale.
_RISK_ORDINAL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


def _worst_admet_risk(hit: dict) -> str:
    """A real "admet_risk" composite from fields ScreenHit actually has
    (herg_risk, cyp3a4_risk) — 2026-08-14, replacing a field that was
    always "" because ScreenHit never had an "admet_risk" key to read in
    the first place. Worst-of-two, not an average: a compound that is
    safe on one axis but HIGH on the other is still a HIGH-risk compound
    for triage purposes. "" (not "LOW") when neither field is present, so
    a genuinely un-scored molecule is never mistaken for one confirmed
    low-risk."""
    levels = [hit.get("herg_risk"), hit.get("cyp3a4_risk")]
    scored = [_RISK_ORDINAL[lv] for lv in levels if lv in _RISK_ORDINAL]
    if not scored:
        return ""
    worst = max(scored)
    return {0: "LOW", 1: "MEDIUM", 2: "HIGH"}[worst]


async def _gate_free_tier(
    request: Request, endpoint: str, qubits: int = 10, tool: str = "screening"
) -> None:
    """2026-08-08: /api/v1/pharma is in _OPTIONAL_LICENSE_PATHS (site tools
    were hard-401ing for every unlicensed user) — without this, the SDF
    endpoints would become unlimited-free.

    K-245 follow-up (07.09.2026, audit/findings/K.md): the licensed branch
    used to be a bare `return` — the exact same gap already found and fixed
    in pharma_chem.py/pharma_discovery.py this session, missed here because
    this file wasn't touched in that pass. A licensed caller (including an
    unconfigured "contract" tier) got ZERO enforcement: no tool-allowlist,
    no is_configured check, no qubit ceiling, no daily-call count. Now
    delegates to the shared _check_domain_license_or_credit for that
    branch, with a real molecule-count-derived `qubits` (not a flat
    nominal value — these are batch endpoints, up to 100k molecules per
    call, unlike pharma_chem.py's single-molecule lookups)."""
    if getattr(request.state, "license", None) is not None:
        await _check_domain_license_or_credit(request, qubits, endpoint=endpoint, tool=tool)
        return
    try:
        uid = await resolve_account_id(request)
    except HTTPException:
        uid = None
    if uid is None:
        raise HTTPException(
            status_code=401,
            detail="Потрібна валідна ліцензія або вхід для безкоштовного кредитного тарифу.",
        )
    from api.utils.credit_manager import deduct_credit

    ok, _balance = await deduct_credit(uid, endpoint=endpoint)
    if not ok:
        raise HTTPException(
            status_code=402,
            detail=(
                "Баланс кредитів безкоштовного тарифу — 0. "
                "Додайте ліцензійний ключ або поповніть кредити на /billing/credits."
            ),
        )

# ─────────────────────────────────────────────────────────────────────────────
# SDF Parse / Build helpers
# ─────────────────────────────────────────────────────────────────────────────

# Property names that are understood as SMILES
_SMILES_KEYS = frozenset({
    "SMILES", "smiles", "Canonical_SMILES", "canonical_smiles",
    "IsomericSMILES", "isomeric_smiles", "SMILES_canonical",
    "Smiles", "SMILES_iso",
})


def parse_sdf_molecules(sdf_text: str) -> List[dict]:
    """Parse SDF/SD text into a list of molecule dicts.

    Each dict has: name, smiles (str), properties (dict[str, str]).
    Molecules without a detectable SMILES are silently skipped.

    K-432 (30.09.2026): a "> <SMILES>" property field was previously used
    verbatim with zero validation -- live-reproduced with a crafted SDF
    carrying "CC(C)(C)(C)(C)(C)(C)" (RDKit-unparseable, a carbon with 7
    substituents) as its SMILES property: POST /pharma/screen/sdf accepted
    it (molecules_processed=2, not 1) and scored the non-molecule anyway.
    The mol-block RDKit fallback path below was already safe (Chem.
    MolFromMolBlock returning non-None already guarantees validity) -- only
    the property-field path was unchecked. Now validated the same way a
    missing SMILES already was: silently skipped, not scored.
    """
    molecules: List[dict] = []
    # Split on $$$$ record terminator (may have trailing whitespace)
    blocks = re.split(r"\$\$\$\$\s*", sdf_text)

    for block in blocks:
        block = block.strip()
        if not block:
            continue

        lines = block.splitlines()
        name = lines[0].strip() if lines else f"mol_{len(molecules)}"
        if not name:
            name = f"mol_{len(molecules)}"

        # ── Extract SDF property fields ( > <KEY> \n value ) ──────────────
        props: dict = {}
        i = 0
        while i < len(lines):
            m = re.match(r"^>\s*<(.+?)>", lines[i])
            if m:
                key = m.group(1).strip()
                val_parts: List[str] = []
                i += 1
                while i < len(lines) and lines[i].strip():
                    val_parts.append(lines[i].strip())
                    i += 1
                props[key] = " ".join(val_parts)
            else:
                i += 1

        # ── Resolve SMILES ─────────────────────────────────────────────────
        smiles = ""
        for key in _SMILES_KEYS:
            if key in props and props[key] and _is_valid_smiles(props[key]):
                smiles = props[key].strip()
                break

        # Fallback: try rdkit to convert mol block to SMILES
        if not smiles and "M  END" in block:
            try:
                from rdkit import Chem  # type: ignore
                mol_end_idx = block.index("M  END") + len("M  END")
                mol_block = block[:mol_end_idx]
                mol = Chem.MolFromMolBlock(mol_block + "\n", removeHs=False)
                if mol is not None:
                    smiles = Chem.MolToSmiles(mol)
            except Exception:
                pass

        if smiles:
            molecules.append({"name": name, "smiles": smiles, "properties": props})

        if len(molecules) >= _MAX_MOLECULES:
            break

    return molecules


def build_sdf_output(molecules: List[dict], scores: List[dict]) -> str:
    """Build an SDF string with original properties + AQOE scores appended."""
    buf = io.StringIO()
    for mol, score in zip(molecules, scores):
        # Minimal mol block header (0 atoms — SMILES carries the structure)
        buf.write(f"{mol['name']}\n")
        buf.write("  AQOE  Generated by A.B.S.O.L.U.T.E.\n")
        buf.write("\n")
        buf.write("  0  0  0  0  0  0  0  0  0  0999 V2000\n")
        buf.write("M  END\n")

        # Original properties (pass-through)
        for k, v in mol.get("properties", {}).items():
            buf.write(f"> <{k}>\n{v}\n\n")

        # Append SMILES if not already present
        if "SMILES" not in mol.get("properties", {}):
            buf.write(f"> <SMILES>\n{mol['smiles']}\n\n")

        # AQOE scores
        buf.write(f"> <AQOE_Probability>\n{score.get('probability', 0.0):.6f}\n\n")
        buf.write(f"> <AQOE_IC50_nM>\n{score.get('ic50_nm', 0.0):.4f}\n\n")
        buf.write(f"> <AQOE_QED>\n{score.get('qed', 0.0):.4f}\n\n")
        buf.write(f"> <AQOE_Engine>\n{score.get('engine', '')}\n\n")
        admet = score.get("admet_risk", "")
        if admet:
            buf.write(f"> <AQOE_ADMET_Risk>\n{admet}\n\n")
        # Only meaningful for /pharma/screen/sdf — a molecule that never cleared
        # binding_threshold_kcal has an all-zero score row above with nothing
        # else distinguishing it from a real (if weak) hit. Defaults True for
        # /pharma/admet/sdf, which scores every molecule unconditionally.
        buf.write(f"> <AQOE_Is_Hit>\n{score.get('is_hit', True)}\n\n")
        buf.write("$$$$\n")

    return buf.getvalue()


def build_csv_output(molecules: List[dict], scores: List[dict]) -> str:
    """Return CSV with molecule name, SMILES, original props, and AQOE scores."""
    if not molecules:
        return ""

    # Collect all property keys across molecules
    all_prop_keys: List[str] = []
    seen: set = set()
    for mol in molecules:
        for k in mol.get("properties", {}):
            if k not in seen:
                all_prop_keys.append(k)
                seen.add(k)

    fieldnames = (
        ["name", "smiles"]
        + all_prop_keys
        + ["aqoe_probability", "aqoe_ic50_nm", "aqoe_qed", "aqoe_engine",
           "aqoe_admet_risk", "aqoe_is_hit"]
    )

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()

    for mol, score in zip(molecules, scores):
        row: dict = {"name": mol["name"], "smiles": mol["smiles"]}
        row.update(mol.get("properties", {}))
        row["aqoe_probability"] = f"{score.get('probability', 0.0):.6f}"
        row["aqoe_ic50_nm"]     = f"{score.get('ic50_nm', 0.0):.4f}"
        row["aqoe_qed"]         = f"{score.get('qed', 0.0):.4f}"
        row["aqoe_engine"]      = score.get("engine", "")
        row["aqoe_admet_risk"]  = score.get("admet_risk", "")
        row["aqoe_is_hit"]      = score.get("is_hit", True)
        writer.writerow(row)

    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# Internal scoring helper (calls existing pharma screening logic)
# ─────────────────────────────────────────────────────────────────────────────

async def _score_molecules(request: Request, molecules: List[dict],
                            target_protein: str, top_hits: int) -> List[dict]:
    """Score a list of parsed molecules using the existing screen-smiles pipeline."""
    from api.routes.pharma import screen_smiles, ScreenSmilesRequest  # local import avoids circular

    if not molecules:
        return []

    smiles_list = [m["smiles"] for m in molecules]
    req_body = ScreenSmilesRequest(
        compounds=smiles_list,
        target_protein=target_protein,
        top_hits=min(top_hits, len(smiles_list)),
        apply_lipinski_filter=False,  # don't pre-filter — user explicitly uploaded these
    )
    # screen_smiles requires (request, response, body) -- the Response object is
    # only used for setting headers, a throwaway instance is fine here.
    result = await screen_smiles(request, Response(), req_body)

    # Build a smiles → score map from hits
    # K-211 (02.09.2026, audit/findings/K.md): screen_smiles()'s "hits" list
    # holds real ScreenHit Pydantic model instances (2026-08-22 comment on
    # screen_smiles() itself says so explicitly), not dicts -- calling
    # .get() on one raises AttributeError. Live-verified this crashed
    # /pharma/screen/sdf with a 500 on the FIRST real hit in an uploaded
    # SDF (a real EGFR-inhibitor-like compound against target "egfr"); an
    # all-miss batch never hit this code path at all, so it went uncaught.
    # .model_dump() once here keeps every downstream .get() (including
    # _worst_admet_risk's) working unchanged.
    hits_map: dict = {}
    for hit in result.get("hits", []):
        hit = hit.model_dump() if hasattr(hit, "model_dump") else hit
        smi = hit.get("smiles", "")
        if smi:
            hits_map[smi] = hit

    scores: List[dict] = []
    for mol in molecules:
        hit = hits_map.get(mol["smiles"], {})
        scores.append({
            # NOTE: "probability" has no defined equivalent in the screening hit
            # shape (api/routes/pharma.py's ScreenHit never has this key, and
            # nothing per-compound in that pipeline is a literal probability —
            # the closest quantities, candidate_score/qed_score, are composite
            # scores, not probabilities; mislabeling one as "probability" would
            # be a worse bug than leaving this at its documented default) —
            # left at its long-standing default rather than inventing a mapping.
            "probability": hit.get("probability", 0.0),
            "ic50_nm":     hit.get("ic50_nm", 0.0),
            # BUG FIX: hit dicts store this as "qed_score", not "qed" — the old
            # `hit.get("qed", 0.0)` read a key that never exists on a real hit,
            # so QED silently reported 0.0 for every molecule, hit or not.
            "qed":         hit.get("qed_score", 0.0),
            "engine":      hit.get("engine", result.get("quantum_engine", "")),
            # BUG FIX (2026-08-14): same class as qed above — ScreenHit never
            # had an "admet_risk" key either, so this was unconditionally "".
            # _worst_admet_risk derives a real signal from herg_risk/cyp3a4_risk,
            # both of which DO exist on every real hit.
            "admet_risk":  _worst_admet_risk(hit) if hit else "",
            "is_hit":      bool(hit),
        })

    return scores


async def _admet_molecules(request: Request, molecules: List[dict]) -> List[dict]:
    """Run ADMET prediction on a list of parsed molecules."""
    # Real names (previously wrong: admet_prediction/AdmetRequest don't exist —
    # this made /pharma/admet/sdf raise ImportError on every call).
    from api.routes.pharma import predict_admet_smiles, ADMETSmilesRequest  # local import

    scores: List[dict] = []
    for mol in molecules:
        try:
            admet_body = ADMETSmilesRequest(smiles=mol["smiles"], name=mol["name"])
            result = await predict_admet_smiles(request, admet_body)
            # ADMET has no probability/IC50/QED concepts (those are screening
            # metrics) -- overall_drug_likeness/verdict are the real ADMET
            # fields, reused here rather than inventing values that don't exist.
            scores.append({
                "probability": result.get("overall_drug_likeness", 0.0),
                "ic50_nm":     0.0,
                "qed":         0.0,
                "engine":      result.get("quantum_engine", ""),
                "admet_risk":  result.get("verdict", ""),
                "admet_full":  result,
            })
        except Exception as exc:
            logger.warning("ADMET failed for %s: %s", mol["smiles"], exc)
            scores.append({"probability": 0.0, "ic50_nm": 0.0, "qed": 0.0,
                           "engine": "", "admet_risk": "error"})
    return scores


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/pharma/screen/sdf",
             summary="Screen compounds from SDF file",
             tags=["pharma-sdf"])
async def screen_sdf(
    request: Request,
    file: UploadFile = File(..., description="SDF/SD structure file (≤ 50 MB, ≤ 100k molecules)"),
    target_protein: str  = Form("unknown", description="Target protein name or PDB ID"),
    top_hits: int        = Form(50, ge=1, le=10_000, description="Max hits"),
    output_format: str   = Form("sdf", description="Output format: sdf | csv | json"),
):
    """Accept a native SDF file and return enriched results in the requested format.

    Designed for direct use from KNIME, Pipeline Pilot, or any tool that exports SDF.
    No SMILES conversion required — SMILES is extracted from SDF properties or
    computed via RDKit from the mol block.
    """
    t0 = time.perf_counter()

    raw = await file.read()
    if len(raw) > _MAX_SDF_BYTES:
        raise HTTPException(413, f"SDF-файл перевищує ліміт {_MAX_SDF_BYTES // 1_048_576} МБ")

    sdf_text = raw.decode("utf-8", errors="replace")
    molecules = parse_sdf_molecules(sdf_text)

    if not molecules:
        raise HTTPException(422, "У SDF-файлі не знайдено молекул з валідним SMILES. "
                                 "Переконайтесь, що SMILES збережено як властивість (> <SMILES>), "
                                 "або що mol-блоки у форматі V2000/V3000, придатному для RDKit.")

    # Gated after parsing (K-245 follow-up) so the qubit ceiling reflects
    # the real batch size, matching /pharma/screen's n_compounds x 5 --
    # this is a batch endpoint (up to 100k molecules), not the flat
    # nominal qubits=10 pharma_chem.py's single-molecule lookups use.
    qubits = min(len(molecules) * 5, 1_000_000_000_000_000_000)
    await _gate_free_tier(request, "/pharma/screen/sdf", qubits=qubits, tool="screening")

    scores = await _score_molecules(request, molecules, target_protein, top_hits)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    fmt = output_format.lower().strip()

    if fmt == "csv":
        content = build_csv_output(molecules, scores)
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=aqoe_screen.csv",
                     "X-Elapsed-Ms": f"{elapsed_ms:.1f}"},
        )

    if fmt == "json":
        return {
            "molecules_processed": len(molecules),
            "elapsed_ms": round(elapsed_ms, 1),
            "results": [
                {"name": m["name"], "smiles": m["smiles"], **s}
                for m, s in zip(molecules, scores)
            ],
        }

    # Default: SDF
    content = build_sdf_output(molecules, scores)
    return StreamingResponse(
        io.BytesIO(content.encode("utf-8")),
        media_type="chemical/x-mdl-sdfile",
        headers={"Content-Disposition": "attachment; filename=aqoe_screen.sdf",
                 "X-Elapsed-Ms": f"{elapsed_ms:.1f}",
                 "X-Molecules-Processed": str(len(molecules))},
    )


@router.post("/pharma/admet/sdf",
             summary="ADMET prediction from SDF file",
             tags=["pharma-sdf"])
async def admet_sdf(
    request: Request,
    file: UploadFile = File(..., description="SDF/SD structure file"),
    output_format: str = Form("sdf", description="Output format: sdf | csv | json"),
):
    """Compute ADMET properties for all molecules in an SDF file."""
    t0 = time.perf_counter()

    raw = await file.read()
    if len(raw) > _MAX_SDF_BYTES:
        raise HTTPException(413, "SDF-файл завеликий")

    sdf_text = raw.decode("utf-8", errors="replace")
    molecules = parse_sdf_molecules(sdf_text)

    if not molecules:
        raise HTTPException(422, "У SDF-файлі не знайдено молекул з валідним SMILES.")

    # Gated after parsing (K-245 follow-up), matching /pharma/admet's
    # n_compounds x 4 qubit formula.
    qubits = min(len(molecules) * 4, 1_000_000_000_000_000_000)
    await _gate_free_tier(request, "/pharma/admet/sdf", qubits=qubits, tool="admet")

    scores = await _admet_molecules(request, molecules)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    fmt = output_format.lower().strip()

    if fmt == "csv":
        content = build_csv_output(molecules, scores)
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=aqoe_admet.csv"},
        )

    if fmt == "json":
        return {
            "molecules_processed": len(molecules),
            "elapsed_ms": round(elapsed_ms, 1),
            "results": [
                {"name": m["name"], "smiles": m["smiles"], **{k: v for k, v in s.items() if k != "admet_full"}}
                for m, s in zip(molecules, scores)
            ],
        }

    content = build_sdf_output(molecules, scores)
    return StreamingResponse(
        io.BytesIO(content.encode("utf-8")),
        media_type="chemical/x-mdl-sdfile",
        headers={"Content-Disposition": "attachment; filename=aqoe_admet.sdf",
                 "X-Elapsed-Ms": f"{elapsed_ms:.1f}"},
    )


@router.get("/pharma/sdf/capabilities", tags=["pharma-sdf"])
async def sdf_capabilities():
    return {
        "endpoints": ["/pharma/screen/sdf", "/pharma/admet/sdf"],
        "max_file_size_mb": _MAX_SDF_BYTES // 1_048_576,
        "max_molecules":    _MAX_MOLECULES,
        "output_formats":   ["sdf", "csv", "json"],
        "smiles_sources":   list(_SMILES_KEYS) + ["rdkit_mol_block"],
        "sdf_versions":     ["V2000", "V3000"],
        "description": (
            "Нативна інтеграція SDF-файлів для KNIME, Pipeline Pilot, "
            "Schrödinger та інших хемоінформатичних інструментів."
        ),
    }
