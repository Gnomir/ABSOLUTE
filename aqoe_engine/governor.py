# -*- coding: utf-8 -*-
"""
governor.py — the Zero-Trust Closed-Loop controller (real-time re-tuning).

This closes the loop the manifesto describes:

    Native Core pre-flight  ->  AI Governor re-tunes the Blueprint  ->
    verified task (n_eff <= 106) executes on the frozen kernel  ->
    AQOE accuracy passport  ->  tamper-evident ledger.

    run_preflight()  ->  apply_preflight()  ->  orchestrator.run_manifest()
                                                  ->  Ledger.append_passport()

Design decisions
----------------
* The "AI Governor" here is a **deterministic control law**, not an LLM and not
  a stochastic optimiser. That is deliberate and honest: the manifesto's own
  priority is eliminating "stochastic/probabilistic errors", so the re-tuning
  policy is reproducible — the same (manifest, preflight report) always yields
  the same adjusted Blueprint. An LLM may *author* the Blueprint upstream (and
  is validated by :mod:`aqoe_engine.blueprint`), but the closed-loop *correction*
  is pure, testable arithmetic.
* The governor may change only **operational** knobs (batch size). It never
  touches the weights, the mapping, or any amplitude — the Golden-Zone invariant
  is preserved by construction and re-asserted before execution.
* A non-deterministic pre-flight **blocks** execution ("відсікання до виконання")
  — nothing flows to the passport/ledger unless the probe passed.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .adaptation import (
    DEFAULT_MAPPING,
    descriptors_from_manifest,
    effective_dimensionality,
)
from .blueprint import assert_executable
from .domain_policy import enforce_domain_policy
from .golden import GOLDEN_MAX_N
from .ledger import Ledger
from .orchestrator import OrchestrationResult, run_manifest
from .preflight import PreflightReport, run_preflight
from .provenance import (
    assert_weight_evidence,
    parse_provenance,
    provenance_ledger_entry,
)
from .proof import build_passport
from .tensor import DEFAULT_BLOCK_VARIABLES, TensorResult, tensor_amplitude


@dataclass(frozen=True)
class GovernorDecision:
    """The governor's re-tuned manifest and why."""

    adjusted_manifest: Dict[str, Any]
    actions: List[str] = field(default_factory=list)
    n_eff: float = 0.0
    golden_zone_ok: bool = True
    blocked: bool = False
    reason: str = ""

    def as_dict(self) -> dict:
        return {
            "actions": list(self.actions),
            "n_eff": self.n_eff,
            "golden_zone_ok": self.golden_zone_ok,
            "blocked": self.blocked,
            "reason": self.reason,
        }


def _current_batch(manifest: Dict[str, Any]) -> Optional[int]:
    calib = manifest.get("hardware_auto_calibration") or {}
    value = calib.get("allocated_batch_size")
    return value if isinstance(value, int) else None


def _n_eff_of(manifest: Dict[str, Any]) -> float:
    descriptors, values = descriptors_from_manifest(manifest.get("variable_descriptors") or [])
    return effective_dimensionality(descriptors, values or None).n_eff


def apply_preflight(
    manifest: Dict[str, Any], report: PreflightReport
) -> GovernorDecision:
    """Re-tune ``manifest`` from a pre-flight report (operational knobs only)."""
    adjusted = copy.deepcopy(manifest)
    # §1.2 Domain-Driven Poincaré policy: force the module config the domain
    # requires (logistics => enabled, HFT/financial => disabled for Zero-Bloat).
    # Compute-neutral: it only normalises ``mathematical_modules`` flags, which
    # the Golden-Zone amplitude path never consumes — weights/n_eff/P unchanged.
    policy = enforce_domain_policy(adjusted)

    if not report.safe_to_execute:
        return GovernorDecision(
            adjusted_manifest=adjusted,
            actions=["block_execution"],
            n_eff=_n_eff_of(adjusted),
            golden_zone_ok=False,
            blocked=True,
            reason=f"preflight not safe to execute: {report.anomaly_flags}",
        )

    actions: List[str] = []
    if policy.changed:
        actions.append(
            f"enforce_poincare:{policy.domain}={policy.enforced}"
        )
    advice = report.advice
    if advice.throttle_recommended:
        batch = _current_batch(adjusted)
        if batch is None or batch > advice.max_batch_size:
            calib = adjusted.setdefault("hardware_auto_calibration", {})
            calib["allocated_batch_size"] = advice.max_batch_size
            actions.append(f"reduce_batch:{batch}->{advice.max_batch_size}")

    n_eff = _n_eff_of(adjusted)
    golden_ok = n_eff <= GOLDEN_MAX_N
    if not golden_ok:
        return GovernorDecision(
            adjusted_manifest=adjusted,
            actions=actions,
            n_eff=n_eff,
            golden_zone_ok=False,
            blocked=True,
            reason=f"adjusted manifest leaves Golden Zone (n_eff={n_eff})",
        )
    return GovernorDecision(
        adjusted_manifest=adjusted,
        actions=actions or ["no_change"],
        n_eff=n_eff,
        golden_zone_ok=True,
        blocked=False,
        reason="ok",
    )


