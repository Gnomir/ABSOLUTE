"""
Representation-Invariance Robustness Check -- Etap 6.8 (docs/roadmaps/
ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), related to Article 15
(Accuracy, robustness and cybersecurity).

Research spike (docs/roadmaps/ETAP_6_8_ADVERSARIAL_ROBUSTNESS_SPIKE_
2026-08-22.md) found the roadmap's "Adversarial Robustness Test" label
covers two different questions with very different fabrication risk:

(A) Representation invariance -- does a model's prediction change when
    the SAME molecule is written as a DIFFERENT (but chemically
    identical) SMILES string? Real, published methodology: SMILES
    enumeration (Bjerrum, "SMILES Enumeration as Data Augmentation for
    Deep Learning in Drug Discovery", 2017), implemented directly via
    RDKit's Chem.MolToSmiles(mol, doRandom=True). This module implements
    (A) only.

(B) True adversarial robustness -- deliberately crafted small chemical
    perturbations designed to flip a prediction -- requires a curated
    bioisosteric-replacement rule set and a worst-case search procedure
    that do not exist in this codebase, and were NOT built here; see the
    spike doc for why building them in one pass would repeat the
    fabrication-risk pattern already found in K-76 (PAPER_12).

*** THIS IS NOT AN ADVERSARIAL ATTACK TEST. *** A model that passes this
check is invariant to how the SAME molecule is spelled as text -- it is
NOT thereby shown to be robust against a deliberately crafted, chemically
different perturbation designed to fool it. Stated here and repeated in
the API response, since conflating the two would be exactly the kind of
overclaim this session's audit work has been correcting elsewhere.

Reuses core/prediction_uncertainty.py::quantify() unmodified for every
variant -- no new model-calling logic, no new featurization.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from core.prediction_uncertainty import SUPPORTED_MODELS, UnknownModel, quantify

_MAX_VARIANTS_REQUESTED = 50
_MAX_GENERATION_ATTEMPTS_MULTIPLIER = 5


@dataclass
class RepresentationRobustnessResult:
    model_available: bool
    smiles_valid: bool
    n_variants_requested: int
    n_variants_generated: int
    variant_smiles: List[str]
    point_estimates: List[float]
    spread: Optional[float]
    all_predictions_identical: Optional[bool]
    error: Optional[str] = None


def _generate_smiles_variants(smiles: str, n_variants: int):
    """Real RDKit SMILES enumeration -- confirmed working via direct
    venv call before this module was written (see spike doc): distinct
    random atom-traversal orderings of the SAME molecular graph, all of
    which canonicalize back to the same molecule. Small/symmetric
    molecules may not have n_variants distinct representations -- this
    returns however many unique ones were actually found, capped at a
    bounded number of attempts rather than looping forever."""
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None, None

    canonical = Chem.MolToSmiles(mol)
    variants = {canonical}
    max_attempts = n_variants * _MAX_GENERATION_ATTEMPTS_MULTIPLIER
    for _ in range(max_attempts):
        if len(variants) >= n_variants:
            break
        variants.add(Chem.MolToSmiles(mol, doRandom=True))

    return canonical, list(variants)


def check_representation_robustness(
    model_name: str, smiles: str, n_variants: int = 10
) -> RepresentationRobustnessResult:
    if model_name not in SUPPORTED_MODELS:
        raise UnknownModel(
            f"Unknown model '{model_name}', expected one of {SUPPORTED_MODELS}")

    n_variants = max(1, min(n_variants, _MAX_VARIANTS_REQUESTED))

    canonical, variant_list = _generate_smiles_variants(smiles, n_variants)
    if canonical is None:
        return RepresentationRobustnessResult(
            model_available=True,
            smiles_valid=False,
            n_variants_requested=n_variants,
            n_variants_generated=0,
            variant_smiles=[],
            point_estimates=[],
            spread=None,
            all_predictions_identical=None,
            error=f"Invalid SMILES, could not featurize: '{smiles}'",
        )

    point_estimates: List[float] = []
    for variant in variant_list:
        result: Dict[str, Any] = quantify(model_name, variant)
        if not result["model_available"]:
            return RepresentationRobustnessResult(
                model_available=False,
                smiles_valid=True,
                n_variants_requested=n_variants,
                n_variants_generated=len(variant_list),
                variant_smiles=variant_list,
                point_estimates=[],
                spread=None,
                all_predictions_identical=None,
            )
        point_estimates.append(result["point_estimate"])

    spread = round(max(point_estimates) - min(point_estimates), 6)

    return RepresentationRobustnessResult(
        model_available=True,
        smiles_valid=True,
        n_variants_requested=n_variants,
        n_variants_generated=len(variant_list),
        variant_smiles=variant_list,
        point_estimates=point_estimates,
        spread=spread,
        all_predictions_identical=(spread == 0.0),
    )
