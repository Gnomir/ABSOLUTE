# -*- coding: utf-8 -*-
"""
domain_policy.py — §1.2 Domain-Driven Poincaré-module policy (Control Plane).

The v2.0.1 requirements make an architectural demand that until now was only a
*declared but inert* manifest field:

    "для домену «Логістика» активується модуль Пуанкаре … для HFT-фінансів на
     рівні Control Plane встановлюється вимога ПРИМУСОВОГО ВИМКНЕННЯ цього
     модуля для мінімізації латентності."

`mathematical_modules.poincare_disk_enabled` existed in the JSON Schema but no
code read it, so a manifest could claim anything and the pipeline would ignore
it — exactly the "declared-but-unenforced" gap. This module closes it at the
Control Plane (NOT in the frozen kernel; the requirements themselves defer the
in-kernel enforcement to "next iterations").

What "the Poincaré module" means here
-------------------------------------
The Poincaré disk metric ``R(N) = tanh(log2(N+1)/10)`` is the kernel's *engine
routing* geometry. Two facts make forcing it off genuinely meaningful and safe:

* Hyperbolic (non-Euclidean) graph modelling is only semantically wanted for
  topology-style domains (``logistics_topology``) — hence REQUIRED ON there.
* HFT / financial analytics is latency-critical (Zero-Bloat) and does not model
  non-Euclidean graphs — hence REQUIRED OFF there.

Crucially this is **compute-neutral**: it normalises a *configuration flag* the
Golden-Zone amplitude path (``golden.evaluate_amplitude``) never consumes, so it
cannot change any ``w_j``, ``n_eff`` or amplitude value. The invariant
``n_eff <= 106`` and byte-identical numerics are untouched — this is purely the
"deterministic guardrail / circuit breaker" layer the DDLA architecture mandates.

API
---
* :func:`enforce_domain_policy` — force the domain-required setting in an owned
  (already-copied) manifest; returns a :class:`DomainPolicyDecision`.
* :func:`apply_domain_policy` — non-mutating convenience returning a fixed copy.
* :func:`check_domain_policy` — STRICT audit: raise if the declared setting
  contradicts the domain's required policy (for CI / compliance gates).
* :func:`domain_policy_status` — pure report, no mutation.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Dict, Optional

# The manifest domain strings (see schemas/gemini_configurator_manifest.json).
# Only domains with a *mandatory* Poincaré stance are listed; everything else
# (molecular_screening*, custom, …) is policy-free and keeps whatever the
# operator declared. Keeping this a data table — not inline ifs — so the policy
# is auditable in one glance and extendable without touching logic.
DOMAIN_REQUIRES_POINCARE: Dict[str, bool] = {
    "logistics_topology": True,    # non-Euclidean graph modelling wanted
    "financial_analytics": False,  # HFT / Zero-Bloat: forced OFF for latency
}

_SETTING_KEY = "poincare_disk_enabled"


class DomainPolicyError(ValueError):
    """A declared module configuration contradicts its domain's required policy."""


@dataclass(frozen=True)
class DomainPolicyDecision:
    """Outcome of evaluating (and possibly enforcing) the domain policy."""

    domain: str
    required: Optional[bool]      # what the domain mandates (None == free)
    declared: Optional[bool]      # what the operator asked for
    enforced: Optional[bool]      # the authoritative value after enforcement
    changed: bool                 # True iff enforcement overrode the declaration

    @property
    def is_conformant(self) -> bool:
        """True if nothing had to be overridden (or the domain is policy-free)."""
        return not self.changed

    def as_dict(self) -> dict:
        return {
            "domain": self.domain,
            "poincare_required": self.required,
            "poincare_declared": self.declared,
            "poincare_enforced": self.enforced,
            "changed": self.changed,
        }


def required_poincare_setting(domain: Optional[str]) -> Optional[bool]:
    """The mandated ``poincare_disk_enabled`` for ``domain`` (``None`` == free)."""
    if not isinstance(domain, str):
        return None
    return DOMAIN_REQUIRES_POINCARE.get(domain)


