# -*- coding: utf-8 -*-
"""
Pharma Formula Invariant Sentinel

Motivation (2026-08-04): investigated whether the existing molecular
simulation/screening sentinels (Papers #21/#22, core/molecular_simulation_
sentinel.py, core/molecular_screening_sentinel.py) had a genuine invariant
gap worth closing. Reading both closely (and their governing papers,
PAPER_TWO_GROVER_TECHNOLOGIES.md / PAPER_09_SIAM_SUBMISSION_UA.md) shows
they verify a DIFFERENT layer than expected: the underlying O(1) Grover/
amplitude engine itself (ranking preservation, Mantissa Horizon, bridge
convergence, cross-engine agreement, multi-target scaling) -- not the
pharmacology-specific QSAR formulas (Cheng-Prusoff IC50/pIC50, QED,
potency classification) that /pharma/screen and /pharma/admet actually
compute on top of that engine. Neither of those two sentinels was ever
meant to cover this layer, and neither does -- so this is not padding an
existing sentinel, it's closing a real, previously-unguarded gap adjacent
to them.

Concretely: /pharma/screen computes IC50 (nM) and pIC50 from the SAME ΔG
via two INDEPENDENT formulas (_ic50_from_dg, _pic50_from_dg,
api/routes/pharma.py). They are algebraically the same relationship
(pIC50 = -log10(IC50_M)) expressed twice -- if either formula, or the RT
constant they share, is edited without the other being updated to match,
the two numbers silently diverge and every downstream consumer (potency
classification, selectivity index, hERG/CYP3A4 risk tiers that key off
pIC50) gets a self-inconsistent result. No test or sentinel currently
checks this. This module does, analytically (no live app/HTTP needed,
same style as the two existing molecular sentinels) -- plus a handful of
other real, checkable QSAR-formula invariants in the same file.

Author: Winner (partner), on the Inventor's request -- 2026-08-04
"""

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class FormulaInvariantReport:
    """Complete sentinel verification report."""
    p1_ic50_pic50_identity: Dict = field(default_factory=dict)
    p2_binding_potency_monotonicity: Dict = field(default_factory=dict)
    p3_qed_bounds: Dict = field(default_factory=dict)
    p4_potency_class_boundaries: Dict = field(default_factory=dict)
    p5_ic50_physical_sanity: Dict = field(default_factory=dict)
    p6_candidate_score_bounds: Dict = field(default_factory=dict)
    p7_candidate_score_efficacy_monotonicity: Dict = field(default_factory=dict)
    p8_candidate_score_qed_monotonicity: Dict = field(default_factory=dict)
    p9_candidate_score_toxicity_ordering: Dict = field(default_factory=dict)
    p10_candidate_score_weight_invariant: Dict = field(default_factory=dict)
    p11_entropy_penalty_monotonicity: Dict = field(default_factory=dict)
    p12_env_correction_bounds: Dict = field(default_factory=dict)
    p13_hamiltonian_coefficient_invariant: Dict = field(default_factory=dict)
    fingerprint: str = ""
    all_passed: bool = False


def _probe_ic50_pic50_identity() -> Dict:
    """P1 — pIC50 = -log10(IC50_M) must hold EXACTLY (within float rounding)
    for both formulas derived from the same ΔG, across a realistic ΔG range
    covering weak to ultra-potent binders."""
    from api.routes.pharma import _ic50_from_dg, _pic50_from_dg

    dg_values = [round(-4.0 - i * 0.5, 2) for i in range(20)]  # -4.0 .. -13.5 kcal/mol
    tested, passed, max_error = 0, 0, 0.0
    failures = []
    for dg in dg_values:
        tested += 1
        ic50_nm = _ic50_from_dg(dg)
        pic50_direct = _pic50_from_dg(dg)
        pic50_derived = -math.log10(ic50_nm * 1e-9)
        error = abs(pic50_direct - pic50_derived)
        max_error = max(max_error, error)
        if error < 0.01:  # 2-decimal rounding in _pic50_from_dg's own contract
            passed += 1
        else:
            failures.append({"dg": dg, "pic50_direct": pic50_direct,
                              "pic50_derived_from_ic50": round(pic50_derived, 4),
                              "error": round(error, 6)})
    return {"tested": tested, "passed": passed, "max_error": round(max_error, 6),
            "failures": failures}


