"""One-off merge script (28.08.2026, partner request: expand 20 -> 30
curated targets). Builds ONLY the 10 new TARGETS entries added to
build_target_reference_ligands.py (ar/esr1/bcl2/idh1/idh2/ezh2/top1/
hdac1/dpp4/ptgs2) and merges them into the existing joblib in place --
does NOT touch the 20 already-built targets, avoiding the corruption
incident from the ALK/MET-era blind full-rebuild (K-147: a rate-limited
full rerun wiped 7 already-built targets down to just EGFR, recovered
via git checkout).

Retries each target on ChEMBL 500s (confirmed real server instability,
not classic rate-limiting -- K-148/CDK4 precedent), not just once.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import joblib
from build_target_reference_ligands import TARGETS, build_target, OUT_PATH, log

NEW_KEYS = ["ar", "esr1", "bcl2", "idh1", "idh2", "ezh2", "top1", "hdac1", "dpp4", "ptgs2"]


def build_with_retries(key: str, cfg: dict, max_attempts: int = 4):
    for attempt in range(1, max_attempts + 1):
        entry = build_target(key, cfg)
        if entry is not None:
            return entry
        log(f"  {key}: attempt {attempt}/{max_attempts} failed, retrying in {attempt * 15}s...")
        time.sleep(attempt * 15)
    return None


def main():
    existing = joblib.load(OUT_PATH)
    data, alias_map, manifest = existing["data"], existing["alias_map"], existing["manifest"]
    log(f"Loaded existing joblib: {len(data)} targets already present: {sorted(data.keys())}")

    built, failed = [], []
    for key in NEW_KEYS:
        if key in data:
            log(f"  {key}: already present, skipping")
            continue
        cfg = TARGETS[key]
        entry = build_with_retries(key, cfg)
        if entry is None:
            log(f"  {key}: FAILED after retries")
            failed.append(key)
            continue
        data[key] = entry
        for alias in cfg["aliases"]:
            alias_map[alias] = key
        built.append(key)
        # Save after every successful target so a later failure doesn't
        # lose earlier progress in this same run.
        manifest["targets"] = {
            k: {"chembl_target_id": v["chembl_target_id"], "target_name": v["target_name"],
                "n_compounds": v["n_compounds"], "aliases": v["aliases"]}
            for k, v in data.items()
        }
        manifest["unresolved_or_empty"] = [k for k in TARGETS if k not in data]
        manifest["built_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        joblib.dump({"data": data, "alias_map": alias_map, "manifest": manifest}, OUT_PATH, compress=3)
        log(f"  {key}: OK, {entry['n_compounds']} compounds -- saved ({len(data)} targets total)")

    log(f"Done. Built: {built}. Failed: {failed}. Total targets now: {len(data)}")


if __name__ == "__main__":
    main()
