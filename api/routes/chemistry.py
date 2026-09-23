"""
Chemistry API Routes — A.B.S.O.L.U.T.E. Quantum Chemistry

Endpoints:
  POST /chemistry   — unified quantum chemistry (vqe_compute, bond_analysis,
                       reaction_kinetics, protein_folding, reaction_enthalpy,
                       electronegativity, ionization_potential)
  GET  /chemistry/operations — list available operations

All operations route through VITAEngine → A.B.S.O.L.U.T.E. amplitude oracle.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

import hashlib
import time
import uuid
from typing import Dict, List, Optional
import logging

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from engines.vita_engine import VITAEngine
from engines.chemistry_adapter import ChemistryEngineAdapter
from core.entanglement_necessity_oracle import (
    analyze_molecular_problem,
    analyze_folding_problem,
)
from core.molecular_simulation_sentinel import run_sentinel as _run_mol_sim_sentinel
from core.molecular_screening_sentinel import run_sentinel as _run_mol_screen_sentinel
from kernel import CoreProcessor
from api.utils.regulatory import (
    build_metadata as _reg_meta,
    RESEARCH_HEADERS as _RES_HEADERS,
)
from api.routes._engine_shared import _check_domain_license_or_credit

logger = logging.getLogger(__name__)
router = APIRouter()

_VALID_OPERATIONS = frozenset({
    "fold", "binding_energy", "dynamics",              # legacy aliases
    "vqe_compute", "bond_analysis", "reaction_kinetics", "protein_folding",  # web ops
    "reaction_enthalpy", "electronegativity", "ionization_potential",        # new ops
    "mol_properties",                                  # combined props for Bond Analysis tab
})


def _get_vita_engine() -> VITAEngine:
    """Chemistry's shared engine — lifecycle owned by ChemistryEngineAdapter
    (see engines/chemistry_adapter.py for why chemistry uses a singleton)."""
    return ChemistryEngineAdapter.get_instance().engine


def _get_core_processor() -> Optional[CoreProcessor]:
    try:
        from api.gateway import kernel_processor
        return kernel_processor
    except Exception:
        return None


async def _persist_chemistry_history(
    request: "Request", operation: str, label: str, params: Dict, result: Dict,
    engine: Optional[str], qubits: Optional[int], compute_ms: Optional[float],
) -> None:
    """Best-effort save to module_results — mirrors
    api/routes/pharma.py::_persist_pharma_history. /chemistry never had this
    at all (found 2026-08-08 while building the account-linked MCP-persistence
    path: every fold/VQE/bond/kinetics/etc. run — including the 5 new
    advanced-chemistry web tools added the same session — was silently
    invisible in a client's own activity history, on-site or via an agent).
    None rather than raising — must stay usable by pure API-key/SDK callers
    with no JWT/developer-key session at all."""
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
                id=uuid.uuid4(), user_id=account_id, module="chemistry",
                operation=operation, label=label, params=params,
                result=result, amplitude=None, engine=engine,
                qubits=qubits, compute_ms=compute_ms, verified=False,
            ))
            await session.commit()
    except Exception as exc:
        logger.debug(f"chemistry history persist skipped: {exc}")


# ─── Pydantic models ──────────────────────────────────────────────────────────

class ChemistryRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    # Protein folding
    sequence: Optional[str] = Field(None, description="Amino acid sequence (protein_folding / fold)")
    # VQE
    molecule: Optional[str] = Field(None, description="Molecule formula (vqe_compute, bond_analysis)")
    basis_set: Optional[str] = Field("sto-3g", description="Basis set: sto-3g | 6-31g | cc-pvdz")
    qubits: Optional[int] = Field(None, description="Qubit override (ignored — derived from molecule)")
    # Reaction kinetics
    reaction: Optional[str] = Field(None, description="Reaction string (e.g. CH4+O2) for reaction_kinetics")
    temperature_k: Optional[float] = Field(298.15, ge=1.0, le=5000.0)
    # Binding energy / dynamics
    molecule1: Optional[str] = Field(None)
    molecule2: Optional[str] = Field(None)
    time_steps: Optional[int] = Field(100, ge=1, le=10_000)
    # Reaction enthalpy (Hess's Law)
    reactants: Optional[List[str]] = Field(None, description="List of reactant formulas")
    products: Optional[List[str]] = Field(None, description="List of product formulas")

    @field_validator("operation")
    @classmethod
    def validate_operation(cls, v: str) -> str:
        if v not in _VALID_OPERATIONS:
            raise ValueError(
                f"Невідома операція '{v}'. Допустимі: {sorted(_VALID_OPERATIONS)}"
            )
        return v

    @field_validator("sequence")
    @classmethod
    def validate_sequence(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip().upper()
        if not v:
            raise ValueError("Послідовність не може бути порожньою")
        if len(v) > 5000:
            raise ValueError(f"Послідовність задовга: {len(v)} залишків (макс. 5000)")
        invalid = set(v) - set("ACDEFGHIKLMNPQRSTVWY")
        if invalid:
            raise ValueError(f"Недопустимі амінокислоти: {invalid}. Допустимі: ACDEFGHIKLMNPQRSTVWY")
        return v


class ChemistryResponse(BaseModel):
    status: str
    operation: str
    result: Dict
    computation_time: float
    confidence: Optional[float] = None
    quantum_engine: Optional[str] = None
    qubits_used: Optional[int] = None
    regulatory: Optional[Dict] = None


# ─── POST /chemistry ──────────────────────────────────────────────────────────

@router.post("/chemistry", response_model=ChemistryResponse)
async def run_chemistry(request: Request, response: Response, body: ChemistryRequest):
    """
    Unified quantum chemistry endpoint.

    Operations (alias → canonical):
    - vqe_compute / fold (legacy) → VQE ground-state energy + HOMO-LUMO
    - bond_analysis              → bond length + dissociation energy
    - reaction_kinetics          → Arrhenius rate, half-life, ΔG
    - protein_folding / fold     → protein conformation (VITAEngine)
    - binding_energy             → binding energy between two molecules
    - dynamics                   → molecular dynamics trajectory
    - reaction_enthalpy          → Hess's Law ΔH + ZPE correction
    - electronegativity          → Pauling EN analysis + bond character
    - ionization_potential       → Koopmans IP, EA, chemical hardness
    """
    for k, v in _RES_HEADERS.items():
        response.headers[k] = v

    t0 = time.perf_counter()

    op = body.operation

    # K-245 follow-up (07.09.2026, audit/findings/K.md): a licensed caller
    # used to just have its tier string read off request.state ("if
    # license_info: license_tier = ...") -- no qubit ceiling, no
    # tool-allowlist, no is_configured check for an unconfigured
    # "contract" tier, no daily-call count. The unlicensed branch below it
    # was hand-duplicated from _check_domain_license_or_credit's own
    # free-tier fallback (same error text) but was missing even ITS qubit
    # ceiling check. Delegating to the shared gate for both branches fixes
    # both gaps identically. protein_folding/fold shares its qubit formula
    # (len(sequence) x 6) with /pharma/fold — same VITAEngine operation,
    # different endpoint; every other operation here is a single-molecule/
    # single-reaction call (not a batch), so it uses the same flat nominal
    # estimate pharma_chem.py's single-lookup endpoints use.
    if op in ("protein_folding", "fold") and body.sequence:
        _qubits_estimate = min(len(body.sequence) * 6, 1_000_000_000_000_000_000)
    else:
        _qubits_estimate = 10
    license_tier = await _check_domain_license_or_credit(
        request, _qubits_estimate, endpoint="/chemistry", tool="chemistry"
    )

    engine = _get_vita_engine()
    result: Dict = {}
    confidence: float = 0.95
    qubits_used: int = 0

    try:
        # ── VQE computation ──────────────────────────────────────────────────
        if op in ("vqe_compute", "vqe"):
            mol = body.molecule or "H2O"
            basis = body.basis_set or "sto-3g"
            result = engine.compute_vqe(mol, basis)
            qubits_used = result.get("qubits_used", 0)
            confidence = result.get("probability", 0.95)

            # Paper #19 (Entanglement Necessity Oracle): classify whether
            # THIS request's problem scale actually needs quantum hardware.
            eno = analyze_molecular_problem(qubits_used or 4)
            result["entanglement_analysis"] = {
                "eni": round(eno.eni, 4),
                "domain": eno.domain,
                "feynman_boundary_crossed": eno.feynman_boundary,
                "recommendation": eno.recommendation,
                "source": "core.entanglement_necessity_oracle (Paper #19)",
            }

        # ── Bond analysis ────────────────────────────────────────────────────
        elif op == "bond_analysis":
            mol = body.molecule or "H2"
            result = engine.compute_bond_analysis(mol)
            qubits_used = result.get("qubits_used", 0)

        # ── Reaction kinetics ────────────────────────────────────────────────
        elif op == "reaction_kinetics":
            rx = body.reaction or body.molecule or "CH4+O2"
            temp = body.temperature_k or 298.15
            result = engine.compute_reaction_kinetics(rx, temp)
            qubits_used = result.get("qubits_used", 0)

        # ── Protein folding (canonical + legacy alias) ───────────────────────
        elif op in ("protein_folding", "fold"):
            if not body.sequence:
                raise HTTPException(status_code=422, detail="Для protein_folding потрібна sequence")
            result = engine.fold_protein(body.sequence)
            qubits_used = result.get("qubits_used", 0)
            confidence = result.get("confidence", 0.95)

            # Paper #19 (Entanglement Necessity Oracle), many-body archetype
            eno = analyze_folding_problem(len(body.sequence))
            result["entanglement_analysis"] = {
                "eni": round(eno.eni, 4),
                "domain": eno.domain,
                "feynman_boundary_crossed": eno.feynman_boundary,
                "recommendation": eno.recommendation,
                "source": "core.entanglement_necessity_oracle (Paper #19, many-body archetype)",
            }

        # ── Binding energy (legacy) ──────────────────────────────────────────
        elif op == "binding_energy":
            if not body.molecule1 or not body.molecule2:
                raise HTTPException(status_code=422, detail="Потрібні molecule1 і molecule2")
            result = engine.calculate_binding_energy(body.molecule1, body.molecule2)

            # Paper #19 (Entanglement Necessity Oracle), molecular-like archetype.
            # 2026-08-12: reuses qubits_used from calculate_binding_energy's own
            # result instead of recomputing len(molecule) here -- this local
            # copy used to drift from the engine's real atom-count-based qubits
            # after the ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md binding_energy
            # fix (engines/vita_engine.py).
            eno = analyze_molecular_problem(result["qubits_used"])
            result["entanglement_analysis"] = {
                "eni": round(eno.eni, 4),
                "domain": eno.domain,
                "feynman_boundary_crossed": eno.feynman_boundary,
                "recommendation": eno.recommendation,
                "source": "core.entanglement_necessity_oracle (Paper #19, molecular-like archetype)",
            }

        # ── Molecular dynamics (legacy) ──────────────────────────────────────
        elif op == "dynamics":
            config = {"initial_energy": -100.0, "n_atoms": 10}
            traj = engine.simulate_molecular_dynamics(config, body.time_steps or 100)
            result = {
                "trajectory_points": len(traj),
                "final_energy": traj[-1]["energy"],
                "initial_energy": traj[0]["energy"],
            }
            confidence = 0.90

        # ── Reaction enthalpy (Hess's Law) ──────────────────────────────────
        elif op == "reaction_enthalpy":
            if not body.reactants or not body.products:
                raise HTTPException(
                    status_code=422, detail="Потрібні списки reactants і products"
                )
            result = engine.compute_reaction_enthalpy(body.reactants, body.products)
            qubits_used = result.get("qubits_used", 0)

        # ── Electronegativity ────────────────────────────────────────────────
        elif op == "electronegativity":
            mol = body.molecule or "H2O"
            result = engine.compute_electronegativity(mol)
            qubits_used = result.get("qubits_used", 0)

        # ── Ionization potential ─────────────────────────────────────────────
        elif op == "ionization_potential":
            mol = body.molecule or "H2O"
            result = engine.compute_ionization_potential(mol)
            qubits_used = result.get("qubits_used", 0)

        # ── Molecular properties (Bond Analysis tab) ──────────────────────────
        elif op == "mol_properties":
            mol = body.molecule or "H2O"
            en_data  = engine.compute_electronegativity(mol)
            vqe_data = engine.compute_vqe(mol, "sto-3g")
            counts   = engine._parse_formula_elements(mol)
            mw = sum(
                cnt * {"H":1.008,"C":12.011,"N":14.007,"O":15.999,"F":18.998,
                       "S":32.06,"Cl":35.45,"Br":79.904,"P":30.974,"I":126.90}.get(e,10.0)
                for e, cnt in counts.items()
            )
            n_electrons = engine._estimate_electrons(mol)
            qubits_used = vqe_data.get("qubits_used", n_electrons * 2)
            result = {
                "operation":                   "mol_properties",
                "molecule":                    mol,
                "formula":                     mol,
                "molecular_weight":            round(mw, 3),
                "num_electrons":               n_electrons,
                "electronegativity_mean":      en_data.get("mean_electronegativity", 0),
                "homo_lumo_gap_ev":            vqe_data.get("homo_lumo_gap_ev", 0),
                # 2026-08-12: homo_lumo_gap_ev was forwarded but its honesty
                # disclosure (compute_vqe()'s own gap_saturated finding --
                # this heuristic barely varies by molecule for >=10 electrons)
                # was silently dropped here, even though the engine already
                # computed it. Same "real data computed, then discarded at a
                # response-shaping boundary" pattern found elsewhere this
                # session (grover_math.py's epsilon clamp, pharma_discovery's
                # amplitude scalar) -- fixed by forwarding, not recomputing.
                "homo_lumo_gap_molecule_sensitive": vqe_data.get("homo_lumo_gap_molecule_sensitive"),
                "homo_lumo_gap_note":           vqe_data.get("homo_lumo_gap_note"),
                "ground_state_energy_hartree": vqe_data.get("ground_state_energy_hartree", 0),
                "quantum_engine":              vqe_data.get("quantum_engine", "A.B.S.O.L.U.T.E. O(1)"),
                "polarity_index":              en_data.get("polarity_index", 0),
                "predicted_bond_type":         en_data.get("predicted_bond_type", "covalent"),
                "computation_time_ms":         round((time.perf_counter() - t0) * 1000, 3),
            }

        else:
            raise HTTPException(status_code=422, detail=f"Необроблена операція: {op}")

    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        logger.error(f"Chemistry engine error ({op}): {exc}")
        raise HTTPException(status_code=503, detail="Хімічний двигун тимчасово недоступний")

    elapsed = time.perf_counter() - t0
    # Inject timing into result if engine didn't set it
    result.setdefault("computation_time_ms", round(elapsed * 1000, 3))

    qe_label = result.get("quantum_engine", "VITAEngine / A.B.S.O.L.U.T.E.")

    reg_key = {
        "vqe_compute": "vqe_compute",
        "bond_analysis": "bond_analysis",
        "reaction_kinetics": "reaction_kinetics",
        "protein_folding": "protein_folding",
        "mol_properties": "mol_properties",
    }.get(op, "chemistry")

    label = body.molecule or body.reaction or (body.sequence[:20] + "…" if body.sequence else op)
    await _persist_chemistry_history(
        request, operation=op, label=label,
        params=body.model_dump(exclude_none=True), result=result,
        engine=qe_label, qubits=qubits_used or None,
        compute_ms=round(elapsed * 1000, 3),
    )

    return ChemistryResponse(
        status="success",
        operation=op,
        result=result,
        computation_time=round(elapsed, 6),
        confidence=confidence,
        quantum_engine=qe_label,
        qubits_used=qubits_used or None,
        regulatory=_reg_meta(reg_key),
    )


# ─── GET /chemistry/operations ───────────────────────────────────────────────

@router.get("/chemistry/operations")
async def list_operations():
    """List all available chemistry operations with required parameters."""
    return {
        "operations": [
            {
                "name": "vqe_compute",
                "description": "Енергія основного стану VQE + розрив HOMO-LUMO (24 молекули, 3 базисні набори)",
                "requires": ["molecule"],
                "optional": ["basis_set"],
                "supported_molecules": [
                    "H2", "He", "LiH", "Li2", "BeH2", "H2O", "NH3", "CH4", "HF",
                    "CO", "N2", "C2H2", "O2", "C2H4", "H2S", "HCl", "CO2", "N2O",
                    "C6H6", "C2H5OH", "CH3OH", "C2H6", "C9H8O4", "C8H10N4O2",
                ],
                "supported_basis_sets": ["sto-3g", "6-31g", "cc-pvdz"],
            },
            {
                "name": "bond_analysis",
                "description": "Довжина зв'язку (Å), енергія дисоціації (ккал/моль)",
                "requires": ["molecule"],
                "supported_molecules": [
                    "H2", "N2", "O2", "CO", "HCl", "HF", "F2", "Cl2", "NO",
                    "OH", "NH", "C2H2", "C2H4", "CH4", "HBr", "I2", "H2O",
                    "CO2", "N2O", "SO2",
                ],
            },
            {
                "name": "reaction_kinetics",
                "description": "Константа швидкості Арреніуса, період напіврозпаду, ΔG (Габер-Бош, горіння…)",
                "requires": ["reaction"],
                "optional": ["temperature_k"],
                "supported_reactions": [
                    "CH4+O2", "H2+O2", "N2+H2", "CO+H2O", "C2H4+H2",
                    "C2H2+H2", "SO2+O2", "NO+O3", "CH3OH", "CO2+H2",
                ],
            },
            {
                "name": "protein_folding",
                "description": "Прогноз вторинної структури білка через Chou-Fasman + амплітуду",
                "requires": ["sequence"],
            },
            {
                "name": "reaction_enthalpy",
                "description": "ΔH за законом Гесса + квантова поправка ZPE",
                "requires": ["reactants", "products"],
            },
            {
                "name": "electronegativity",
                "description": "Аналіз ЕН за Полінгом, індекс полярності, характер зв'язку",
                "requires": ["molecule"],
            },
            {
                "name": "ionization_potential",
                "description": "Перший потенціал іонізації (еВ), спорідненість до електрона, хімічна твердість (Купманс)",
                "requires": ["molecule"],
            },
            {
                "name": "binding_energy",
                "description": "Квантова енергія зв'язування між двома молекулами (ккал/моль)",
                "requires": ["molecule1", "molecule2"],
            },
            {
                "name": "dynamics",
                "description": "Траєкторія молекулярної динаміки (еволюція фази Гровера)",
                "optional": ["time_steps"],
            },
        ],
        "mathematical_certification": _chemistry_math_certification(),
    }


def _chemistry_math_certification() -> Dict:
    """
    Live self-verification status of the math backing chemistry's endpoints.
    Runs sentinels fresh on every call rather than caching a static claim, so
    a real regression flips this to failed instead of silently going stale.
    If a sentinel itself fails to import/run, that is reported as a failure
    rather than silently omitted.

    2026-08-03: added math_invariant_sentinel (MIS, Paper #14) alongside the
    two molecular sentinels, mirroring the same fix in api/routes/pharma.py's
    _pharma_math_certification() — same underlying _amplitude()/_dominant()
    dependency, same rationale (already wired into admin-only GET /health
    since 2026-08-01, but not surfaced at the domain-specific level here).
    """
    try:
        mol_sim = _run_mol_sim_sentinel()
        mol_screen = _run_mol_screen_sentinel()
        result = {
            "molecular_simulation_sentinel": {
                "paper": 21,
                "all_passed": mol_sim.all_passed,
                "fingerprint": mol_sim.fingerprint,
            },
            "molecular_screening_sentinel": {
                "paper": 22,
                "all_passed": mol_screen.all_passed,
                "fingerprint": mol_screen.fingerprint,
            },
            "entanglement_necessity_oracle": {
                "paper": 19,
                "description": "Класифікує, чи потребує дана задача квантового апаратного забезпечення",
            },
        }
        try:
            from core.math_invariant_sentinel import compute_fingerprint
            mis = compute_fingerprint()
            result["math_invariant_sentinel"] = {
                "paper": 14,
                "description": "Перевіряє ключові інваріанти амплітудного двигуна "
                                "(_amplitude()/_dominant()), від яких залежить "
                                "кожне обчислення chemistry на цій сторінці",
                "all_passed": mis.all_passed,
                "fingerprint": mis.fingerprint,
                "n_probes": len(mis.probes),
            }
        except Exception as exc:
            result["math_invariant_sentinel"] = {"error": f"unavailable: {exc}"}
        return result
    except Exception as exc:
        return {"error": f"sentinel verification unavailable: {exc}"}