def _probe_binding_potency_monotonicity() -> Dict:
    """P2 — stronger binding (more negative ΔG) must never produce a WEAKER
    reported potency: as ΔG decreases, IC50 must decrease and pIC50 must
    increase, monotonically, no exceptions."""
    from api.routes.pharma import _ic50_from_dg, _pic50_from_dg

    dg_values = sorted([round(-4.0 - i * 0.3, 2) for i in range(30)], reverse=True)  # weakest -> strongest
    ic50s = [_ic50_from_dg(dg) for dg in dg_values]
    pic50s = [_pic50_from_dg(dg) for dg in dg_values]

    tested = len(dg_values) - 1
    ic50_violations = sum(1 for i in range(tested) if not (ic50s[i + 1] < ic50s[i]))
    pic50_violations = sum(1 for i in range(tested) if not (pic50s[i + 1] > pic50s[i]))
    passed = tested - max(ic50_violations, pic50_violations)

    return {"tested": tested, "passed": passed,
            "ic50_monotonicity_violations": ic50_violations,
            "pic50_monotonicity_violations": pic50_violations}


def _probe_qed_bounds() -> Dict:
    """P3 — QED (Bickerton et al. 2012) is a weighted geometric mean of
    desirability functions each bounded in (0, 1] -- the TRUE, unrounded QED
    is therefore always in (0, 1] by construction, never exactly 0. The
    function's public contract rounds to 3 decimals though, so at extreme,
    physically-unrealistic inputs (e.g. MW=1200 combined with very negative
    logP) the true value can be small enough (~1e-8 range) to display as
    exactly 0.000 -- a rounding artifact, not a formula error, confirmed by
    hand-computing the raw per-feature desirability terms for that exact
    input during this sentinel's own construction (2026-08-04). The
    documented, correct bound is therefore [0.0, 1.0], not (0.0, 1.0]."""
    from api.routes.pharma import _qed_score

    tested, passed, out_of_range = 0, 0, []
    for mw in (100, 200, 335, 500, 800, 1200):
        for logp in (-3, 0, 2.5, 5, 8):
            for hbd in (0, 2, 5, 10):
                for hba in (0, 3, 8, 15):
                    for rotb in (0, 5, 11, 20):
                        tested += 1
                        qed = _qed_score(float(mw), float(logp), hbd, hba, rotb)
                        if 0.0 <= qed <= 1.0:
                            passed += 1
                        else:
                            out_of_range.append({
                                "mw": mw, "logp": logp, "hbd": hbd, "hba": hba,
                                "rotb": rotb, "qed": qed,
                            })
    return {"tested": tested, "passed": passed,
            "out_of_range_count": len(out_of_range),
            "out_of_range_sample": out_of_range[:5]}


def _probe_potency_class_boundaries() -> Dict:
    """P4 — _drug_potency_class's returned category must exactly match its
    own documented pIC50 thresholds (ULTRA_POTENT>=9.0, VERY_POTENT>=8.0,
    POTENT>=7.0, MODERATE>=6.0, WEAK>=5.0, else INACTIVE) at and just below
    each boundary -- catches an off-by-one/wrong-comparison-operator edit
    that a plain unit test with round numbers might not."""
    from api.routes.pharma import _drug_potency_class

    boundaries = [
        (9.0, "ULTRA_POTENT"), (8.999, "VERY_POTENT"),
        (8.0, "VERY_POTENT"), (7.999, "POTENT"),
        (7.0, "POTENT"), (6.999, "MODERATE"),
        (6.0, "MODERATE"), (5.999, "WEAK"),
        (5.0, "WEAK"), (4.999, "INACTIVE"),
    ]
    tested, passed, failures = 0, 0, []
    for pic50, expected in boundaries:
        tested += 1
        actual = _drug_potency_class(pic50)
        if actual == expected:
            passed += 1
        else:
            failures.append({"pic50": pic50, "expected": expected, "actual": actual})
    return {"tested": tested, "passed": passed, "failures": failures}


def _probe_ic50_physical_sanity() -> Dict:
    """P5 — IC50 (a concentration) must always be a positive, finite number
    -- never zero, negative, NaN, or infinite -- across an extreme ΔG range
    including values far outside typical screening (guards the `max(1e-6,
    ...)` floor and the exp() call against overflow/underflow regressions)."""
    from api.routes.pharma import _ic50_from_dg

    dg_values = [0.0, -1.0, -5.0, -10.0, -20.0, -50.0, -100.0, 5.0, 20.0]
    tested, passed, failures = 0, 0, []
    for dg in dg_values:
        tested += 1
        try:
            ic50 = _ic50_from_dg(dg)
            ok = ic50 > 0 and math.isfinite(ic50)
        except Exception as exc:
            ic50, ok = None, False
        if ok:
            passed += 1
        else:
            failures.append({"dg": dg, "ic50": ic50})
    return {"tested": tested, "passed": passed, "failures": failures}