@dataclass(frozen=True)
class ClosedLoopResult:
    ran: bool
    preflight: PreflightReport
    decision: GovernorDecision
    orchestration: Optional[OrchestrationResult]
    ledger_block: Optional[dict]
    provenance: Optional[dict] = None

    def report(self) -> dict:
        return {
            "ran": self.ran,
            "preflight": self.preflight.as_dict(),
            "governor": self.decision.as_dict(),
            "provenance": self.provenance,
            "orchestration": self.orchestration.report() if self.orchestration else None,
            "ledger_block": self.ledger_block,
        }


def _evidence_gate(manifest: Dict[str, Any]):
    """Shared Article-13 weight-provenance gate for both closed-loop paths.

    Parses any declared ``weight_provenance`` evidence against the manifest's
    descriptors and fails closed on stale/absent-but-required evidence.
    Returns ``(descriptors, records)`` (``records`` empty when nothing declared).
    """
    raw_prov = manifest.get("weight_provenance") or []
    records = [parse_provenance(entry) for entry in raw_prov]
    descriptors, _values = descriptors_from_manifest(
        manifest.get("variable_descriptors") or []
    )
    if records:
        assert_weight_evidence(
            records,
            descriptors=descriptors,
            uniform_justification=records[0].binding_note,
        )
    return descriptors, records


def run_closed_loop(
    manifest: Dict[str, Any],
    *,
    ledger: Optional[Ledger] = None,
    target: float = 1.0,
    preflight_iterations: Optional[int] = None,
) -> ClosedLoopResult:
    """Execute the full Zero-Trust loop for one Blueprint manifest.

    preflight -> governor re-tune -> frozen compute -> AQOE passport -> ledger.
    If ``ledger`` is given, the verified passport is appended (hash-chained).
    """
    assert_executable(manifest)  # hard structural gate before anything runs

    # Weight-provenance gate (Article 13): if the manifest declares evidence
    # for w_j, it must bind to the exact declared weights — or nothing runs.
    descriptors, records = _evidence_gate(manifest)

    kwargs: Dict[str, Any] = {}
    if preflight_iterations is not None:
        kwargs["iterations"] = preflight_iterations
    report = run_preflight(**kwargs)
    decision = apply_preflight(manifest, report)

    if decision.blocked:
        return ClosedLoopResult(
            ran=False,
            preflight=report,
            decision=decision,
            orchestration=None,
            ledger_block=None,
            provenance=None,
        )

    # Evidence enters the chain BEFORE the result block (audit reads:
    # evidence -> snapshot -> result).
    if ledger is not None and records:
        ledger.append(
            provenance_ledger_entry(
                records, manifest_id=str(manifest.get("manifest_id", "")),
                descriptors=descriptors,
            )
        )

    result = run_manifest(decision.adjusted_manifest, target=target)

    block_dict: Optional[dict] = None
    if ledger is not None and result.passport is not None:
        block = ledger.append_passport(result.passport)
        block_dict = block.as_dict()

    return ClosedLoopResult(
        ran=True,
        preflight=report,
        decision=decision,
        orchestration=result,
        ledger_block=block_dict,
        provenance=(
            provenance_ledger_entry(
                records, manifest_id=str(manifest.get("manifest_id", "")),
                descriptors=descriptors,
            )
            if records
            else None
        ),
    )


