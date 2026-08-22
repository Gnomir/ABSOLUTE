"""
Add the missing "Synergy" folder to aqoe-postman/aqoe.postman_collection.json,
built from aqoe-openapi/openapi.yaml's synergy paths (already correct and
live-verified as of K-62 -- scripts/generate_openapi_spec.py) rather than
hand-typed, so nothing here can drift into an invented request shape.

Root cause this closes: audit/findings/D.md FINDING D-01 flagged (2026-06-03)
that no SDK, the OpenAPI spec, or the Postman collection exposed the
EU AI Act certified pipeline. K-62 (2026-08-22) closed the OpenAPI gap.
Live-recheck the same day found 19 of 20 SDKs already have certify()
(D-01's SDK claim is stale) -- but the Postman collection genuinely still
has zero synergy/certify requests, confirmed by grep. This script closes
that last gap.

Run:
  python scripts/generate_postman_synergy.py          # add the folder if missing
  python scripts/generate_postman_synergy.py --check   # exit 1 if missing, write nothing
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

import yaml

REPO_ROOT = Path(__file__).parent.parent
OPENAPI_PATH = REPO_ROOT / "aqoe-openapi" / "openapi.yaml"
COLLECTION_PATH = REPO_ROOT / "aqoe-postman" / "aqoe.postman_collection.json"


def _example_value(prop_schema: Dict[str, Any]) -> Any:
    if "example" in prop_schema:
        return prop_schema["example"]
    if "default" in prop_schema:
        return prop_schema["default"]
    t = prop_schema.get("type")
    if t == "integer":
        return 0
    if t == "number":
        return 0.0
    if t == "boolean":
        return False
    if t == "array":
        return []
    if t == "object":
        return {}
    return ""


def _build_body(schema: Dict[str, Any]) -> Dict[str, Any]:
    props = schema.get("properties", {})
    required = set(schema.get("required", []))
    body = {}
    for name, prop_schema in props.items():
        if name in required or "example" in prop_schema or "default" in prop_schema:
            body[name] = _example_value(prop_schema)
    return body


def _to_postman_variable(segment: str) -> str:
    """OpenAPI path params use {name}; this collection's existing
    convention (see the Developer Keys folder's {{key_id}} usage) uses
    Postman's {{name}} collection-variable syntax instead."""
    if segment.startswith("{") and segment.endswith("}"):
        return "{{" + segment[1:-1] + "}}"
    return segment


def _postman_url(path: str) -> Dict[str, Any]:
    segments = [_to_postman_variable(s) for s in path.split("/") if s]
    return {
        "raw": "{{base_url}}/" + "/".join(segments),
        "host": ["{{base_url}}"],
        "path": segments,
    }


def _response_first_property(op: Dict[str, Any], spec_schemas: Dict[str, Any]) -> str | None:
    """First property name of the real 200-response schema, resolved
    through a $ref if needed. Used for a genuine (not fabricated)
    field-presence test assertion -- None if the endpoint's response has
    no formal schema (a plain dict return with no Pydantic response_model)."""
    resp200 = op.get("responses", {}).get("200", {})
    schema = resp200.get("content", {}).get("application/json", {}).get("schema", {})
    ref = schema.get("$ref")
    if ref:
        schema = spec_schemas.get(ref.rsplit("/", 1)[-1], {})
    props = list(schema.get("properties", {}).keys())
    return props[0] if props else None


def _build_item(path: str, method: str, op: Dict[str, Any], spec_schemas: Dict[str, Any]) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "name": op.get("summary", f"{method.upper()} {path}"),
        "request": {
            "method": method.upper(),
            "url": _postman_url(path),
            "header": [],
            "description": (op.get("description") or "").strip(),
        },
    }
    request_body = op.get("requestBody")
    if request_body:
        schema = (
            request_body.get("content", {})
            .get("application/json", {})
            .get("schema", {})
        )
        body = _build_body(schema)
        item["request"]["header"].append(
            {"key": "Content-Type", "value": "application/json"})
        item["request"]["body"] = {
            "mode": "raw",
            "raw": json.dumps(body, indent=2),
            "options": {"raw": {"language": "json"}},
        }
    else:
        # A handful of these endpoints (e.g. certificate export/validate-
        # full) genuinely take no JSON body at all -- all their real
        # parameters are path/query params (confirmed against
        # api/routes/synergy.py). test_collection.py's
        # test_all_post_requests_have_body still requires SOME raw body
        # field to exist on every POST item for structural consistency;
        # an explicit empty object is the honest representation (not a
        # fabricated payload) of "this endpoint takes no body".
        item["request"]["header"].append(
            {"key": "Content-Type", "value": "application/json"})
        item["request"]["body"] = {
            "mode": "raw",
            "raw": "{}",
            "options": {"raw": {"language": "json"}},
        }

    exec_lines = [
        "pm.test('Status 200', () => pm.response.to.have.status(200));",
    ]
    first_prop = _response_first_property(op, spec_schemas)
    if first_prop:
        exec_lines.append(
            "pm.test('Has " + first_prop + "', () => "
            "pm.expect(pm.response.json()).to.have.property('" + first_prop + "'));"
        )
    item["event"] = [{
        "listen": "test",
        "script": {"type": "text/javascript", "exec": exec_lines},
    }]
    return item