def _probe_candidate_score_bounds() -> Dict:
    """P6 — H_candidate (_candidate_score, added 2026-08-04 alongside /pharma/screen's
    rank_by="composite" option) must lie in [0.0, 1.0] for every combination on a
    realistic grid — proven constructively by the formula's own docstring (each
    weighted component is individually bounded, weights sum so the extremes land
    exactly on 0.0 and 1.0), checked here empirically rather than trusted."""
    from api.routes.pharma import _candidate_score

    tested, passed, out_of_range = 0, 0, []
    for pic50 in (0.0, 3.0, 5.0, 7.0, 9.0, 12.0, 14.0):
        for qed in (0.0, 0.25, 0.5, 0.75, 1.0):
            for si in (1.0, 10.0, 100.0, 1000.0):
                for herg in ("LOW", "MEDIUM", "HIGH"):
                    for cyp in ("LOW", "MEDIUM", "HIGH"):
                        tested += 1
                        h = _candidate_score(pic50, qed, si, herg, cyp)
                        if 0.0 <= h <= 1.0:
                            passed += 1
                        else:
                            out_of_range.append({
                                "pic50": pic50, "qed": qed, "si": si,
                                "herg": herg, "cyp": cyp, "h": h,
                            })
    return {"tested": tested, "passed": passed,
            "out_of_range_count": len(out_of_range),
            "out_of_range_sample": out_of_range[:5]}


def _probe_candidate_score_efficacy_monotonicity() -> Dict:
    """P7 — holding QED/selectivity/toxicity fixed, H_candidate must strictly
    increase as pIC50 (potency) increases -- a stronger binder must never score
    lower than a weaker one, all else equal."""
    from api.routes.pharma import _candidate_score

    pic50_values = [round(2.0 + i * 0.5, 2) for i in range(20)]  # 2.0 .. 11.5
    scores = [_candidate_score(p, 0.6, 50.0, "LOW", "LOW") for p in pic50_values]

    tested = len(scores) - 1
    violations = sum(1 for i in range(tested) if not (scores[i + 1] > scores[i]))
    return {"tested": tested, "passed": tested - violations,
            "violations": violations}


def _probe_candidate_score_qed_monotonicity() -> Dict:
    """P8 — holding pIC50/selectivity/toxicity fixed, H_candidate must strictly
    increase as QED (drug-likeness) increases."""
    from api.routes.pharma import _candidate_score

    qed_values = [round(i * 0.05, 2) for i in range(21)]  # 0.00 .. 1.00
    scores = [_candidate_score(8.0, q, 50.0, "LOW", "LOW") for q in qed_values]

    tested = len(scores) - 1
    violations = sum(1 for i in range(tested) if not (scores[i + 1] > scores[i]))
    return {"tested": tested, "passed": tested - violations,
            "violations": violations}


def _probe_candidate_score_toxicity_ordering() -> Dict:
    """P9 — holding pIC50/QED/selectivity fixed, H_candidate must strictly
    decrease as hERG/CYP3A4 risk worsens: H(LOW,LOW) > H(MEDIUM,MEDIUM) >
    H(HIGH,HIGH). A more toxic compound must never outrank a less toxic one
    that is otherwise identical."""
    from api.routes.pharma import _candidate_score

    h_low = _candidate_score(8.0, 0.7, 50.0, "LOW", "LOW")
    h_med = _candidate_score(8.0, 0.7, 50.0, "MEDIUM", "MEDIUM")
    h_high = _candidate_score(8.0, 0.7, 50.0, "HIGH", "HIGH")

    ordered = h_low > h_med > h_high
    return {"tested": 1, "passed": 1 if ordered else 0,
            "h_low": h_low, "h_medium": h_med, "h_high": h_high,
            "correctly_ordered": ordered}


