"""Machine check of the core freeze (ISS-036) — replaces hand-written hashes.

    python scripts/verify_core_freeze.py                      # check, exit 1 on any drift
    python scripts/verify_core_freeze.py --sync               # copy canonical artifacts to their copies
    python scripts/verify_core_freeze.py --update --reason "ISS-xxx: ..."   # re-baseline after an approved change

Text sources are hashed with CRLF→LF normalisation (independent of core.autocrlf);
binaries are hashed raw. Every deployed copy of a compiled artifact must be byte-identical
to its canonical build — stale copies are moved to archive/stale_binaries/ by --sync.
"""
import argparse
import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "core" / "freeze_manifest.json"
BINARY = {".wasm", ".pyd", ".so"}


def digest(path: Path) -> str:
    data = path.read_bytes()
    if path.suffix not in BINARY:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def load() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def check(manifest: dict) -> list:
    """Return a list of human-readable problems (empty = frozen core intact)."""
    problems = []
    for rel, expected in manifest["frozen"].items():
        p = ROOT / rel
        if not p.exists():
            problems.append(f"MISSING frozen file {rel}")
        elif digest(p) != expected:
            problems.append(f"CHANGED frozen file {rel} (approve + --update --reason)")
    for canon, spec in manifest["artifacts"].items():
        c = ROOT / canon
        if not c.exists():
            continue  # not built on this machine; copies are checked once it is
        h = digest(c)
        if spec.get("sha256") and h != spec["sha256"]:
            problems.append(f"CHANGED artifact {canon} (rebuild from frozen source or --update)")
        for rel in spec["copies"]:
            cp = ROOT / rel
            if cp.exists() and digest(cp) != h:
                problems.append(f"STALE copy {rel} != {canon} (run --sync)")
    return problems


def sync(manifest: dict) -> None:
    for canon, spec in manifest["artifacts"].items():
        c = ROOT / canon
        if not c.exists():
            continue
        h = digest(c)
        for rel in spec["copies"]:
            cp = ROOT / rel
            if cp.exists() and digest(cp) == h:
                continue
            if cp.exists():
                keep = ROOT / "archive" / "stale_binaries" / f"{rel}.{digest(cp)[:12]}"
                keep.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(cp), str(keep))
                print(f"archived {rel} -> {keep.relative_to(ROOT)}")
            cp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(c, cp)
            print(f"synced   {rel} <- {canon}")


def update(manifest: dict, reason: str) -> None:
    changed = []
    for rel in manifest["frozen"]:
        h = digest(ROOT / rel)
        if h != manifest["frozen"][rel]:
            manifest["frozen"][rel] = h
            changed.append(rel)
    for canon, spec in manifest["artifacts"].items():
        if "sha256" in spec and (ROOT / canon).exists():
            h = digest(ROOT / canon)
            if h != spec["sha256"]:
                spec["sha256"] = h
                changed.append(canon)
    manifest["amendments"].append(
        {"date": datetime.date.today().isoformat(), "reason": reason, "changed": changed})
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"re-baselined {len(changed)} entr{'y' if len(changed) == 1 else 'ies'}: {changed}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sync", action="store_true")
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--reason")
    a = ap.parse_args()
    m = load()
    if a.update:
        if not a.reason:
            ap.error("--update requires --reason (who approved what, journal id)")
        update(m, a.reason)
        m = load()
    if a.sync:
        sync(m)
    problems = check(m)
    for p in problems:
        print(p)
    print("CORE FREEZE: OK" if not problems else f"CORE FREEZE: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
