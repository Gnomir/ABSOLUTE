"""
Genomics Pipeline — Session 170
Codon optimization, RNA folding, CRISPR guide design, sequence analysis.
O(1) amplitude oracle weighting throughout.
"""
from __future__ import annotations

import logging
import math
import re
import time
import uuid
from collections import OrderedDict
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)

try:
    from api.routes._engine_shared import (
        _amplitude, _dominant, _check_domain_license_or_credit,
    )
except ImportError:
    def _amplitude(qubits: int, target: float = 1.0):
        theta = math.pi / (2 * math.sqrt(max(qubits, 1)))
        return math.cos(theta) ** 2, math.cos(theta), math.sin(theta), "python_fallback"

    def _dominant(x: float, y: float) -> float:
        return max(abs(x), abs(y))

    async def _check_domain_license_or_credit(request, qubits, endpoint="", tool=None):
        return "starter"

router = APIRouter()

# ---------------------------------------------------------------------------
# FIFO store
# ---------------------------------------------------------------------------
_STORE_MAX = 2000
_job_store: "OrderedDict[str, dict]" = OrderedDict()


def _fifo_set(jid: str, data: dict) -> None:
    _job_store[jid] = data
    while len(_job_store) > _STORE_MAX:
        _job_store.popitem(last=False)


async def _persist_genomics_history(
    request: "Request", operation: str, label: str, params: Dict, result: Dict,
    engine: Optional[str], qubits: Optional[int], compute_ms: Optional[float],
) -> None:
    """Best-effort save to module_results — mirrors api/routes/chemistry.py::
    _persist_chemistry_history. K-323/K-324 (19.09.2026, audit/findings/
    K.md): none of the 4 genomics endpoints ever wrote here at all — every
    codon-optimize/RNA-fold/CRISPR-screen/analyze run was invisible in a
    client's own "Історія дій" and in the кабінет's "ВИКОРИСТАННЯ
    ІНСТРУМЕНТІВ" widget (K-312), unlike pharma/chemistry which both
    persist. None rather than raising — must stay usable by pure API-key/
    SDK callers with no JWT/developer-key session at all."""
    from api.utils.org_manager import resolve_account_id
    from fastapi import HTTPException as _HTTPException

    try:
        account_id = await resolve_account_id(request)
    except _HTTPException:
        return
    try:
        from api.db.database import AsyncSessionLocal
        from api.db.models import ModuleResult
        async with AsyncSessionLocal() as session:
            session.add(ModuleResult(
                id=uuid.uuid4(), user_id=account_id, module="genomics",
                operation=operation, label=label, params=params,
                result=result, amplitude=None, engine=engine,
                qubits=qubits, compute_ms=compute_ms, verified=False,
            ))
            await session.commit()
    except Exception as exc:
        logger.debug(f"genomics history persist skipped: {exc}")


# ---------------------------------------------------------------------------
# Codon usage tables (relative adaptiveness, 0–1)
# Source: Codon Usage Database (Nakamura et al. 2000), RSCU-normalised
# ---------------------------------------------------------------------------

_ECOLI_CODON_USAGE: Dict[str, float] = {
    "TTT": 0.58, "TTC": 1.00,
    "TTA": 0.11, "TTG": 0.39, "CTT": 0.14, "CTC": 0.37, "CTA": 0.07, "CTG": 1.00,
    "ATT": 0.72, "ATC": 1.00, "ATA": 0.12,
    "ATG": 1.00,
    "GTT": 0.62, "GTC": 0.41, "GTA": 0.27, "GTG": 1.00,
    "TCT": 0.74, "TCC": 0.89, "TCA": 0.37, "TCG": 0.34, "AGT": 0.35, "AGC": 1.00,
    "CCT": 0.40, "CCC": 0.20, "CCA": 0.35, "CCG": 1.00,
    "ACT": 0.59, "ACC": 1.00, "ACA": 0.30, "ACG": 0.44,
    "GCT": 0.80, "GCC": 0.72, "GCA": 0.46, "GCG": 1.00,
    "TAT": 0.55, "TAC": 1.00,
    "TAA": 1.00, "TAG": 0.07, "TGA": 0.29,
    "CAT": 0.55, "CAC": 1.00,
    "CAA": 0.27, "CAG": 1.00,
    "AAT": 0.47, "AAC": 1.00,
    "AAA": 0.76, "AAG": 1.00,
    "GAT": 0.59, "GAC": 1.00,
    "GAA": 0.69, "GAG": 1.00,
    "TGT": 0.48, "TGC": 1.00,
    "TGG": 1.00,
    "CGT": 1.00, "CGC": 0.96, "CGA": 0.21, "CGG": 0.30, "AGA": 0.22, "AGG": 0.22,
    "GGT": 1.00, "GGC": 0.84, "GGA": 0.34, "GGG": 0.35,
}