def _probe_candidate_score_weight_invariant() -> Dict:
    """P10 — the documented weight constants must not silently drift:
    w_efficacy + w_qed + w_selectivity == 0.75 exactly, w_toxicity == 0.25
    exactly (analogous to poincare_metric_sentinel.py's P8 LOG_SCALE-constant
    probe -- a single edited constant here would shift H_candidate's entire
    range and every ranking derived from it without any single probe above
    necessarily catching it)."""
    from api.routes.pharma import (
        _CANDIDATE_SCORE_W_EFFICACY, _CANDIDATE_SCORE_W_QED,
        _CANDIDATE_SCORE_W_SELECTIVITY, _CANDIDATE_SCORE_W_TOXICITY,
    )

    positive_sum = (_CANDIDATE_SCORE_W_EFFICACY + _CANDIDATE_SCORE_W_QED
                    + _CANDIDATE_SCORE_W_SELECTIVITY)
    positive_ok = abs(positive_sum - 0.75) < 1e-12
    toxicity_ok = abs(_CANDIDATE_SCORE_W_TOXICITY - 0.25) < 1e-12
    passed = 1 if (positive_ok and toxicity_ok) else 0

    return {"tested": 1, "passed": passed,
            "positive_weight_sum": positive_sum, "toxicity_weight": _CANDIDATE_SCORE_W_TOXICITY,
            "positive_ok": positive_ok, "toxicity_ok": toxicity_ok}


def _probe_entropy_penalty_monotonicity() -> Dict:
    """P11 -- H_entropy (_entropy_penalty_kcal, hamiltonian_v1, added 2026-08-04
    alongside /pharma/screen's binding_model="hamiltonian_v1" option) must be
    non-negative for every rotatable-bond count and strictly increasing --
    more rotors frozen on binding must never cost LESS free energy than
    fewer, proven by construction (linear, positive 0.7 coefficient) and
    checked here empirically."""
    from api.routes.pharma import _entropy_penalty_kcal

    rotb_values = list(range(0, 21))  # 0 .. 20 rotatable bonds
    penalties = [_entropy_penalty_kcal(r) for r in rotb_values]

    negative = [p for p in penalties if p < 0.0]
    tested = len(penalties) - 1
    violations = sum(1 for i in range(tested) if not (penalties[i + 1] > penalties[i]))

    return {"tested": tested, "passed": tested - violations,
            "violations": violations, "negative_count": len(negative)}


def _probe_env_correction_bounds() -> Dict:
    """P12 -- H_env (_env_correction_kcal) must always be in [0, 0.3] and
    exactly 0.0 for a genuinely neutral compound (hbd=0, hba=0 -- neither
    the acid nor base detection rule in _pka_estimate can fire, so
    ionization_type is always NEUTRAL and ionized_fraction is always 0
    regardless of pH)."""
    from api.routes.pharma import _env_correction_kcal

    tested, passed, out_of_range = 0, 0, []
    for mw in (100.0, 200.0, 350.0, 500.0):
        for logp in (-2.0, 1.0, 2.5, 4.0, 6.0):
            for hbd in (0, 1, 3, 5):
                for hba in (0, 2, 5, 10):
                    for ph in (1.0, 4.0, 7.4, 10.0, 13.0):
                        tested += 1
                        v = _env_correction_kcal(mw, logp, hbd, hba, ph)
                        if 0.0 <= v <= 0.3:
                            passed += 1
                        else:
                            out_of_range.append({
                                "mw": mw, "logp": logp, "hbd": hbd,
                                "hba": hba, "ph": ph, "v": v,
                            })

    neutral_values = [
        _env_correction_kcal(200.0, 2.0, 0, 0, ph)
        for ph in (1.0, 4.0, 7.4, 10.0, 13.0)
    ]
    neutral_all_zero = all(v == 0.0 for v in neutral_values)

    return {"tested": tested, "passed": passed,
            "out_of_range_count": len(out_of_range),
            "out_of_range_sample": out_of_range[:5],
            "neutral_all_zero": neutral_all_zero,
            "neutral_values": neutral_values}


def _probe_hamiltonian_coefficient_invariant() -> Dict:
    """P13 -- the two documented hamiltonian_v1 coefficients must not
    silently drift: the Andrews et al. 1984 entropy coefficient (0.7
    kcal/mol per rotatable bond) and the env-correction coefficient (0.3
    kcal/mol at full ionization). Checked by direct evaluation at known
    reference points, analogous to P10's weight-sum invariant and
    poincare_metric_sentinel.py's P8 LOG_SCALE-constant probe."""
    from api.routes.pharma import _entropy_penalty_kcal, _env_correction_kcal

    entropy_at_one = _entropy_penalty_kcal(1)
    entropy_ok = abs(entropy_at_one - 0.7) < 1e-9

    # hbd=1, logp=0 (acid path, since 0<3.5), mw=200 -> some ionized fraction
    # at very low pH the acid form is fully protonated (ionized_fraction->0);
    # at very high pH it's fully deprotonated (ionized_fraction->1), which
    # must saturate at exactly the 0.3 coefficient, not drift.
    env_saturated = _env_correction_kcal(200.0, 0.0, 1, 0, 14.0)
    env_ok = abs(env_saturated - 0.3) < 0.01

    passed = 1 if (entropy_ok and env_ok) else 0
    return {"tested": 1, "passed": passed,
            "entropy_coefficient": entropy_at_one, "entropy_ok": entropy_ok,
            "env_coefficient_saturated": env_saturated, "env_ok": env_ok}