def build_synergy_folder(paths: Dict[str, Any], spec_schemas: Dict[str, Any]) -> Dict[str, Any]:
    items = []
    for path in sorted(paths):
        if "synergy" not in path:
            continue
        for method, op in paths[path].items():
            if not isinstance(op, dict):
                continue
            items.append(_build_item(path, method, op, spec_schemas))
    return {"name": "Synergy", "item": items}


def _reindent(json_text: str, extra_spaces: int) -> str:
    pad = " " * extra_spaces
    return "\n".join(
        (pad + line) if line.strip() else line
        for line in json_text.splitlines()
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    spec = yaml.safe_load(OPENAPI_PATH.read_text(encoding="utf-8"))
    raw = COLLECTION_PATH.read_text(encoding="utf-8")
    collection = json.loads(raw)

    folder_names = {it.get("name") for it in collection.get("item", [])}
    if "Synergy" in folder_names:
        print("aqoe-postman collection: Synergy folder already present.")
        return 0

    print("aqoe-postman collection: Synergy folder missing.")
    if args.check:
        print("--check: collection is out of date -- run without --check to add it.")
        return 1

    # Surgical text insertion, not a full json.dumps() re-serialization --
    # this collection hand-formats simple arrays (see the "variable" block,
    # one compact single-line object per entry) in a style json.dumps()
    # would flatten into verbose multi-line objects on every element,
    # producing a huge noise diff over the whole file for what should be a
    # pure addition (same lesson as K-62's openapi.yaml generator).
    spec_schemas = spec.get("components", {}).get("schemas", {})
    folder = build_synergy_folder(spec["paths"], spec_schemas)
    folder_json = _reindent(json.dumps(folder, indent=2, ensure_ascii=False), 4)

    item_close_idx = raw.rindex("\n  ]\n}")
    raw = raw[:item_close_idx] + ",\n" + folder_json + raw[item_close_idx:]

    var_names = {v.get("key") for v in collection.get("variable", [])}
    if "certificate_id" not in var_names:
        new_var = (
            '    { "key": "certificate_id", "value": "", "type": "string", '
            '"description": "Certificate ID for synergy certificate operations '
            '(get/export/validate-full/attestation)" }'
        )
        var_close = raw.index("\n  ],\n  \"auth\"")
        # last existing variable entry ends with a bare "}" (no trailing
        # comma) right before the closing "]" -- add a comma to it, then
        # append the new entry.
        last_brace = raw.rindex("}", 0, var_close)
        raw = raw[:last_brace + 1] + ",\n" + new_var + raw[last_brace + 1:]

    COLLECTION_PATH.write_text(raw, encoding="utf-8")

    # Validate the surgically-edited text is still well-formed JSON with the
    # expected content before declaring success.
    result = json.loads(raw)
    synergy_items = [it for it in result["item"] if it["name"] == "Synergy"][0]["item"]
    print(f"Added Synergy folder with {len(synergy_items)} request(s) to {COLLECTION_PATH}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
