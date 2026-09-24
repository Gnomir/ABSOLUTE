"""ISOLATED EXPERIMENT -- standalone (torch-free) Mordred descriptor cache
builder for Part 29 (24.09.2026).

WHY THIS FILE EXISTS: the first Part 29 attempt called
compute_mordred_matrix() (mordred's own multiprocessing pool, Windows
'spawn') from INSIDE run_part29_pytorch_mordred_descriptors.py, which
already imports torch + aqua_lorentz_pytorch at module level. Windows
'spawn' re-executes the whole __main__ module in every worker process, so
all 12 workers redundantly re-imported torch (heavy) and rebuilt the full
1613-descriptor Mordred Calculator before doing any real work -- live-
measured: still stuck in that import phase after 39 minutes wall-clock
(process killed, confirmed via `Get-Process` CPU-time barely moving and
zero data-ready log line). The identical computation, run standalone with
NO torch import anywhere in the process tree, took 249.6s (verified
2026-09-24). This script reproduces that fast, torch-free path and caches
the result to disk so the training script never needs to invoke Mordred's
multiprocessing pool itself.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

CACHE_PATH = Path(__file__).parent / "_mordred_b3db_cache.json"


def main():
    import prepare_b3db_mordred as m
    from prepare_b3db_multitoken import load_valid_rows

    rows = load_valid_rows(limit_scan=7807)
    print(f"[INFO] {len(rows)} RDKit-parseable, labeled B3DB molecules scanned", flush=True)

    t0 = time.time()
    raw_matrix = m.compute_mordred_matrix(rows, nproc=None)
    print(f"[INFO] Mordred matrix computed in {time.time()-t0:.1f}s", flush=True)

    stable = []
    for name in m._CATALOGUE_ORDER:
        if all(m._is_finite_number(row.get(name)) for row in raw_matrix):
            stable.append(name)
    print(f"[INFO] {len(stable)} of {len(m._CATALOGUE_ORDER)} descriptors "
          f"finite across ALL {len(rows)} molecules -> max seq_len="
          f"{len(stable)//63}", flush=True)

    cache = {
        "n_rows": len(rows),
        "smiles": [r["SMILES"].strip() for r in rows],
        "labels": [r["BBB+/BBB-"].strip() for r in rows],
        "stable_descriptor_names": stable,
        "matrix": [[row[n] for n in stable] for row in raw_matrix],
    }
    CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")
    print(f"[INFO] cache written to {CACHE_PATH} "
          f"({CACHE_PATH.stat().st_size/1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    main()