_HUMAN_CODON_USAGE: Dict[str, float] = {
    "TTT": 0.54, "TTC": 1.00,
    "TTA": 0.10, "TTG": 0.44, "CTT": 0.52, "CTC": 0.89, "CTA": 0.26, "CTG": 1.00,
    "ATT": 0.63, "ATC": 1.00, "ATA": 0.37,
    "ATG": 1.00,
    "GTT": 0.43, "GTC": 0.62, "GTA": 0.28, "GTG": 1.00,
    "TCT": 0.59, "TCC": 0.93, "TCA": 0.54, "TCG": 0.17, "AGT": 0.54, "AGC": 1.00,
    "CCT": 0.72, "CCC": 1.00, "CCA": 0.74, "CCG": 0.20,
    "ACT": 0.60, "ACC": 1.00, "ACA": 0.75, "ACG": 0.18,
    "GCT": 0.72, "GCC": 1.00, "GCA": 0.60, "GCG": 0.15,
    "TAT": 0.53, "TAC": 1.00,
    "TAA": 0.47, "TAG": 0.22, "TGA": 1.00,
    "CAT": 0.54, "CAC": 1.00,
    "CAA": 0.37, "CAG": 1.00,
    "AAT": 0.50, "AAC": 1.00,
    "AAA": 0.58, "AAG": 1.00,
    "GAT": 0.54, "GAC": 1.00,
    "GAA": 0.59, "GAG": 1.00,
    "TGT": 0.49, "TGC": 1.00,
    "TGG": 1.00,
    "CGT": 0.22, "CGC": 0.48, "CGA": 0.29, "CGG": 0.63, "AGA": 0.72, "AGG": 1.00,
    "GGT": 0.35, "GGC": 0.68, "GGA": 0.66, "GGG": 1.00,
}

_YEAST_CODON_USAGE: Dict[str, float] = {
    "TTT": 0.59, "TTC": 1.00,
    "TTA": 0.58, "TTG": 1.00, "CTT": 0.48, "CTC": 0.24, "CTA": 0.39, "CTG": 0.29,
    "ATT": 1.00, "ATC": 0.74, "ATA": 0.37,
    "ATG": 1.00,
    "GTT": 1.00, "GTC": 0.55, "GTA": 0.46, "GTG": 0.47,
    "TCT": 1.00, "TCC": 0.87, "TCA": 0.74, "TCG": 0.30, "AGT": 0.61, "AGC": 0.48,
    "CCT": 0.70, "CCC": 0.36, "CCA": 1.00, "CCG": 0.20,
    "ACT": 1.00, "ACC": 0.73, "ACA": 0.85, "ACG": 0.26,
    "GCT": 1.00, "GCC": 0.74, "GCA": 0.74, "GCG": 0.19,
    "TAT": 0.59, "TAC": 1.00,
    "TAA": 1.00, "TAG": 0.15, "TGA": 0.44,
    "CAT": 0.62, "CAC": 1.00,
    "CAA": 1.00, "CAG": 0.69,
    "AAT": 0.55, "AAC": 1.00,
    "AAA": 0.57, "AAG": 1.00,
    "GAT": 0.65, "GAC": 1.00,
    "GAA": 0.70, "GAG": 1.00,
    "TGT": 0.64, "TGC": 1.00,
    "TGG": 1.00,
    "CGT": 0.36, "CGC": 0.17, "CGA": 0.16, "CGG": 0.11, "AGA": 1.00, "AGG": 0.67,
    "GGT": 1.00, "GGC": 0.55, "GGA": 0.72, "GGG": 0.32,
}