def run_sentinel() -> FormulaInvariantReport:
    """Execute all 13 probes and generate a report."""
    report = FormulaInvariantReport()

    report.p1_ic50_pic50_identity = _probe_ic50_pic50_identity()
    report.p2_binding_potency_monotonicity = _probe_binding_potency_monotonicity()
    report.p3_qed_bounds = _probe_qed_bounds()
    report.p4_potency_class_boundaries = _probe_potency_class_boundaries()
    report.p5_ic50_physical_sanity = _probe_ic50_physical_sanity()
    report.p6_candidate_score_bounds = _probe_candidate_score_bounds()
    report.p7_candidate_score_efficacy_monotonicity = _probe_candidate_score_efficacy_monotonicity()
    report.p8_candidate_score_qed_monotonicity = _probe_candidate_score_qed_monotonicity()
    report.p9_candidate_score_toxicity_ordering = _probe_candidate_score_toxicity_ordering()
    report.p10_candidate_score_weight_invariant = _probe_candidate_score_weight_invariant()
    report.p11_entropy_penalty_monotonicity = _probe_entropy_penalty_monotonicity()
    report.p12_env_correction_bounds = _probe_env_correction_bounds()
    report.p13_hamiltonian_coefficient_invariant = _probe_hamiltonian_coefficient_invariant()

    fingerprint_input = {
        "P1": report.p1_ic50_pic50_identity.get("max_error", 1),
        "P2": (report.p2_binding_potency_monotonicity.get("ic50_monotonicity_violations", 1),
               report.p2_binding_potency_monotonicity.get("pic50_monotonicity_violations", 1)),
        "P3": report.p3_qed_bounds.get("out_of_range_count", 1),
        "P4": report.p4_potency_class_boundaries.get("passed", 0),
        "P5": report.p5_ic50_physical_sanity.get("passed", 0),
        "P6": report.p6_candidate_score_bounds.get("out_of_range_count", 1),
        "P7": report.p7_candidate_score_efficacy_monotonicity.get("violations", 1),
        "P8": report.p8_candidate_score_qed_monotonicity.get("violations", 1),
        "P9": report.p9_candidate_score_toxicity_ordering.get("passed", 0),
        "P10": report.p10_candidate_score_weight_invariant.get("passed", 0),
        "P11": report.p11_entropy_penalty_monotonicity.get("violations", 1),
        "P12": report.p12_env_correction_bounds.get("out_of_range_count", 1),
        "P13": report.p13_hamiltonian_coefficient_invariant.get("passed", 0),
    }
    report.fingerprint = hashlib.sha256(
        json.dumps(fingerprint_input, sort_keys=True, default=str).encode()
    ).hexdigest()[:32]

    report.all_passed = all([
        report.p1_ic50_pic50_identity.get("passed", 0) == report.p1_ic50_pic50_identity.get("tested", -1),
        report.p2_binding_potency_monotonicity.get("passed", 0) == report.p2_binding_potency_monotonicity.get("tested", -1),
        report.p3_qed_bounds.get("out_of_range_count", 1) == 0,
        report.p4_potency_class_boundaries.get("passed", 0) == report.p4_potency_class_boundaries.get("tested", -1),
        report.p5_ic50_physical_sanity.get("passed", 0) == report.p5_ic50_physical_sanity.get("tested", -1),
        report.p6_candidate_score_bounds.get("out_of_range_count", 1) == 0,
        report.p7_candidate_score_efficacy_monotonicity.get("violations", 1) == 0,
        report.p8_candidate_score_qed_monotonicity.get("violations", 1) == 0,
        report.p9_candidate_score_toxicity_ordering.get("passed", 0) == 1,
        report.p10_candidate_score_weight_invariant.get("passed", 0) == 1,
        report.p11_entropy_penalty_monotonicity.get("violations", 1) == 0,
        report.p12_env_correction_bounds.get("out_of_range_count", 1) == 0,
        report.p12_env_correction_bounds.get("neutral_all_zero", False) is True,
        report.p13_hamiltonian_coefficient_invariant.get("passed", 0) == 1,
    ])

    return report


def deployment_gate(report: Optional[FormulaInvariantReport] = None) -> bool:
    """Deployment gate: ALL probes must pass."""
    if report is None:
        report = run_sentinel()
    return report.all_passed
