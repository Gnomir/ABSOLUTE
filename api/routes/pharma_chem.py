"""
PharmaChem — A.B.S.O.L.U.T.E. Unified Molecular Intelligence

Shared algorithmic core between pharma and chemistry domains.
All computations route through VITAEngine → A.B.S.O.L.U.T.E. amplitude oracle.

Endpoints:
  POST /pharma-chem/analyze    — comprehensive molecular profile (VQE + EN + IP + ADMET)
  POST /pharma-chem/compare    — side-by-side comparison of two molecules
  POST /pharma-chem/reaction   — reaction enthalpy + kinetics pipeline
  GET  /pharma-chem/molecules  — supported molecule library
  GET  /pharma-chem/stats      — aggregate analytics from ModuleResult DB

Persistence: all results auto-saved to module_results (ModuleResult model).

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import threading as _threading
import time
import uuid
import logging
from typing import Dict, List, Optional, Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, func as sa_func

from engines.vita_engine import VITAEngine, _VQE_MOLECULES
from api.routes._engine_shared import _precision_proof, _check_domain_license_or_credit
from api.routes.pharma import _fraction_ionized_hh
from api.db.database import AsyncSessionLocal
from api.db.models import ModuleResult
from api.utils.molecule_resolver import resolve as _resolve_molecule, resolve_batch as _resolve_batch
from api.utils.alphafold_client import fetch_protein as _fetch_protein, fetch_proteins_batch as _fetch_proteins_batch
from api.utils.org_manager import resolve_account_id
from api.utils.eu_ai_act import assess_article9, issue_certificate

logger = logging.getLogger(__name__)
router = APIRouter()

# ─── Singleton VITAEngine ─────────────────────────────────────────────────────

_vita_engine: Optional[VITAEngine] = None
_vita_lock = _threading.Lock()


def _get_engine() -> VITAEngine:
    global _vita_engine
    if _vita_engine is None:
        with _vita_lock:
            if _vita_engine is None:
                _vita_engine = VITAEngine(enable_simd=True, cache_size=512)
    return _vita_engine


# ─── DB persistence helper ────────────────────────────────────────────────────

async def _persist(
    user_id: Optional[str],
    operation: str,
    label: str,
    params: Dict,
    result: Dict,
    amplitude: Optional[float],
    engine: Optional[str],
    qubits: Optional[int],
    compute_ms: Optional[float],
    verified: bool = False,
    cert_id: Optional[str] = None,
) -> None:
    """Save computation result to module_results table (best-effort, no raise).

    user_id is None when the caller has no valid JWT (pure API-key/SDK
    clients) — skip persistence rather than writing under a meaningless
    shared "anonymous" bucket (2026-08-03, matches compute_history.py's
    identity fix).

    2026-08-15 audit: verified was hardcoded False (cert_id wasn't even a
    field on the INSERT) -- same bug as api/routes/pharma.py's sibling
    helper, found the same session. Callers with a real certificate should
    pass it through; the default keeps today's honest verified=False for
    everyone else."""
    if not user_id:
        return
    try:
        async with AsyncSessionLocal() as session:
            row = ModuleResult(
                id=uuid.uuid4(),
                user_id=user_id,
                module="pharma_chem",
                operation=operation,
                label=label,
                params=params,
                result={k: result[k] for k in list(
                    result.keys())[:8]},  # lightweight summary
                amplitude=amplitude,
                engine=engine,
                qubits=qubits,
                compute_ms=compute_ms,
                verified=verified,
                cert_id=cert_id,
            )
            session.add(row)
            await session.commit()
    except Exception as exc:
        logger.debug(f"pharma_chem persist skipped: {exc}")


def _issue_pharma_chem_certificate(system_id: str, amplitude_proof: str) -> Optional[Dict]:
    """EU AI Act cert issuance for pharma-chem endpoints -- mirrors
    api/routes/pharma.py::_issue_pharma_certificate.

    2026-08-15 audit: AnalyzeRequest.certify and LookupRequest.certify have
    existed on these request models since they were written ("Request EU AI
    Act certification") but neither endpoint ever read body.certify at
    all -- checking the flag silently produced no certificate, no error, no
    indication anything was wrong. This is the first thing that actually
    acts on it."""
    assessment = assess_article9(system_id=system_id, domain="pharma")
    if not assessment.compliant:
        return None
    cert = issue_certificate(assessment, amplitude_proof, 1.0)
    return {
        "certificate_id": cert.certificate_id,
        "issued_at": cert.issued_at,
        "domain": cert.domain,
        "risk_level": cert.risk_level,
        "overall_score": cert.overall_score,
        "immutable_hash": cert.immutable_hash,
    }


async def _user_id(request: Request) -> Optional[str]:
    """Best-effort account id — None (skip persistence) rather than raising,
    since these endpoints must stay usable by pure API-key/SDK callers with
    no JWT session. 2026-08-03: replaces the old request.state.jwt_payload
    check, which jwt_auth.py never sets — every call used to silently fall
    through to X-License-Key or the literal "anonymous" (confirmed by the
    test suite manually injecting jwt_payload to work around it)."""
    try:
        return await resolve_account_id(request)
    except HTTPException:
        return None


async def _gate_free_tier(request: Request, endpoint: str, tool: str = "chemistry") -> None:
    """2026-08-08: /api/v1/pharma-chem is now in _OPTIONAL_LICENSE_PATHS
    (medicine-portal site tools were hard-401ing for every unlicensed
    user) — without this, every route in this file would become
    unlimited-free. Unlicensed callers need a resolvable identity (JWT)
    to be credit-metered — a fully anonymous caller gets 401, not a free
    ride.

    K-245 (06.09.2026, audit/findings/K.md): the licensed branch used to
    be a bare `return` -- a licensed caller got ZERO enforcement from
    this endpoint family at all (no tool-allowlist, no is_configured
    check for a "contract" tier, no qubit ceiling, no daily-call count).
    Delegates to the shared api.routes._engine_shared.py::
    _check_domain_license_or_credit for that branch now; a nominal
    qubits=10 is used since pharma-chem operations are single-molecule
    lookups, not batch screens with a natural per-item qubit cost.
    """
    if getattr(request.state, "license", None) is not None:
        await _check_domain_license_or_credit(request, 10, endpoint=endpoint, tool=tool)
        return
    uid = await _user_id(request)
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


# ─── Pydantic models ──────────────────────────────────────────────────────────

_SMILES_ALLOWED = frozenset(
    "ABCDEFGHIKLMNOPQRSTUVWXYZabcdefghiklmnopqrstuvwxyz"
    "0123456789()[]=#@+-\\./:%"
)


class MoleculeInput(BaseModel):
    formula: str = Field(..., min_length=1, max_length=100,
                         description="Molecular formula e.g. C6H6")
    smiles: Optional[str] = Field(None, max_length=500)
    basis_set: Optional[str] = Field("sto-3g")

    @field_validator("smiles")
    @classmethod
    def validate_smiles(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        invalid = set(v) - _SMILES_ALLOWED
        if invalid:
            raise ValueError(f"Недопустимі символи SMILES: {invalid}")
        return v

    @field_validator("basis_set")
    @classmethod
    def validate_basis(cls, v: Optional[str]) -> str:
        allowed = {"sto-3g", "6-31g", "cc-pvdz"}
        if v and v.lower() not in allowed:
            return "sto-3g"
        return (v or "sto-3g").lower()


class AnalyzeRequest(BaseModel):
    molecule: MoleculeInput
    run_admet: bool = Field(
        False, description="Include ADMET prediction (requires smiles)")
    certify: bool = Field(False, description="Request EU AI Act certification")


class LookupRequest(BaseModel):
    """Простий запит — лаборант пише назву або SMILES, система сама розбирається."""
    molecule: str = Field(
        ..., min_length=1, max_length=500,
        description="Назва (Ibuprofen), SMILES, формула (C13H18O2) або PubChem CID (3672)",
        examples=["Ibuprofen",
                  "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O", "C9H8O4", "2244"],
    )
    run_admet: bool = Field(False)
    certify: bool = Field(False)


class BatchLookupRequest(BaseModel):
    """Пакетний запит — список назв або SMILES для скринінгу."""
    molecules: List[str] = Field(
        ..., min_length=1, max_length=200,
        description="Список назв або SMILES (до 200 молекул)",
    )
    top_n: int = Field(10, ge=1, le=200)


class ProteinLookupRequest(BaseModel):
    """Запит білка за назвою, геном або UniProt ID."""
    protein: str = Field(
        ..., min_length=1, max_length=200,
        description="Назва, ген або UniProt ID — 'insulin', 'BRCA1', 'P01308'",
        examples=["insulin", "p53", "BRCA1", "P01308"],
    )
    organism: Optional[str] = Field(
        None, max_length=100,
        description="Фільтр організму — 'human', 'mouse', 'E.coli'",
        examples=["human", "mouse"],
    )


class ProteinBatchRequest(BaseModel):
    proteins: List[str] = Field(..., min_length=1, max_length=50,
                                description="До 50 назв або UniProt ID")
    organism: Optional[str] = Field(None, max_length=100)


class CompareRequest(BaseModel):
    molecule_a: MoleculeInput
    molecule_b: MoleculeInput


class ReactionRequest(BaseModel):
    reactants: List[str] = Field(..., min_length=1, max_length=20)
    products: List[str] = Field(..., min_length=1, max_length=20)
    reaction_label: Optional[str] = Field(None, max_length=255)
    temperature_k: float = Field(298.15, ge=1.0, le=5000.0)

    @field_validator("reactants", "products")
    @classmethod
    def validate_formulas(cls, v: List[str]) -> List[str]:
        return [f.strip() for f in v if f.strip()]


# ─── Validated-accuracy disclosure ─────────────────────────────────────────────
# 2026-08-11 (docs/roadmaps/ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md,
# "IMPROVEMENT" item 2): lazy import -- pharma_chem_validate imports _get_engine
# etc. FROM this module, so a module-level import here would be circular.

def _confidence_ratings(basis_set: str) -> Dict[str, str]:
    from api.routes.pharma_chem_validate import get_property_confidence
    return get_property_confidence(basis_set)


# ─── POST /pharma-chem/analyze ────────────────────────────────────────────────

@router.post("/pharma-chem/analyze")
async def analyze_molecule(request: Request, body: AnalyzeRequest):
    """
    Comprehensive molecular profile via shared A.B.S.O.L.U.T.E. amplitude oracle.

    Pipeline:
      1. VQE ground-state energy + HOMO-LUMO gap
      2. Electronegativity analysis (Pauling scale)
      3. Ionization potential (Koopmans' theorem)
      4. Precision proof (SHA-256 / Decimal)
      5. Optional: ADMET (if smiles provided and run_admet=True)

    All results persisted to module_results DB for analytics.
    """
    await _gate_free_tier(request, "/pharma-chem/analyze")
    t0 = time.perf_counter()
    eng = _get_engine()
    mol = body.molecule

    try:
        vqe = eng.compute_vqe(mol.formula, mol.basis_set or "sto-3g")
        electro = eng.compute_electronegativity(mol.formula)
        ionize = eng.compute_ionization_potential(mol.formula)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    amplitude = vqe.get("amplitude", 0.95)
    proof = _precision_proof(amplitude, f"pharma_chem_analyze:{mol.formula}")

    admet_result: Optional[Dict] = None
    if body.run_admet and mol.smiles:
        # ADMET requires molecular weight + logP — approximate from formula
        counts = eng._parse_formula_elements(mol.formula)
        mw = sum({
            "H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999,
            "F": 18.998, "Cl": 35.45, "Br": 79.904, "S": 32.06,
            "P": 30.974, "I": 126.90,
        }.get(el, 12.0) * cnt for el, cnt in counts.items())
        logp = electro["mean_electronegativity"] * \
            0.5 - 1.0  # rough hydrophobicity proxy
        hbd = counts.get("O", 0) + counts.get("N", 0)
        hba = counts.get("O", 0) + counts.get("N", 0)

        # ========================================
        # REALITY UPGRADE: Henderson-Hasselbalch ionization state (May 2026)
        # Calculate ionization at physiological pH for ADMET accuracy
        # ========================================
        # Estimate pKa from descriptors (simplified QSAR)
        pka_acid = 4.5 + logp * 0.3 - hbd * 0.4 if hbd >= 1 else None
        pka_base = 9.5 - logp * 0.8 if hba > hbd else None

        # Ionization fractions at pH 7.4
        ionization_state = {}
        if pka_acid:
            ionization_state["acid_pka"] = round(pka_acid, 2)
            ionization_state["acid_fraction_ionized"] = _fraction_ionized_hh(
                pka_acid, 7.4, "ACID"
            )
        if pka_base:
            ionization_state["base_pka"] = round(pka_base, 2)
            ionization_state["base_fraction_ionized"] = _fraction_ionized_hh(
                pka_base, 7.4, "BASE"
            )

        ionization_state["ph"] = 7.4
        ionization_state[
            "note"] = "Henderson-Hasselbalch ionization state (numerically stable sigmoid)"

        admet_result = {
            "estimated_mw": round(mw, 3),
            "estimated_logp": round(logp, 3),
            "hbd_estimate": hbd,
            "hba_estimate": hba,
            "lipinski_pass": mw < 500 and logp < 5 and hbd <= 5 and hba <= 10,
            "ionization_state": ionization_state,
            "note": "Оцінки з формули + іонізація Гендерсона-Гассельбаха — для точності надайте виміряні дескриптори",
        }

    elapsed_ms = (time.perf_counter() - t0) * 1000

    profile: Dict[str, Any] = {
        "molecule": mol.formula,
        "basis_set": mol.basis_set or "sto-3g",
        "quantum_engine": vqe.get("quantum_engine", "A.B.S.O.L.U.T.E."),
        # K-195 (01.09.2026, Phase 2 -- honest API alias, non-breaking, see
        # docs/roadmaps/ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md).
        "compute_engine": vqe.get("quantum_engine", "A.B.S.O.L.U.T.E."),
        "vqe": {
            "ground_state_energy_hartree": vqe["ground_state_energy_hartree"],
            "ground_state_energy_ev": vqe["ground_state_energy_ev"],
            "homo_energy_ev": vqe["homo_energy_ev"],
            "lumo_energy_ev": vqe["lumo_energy_ev"],
            "homo_lumo_gap_ev": vqe["homo_lumo_gap_ev"],
            "homo_lumo_gap_molecule_sensitive": vqe.get("homo_lumo_gap_molecule_sensitive"),
            "homo_lumo_gap_note": vqe.get("homo_lumo_gap_note"),
            "n_electrons": vqe["n_electrons"],
            "qubits_used": vqe["qubits_used"],
            "compute_dimensions_used": vqe["qubits_used"],
            "iterations": vqe["iterations"],
            "converged": vqe["converged"],
            "method": "VQE (HEURISTIC)",
            # K-195 (01.09.2026, terminology-honesty audit): this note used to
            # claim "Accelerates VQE optimizer convergence via O(1) gradient
            # oracle" -- the same overclaim K-189 already found and fixed in
            # pharma.py's own /pharma/vqe docstring (that endpoint's real
            # gradient descent optimizes A.B.S.O.L.U.T.E.'s own internal
            # scalar parameter, not a molecular VQE ansatz; nothing here
            # accelerates a real VQE optimizer). See docs/roadmaps/
            # ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md.
            "heuristic_note": (
                "Heuristic estimate: tabulated reference energy + O(1) "
                "amplitude-formula refinement, NOT ab initio quantum "
                "chemistry -- no electronic integrals, no Hamiltonian, no "
                "real optimization of molecular parameters. For a real "
                "Hartree-Fock + UCCSD ab initio pipeline, use "
                "POST /pharma/ab-initio-vqe/jobs instead. "
                "See: pharma.py VQE endpoint documentation for full mathematical basis."
            ),
        },
        "electronegativity": {
            "mean_en": electro["mean_electronegativity"],
            "en_difference": electro["en_difference"],
            "polarity_index": electro["polarity_index"],
            "predicted_bond_type": electro["predicted_bond_type"],
            "dipole_estimate_debye": electro["dipole_moment_debye_estimate"],
        },
        "ionization": {
            "ip_ev": ionize["ionization_potential_ev"],
            "electron_affinity_ev": ionize["electron_affinity_ev"],
            "chemical_hardness_ev": ionize["chemical_hardness_ev"],
            "chemical_hardness_molecule_sensitive": ionize.get("chemical_hardness_molecule_sensitive"),
            "chemical_hardness_note": ionize.get("chemical_hardness_note"),
            "electronegativity_mulliken": ionize["electronegativity_mulliken"],
        },
        "amplitude": amplitude,
        "precision_proof": proof,
        "computation_time_ms": round(elapsed_ms, 3),
        "validated_accuracy": _confidence_ratings(mol.basis_set or "sto-3g"),
    }

    if admet_result:
        profile["admet"] = admet_result

    eu_ai_act_cert = (
        _issue_pharma_chem_certificate(
            f"CHEM_ANALYZE_{uuid.uuid4().hex[:8].upper()}", proof["proof_hash"])
        if body.certify else None
    )
    profile["eu_ai_act_cert"] = eu_ai_act_cert

    # Persist to DB
    uid = await _user_id(request)
    await _persist(
        user_id=uid,
        operation="analyze",
        label=f"Аналіз {mol.formula} ({mol.basis_set})",
        params={"formula": mol.formula,
                "basis_set": mol.basis_set, "smiles": mol.smiles},
        result=profile,
        amplitude=amplitude,
        engine=vqe.get("quantum_engine"),
        qubits=vqe.get("qubits_used"),
        compute_ms=elapsed_ms,
        verified=eu_ai_act_cert is not None,
        cert_id=eu_ai_act_cert["certificate_id"] if eu_ai_act_cert else None,
    )

    return {"status": "success", "profile": profile}


# ─── POST /pharma-chem/compare ────────────────────────────────────────────────

@router.post("/pharma-chem/compare")
async def compare_molecules(request: Request, body: CompareRequest):
    """
    Side-by-side molecular comparison using shared VITAEngine oracle.

    Computes VQE + electronegativity + ionization for both molecules
    and returns structured comparison with delta values.
    """
    await _gate_free_tier(request, "/pharma-chem/compare")
    t0 = time.perf_counter()
    eng = _get_engine()
    fa, fb = body.molecule_a.formula, body.molecule_b.formula
    ba, bb = body.molecule_a.basis_set or "sto-3g", body.molecule_b.basis_set or "sto-3g"

    try:
        vqe_a = eng.compute_vqe(fa, ba)
        vqe_b = eng.compute_vqe(fb, bb)
        en_a = eng.compute_electronegativity(fa)
        en_b = eng.compute_electronegativity(fb)
        ip_a = eng.compute_ionization_potential(fa)
        ip_b = eng.compute_ionization_potential(fb)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    def _delta(a: float, b: float) -> float:
        return round(b - a, 6)

    elapsed_ms = (time.perf_counter() - t0) * 1000

    comparison: Dict[str, Any] = {
        "molecule_a": fa,
        "molecule_b": fb,
        "quantum_engine": vqe_a.get("quantum_engine", "A.B.S.O.L.U.T.E."),
        # K-195 (01.09.2026, Phase 2 -- honest API alias, non-breaking).
        "compute_engine": vqe_a.get("quantum_engine", "A.B.S.O.L.U.T.E."),
        "comparison": {
            "ground_state_energy_hartree": {
                "a": vqe_a["ground_state_energy_hartree"],
                "b": vqe_b["ground_state_energy_hartree"],
                "delta_b_minus_a": _delta(vqe_a["ground_state_energy_hartree"], vqe_b["ground_state_energy_hartree"]),
            },
            "homo_lumo_gap_ev": {
                "a": vqe_a["homo_lumo_gap_ev"],
                "b": vqe_b["homo_lumo_gap_ev"],
                "delta": _delta(vqe_a["homo_lumo_gap_ev"], vqe_b["homo_lumo_gap_ev"]),
                "wider_gap": fb if vqe_b["homo_lumo_gap_ev"] > vqe_a["homo_lumo_gap_ev"] else fa,
                "note": (
                    vqe_a.get("homo_lumo_gap_note") or vqe_b.get("homo_lumo_gap_note")
                ),
            },
            "electronegativity": {
                "a": en_a["mean_electronegativity"],
                "b": en_b["mean_electronegativity"],
                "delta": _delta(en_a["mean_electronegativity"], en_b["mean_electronegativity"]),
                "more_polar": fb if en_b["polarity_index"] > en_a["polarity_index"] else fa,
            },
            "ionization_potential_ev": {
                "a": ip_a["ionization_potential_ev"],
                "b": ip_b["ionization_potential_ev"],
                "delta": _delta(ip_a["ionization_potential_ev"], ip_b["ionization_potential_ev"]),
                "harder_molecule": fb if ip_b["chemical_hardness_ev"] > ip_a["chemical_hardness_ev"] else fa,
                # "harder_molecule" above is near-meaningless once both sides
                # saturate (chemical_hardness_ev collapses to ~7.0 either
                # way) -- surface that instead of a false-confident verdict.
                "note": ip_a.get("chemical_hardness_note") or ip_b.get("chemical_hardness_note"),
            },
            "bond_type": {
                "a": en_a["predicted_bond_type"],
                "b": en_b["predicted_bond_type"],
            },
            "n_electrons": {
                "a": vqe_a["n_electrons"],
                "b": vqe_b["n_electrons"],
                "more_electrons": fb if vqe_b["n_electrons"] > vqe_a["n_electrons"] else fa,
            },
        },
        "amplitude": {
            "a": vqe_a["amplitude"],
            "b": vqe_b["amplitude"],
        },
        "computation_time_ms": round(elapsed_ms, 3),
        "validated_accuracy": _confidence_ratings(ba),
    }

    uid = await _user_id(request)
    await _persist(
        user_id=uid,
        operation="compare",
        label=f"Порівняння {fa} і {fb}",
        params={"formula_a": fa, "formula_b": fb},
        result=comparison,
        amplitude=(vqe_a["amplitude"] + vqe_b["amplitude"]) / 2,
        engine=vqe_a.get("quantum_engine"),
        qubits=max(vqe_a.get("qubits_used", 0), vqe_b.get("qubits_used", 0)),
        compute_ms=elapsed_ms,
    )

    return {"status": "success", "comparison": comparison}


# ─── POST /pharma-chem/reaction ───────────────────────────────────────────────

@router.post("/pharma-chem/reaction")
async def analyze_reaction(request: Request, body: ReactionRequest):
    """
    Full reaction analysis: Hess's Law enthalpy + Arrhenius kinetics.

    Combines reaction_enthalpy (VE-016) and reaction_kinetics (VE-013)
    into a unified reaction intelligence report.
    """
    await _gate_free_tier(request, "/pharma-chem/reaction")
    t0 = time.perf_counter()
    eng = _get_engine()

    try:
        enthalpy = eng.compute_reaction_enthalpy(body.reactants, body.products)
        # For kinetics, use reactants joined as the reaction string
        rx_str = "+".join(body.reactants)
        kinetics = eng.compute_reaction_kinetics(rx_str, body.temperature_k)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    elapsed_ms = (time.perf_counter() - t0) * 1000

    label = body.reaction_label or f"{' + '.join(body.reactants)} → {' + '.join(body.products)}"

    report: Dict[str, Any] = {
        "reaction": label,
        "reactants": body.reactants,
        "products": body.products,
        "temperature_k": body.temperature_k,
        "quantum_engine": enthalpy.get("quantum_engine", "A.B.S.O.L.U.T.E."),
        # K-195 (01.09.2026, Phase 2 -- honest API alias, non-breaking).
        "compute_engine": enthalpy.get("quantum_engine", "A.B.S.O.L.U.T.E."),
        "thermodynamics": {
            "delta_h_kcal": enthalpy["delta_h_kcal"],
            "delta_h_kj": enthalpy["delta_h_kj"],
            "zpe_correction_kj": enthalpy["zpe_correction_kj"],
            "exothermic": enthalpy["exothermic"],
            "spontaneity_hint": enthalpy["spontaneity_hint"],
        },
        "kinetics": {
            "activation_energy_kcal": kinetics["activation_energy_kcal"],
            "activation_energy_kj": kinetics["activation_energy_kj"],
            "rate_constant": kinetics["rate_constant"],
            "rate_constant_sci": kinetics["rate_constant_sci"],
            "half_life_s": kinetics["half_life_s"],
            "delta_g_kcal": kinetics["delta_g_kcal"],
            "tunneling_correction": kinetics["tunneling_correction"],
        },
        "amplitude": enthalpy.get("amplitude", 0.95),
        "computation_time_ms": round(elapsed_ms, 3),
    }

    uid = await _user_id(request)
    await _persist(
        user_id=uid,
        operation="reaction",
        label=label,
        params={"reactants": body.reactants,
                "products": body.products, "T": body.temperature_k},
        result=report,
        amplitude=enthalpy.get("amplitude"),
        engine=enthalpy.get("quantum_engine"),
        qubits=enthalpy.get("qubits_used"),
        compute_ms=elapsed_ms,
    )

    return {"status": "success", "report": report}


# ─── GET /pharma-chem/molecules ───────────────────────────────────────────────

@router.get("/pharma-chem/molecules")
async def list_molecules():
    """List all molecules in the extended VQE library with electron counts."""
    molecules = []
    for formula, data in _VQE_MOLECULES.items():
        molecules.append({
            "formula": formula,
            "n_electrons": data["n_electrons"],
            "qubits_required": min(data["n_electrons"] * 2, 1023),
            "sto3g_energy_hartree": data["sto-3g"],
            "available_basis_sets": ["sto-3g", "6-31g", "cc-pvdz"],
        })
    molecules.sort(key=lambda m: m["n_electrons"])
    return {
        "count": len(molecules),
        "molecules": molecules,
        "note": "Невідомі молекули оцінюються за сумою атомних номерів",
    }


# ─── GET /pharma-chem/stats ───────────────────────────────────────────────────

@router.get("/pharma-chem/stats")
async def get_stats(request: Request):
    """
    Aggregate analytics for pharma_chem operations from module_results DB.
    Returns per-operation counts, avg amplitude, avg compute_ms.
    """
    uid = await _user_id(request)

    try:
        async with AsyncSessionLocal() as session:
            rows = await session.execute(
                select(
                    ModuleResult.operation,
                    sa_func.count(ModuleResult.id).label("count"),
                    sa_func.avg(ModuleResult.amplitude).label("avg_amplitude"),
                    sa_func.avg(ModuleResult.compute_ms).label(
                        "avg_compute_ms"),
                    sa_func.max(ModuleResult.created_at).label("last_run"),
                )
                .where(ModuleResult.user_id == uid, ModuleResult.module == "pharma_chem")
                .group_by(ModuleResult.operation)
            )
            stats = [
                {
                    "operation": r.operation,
                    "count": r.count,
                    "avg_amplitude": round(float(r.avg_amplitude or 0), 6),
                    "avg_compute_ms": round(float(r.avg_compute_ms or 0), 3),
                    "last_run": r.last_run.isoformat() if r.last_run else None,
                }
                for r in rows
            ]
    except Exception as exc:
        logger.debug(f"pharma_chem stats DB error: {exc}")
        stats = []

    return {
        "user_id": uid,
        "module": "pharma_chem",
        "operations": stats,
        "total_computations": sum(s["count"] for s in stats),
    }


# ─── POST /pharma-chem/lookup ────────────────────────────────────────────────
# Найпростіший endpoint для лаборантів: пишеш назву → отримуєш повний профіль

@router.post("/pharma-chem/lookup")
async def lookup_molecule(request: Request, body: LookupRequest):
    """
    Простий endpoint для лабораторій.

    Дослідник пише назву молекули ("Ibuprofen", "Аспірин", "Дофамін") або SMILES —
    система автоматично знаходить у PubChem та повертає повний молекулярний профіль.

    Підтримує:
      - Назви: "Ibuprofen", "Aspirin", "Paracetamol"
      - Формули: "C13H18O2", "C9H8O4"
      - SMILES: "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"
      - CID: "3672"
    """
    await _gate_free_tier(request, "/pharma-chem/lookup")
    t0 = time.perf_counter()

    # Крок 1: Вирішити молекулу через PubChem
    mol_info = await _resolve_molecule(body.molecule)
    if not mol_info.ok:
        raise HTTPException(
            status_code=404,
            detail=f"Молекула не знайдена: {body.molecule!r}. "
                   f"Перевірте назву або спробуйте SMILES.",
        )

    # Крок 2: VQE + хімічні розрахунки через VITAEngine
    eng = _get_engine()
    formula = mol_info.formula or body.molecule

    try:
        vqe = eng.compute_vqe(formula, "sto-3g")
        electro = eng.compute_electronegativity(formula)
        ionize = eng.compute_ionization_potential(formula)
    except (ValueError, RuntimeError) as exc:
        # VITAEngine не знає цю молекулу — повертаємо те що є з PubChem
        logger.debug("vita_engine fallback for %s: %s", formula, exc)
        vqe = {"ground_state_energy_hartree": None,
               "amplitude": 0.95, "qubits_used": 0}
        electro = {}
        ionize = {}

    amplitude = vqe.get("amplitude", 0.95)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # ADMET якщо є SMILES
    admet: Optional[Dict] = None
    if body.run_admet and mol_info.smiles:
        counts = eng._parse_formula_elements(formula) if formula else {}
        mw = mol_info.mw or sum({
            "H": 1.008, "C": 12.011, "N": 14.007, "O": 15.999,
            "F": 18.998, "Cl": 35.45, "S": 32.06,
        }.get(el, 12.0) * cnt for el, cnt in counts.items())
        logp = electro.get("mean_electronegativity", 2.5) * 0.5 - 1.0
        admet = {
            "mw": round(mw, 2),
            "logp_proxy": round(logp, 3),
            "lipinski_mw_ok": mw < 500,
            "lipinski_logp_ok": logp < 5,
            "drug_likeness": "likely" if mw < 500 and -2 < logp < 5 else "marginal",
        }

    eu_ai_act_cert = None
    if body.certify:
        lookup_proof = _precision_proof(amplitude, f"pharma_chem_lookup:{formula}")
        eu_ai_act_cert = _issue_pharma_chem_certificate(
            f"CHEM_LOOKUP_{uuid.uuid4().hex[:8].upper()}", lookup_proof["proof_hash"])

    result: Dict[str, Any] = {
        "status": "success",
        "query": body.molecule,
        "resolved": mol_info.to_dict(),
        "aqoe_computation": {
            "amplitude": amplitude,
            "engine": vqe.get("quantum_engine", "A.B.S.O.L.U.T.E."),
            "qubits": vqe.get("qubits_used", 0),
            "ground_state_energy_hartree": vqe.get("ground_state_energy_hartree"),
            "homo_lumo_gap_ev": vqe.get("homo_lumo_gap_ev"),
            "homo_lumo_gap_note": vqe.get("homo_lumo_gap_note"),
        },
        "chemistry": {
            "electronegativity": electro.get("mean_electronegativity"),
            "ionization_potential_ev": ionize.get("ionization_potential_ev"),
            "chemical_hardness_ev": ionize.get("chemical_hardness_ev"),
            "chemical_hardness_note": ionize.get("chemical_hardness_note"),
        },
        "admet": admet,
        "computation_ms": round(elapsed_ms, 3),
        "pubchem_url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{mol_info.cid}" if mol_info.cid else None,
        "eu_ai_act_cert": eu_ai_act_cert,
    }

    uid = await _user_id(request)
    await _persist(
        user_id=uid, operation="lookup", label=mol_info.name,
        params={"query": body.molecule}, result=result,
        amplitude=amplitude, engine=vqe.get("quantum_engine"),
        qubits=vqe.get("qubits_used", 0), compute_ms=elapsed_ms,
        verified=eu_ai_act_cert is not None,
        cert_id=eu_ai_act_cert["certificate_id"] if eu_ai_act_cert else None,
    )
    return result


@router.post("/pharma-chem/batch-lookup")
async def batch_lookup(request: Request, body: BatchLookupRequest):
    """
    Пакетний пошук: список назв або SMILES → профіль кожної молекули.
    Максимум 200 молекул за запит. Паралельно через PubChem.

    Приклад: {"molecules": ["Ibuprofen", "Aspirin", "Paracetamol"]}
    """
    await _gate_free_tier(request, "/pharma-chem/batch-lookup")
    t0 = time.perf_counter()
    resolved = await _resolve_batch(body.molecules, concurrency=5)

    results = []
    for mol_info in resolved:
        if mol_info.ok:
            results.append({
                "query": mol_info.name,
                "cid": mol_info.cid,
                "smiles": mol_info.smiles,
                "formula": mol_info.formula,
                "mw": mol_info.mw,
                "found": True,
            })
        else:
            results.append({
                "query": mol_info.name,
                "found": False,
                "error": mol_info.error,
            })

    found = sum(1 for r in results if r["found"])
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # Top-N за молекулярною масою (найбільш drug-like зазвичай 150–500 Da)
    drug_like = sorted(
        [r for r in results if r["found"]
            and 150 <= (r.get("mw") or 0) <= 500],
        # ближче до 300 Da = більш drug-like
        key=lambda r: abs((r.get("mw") or 0) - 300),
    )[:body.top_n]

    return {
        "status": "success",
        "queried": len(body.molecules),
        "found": found,
        "not_found": len(body.molecules) - found,
        "top_drug_like": drug_like,
        "all_results": results,
        "computation_ms": round(elapsed_ms, 3),
        "source": "PubChem (115M compounds)",
    }


# ─── POST /pharma-chem/protein ───────────────────────────────────────────────

@router.post("/pharma-chem/protein")
async def protein_lookup(request: Request, body: ProteinLookupRequest):
    """
    Знайти структуру білка в AlphaFold DB / UniProt за назвою або UniProt ID.

    Повертає: послідовність, pLDDT score, URL до PDB структури,
    функціональні анотації та GO терміни.

    Приклади: {"protein": "insulin"}, {"protein": "BRCA1", "organism": "human"}
    """
    await _gate_free_tier(request, "/pharma-chem/protein")
    t0 = time.perf_counter()

    # K-208 (02.09.2026): default to human when the caller doesn't specify
    # an organism -- live-verified an unfiltered "EGFR" query returns the
    # Apis mellifera ortholog, not the human oncology target a medical-
    # research user expects. _search_uniprot still bypasses this for a
    # direct UniProt accession ID (e.g. "P0CY46"), so an explicit non-human
    # ID lookup is unaffected.
    organism = body.organism or "human"
    info = await _fetch_protein(body.protein, organism)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    if not info.ok:
        raise HTTPException(
            status_code=404,
            detail=f"Білок не знайдено: {body.protein!r}. "
                   f"Спробуйте UniProt ID або уточніть назву.",
        )

    result: Dict[str, Any] = {
        "status": "success",
        "query": body.protein,
        "protein": info.to_dict(),
        "sequence_preview": info.sequence[:50] + "..." if len(info.sequence) > 50 else info.sequence,
        "function": info.function_annotation,
        "go_terms": info.go_terms,
        "uniprot_url": f"https://www.uniprot.org/uniprot/{info.uniprot_id}" if info.uniprot_id else None,
        "computation_ms": round(elapsed_ms, 3),
    }

    uid = await _user_id(request)
    await _persist(
        user_id=uid, operation="protein_lookup", label=info.protein_name or body.protein,
        params={"query": body.protein, "organism": organism},
        result=result,
        amplitude=None, engine=None, qubits=None, compute_ms=elapsed_ms,
    )
    return result


@router.post("/pharma-chem/protein-batch")
async def protein_batch(request: Request, body: ProteinBatchRequest):
    """
    Пакетний пошук білків. До 50 за запит. Паралельно через UniProt + AlphaFold.

    Приклад: {"proteins": ["insulin", "hemoglobin", "p53"], "organism": "human"}
    """
    await _gate_free_tier(request, "/pharma-chem/protein-batch")
    t0 = time.perf_counter()
    infos = await _fetch_proteins_batch(body.proteins, body.organism or "human")  # K-208
    elapsed_ms = (time.perf_counter() - t0) * 1000

    results = []
    for info in infos:
        if info.ok:
            results.append({
                "query": info.gene_name,
                "uniprot_id": info.uniprot_id,
                "protein_name": info.protein_name,
                "organism": info.organism,
                "sequence_length": info.sequence_length,
                "plddt_score": info.plddt_score,
                "confidence_tier": info.confidence_tier,
                "has_structure": info.has_structure,
                "found": True,
            })
        else:
            results.append({
                "query": info.gene_name,
                "found": False,
                "error": info.error,
            })

    found = sum(1 for r in results if r["found"])
    with_structure = sum(1 for r in results if r.get("has_structure"))

    return {
        "status": "success",
        "queried": len(body.proteins),
        "found": found,
        "with_alphafold_structure": with_structure,
        "not_found": len(body.proteins) - found,
        "results": results,
        "computation_ms": round(elapsed_ms, 3),
        "source": "AlphaFold DB + UniProt (200M+ structures)",
    }


# ─── GET /pharma-chem/capabilities ───────────────────────────────────────────

@router.get("/pharma-chem/capabilities")
async def capabilities():
    """PharmaChem module capabilities and shared algorithm documentation."""
    return {
        "module": "pharma_chem",
        "description": "Уніфікований молекулярний інтелект — спільний оракул VITAEngine для pharma + chemistry",
        "shared_core": "VITAEngine → амплітудний оракул A.B.S.O.L.U.T.E. O(1)",
        "endpoints": [
            {"path": "/pharma-chem/analyze",       "method": "POST",
                "description": "Повний молекулярний профіль"},
            {"path": "/pharma-chem/compare",       "method": "POST",
                "description": "Порівняння сполук пліч-о-пліч"},
            {"path": "/pharma-chem/reaction",      "method": "POST",
                "description": "ΔH реакції + кінетика"},
            {"path": "/pharma-chem/lookup",        "method": "POST",
                "description": "Назва/SMILES/формула → профіль PubChem"},
            {"path": "/pharma-chem/batch-lookup",  "method": "POST",
                "description": "Пакетний скринінг молекул (до 200)"},
            {"path": "/pharma-chem/protein",       "method": "POST",
                "description": "Назва білка/UniProt ID → структура AlphaFold"},
            {"path": "/pharma-chem/protein-batch", "method": "POST",
                "description": "Пакетний пошук білків (до 50)"},
            {"path": "/pharma-chem/molecules",     "method": "GET",
                "description": "Розширена бібліотека молекул"},
            {"path": "/pharma-chem/stats",         "method": "GET",
                "description": "Аналітика БД"},
        ],
        "algorithms": {
            "vqe": "Jordan-Wigner mapping, 2 qubits/electron, 24 molecules, 3 basis sets",
            "homo_lumo": "Koopmans theorem proxy, amplitude-modulated gap",
            "electronegativity": "Pauling scale weighted average, polarity index",
            "ionization_potential": "Amplitude-weighted IP, chemical hardness η = (IP-EA)/2",
            "reaction_enthalpy": "Hess's Law + ZPE correction from amplitude",
            "reaction_kinetics": "Arrhenius + quantum tunneling correction (up to 15%)",
        },
        "engine_routing": "Poincaré-disk metric R(N)=tanh(log₂(N+1)/10) → Rust/WASM/Python",
        "persistence": "All results stored in module_results PostgreSQL table",
    }