def resolve_poincare_enabled(domain: Optional[str], *, default: bool = True) -> bool:
    """Bridge: the *kernel* ``poincare_enabled`` flag for ``router.compute_amplitude``.

    Maps a Blueprint domain onto the §1.2 in-kernel Poincaré-module switch
    (`router.dispatch_engine` / `compute_amplitude(poincare_enabled=...)`):

    * ``financial_analytics`` (HFT) -> ``False`` (raw-integer path, no tanh/log2)
    * ``logistics_topology``        -> ``True``  (hyperbolic-radius path)
    * policy-free / unknown         -> ``default`` (True unless overridden)

    Direction of dependency matters: the Control Plane reads the domain and
    passes a plain bool *into* the kernel; the kernel never imports this module,
    so the frozen-kernel/SSOT layering stays intact. Either setting yields the
    same engine and amplitude (see `router.dispatch_engine`) — this only chooses
    how much work the routing decision does.
    """
    required = required_poincare_setting(domain)
    return default if required is None else required


def _evaluate(manifest: Dict[str, Any], *, mutate: bool) -> DomainPolicyDecision:
    """Compute the decision; when ``mutate`` and an owned ``mathematical_modules``
    dict exists, force the required setting into it. Never *creates* the
    ``mathematical_modules`` key on a manifest that lacks it (so unrelated
    test fixtures / partial dicts are left structurally untouched).
    """
    domain = manifest.get("domain")
    required = required_poincare_setting(domain)
    modules = manifest.get("mathematical_modules")
    has_block = isinstance(modules, dict)
    declared = modules.get(_SETTING_KEY) if has_block else None

    if required is None or not has_block:
        # Policy-free domain, or no module block to write into → keep declared.
        return DomainPolicyDecision(
            domain=str(domain or ""),
            required=required,
            declared=declared,
            enforced=declared,
            changed=False,
        )

    if declared == required:
        return DomainPolicyDecision(
            domain=str(domain), required=required, declared=declared,
            enforced=required, changed=False,
        )

    # Mismatch against a mandatory stance → force it (примусово).
    if mutate:
        modules[_SETTING_KEY] = required
    return DomainPolicyDecision(
        domain=str(domain), required=required, declared=declared,
        enforced=required, changed=True,
    )


def enforce_domain_policy(manifest: Dict[str, Any]) -> DomainPolicyDecision:
    """Force the domain-required Poincaré setting **into the given dict**.

    The caller must pass a manifest it owns (a private copy). Prefer
    :func:`apply_domain_policy` when you do not want to mutate in place.
    """
    return _evaluate(manifest, mutate=True)


def apply_domain_policy(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Return a deep copy of ``manifest`` with the domain policy enforced."""
    adjusted = copy.deepcopy(manifest)
    enforce_domain_policy(adjusted)
    return adjusted


def apply_and_report(manifest: Dict[str, Any]):
    """Return ``(fixed_copy, decision)`` without touching the input manifest."""
    adjusted = copy.deepcopy(manifest)
    decision = enforce_domain_policy(adjusted)
    return adjusted, decision


def domain_policy_status(manifest: Dict[str, Any]) -> DomainPolicyDecision:
    """Pure report of the policy for ``manifest``; mutates nothing."""
    return _evaluate(manifest, mutate=False)


def check_domain_policy(manifest: Dict[str, Any]) -> DomainPolicyDecision:
    """STRICT gate: raise :class:`DomainPolicyError` if the declaration breaks a
    mandatory domain stance. For CI / compliance audit — does NOT auto-correct.
    """
    decision = domain_policy_status(manifest)
    if decision.required is not None and decision.declared != decision.required:
        stance = "DISABLED" if not decision.required else "ENABLED"
        raise DomainPolicyError(
            f"domain {decision.domain!r} requires the Poincaré module to be "
            f"{stance} (poincare_disk_enabled={decision.required}), but the "
            f"Blueprint declares {decision.declared!r} — refusing (Zero-Bloat / "
            "domain-coherence circuit breaker)."
        )
    return decision


__all__ = [
    "DOMAIN_REQUIRES_POINCARE",
    "DomainPolicyError",
    "DomainPolicyDecision",
    "required_poincare_setting",
    "resolve_poincare_enabled",
    "enforce_domain_policy",
    "apply_domain_policy",
    "apply_and_report",
    "domain_policy_status",
    "check_domain_policy",
]