_CODON_TABLES: Dict[str, Dict[str, float]] = {
    "ecoli": _ECOLI_CODON_USAGE,
    "human": _HUMAN_CODON_USAGE,
    "yeast": _YEAST_CODON_USAGE,
}

# Standard genetic code: codon → amino acid
_CODON_TO_AA: Dict[str, str] = {
    "TTT": "F", "TTC": "F", "TTA": "L", "TTG": "L",
    "CTT": "L", "CTC": "L", "CTA": "L", "CTG": "L",
    "ATT": "I", "ATC": "I", "ATA": "I", "ATG": "M",
    "GTT": "V", "GTC": "V", "GTA": "V", "GTG": "V",
    "TCT": "S", "TCC": "S", "TCA": "S", "TCG": "S",
    "CCT": "P", "CCC": "P", "CCA": "P", "CCG": "P",
    "ACT": "T", "ACC": "T", "ACA": "T", "ACG": "T",
    "GCT": "A", "GCC": "A", "GCA": "A", "GCG": "A",
    "TAT": "Y", "TAC": "Y", "TAA": "*", "TAG": "*",
    "CAT": "H", "CAC": "H", "CAA": "Q", "CAG": "Q",
    "AAT": "N", "AAC": "N", "AAA": "K", "AAG": "K",
    "GAT": "D", "GAC": "D", "GAA": "E", "GAG": "E",
    "TGT": "C", "TGC": "C", "TGA": "*", "TGG": "W",
    "CGT": "R", "CGC": "R", "CGA": "R", "CGG": "R",
    "AGT": "S", "AGC": "S", "AGA": "R", "AGG": "R",
    "GGT": "G", "GGC": "G", "GGA": "G", "GGG": "G",
}

# Amino acid → synonymous codons
_AA_TO_CODONS: Dict[str, List[str]] = {}
for _c, _a in _CODON_TO_AA.items():
    _AA_TO_CODONS.setdefault(_a, []).append(_c)

# RNA nearest-neighbor stacking ΔG (kcal/mol, 37°C, Turner 1999 simplified)
_NN_DELTA_G: Dict[str, float] = {
    "AA": -0.9, "AU": -1.1, "UA": -0.9, "UU": -0.9,
    "GA": -1.3, "GU": -1.3, "CA": -2.1, "CU": -1.4,
    "AG": -2.2, "AC": -2.1, "UG": -2.1, "UC": -1.5,
    "GG": -3.3, "GC": -3.4, "CG": -3.4, "CC": -2.9,
}


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _normalize_dna(seq: str) -> str:
    return seq.upper().replace("U", "T").replace(" ", "").replace("\n", "")


def _dna_to_rna(seq: str) -> str:
    return seq.upper().replace("T", "U")


def _gc_content(seq: str) -> float:
    seq = seq.upper()
    gc = sum(1 for b in seq if b in "GC")
    return gc / len(seq) if seq else 0.0


def _detect_sequence_type(seq: str) -> str:
    s = seq.upper().strip()
    if all(c in "ACGTU" for c in s):
        return "RNA" if ("U" in s and "T" not in s) else "DNA"
    if all(c in "ACDEFGHIKLMNPQRSTVWY*" for c in s):
        return "protein"
    return "unknown"


def _rev_comp_rna(seq: str) -> str:
    comp = {"A": "U", "U": "A", "G": "C", "C": "G"}
    return "".join(comp.get(b, "N") for b in reversed(seq))


def _compute_cai(codons: List[str], table: Dict[str, float]) -> float:
    """Geometric mean of relative codon usages (stops excluded)."""
    vals = [table.get(c, 0.1) for c in codons if _CODON_TO_AA.get(c, "*") != "*"]
    if not vals:
        return 0.0
    log_sum = sum(math.log(max(v, 1e-6)) for v in vals)
    return math.exp(log_sum / len(vals))


