# -*- coding: utf-8 -*-
"""Reproducibility receipts — a general-purpose, stateless proof that a
given (method, inputs, seed) triple deterministically produces a given
output.

2026-08-13 (ROADMAP: pain-point analysis of quantum-cloud screening costs
found in docs/roadmaps/... lab_bottlenecks_roadmap.md — Point A, the
partner's chosen first fundamental direction). NISQ hardware cannot offer
this: shot noise and inter-session calibration drift mean the same
circuit run twice can give different results, so a cloud quantum vendor
can only sell a probabilistic estimate, never a reproducibility proof.
A deterministic, seeded, locally-run computation (this platform's native
2-exchange/tabu/2-opt solvers, the O(1) analytical formula) genuinely can
offer one -- this module makes that provable, not just claimed.

What this proves: the computation is deterministic and reproducible (same
input -> bit-identical output, independently re-checkable by anyone via
verify_reproducibility()). What this does NOT prove: that the underlying
model/heuristic is scientifically accurate -- that is a separate, already
honestly-disclosed question (see the *_note/methodology_note fields built
earlier this session). Conflating the two would repeat exactly the
overclaiming pattern this session's independent audit found and flagged.

Stateless by design: a receipt is self-contained (input_hash + output_hash
+ code_version) and re-checked by RECOMPUTING from the caller-supplied
original inputs, not by looking up a stored database record -- "recompute
and compare" is a strictly stronger guarantee than "trust our archive."
"""
from __future__ import annotations

import hashlib
import json
import logging
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parent.parent

_code_version_lock = threading.Lock()
_code_version_cache: Optional[str] = None


def get_code_version() -> str:
    """Best-effort short git commit hash of the running code, cached at
    first call. Falls back to "unknown" when .git is unavailable (e.g. a
    stripped production Docker image with no build-arg version pipeline
    yet -- see the plan's explicit Phase 2 note) rather than fabricating
    a version string."""
    global _code_version_cache
    if _code_version_cache is not None:
        return _code_version_cache
    with _code_version_lock:
        if _code_version_cache is not None:
            return _code_version_cache
        try:
            result = subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=str(_REPO_ROOT), capture_output=True, text=True, timeout=5,
            )
            version = result.stdout.strip() if result.returncode == 0 else ""
        except Exception as e:
            logger.debug("get_code_version: git unavailable: %r", e)
            version = ""
        _code_version_cache = version or "unknown"
        return _code_version_cache


def _canonical_json(obj: Any) -> str:
    """Deterministic JSON serialization -- same pattern already used by
    api/utils/eu_ai_act.py::issue_certificate() for its immutable_hash.
    Callers are responsible for rounding float fields to a stated
    precision before passing them in (same contract as issue_certificate),
    so this doesn't need its own float-canonicalization scheme."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, default=str)


def compute_receipt(
    method: str,
    inputs: Dict[str, Any],
    output: Dict[str, Any],
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """Compute a reproducibility receipt for one (method, inputs, seed)
    -> output computation.

    Returns a dict with: method, seed, code_version, input_hash,
    output_hash, receipt_hash, issued_at.
    """
    code_version = get_code_version()
    input_hash = hashlib.sha256(_canonical_json(inputs).encode("utf-8")).hexdigest()
    output_hash = hashlib.sha256(_canonical_json(output).encode("utf-8")).hexdigest()
    receipt_payload = f"{method}|{seed}|{input_hash}|{output_hash}|{code_version}"
    receipt_hash = hashlib.sha256(receipt_payload.encode("utf-8")).hexdigest()

    return {
        "method": method,
        "seed": seed,
        "code_version": code_version,
        "input_hash": input_hash,
        "output_hash": output_hash,
        "receipt_hash": receipt_hash,
        "issued_at": datetime.now(timezone.utc).isoformat(),
    }


def verify_reproducibility(
    method: str,
    inputs: Dict[str, Any],
    seed: Optional[int],
    claimed_output_hash: str,
    recompute_fn: Callable[..., Dict[str, Any]],
) -> Dict[str, Any]:
    """Recompute the result live from the original inputs and check
    whether its output_hash matches what was claimed -- proof by
    recomputation, not a lookup against a stored record.

    recompute_fn is called as recompute_fn(**inputs, seed=seed) if seed
    is not None, else recompute_fn(**inputs).
    """
    kwargs = dict(inputs)
    if seed is not None:
        kwargs["seed"] = seed
    recomputed_output = recompute_fn(**kwargs)
    recomputed_receipt = compute_receipt(method, inputs, recomputed_output, seed=seed)
    recomputed_output_hash = recomputed_receipt["output_hash"]

    return {
        "reproducible": recomputed_output_hash == claimed_output_hash,
        "recomputed_output_hash": recomputed_output_hash,
        "claimed_output_hash": claimed_output_hash,
        "code_version": recomputed_receipt["code_version"],
    }
