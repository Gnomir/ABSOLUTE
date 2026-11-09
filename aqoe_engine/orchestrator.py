# -*- coding: utf-8 -*-
"""
orchestrator.py — the LogScalar Core™ control-plane entry point.

Ties the four newly-added control/adaptation planes into the single flow the
v2.0 manifesto describes, WITHOUT ever touching the frozen amplitude kernel:

    LLM blueprint (.json)  ->  blueprint validation (circuit breakers)
                           ->  hardware auto-profiling (honest)
                           ->  Universal Adaptation (w_j -> n_eff, Soft-Clipping)
                           ->  compute_amplitude(n_eff, M)   [the frozen engine]
                           ->  AQOE audit / EU AI Act Art.9  (real checksums)

Guarantees:
* The amplitude is produced by the SAME router/golden kernel the rest of the
  package uses — the orchestrator only decides *which* ``n`` and ``M`` to feed
  it, and ``n_eff`` is mathematically kept in the Golden Zone (<= GOLDEN_MAX_N),
  so the run never reaches the Mantissa Horizon pathology.
* An invalid or inconsistent blueprint raises before the engine is called
  (fail-closed), which is the deterministic guardrail contract.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Sequence

from .adaptation import (
    AdaptationResult,
    DEFAULT_MAPPING,
    VariableDescriptor,
    descriptors_from_manifest,
    effective_dimensionality,
)
from .blueprint import (
    BlueprintError,
    assert_executable,
    compute_reproducibility_hash,
    load_manifest,
)
from .compliance import AuditEvidence, build_audit_block
from .hardware import HardwareProfile, profile_hardware
from .oversight import OversightReport, screen as run_oversight_screen
from .proof import AccuracyPassport, build_passport
from .router import AmplitudeResult, compute_amplitude


@dataclass(frozen=True)
class OrchestrationResult:
    """Everything a Human-in-the-Loop reviewer needs to sign off a run."""

    manifest_id: str
    domain: str
    adaptation: AdaptationResult
    amplitude: AmplitudeResult
    hardware: HardwareProfile
    audit: Dict
    reproducibility_hash: str
    passport: AccuracyPassport
    oversight: OversightReport

    def report(self) -> Dict:
        return {
            "manifest_id": self.manifest_id,
            "domain": self.domain,
            "adaptation": self.adaptation.as_dict(),
            "amplitude": {
                "probability": self.amplitude.probability,
                "x": self.amplitude.x,
                "y": self.amplitude.y,
                "engine": self.amplitude.engine,
            },
            "accuracy_passport": {**self.passport.as_dict(), "sha256": self.passport.sha256()},
            "hardware": self.hardware.as_dict(),
            "oversight": self.oversight.as_dict(),
            "audit": self.audit,
            "reproducibility_hash": self.reproducibility_hash,
        }


def run_variables(
    descriptors: Sequence[VariableDescriptor],
    values: Optional[Sequence[float]] = None,
    *,
    target: float = 1.0,
    budget: Optional[float] = None,
    mapping: str = DEFAULT_MAPPING,
    manifest: Optional[Dict] = None,
    hardware: Optional[HardwareProfile] = None,
    gpg: Optional[AuditEvidence] = None,
    sast: Optional[AuditEvidence] = None,
    sandbox: Optional[AuditEvidence] = None,
) -> OrchestrationResult:
    """Adapt a variable spectrum, run the frozen engine, and attest the result.

    This is the programmatic entry point (no manifest file required). ``manifest``
    may be supplied purely so the audit block binds to its reproducibility hash.
    """
    kwargs = {"mapping": mapping}
    if budget is not None:
        kwargs["budget"] = budget
    adaptation = effective_dimensionality(descriptors, values, **kwargs)

    # The frozen kernel — unchanged. n_eff is guaranteed <= GOLDEN_MAX_N so this
    # always lands in the Rust-Native / Golden-Zone tier.
    amplitude = compute_amplitude(adaptation.engine_qubits, target)
    passport = build_passport(adaptation.engine_qubits, target=target)

    hw = hardware or profile_hardware()
    source_manifest = manifest if manifest is not None else {
        "domain": "custom",
        "variable_count": adaptation.variable_count,
        "target": target,
    }
    audit = build_audit_block(source_manifest, gpg=gpg, sast=sast, sandbox=sandbox)

    # Art.14 meaningful-human-oversight screen (pure observer — reads the SAME
    # kernel, mutates nothing). Kept consistent with the adaptation above by
    # feeding the identical mapping/budget so engine_qubits is reproduced.
    ov_kwargs: Dict = {"target": target, "mapping": mapping}
    if budget is not None:
        ov_kwargs["budget"] = budget
    oversight_report = run_oversight_screen(descriptors, values, **ov_kwargs)

    return OrchestrationResult(
        manifest_id=str((manifest or {}).get("manifest_id", "run_variables")),
        domain=str((manifest or {}).get("domain", "custom")),
        adaptation=adaptation,
        amplitude=amplitude,
        hardware=hw,
        audit=audit,
        reproducibility_hash=compute_reproducibility_hash(source_manifest),
        passport=passport,
        oversight=oversight_report,
    )


def run_manifest(
    manifest=None,
    *,
    text: Optional[str] = None,
    path: Optional[str] = None,
    target: Optional[float] = None,
    mapping: str = DEFAULT_MAPPING,
    hardware: Optional[HardwareProfile] = None,
    gpg: Optional[AuditEvidence] = None,
    sast: Optional[AuditEvidence] = None,
    sandbox: Optional[AuditEvidence] = None,
) -> OrchestrationResult:
    """Execute a full JSON Blueprint manifest end-to-end (fail-closed).

    Args:
        manifest: an already-parsed dict, OR provide ``text`` / ``path`` instead.
        target: override the search-target count ``M`` fed to the engine; if
            omitted, taken from ``core_math_configuration`` or defaults to 1.0.

    Raises:
        BlueprintError: if the manifest is structurally invalid or violates a
            compatibility guardrail — before any computation happens.
    """
    if manifest is None:
        manifest = load_manifest(text=text, path=path)

    # Circuit breakers first: never hand an inconsistent blueprint to the kernel.
    assert_executable(manifest)

    raw_vars = manifest.get("variable_descriptors", [])
    if not raw_vars:
        raise BlueprintError(
            "manifest declares no variable_descriptors; nothing to adapt. "
            "Provide 1..50 dynamic variables or call run_variables directly."
        )

    descriptors, values = descriptors_from_manifest(raw_vars)

    if target is None:
        target = float(
            manifest.get("core_math_configuration", {}).get("target", 1.0)
        )

    return run_variables(
        descriptors,
        values or None,
        target=target,
        mapping=mapping,
        manifest=manifest,
        hardware=hardware,
        gpg=gpg,
        sast=sast,
        sandbox=sandbox,
    )


__all__ = [
    "OrchestrationResult",
    "run_manifest",
    "run_variables",
]
