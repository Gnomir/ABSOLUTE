"""
Real measurement of Stage -1's (K-258) actual speedup on the full descriptor-
computation loop, on the same real Tox21 dataset already used for K-256's
dissertation benchmark (experiments/prefilter_cascade_e2e/) -- not a
synthetic or hand-picked "favorable" batch.

Measures the REAL descriptor-computation loop (parse_smiles + _lipinski +
_pains_alert + compute_ring_descriptors, exactly as run_prefilter_job calls
them) with and without the Stage -1 cheap pre-screen gating it, on the same
7832-compound real dataset, and reports how many compounds Stage -1 actually
catches and how much wall-clock time that saves in practice on THIS dataset
(most drug-like small molecules are well under 500 Da, so the real-world
benefit is dataset-dependent -- reported honestly, not assumed).
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root: run as file or -m

_TOX21_CSV = Path(__file__).resolve().parents[2] / "ABSOLUTE_COLAB" / "data" / "tox21" / "tox21.csv"


def _load_smiles() -> list:
    smiles = []
    with open(_TOX21_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            smi = (row.get("smiles") or "").strip()
            if smi:
                smiles.append(smi)
    return smiles


def main() -> None:
    from api.routes.pharma import _pains_alert
    from api.routes.pharma_library import _LIPINSKI_MW, _lipinski
    from api.utils.cheminformatics import compute_ring_descriptors, parse_smiles
    from core.cheap_smiles_proxy import provably_exceeds_lipinski_mw

    smiles_list = _load_smiles()
    n = len(smiles_list)
    print(f"Real Tox21 dataset: {n} compounds")

    # ── How many does Stage -1 actually catch on THIS real dataset? ──────────
    t0 = time.perf_counter()
    skip_flags = [provably_exceeds_lipinski_mw(s, _LIPINSKI_MW) for s in smiles_list]
    stage_minus1_time = time.perf_counter() - t0
    n_skipped = sum(skip_flags)
    print(f"Stage -1 scan time: {stage_minus1_time:.4f}s for {n} compounds "
          f"({n / stage_minus1_time:.1f} cmpd/s)")
    print(f"Stage -1 catches: {n_skipped}/{n} ({100 * n_skipped / n:.2f}%) "
          f"provably exceed MW={_LIPINSKI_MW} from the raw SMILES alone")

    # ── Baseline: full descriptor loop with NO Stage -1 gating ──────────────
    t0 = time.perf_counter()
    n_ok_baseline = 0
    for smi in smiles_list:
        d = parse_smiles(smi)
        if d.get("error"):
            continue
        _lipinski(d.get("mw"), d.get("logp"), d.get("hbd"), d.get("hba"))
        rb = d.get("rot_bonds")
        if None not in (d.get("mw"), d.get("logp"), d.get("hbd"), d.get("hba"), rb):
            _pains_alert(d.get("mw"), d.get("logp"), d.get("hbd"), d.get("hba"), rb)
        ring = compute_ring_descriptors(smi)
        if not ring.get("error"):
            n_ok_baseline += 1
    baseline_time = time.perf_counter() - t0
    print(f"\n[BASELINE, no Stage -1] {baseline_time:.4f}s for {n} compounds "
          f"({n / baseline_time:.1f} cmpd/s)")

    # ── With Stage -1: skip the RDKit loop entirely for flagged candidates ──
    t0 = time.perf_counter()
    n_ok_gated = 0
    n_skipped_gated = 0
    for smi in smiles_list:
        if provably_exceeds_lipinski_mw(smi, _LIPINSKI_MW):
            n_skipped_gated += 1
            continue
        d = parse_smiles(smi)
        if d.get("error"):
            continue
        _lipinski(d.get("mw"), d.get("logp"), d.get("hbd"), d.get("hba"))
        rb = d.get("rot_bonds")
        if None not in (d.get("mw"), d.get("logp"), d.get("hbd"), d.get("hba"), rb):
            _pains_alert(d.get("mw"), d.get("logp"), d.get("hbd"), d.get("hba"), rb)
        ring = compute_ring_descriptors(smi)
        if not ring.get("error"):
            n_ok_gated += 1
    gated_time = time.perf_counter() - t0
    print(f"[WITH Stage -1]        {gated_time:.4f}s for {n} compounds "
          f"({n / gated_time:.1f} cmpd/s), {n_skipped_gated} skipped")

    speedup = baseline_time / gated_time if gated_time > 0 else float("inf")
    time_saved_pct = 100 * (1 - gated_time / baseline_time)
    print(f"\nReal speedup on this dataset: {speedup:.4f}x "
          f"({time_saved_pct:.2f}% wall-clock time saved)")
    print(f"Sanity check (informal, not a substitute for the real unit tests in "
          f"tests/unit/test_pharma_prefilter.py::TestStageMinus1CheapPreScreen): "
          f"n_ok_baseline={n_ok_baseline}, n_ok_gated={n_ok_gated}, "
          f"n_skipped_gated={n_skipped_gated} -- close but not necessarily exact, "
          f"since a Stage -1-flagged compound may independently also have failed "
          f"ring-descriptor computation in the baseline path for an unrelated reason")


if __name__ == "__main__":
    main()
