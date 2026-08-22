"""
Merge undocumented public endpoints into aqoe-openapi/openapi.yaml,
sourced verbatim from the live FastAPI schema (api.gateway.app.openapi()) --
never hand-typed, so nothing here can drift into invented descriptions or
example values.

Root cause this closes for good: aqoe-openapi/openapi.yaml is hand-curated
(only a deliberate public subset of the ~450 live routes is meant to be
documented -- internal/admin/auth endpoints are correctly excluded). That
curation previously had no feedback loop: audit/findings/D.md FINDING D-04
found 7 (actually 11, live-recounted 2026-08-22) /synergy/* endpoints
silently missing from the spec, and there was no mechanism to catch the
next omission automatically.

Scope rule: a live path is "in scope" for this merge iff it carries an
OpenAPI tag that the yaml's own top-level `tags:` list already declares
(pharma, synergy, ...). That is the existing curation's own signal for
"this category is meant to be public" -- confirmed empirically: `core`,
`developer`, `industry`, `utilities` tags currently have ZERO live route
matches (those live routes aren't tagged that way at all), so this rule
adds nothing for them and only ever fills the pharma/synergy-shaped gap
it was built to close, not the ~436 internal routes.

Run:
  python scripts/generate_openapi_spec.py          # merge missing paths in place
  python scripts/generate_openapi_spec.py --check  # exit 1 if out of date, write nothing (CI gate)
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict, Set

import yaml

REPO_ROOT = Path(__file__).parent.parent
YAML_PATH = REPO_ROOT / "aqoe-openapi" / "openapi.yaml"


def _collect_schema_refs(node: Any, out: Set[str]) -> None:
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            out.add(ref.rsplit("/", 1)[-1])
        for v in node.values():
            _collect_schema_refs(v, out)
    elif isinstance(node, list):
        for v in node:
            _collect_schema_refs(v, out)


def _dump_indented(data: Dict[str, Any], indent_spaces: int) -> str:
    text = yaml.dump(data, default_flow_style=False, sort_keys=False,
                      allow_unicode=True, width=100)
    pad = " " * indent_spaces
    return "\n".join((pad + line) if line.strip() else "" for line in text.splitlines())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                     help="exit 1 if out of date; write nothing")
    args = ap.parse_args()

    os.environ.setdefault("TEST_MODE", "true")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    from api.gateway import app  # noqa: E402  (env must be set first)

    live = app.openapi()
    live_paths: Dict[str, Any] = live["paths"]
    live_schemas: Dict[str, Any] = live.get("components", {}).get("schemas", {})

    doc_text = YAML_PATH.read_text(encoding="utf-8")
    doc = yaml.safe_load(doc_text)
    doc_tags: Set[str] = {t["name"] for t in doc.get("tags", [])}
    doc_paths: Set[str] = set(doc.get("paths", {}).keys())
    doc_schema_names: Set[str] = set((doc.get("components", {}) or {}).get("schemas", {}).keys())

    tag_live_paths: Dict[str, Set[str]] = {}
    for path, item in live_paths.items():
        for method, op in item.items():
            if not isinstance(op, dict):
                continue
            for t in (op.get("tags") or []):
                tag_live_paths.setdefault(t, set()).add(path)

    missing_paths = sorted(
        {p for tag in doc_tags for p in tag_live_paths.get(tag, set())} - doc_paths
    )

    if not missing_paths:
        print("aqoe-openapi/openapi.yaml: 0 undocumented public endpoints (up to date).")
        return 0

    print(f"{len(missing_paths)} undocumented public endpoint(s):")
    for p in missing_paths:
        print(f"  {p}")

    if args.check:
        print("\n--check: yaml is out of date -- run without --check to merge.")
        return 1

    needed_schemas: Set[str] = set()
    for p in missing_paths:
        _collect_schema_refs(live_paths[p], needed_schemas)
    grew = True
    while grew:
        grew = False
        for name in list(needed_schemas):
            before = len(needed_schemas)
            if name in live_schemas:
                _collect_schema_refs(live_schemas[name], needed_schemas)
            if len(needed_schemas) > before:
                grew = True

    new_schema_names = sorted(
        n for n in (needed_schemas - doc_schema_names) if n in live_schemas
    )

    if new_schema_names:
        schemas_block = {n: live_schemas[n] for n in new_schema_names}
        schemas_text = _dump_indented(schemas_block, 4)
        marker = "\npaths:\n"
        idx = doc_text.index(marker)
        doc_text = (
            doc_text[:idx].rstrip("\n") + "\n\n"
            + "  # ── Auto-merged component schemas (scripts/generate_openapi_spec.py) ──\n"
            + schemas_text + "\n"
            + doc_text[idx:]
        )
        print(f"Merged {len(new_schema_names)} new component schema(s): {new_schema_names}")

    paths_block = {p: live_paths[p] for p in missing_paths}
    paths_text = _dump_indented(paths_block, 2)
    doc_text = (
        doc_text.rstrip("\n") + "\n\n"
        + "# ── Auto-merged from the live FastAPI schema (scripts/generate_openapi_spec.py) ──\n"
        + paths_text + "\n"
    )

    YAML_PATH.write_text(doc_text, encoding="utf-8")
    print(f"\nMerged {len(missing_paths)} path(s) into {YAML_PATH}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
