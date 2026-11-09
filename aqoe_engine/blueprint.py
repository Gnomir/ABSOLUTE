# -*- coding: utf-8 -*-
"""
blueprint.py — System Blueprint (manifest) loading, validation & reproducibility.

Control-plane gatekeeper of the LogScalar Core™ DDLA architecture. The LLM
orchestrator (Gemini Configurator) produces a JSON Blueprint; NOTHING is handed
to the deterministic Rust/Python compute kernel until it passes the validators
here — this is the "deterministic guardrail / circuit breaker" layer from the
v2.0 manifesto (EU AI Act Article 9: human-in-the-loop, controlled execution).

Design constraints
------------------
* Pure standard library. ``jsonschema`` is NOT a dependency of this package, so
  a small, explicit JSON-Schema-subset validator is implemented here. It covers
  exactly the keywords used by ``schemas/gemini_configurator_manifest.json``
  (type/object/array/enum/pattern/required/minItems/maxItems/minimum/maximum/
  items/properties) and nothing more — no silent "anything goes".
* Honesty over convenience. Duplicate JSON keys (which ``json.loads`` silently
  collapses) are detected and reported, and the ``reproducibility_hash`` is a
  REAL sha256 over the canonical manifest, never a hard-coded placeholder.

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

_SCHEMA_PATH = os.path.join(
    os.path.dirname(__file__), "schemas", "gemini_configurator_manifest.json"
)

_HEX64 = re.compile(r"^[a-fA-F0-9]{64}$")


class BlueprintError(ValueError):
    """A manifest failed a structural or guardrail check."""


def load_schema() -> Dict[str, Any]:
    """Load the GeminiConfiguratorManifest JSON Schema from the package."""
    with open(_SCHEMA_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ── Duplicate-key detection ───────────────────────────────────────────────────
def _pairs_no_dup(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    keys = [k for k, _ in pairs]
    dups = {k for k in keys if keys.count(k) > 1}
    if dups:
        raise BlueprintError(
            "manifest contains duplicate JSON keys (ambiguous configuration): "
            + ", ".join(sorted(dups))
        )
    return dict(pairs)


def load_manifest(text: Optional[str] = None, *, path: Optional[str] = None) -> Dict[str, Any]:
    """Parse a manifest from a string or file path, rejecting duplicate keys.

    Raises:
        BlueprintError: on invalid JSON or duplicate keys.
    """
    if (text is None) == (path is None):
        raise BlueprintError("provide exactly one of `text` or `path`")
    raw = text if text is not None else open(path, "r", encoding="utf-8").read()
    return json.loads(raw, object_pairs_hook=_pairs_no_dup)


# ── Minimal JSON-Schema-subset validator ──────────────────────────────────────
_TYPE_MAP = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
}


def _type_name(value: Any) -> str:
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "null"


def _validate(value: Any, schema: Dict[str, Any], path: str, errors: List[str]) -> None:
    expected = schema.get("type")
    if expected is not None:
        py = _TYPE_MAP.get(expected)
        # bool is a subclass of int in Python — reject bools for numeric types.
        ok = py is not None and isinstance(value, py) and not (
            expected in ("integer", "number") and isinstance(value, bool)
        )
        if not ok:
            errors.append(
                f"{path}: expected type {expected!r}, got {_type_name(value)}"
            )
            return

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} is not one of {schema['enum']}")

    if expected == "object" or "properties" in schema or "required" in schema:
        if isinstance(value, dict):
            for req in schema.get("required", []):
                if req not in value:
                    errors.append(f"{path}: missing required key {req!r}")
            props = schema.get("properties", {})
            for key, subschema in props.items():
                if key in value:
                    _validate(value[key], subschema, f"{path}.{key}", errors)

    if expected == "array" and isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(
                f"{path}: has {len(value)} items, minimum {schema['minItems']}"
            )
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(
                f"{path}: has {len(value)} items, maximum {schema['maxItems']}"
            )
        item_schema = schema.get("items")
        if item_schema:
            for i, item in enumerate(value):
                _validate(item, item_schema, f"{path}[{i}]", errors)

    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: {value!r} does not match {schema['pattern']!r}")
        if schema.get("format") == "uri" and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:", value):
            errors.append(f"{path}: {value!r} is not a valid URI")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")


def validate_manifest(manifest: Dict[str, Any], *, schema: Optional[Dict[str, Any]] = None) -> List[str]:
    """Return a list of validation errors (empty == valid)."""
    errors: List[str] = []
    _validate(manifest, schema or load_schema(), "$", errors)
    return errors


def assert_manifest_valid(manifest: Dict[str, Any]) -> None:
    """Raise :class:`BlueprintError` if the manifest violates the schema."""
    errors = validate_manifest(manifest)
    if errors:
        raise BlueprintError(
            "manifest failed schema validation:\n  - " + "\n  - ".join(errors)
        )


# ── Compatibility guardrail (circuit breaker) ─────────────────────────────────
def assert_executable(manifest: Dict[str, Any]) -> None:
    """Domain-compatibility checks beyond raw schema shape.

    These implement the manifesto's "compatibility circuit breaker": a
    structurally-valid manifest can still be nonsensical for execution and is
    rejected here, before the compute kernel ever sees it.
    """
    assert_manifest_valid(manifest)

    n_vars = len(manifest.get("variable_descriptors", []))
    declared = (
        manifest.get("core_math_configuration", {})
        .get("dynamic_variables_count")
    )
    if declared is not None and n_vars and declared != n_vars:
        raise BlueprintError(
            f"declared dynamic_variables_count={declared} but "
            f"{n_vars} variable_descriptors present (inconsistent blueprint)"
        )

    gzi = (
        manifest.get("core_math_configuration", {})
        .get("golden_zone_invariant", {})
    )
    if gzi.get("soft_clipping_enabled") and "max_n_eff_limit" in gzi:
        from .golden import GOLDEN_MAX_N

        if float(gzi["max_n_eff_limit"]) > GOLDEN_MAX_N:
            raise BlueprintError(
                f"max_n_eff_limit={gzi['max_n_eff_limit']} exceeds the Golden "
                f"Zone ceiling GOLDEN_MAX_N={GOLDEN_MAX_N} (would risk the "
                "Mantissa Horizon — refuse to execute)"
            )


# ── Real reproducibility hash ─────────────────────────────────────────────────
def compute_reproducibility_hash(manifest: Dict[str, Any]) -> str:
    """Deterministic sha256 (64 hex) over the canonical manifest.

    Canonicalisation: ``sort_keys=True``, no insignificant whitespace, ensure_ascii.
    Two logically identical manifests therefore always hash identically.
    """
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


__all__ = [
    "BlueprintError",
    "load_schema",
    "load_manifest",
    "validate_manifest",
    "assert_manifest_valid",
    "assert_executable",
    "compute_reproducibility_hash",
]