@dataclass(frozen=True)
class TensorClosedLoopResult:
    """Closed-loop outcome for a wide domain decomposed into tensor factors."""

    ran: bool
    preflight: PreflightReport
    decision: GovernorDecision
    tensor: Optional[TensorResult]
    passports: List[dict] = field(default_factory=list)
    ledger_block: Optional[dict] = None
    provenance: Optional[dict] = None

    def report(self) -> dict:
        return {
            "ran": self.ran,
            "preflight": self.preflight.as_dict(),
            "governor": self.decision.as_dict(),
            "provenance": self.provenance,
            "tensor": self.tensor.as_dict() if self.tensor else None,
            "passports": self.passports,
            "ledger_block": self.ledger_block,
        }


def run_closed_loop_tensor(
    manifest: Dict[str, Any],
    *,
    ledger: Optional[Ledger] = None,
    block_variables: int = DEFAULT_BLOCK_VARIABLES,
    target: float = 1.0,
    mapping: str = DEFAULT_MAPPING,
    preflight_iterations: Optional[int] = None,
) -> TensorClosedLoopResult:
    """Close the Zero-Trust loop for a domain that needs > 106 dimensions.

    Same hard gates as :func:`run_closed_loop` (preflight determinism,
    Article-13 weight evidence, governor re-tune, Golden-Zone re-assert), but
    the compute is the Hilbert **tensor decomposition** from :mod:`tensor`: each
    block is adapted to its own ``n_i <= 106`` and certified by its own
    :func:`proof.build_passport`, and the whole composition — with every block
    passport's ``sha256`` — is written to the tamper-evident ledger as one
    linked record. No block factor is a Golden-Zone value, so its passport
    carries the same full-53-bit guarantee as a single-channel run.
    """
    assert_executable(manifest)
    _descriptors, records = _evidence_gate(manifest)

    kwargs: Dict[str, Any] = {}
    if preflight_iterations is not None:
        kwargs["iterations"] = preflight_iterations
    report = run_preflight(**kwargs)
    decision = apply_preflight(manifest, report)

    if decision.blocked:
        return TensorClosedLoopResult(
            ran=False,
            preflight=report,
            decision=decision,
            tensor=None,
            passports=[],
            ledger_block=None,
            provenance=None,
        )

    prov_entry = (
        provenance_ledger_entry(
            records,
            manifest_id=str(manifest.get("manifest_id", "")),
            descriptors=_descriptors,
        )
        if records
        else None
    )
    # Evidence enters the chain BEFORE the result block (evidence -> result).
    if ledger is not None and prov_entry is not None:
        ledger.append(prov_entry)

    adj_descriptors, adj_values = descriptors_from_manifest(
        decision.adjusted_manifest.get("variable_descriptors") or []
    )
    tresult = tensor_amplitude(
        adj_descriptors,
        adj_values or None,
        block_variables=block_variables,
        target=target,
        mapping=mapping,
    )

    passports: List[dict] = []
    for block in tresult.blocks:
        passport = build_passport(block.engine_qubits, target=target)
        passports.append(
            {**passport.as_dict(), "sha256": passport.sha256(), "block_index": block.index}
        )

    block_dict: Optional[dict] = None
    if ledger is not None:
        block_dict = ledger.append(
            {
                "type": "tensor_composition",
                "manifest_id": str(manifest.get("manifest_id", "")),
                "block_count": tresult.block_count,
                "sum_n_eff": tresult.sum_n_eff,
                "combined_probability": tresult.combined_probability,
                "guaranteed_golden_zone": tresult.guaranteed_golden_zone,
                "mapping": tresult.mapping,
                # Full, self-contained per-block passports so the whole audit
                # trail can be re-verified against the frozen kernel later
                # (see aqoe_engine.attestation) — not just hash-linked.
                "block_passports": passports,
                "block_passport_sha256": [p["sha256"] for p in passports],
            }
        ).as_dict()

    return TensorClosedLoopResult(
        ran=True,
        preflight=report,
        decision=decision,
        tensor=tresult,
        passports=passports,
        ledger_block=block_dict,
        provenance=prov_entry,
    )


__all__ = [
    "GovernorDecision",
    "ClosedLoopResult",
    "TensorClosedLoopResult",
    "apply_preflight",
    "run_closed_loop",
    "run_closed_loop_tensor",
]