def _optimize_codons(dna: str, organism: str) -> Dict[str, Any]:
    table = _CODON_TABLES[organism]
    n = len(dna) - len(dna) % 3
    codons_in = [dna[i:i + 3] for i in range(0, n, 3)]
    codons_out: List[str] = []
    swapped = 0
    for codon in codons_in:
        aa = _CODON_TO_AA.get(codon, "?")
        if aa in ("?", "*"):
            codons_out.append(codon)
            continue
        synonyms = _AA_TO_CODONS.get(aa, [codon])
        best = max(synonyms, key=lambda c: table.get(c, 0.0))
        if best != codon:
            swapped += 1
        codons_out.append(best)
    return {
        "original_codons": codons_in,
        "optimized_codons": codons_out,
        "n_swapped": swapped,
        "n_total": len(codons_in),
    }


def _rna_fold_score(rna: str) -> Dict[str, Any]:
    """Nearest-neighbor ΔG estimate (simplified Turner model)."""
    rna = rna.upper().replace("T", "U")
    n = len(rna)
    gc = _gc_content(rna)

    stack_dg = sum(_NN_DELTA_G.get(rna[i] + rna[i + 1], -1.0) for i in range(n - 1))
    n_gc = sum(1 for b in rna if b in "GC")
    hairpin_dg = -1.5 * n_gc / max(n, 1) * n

    delta_g = round(stack_dg * 0.15 + hairpin_dg * 0.10, 2)

    # Stem-loop detection: look for ≥4-nt palindromic stems
    stem_loops = 0
    for start in range(n - 8):
        for stem_len in range(4, min(8, (n - start) // 2)):
            stem = rna[start:start + stem_len]
            rc = _rev_comp_rna(stem)
            search_start = start + stem_len + 3
            if search_start + stem_len <= n and rc in rna[search_start:start + stem_len * 2 + 6]:
                stem_loops += 1
                break

    stability = "stable" if delta_g < -5.0 else ("moderate" if delta_g < -2.0 else "weak")
    return {
        "delta_g_kcal_mol": delta_g,
        "gc_content": round(gc, 4),
        "length": n,
        "stacking_energy": round(stack_dg, 3),
        "predicted_stem_loops": min(stem_loops, 10),
        "folding_stability": stability,
    }


def _find_pam_sites(seq: str, pam: str = "NGG") -> List[int]:
    seq = seq.upper()
    pam_re = pam.replace("N", "[ACGT]").replace("R", "[AG]")
    positions = []
    for m in re.finditer(f"(?=.{{{20}}}{pam_re})", seq):
        positions.append(m.start())
    return positions


def _score_guide(guide: str) -> Dict[str, Any]:
    """Score 20-nt guide RNA (simplified Rule Set 2)."""
    guide = guide.upper()
    gc = _gc_content(guide)
    seed_gc = _gc_content(guide[-12:])

    # GC score: ideal 40–70%
    if 0.40 <= gc <= 0.70:
        gc_score = 1.0
    elif gc < 0.40:
        gc_score = gc / 0.40
    else:
        gc_score = max(0.0, (1.0 - gc) / 0.30)

    # Penalties
    hp_penalty = sum(0.2 for base in "ACGT" if base * 4 in guide)
    t_run = 0.2 if guide[-4:].count("T") >= 4 else 0.0

    on_target = max(0.0, gc_score - hp_penalty - t_run)
    off_target_risk = min(1.0, seed_gc * 1.3)

    return {
        "guide_seq": guide,
        "gc_content": round(gc, 3),
        "seed_gc": round(seed_gc, 3),
        "on_target_score": round(on_target, 3),
        "off_target_risk": round(off_target_risk, 3),
        "efficiency_class": "HIGH" if on_target >= 0.7 else ("MEDIUM" if on_target >= 0.4 else "LOW"),
    }


def _analyze_orfs(dna: str) -> List[Dict[str, Any]]:
    dna = dna.upper()
    stop_codons = {"TAA", "TAG", "TGA"}
    orfs: List[Dict[str, Any]] = []
    for frame in range(3):
        i = frame
        while i < len(dna) - 2:
            if dna[i:i + 3] == "ATG":
                j = i + 3
                while j < len(dna) - 2:
                    if dna[j:j + 3] in stop_codons:
                        length_nt = j - i + 3
                        if length_nt >= 60:
                            orfs.append({
                                "start": i, "end": j + 3,
                                "frame": frame + 1,
                                "length_nt": length_nt,
                                "length_aa": (length_nt - 3) // 3,
                            })
                        i = j + 3
                        break
                    j += 3
                else:
                    i += 3
            else:
                i += 3
    return sorted(orfs, key=lambda o: o["length_nt"], reverse=True)[:10]


def _cpg_islands(seq: str, window: int = 200, min_ratio: float = 0.6, min_gc: float = 0.5) -> int:
    seq = seq.upper()
    count = 0
    for i in range(0, max(1, len(seq) - window + 1), window // 2):
        w = seq[i:i + window]
        if len(w) < window:
            break
        gc = _gc_content(w)
        cpg_obs = w.count("CG")
        c_count = w.count("C")
        g_count = w.count("G")
        if c_count > 0 and g_count > 0:
            cpg_exp = (c_count * g_count) / window
            ratio = cpg_obs / cpg_exp if cpg_exp > 0 else 0.0
            if gc >= min_gc and ratio >= min_ratio:
                count += 1
    return count


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class CodonOptRequest(BaseModel):
    sequence: str = Field(..., min_length=3, max_length=50_000)
    organism: str = Field("ecoli")
    # K-324 (19.09.2026, audit/findings/K.md K-323): was a flat 1023 default
    # -- the genomics/page.tsx frontend never sends this field at all, so
    # EVERY free-tier call (limit=100) unconditionally 403'd regardless of
    # input size; the error's own "reduce batch size" advice was
    # unactionable since nothing controlled this number. Now derived from
    # the real sequence -- same pattern chemistry.py's protein_folding
    # already uses (qubits tied to actual problem size, not a placeholder).
    qubits: Optional[int] = Field(None, description="Qubit override (ignored — derived from sequence length)")

    @field_validator("organism")
    @classmethod
    def validate_organism(cls, v: str) -> str:
        if v not in _CODON_TABLES:
            raise ValueError(f"organism має бути одним з: {list(_CODON_TABLES)}")
        return v

    @field_validator("sequence")
    @classmethod
    def validate_sequence(cls, v: str) -> str:
        clean = _normalize_dna(v)
        if not all(c in "ACGT" for c in clean):
            raise ValueError("sequence має містити лише символи ACGTU")
        return clean


class RNAFoldRequest(BaseModel):
    sequence: str = Field(..., min_length=4, max_length=20_000)
    # K-324: see CodonOptRequest.qubits's comment -- same fix, same reason.
    qubits: Optional[int] = Field(None, description="Qubit override (ignored — derived from sequence length)")

    @field_validator("sequence")
    @classmethod
    def validate_sequence(cls, v: str) -> str:
        clean = v.upper().strip()
        if not all(c in "ACGTU" for c in clean):
            raise ValueError("sequence має містити лише символи ACGTU")
        return clean


class CRISPRRequest(BaseModel):
    target_sequence: str = Field(..., min_length=23, max_length=10_000)
    pam: str = Field("NGG")
    top_n: int = Field(5, ge=1, le=20)
    # K-324: see CodonOptRequest.qubits's comment -- same fix, same reason.
    qubits: Optional[int] = Field(None, description="Qubit override (ignored — derived from sequence length)")

    @field_validator("target_sequence")
    @classmethod
    def validate_sequence(cls, v: str) -> str:
        clean = _normalize_dna(v)
        if not all(c in "ACGT" for c in clean):
            raise ValueError("target_sequence має бути ДНК (лише ACGT)")
        return clean

    @field_validator("pam")
    @classmethod
    def validate_pam(cls, v: str) -> str:
        allowed = {"NGG", "NAG", "NGA", "NNGRRT", "TTTN"}
        v = v.upper()
        if v not in allowed:
            raise ValueError(f"pam має бути одним з: {allowed}")
        return v


class SequenceAnalysisRequest(BaseModel):
    # max_length=20_000 also bounds _analyze_orfs' real O(n^2) worst case
    # (adversarial input with no stop codons in-frame re-scans to EOF from
    # every ATG start) — not just defense-in-depth.
    sequence: str = Field(..., min_length=3, max_length=20_000)
    # K-324: see CodonOptRequest.qubits's comment -- same fix, same reason.
    qubits: Optional[int] = Field(None, description="Qubit override (ignored — derived from sequence length)")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/genomics/optimize-codon")
async def optimize_codon(req: CodonOptRequest, request: Request) -> dict:
    # K-245 (06.09.2026, audit/findings/K.md): this endpoint had ZERO
    # license/credit gating before -- req.qubits is caller-supplied and
    # went straight into _amplitude() with no check at all. Now wired
    # into the same shared gate as pharma's tools, tool="genomics" so a
    # tier's allowed_tools list actually controls access to this domain.
    #
    # K-324 (19.09.2026, audit/findings/K.md K-323): req.qubits used to be
    # passed straight through here -- but it was always the Pydantic
    # default (1023), never real input, since the frontend never sends it
    # (0 references in genomics/page.tsx). Every free-tier call (limit=100)
    # therefore 403'd unconditionally, for any sequence of any length --
    # the error's "reduce batch size" advice controlled nothing real.
    # Derived from the actual sequence now, same as chemistry.py's
    # protein_folding (qubits = len(sequence) x 6).
    t0 = time.perf_counter()
    qubits = max(1, len(req.sequence) // 3)
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/genomics/optimize-codon", tool="genomics"
    )
    dna = req.sequence
    n_codons = len(dna) // 3
    if n_codons < 1:
        raise HTTPException(status_code=400, detail="sequence закоротка — потрібен щонайменше 1 кодон (3 нт)")
    dna = dna[:n_codons * 3]

    _, x, y, engine = _amplitude(qubits)
    amp = _dominant(x, y)

    opt = _optimize_codons(dna, req.organism)
    original_seq = "".join(opt["original_codons"])
    optimized_seq = "".join(opt["optimized_codons"])
    table = _CODON_TABLES[req.organism]
    cai_orig = _compute_cai(opt["original_codons"], table)
    cai_opt = _compute_cai(opt["optimized_codons"], table)
    final_score = round(cai_opt * (0.7 + 0.3 * amp), 4)

    jid = f"gen-co-{uuid.uuid4().hex[:8]}"
    result = {
        "job_id": jid,
        "endpoint": "codon_optimize",
        "organism": req.organism,
        "engine": engine,
        "amplitude": round(amp, 6),
        "original_sequence": original_seq,
        "optimized_sequence": optimized_seq,
        "n_codons": n_codons,
        "n_swapped": opt["n_swapped"],
        "swap_rate": round(opt["n_swapped"] / n_codons, 4),
        "cai_original": round(cai_orig, 4),
        "cai_optimized": round(cai_opt, 4),
        "cai_improvement": round(cai_opt - cai_orig, 4),
        "final_score": final_score,
        "gc_original": round(_gc_content(original_seq), 4),
        "gc_optimized": round(_gc_content(optimized_seq), 4),
    }
    _fifo_set(jid, result)
    await _persist_genomics_history(
        request, operation="codon_optimize", label=f"{req.organism}: {dna[:20]}…",
        params=req.model_dump(exclude_none=True), result=result,
        engine=engine, qubits=qubits, compute_ms=round((time.perf_counter() - t0) * 1000, 3),
    )
    return {"status": "ok", "job": result}


@router.post("/genomics/rna-fold")
async def rna_fold(req: RNAFoldRequest, request: Request) -> dict:
    # K-324 (19.09.2026, audit/findings/K.md K-323): see optimize_codon's
    # comment -- same fix, same reason. RNA folding cost scales with
    # sequence length, so qubits = len(sequence) directly.
    t0 = time.perf_counter()
    qubits = max(1, len(req.sequence))
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/genomics/rna-fold", tool="genomics"
    )
    rna = _dna_to_rna(req.sequence)
    _, x, y, engine = _amplitude(qubits)
    amp = _dominant(x, y)

    fold = _rna_fold_score(rna)
    confidence = round(0.5 + 0.5 * amp, 4)

    jid = f"gen-rf-{uuid.uuid4().hex[:8]}"
    result = {
        "job_id": jid,
        "endpoint": "rna_fold",
        "engine": engine,
        "amplitude": round(amp, 6),
        "rna_sequence": rna,
        "length": fold["length"],
        "delta_g_kcal_mol": fold["delta_g_kcal_mol"],
        "gc_content": fold["gc_content"],
        "stacking_energy": fold["stacking_energy"],
        "predicted_stem_loops": fold["predicted_stem_loops"],
        "folding_stability": fold["folding_stability"],
        "prediction_confidence": confidence,
    }
    _fifo_set(jid, result)
    await _persist_genomics_history(
        request, operation="rna_fold", label=f"{req.sequence[:20]}…",
        params=req.model_dump(exclude_none=True), result=result,
        engine=engine, qubits=qubits, compute_ms=round((time.perf_counter() - t0) * 1000, 3),
    )
    return {"status": "ok", "job": result}


@router.post("/genomics/crispr-screen")
async def crispr_screen(req: CRISPRRequest, request: Request) -> dict:
    # K-324 (19.09.2026, audit/findings/K.md K-323): see optimize_codon's
    # comment -- same fix, same reason. PAM search + guide scoring cost
    # scales with the target sequence length, so qubits = len(target_sequence).
    t0 = time.perf_counter()
    qubits = max(1, len(req.target_sequence))
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/genomics/crispr-screen", tool="genomics"
    )
    seq = req.target_sequence
    pam_positions = _find_pam_sites(seq, req.pam)
    _, x, y, engine = _amplitude(qubits)
    amp = _dominant(x, y)

    guides = []
    for pos in pam_positions:
        guide_dna = seq[pos:pos + 20]
        if len(guide_dna) < 20:
            continue
        scored = _score_guide(guide_dna)
        scored["on_target_score"] = round(min(1.0, scored["on_target_score"] * (0.85 + 0.15 * amp)), 3)
        scored["position"] = pos
        scored["pam_site"] = seq[pos + 20:pos + 23] if pos + 23 <= len(seq) else seq[pos + 20:]
        guides.append(scored)

    guides.sort(key=lambda g: (-g["on_target_score"], g["off_target_risk"]))
    top = guides[:req.top_n]

    jid = f"gen-cr-{uuid.uuid4().hex[:8]}"
    result = {
        "job_id": jid,
        "endpoint": "crispr_screen",
        "pam": req.pam,
        "engine": engine,
        "amplitude": round(amp, 6),
        "target_length": len(seq),
        "n_pam_sites": len(pam_positions),
        "n_guides_scored": len(guides),
        "top_guides": top,
        "best_guide": top[0] if top else None,
        "high_efficiency_count": sum(1 for g in guides if g["efficiency_class"] == "HIGH"),
    }
    _fifo_set(jid, result)
    await _persist_genomics_history(
        request, operation="crispr_screen", label=f"{req.pam}: {seq[:20]}…",
        params=req.model_dump(exclude_none=True), result=result,
        engine=engine, qubits=qubits, compute_ms=round((time.perf_counter() - t0) * 1000, 3),
    )
    return {"status": "ok", "job": result}


@router.post("/genomics/analyze")
async def analyze_sequence(req: SequenceAnalysisRequest, request: Request) -> dict:
    # K-324 (19.09.2026, audit/findings/K.md K-323): see optimize_codon's
    # comment -- same fix, same reason. Analysis cost scales with sequence
    # length, so qubits = len(sequence) directly.
    t0 = time.perf_counter()
    qubits = max(1, len(req.sequence.strip()))
    await _check_domain_license_or_credit(
        request, qubits, endpoint="/genomics/analyze", tool="genomics"
    )
    seq = req.sequence.strip()
    seq_type = _detect_sequence_type(seq)
    _, x, y, engine = _amplitude(qubits)
    amp = _dominant(x, y)

    analysis: Dict[str, Any] = {
        "sequence_type": seq_type,
        "length": len(seq),
        "engine": engine,
        "amplitude": round(amp, 6),
    }

    if seq_type in ("DNA", "RNA"):
        dna = _normalize_dna(seq)
        analysis["gc_content"] = round(_gc_content(dna), 4)
        analysis["molecular_weight_da"] = round(
            sum({"A": 313.2, "T": 304.2, "G": 329.2, "C": 289.2}.get(b, 308.9) for b in dna) - 61.0, 1
        )
        if seq_type == "DNA":
            analysis["cpg_islands"] = _cpg_islands(dna)
            orfs = _analyze_orfs(dna)
            analysis["orfs_found"] = len(orfs)
            analysis["longest_orf_aa"] = orfs[0]["length_aa"] if orfs else 0
            analysis["orfs"] = orfs[:5]
            codons = [dna[i:i + 3] for i in range(0, len(dna) - len(dna) % 3, 3)]
            analysis["codon_adaptation"] = {
                org: round(_compute_cai(codons, tbl), 4)
                for org, tbl in _CODON_TABLES.items()
            }
        else:
            rna = _dna_to_rna(dna)
            fold = _rna_fold_score(rna)
            analysis["delta_g_kcal_mol"] = fold["delta_g_kcal_mol"]
            analysis["predicted_stem_loops"] = fold["predicted_stem_loops"]
            analysis["folding_stability"] = fold["folding_stability"]

    elif seq_type == "protein":
        aa_weights = {
            "G": 57.05, "A": 71.08, "V": 99.13, "L": 113.16, "I": 113.16,
            "P": 97.12, "F": 147.18, "W": 186.21, "M": 131.20, "S": 87.08,
            "T": 101.10, "C": 103.14, "Y": 163.18, "H": 137.14, "D": 115.09,
            "E": 129.12, "N": 114.10, "Q": 128.13, "K": 128.17, "R": 156.19,
        }
        s = seq.upper()
        mw = sum(aa_weights.get(aa, 111.1) for aa in s if aa not in "* ") + 18.02
        analysis["molecular_weight_da"] = round(mw, 1)
        analysis["n_residues"] = sum(1 for aa in s if aa not in "* ")
        aa_count: Dict[str, int] = {}
        for aa in s:
            if aa not in "* ":
                aa_count[aa] = aa_count.get(aa, 0) + 1
        analysis["aa_composition"] = aa_count

    jid = f"gen-an-{uuid.uuid4().hex[:8]}"
    result = {"job_id": jid, "endpoint": "sequence_analyze", **analysis}
    _fifo_set(jid, result)
    await _persist_genomics_history(
        request, operation="sequence_analyze", label=f"{seq_type}: {seq[:20]}…",
        params=req.model_dump(exclude_none=True), result=result,
        engine=engine, qubits=qubits, compute_ms=round((time.perf_counter() - t0) * 1000, 3),
    )
    return {"status": "ok", "job": result}


@router.get("/genomics/organisms")
async def list_organisms() -> dict:
    return {
        "organisms": [
            {"id": "ecoli",  "name": "E. coli K-12",  "use_case": "Експресія бактеріальних білків"},
            {"id": "human",  "name": "Homo sapiens",   "use_case": "Ссавцеві/терапевтичні білки"},
            {"id": "yeast",  "name": "S. cerevisiae",  "use_case": "Еукаріотичні системи експресії"},
        ],
        "pam_options": [
            {"pam": "NGG",    "cas": "SpCas9",   "note": "Найпоширеніший (~1 сайт / 8 нт)"},
            {"pam": "NAG",    "cas": "SpCas9",   "note": "Варіант нижчої ефективності"},
            {"pam": "NGA",    "cas": "SpRY",     "note": "Практично без обмежень PAM"},
            {"pam": "NNGRRT", "cas": "SaCas9",   "note": "Менший Cas9, доставка AAV"},
            {"pam": "TTTN",   "cas": "AsCas12a", "note": "AT-збагачений PAM, AT-збагачені геноми"},
        ],
    }


@router.get("/genomics/job/{job_id}")
async def get_job(job_id: str) -> dict:
    if job_id not in _job_store:
        raise HTTPException(status_code=404, detail=f"завдання '{job_id}' не знайдено")
    return {"status": "ok", "job": _job_store[job_id]}
