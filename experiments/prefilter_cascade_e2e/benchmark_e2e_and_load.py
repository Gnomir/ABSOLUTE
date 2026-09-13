"""
Real end-to-end (HTTP + Postgres + FastAPI BackgroundTasks) throughput,
concurrent-load, and correctness benchmark for the Batch Grover Pre-Filter
3-stage cascade (K-249..K-255, audit/findings/K.md).

This is DELIBERATELY separate from experiments/prefilter_zero_io|
hilbert_tree|entropic_tensor/, which measure each stage's own pure-Python/
numpy algorithmic throughput in isolation. This script measures what a
real client actually experiences going through the full stack: HTTP
upload -> license/account resolution -> FastAPI BackgroundTasks job ->
all 3 stages -> Postgres write -> HTTP poll -- against a LIVE running
`api` Docker container, never mocked.

Real data: ABSOLUTE_COLAB/data/tox21/tox21.csv (7832 real Tox21/PubChem
compounds, already used elsewhere in this repo for the AQUA Tox21
benchmark) -- not synthetic SMILES.

Usage:
    docker compose up -d   # api + postgres + redis must be running
    PYTHONIOENCODING=utf-8 python -m experiments.prefilter_cascade_e2e.benchmark_e2e_and_load
"""
from __future__ import annotations

import csv
import io
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

import httpx

_BASE = "http://localhost:8000/api/v1"
_TOX21_CSV = Path(__file__).resolve().parents[2] / "ABSOLUTE_COLAB" / "data" / "tox21" / "tox21.csv"
_RESULTS_DIR = Path(__file__).resolve().parent
_ADMIN_USER = "admin"
_ADMIN_PASSWORD = "Admin123!"


# ── Data loading ──────────────────────────────────────────────────────────────

def load_tox21_subset(n: int, offset: int = 0) -> bytes:
    """Real compounds, id,smiles CSV -- no synthetic/fabricated SMILES."""
    rows: List[Tuple[str, str]] = []
    with open(_TOX21_CSV, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if i < offset:
                continue
            smiles = (row.get("smiles") or "").strip()
            mol_id = (row.get("mol_id") or "").strip()
            if smiles:
                rows.append((mol_id or f"CMP_{i:06d}", smiles))
            if len(rows) >= n:
                break
    lines = ["id,smiles"] + [f"{cid},{smi}" for cid, smi in rows]
    return ("\n".join(lines) + "\n").encode("utf-8"), len(rows)


# ── Auth ──────────────────────────────────────────────────────────────────────

def _new_authenticated_client() -> httpx.Client:
    # JWT cookie alone resolves to the account's own (free-tier, 100 compute
    # unit) license row -- confirmed live: a 100-compound batch (500 compute
    # units, qubits = n*5) was rejected 403 without this header. The test
    # license key (docs/TESTING.md) raises the ceiling for this real load
    # test the same way a real client's own paid/unlimited license would.
    client = httpx.Client(base_url=_BASE, timeout=120.0, headers={"X-License-Key": "UNLIMITED-TEST-KEY-DEV"})
    r = client.post("/auth/login", json={"user_id": _ADMIN_USER, "password": _ADMIN_PASSWORD})
    r.raise_for_status()
    return client


def _client_from_cookies(cookies: httpx.Cookies) -> httpx.Client:
    """Reuse an already-authenticated session's cookies for a new client --
    a real concurrent client authenticates ONCE and reuses the session, it
    never re-POSTs /auth/login per request. Confirmed live: doing the naive
    thing (each thread calling _new_authenticated_client()) tripped
    /auth/login's own rate limiter (429) well before the prefilter cascade
    itself was ever exercised at concurrency=10 -- a real, but orthogonal,
    finding about the auth endpoint, not the cascade under test."""
    return httpx.Client(base_url=_BASE, timeout=120.0,
                         headers={"X-License-Key": "UNLIMITED-TEST-KEY-DEV"}, cookies=cookies)


# ── Core upload+poll primitive ────────────────────────────────────────────────

def upload_and_wait(
    client: httpx.Client, csv_bytes: bytes, filename: str, *,
    min_score: float = 0.85, top_k: int = 10_000, pharmacophore_dim_n: float = 78.0,
    target_pocket_volume_angstrom3: float = 250.0, timeout_s: float = 180.0,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    files = {"file": (filename, csv_bytes, "text/csv")}
    data = {
        "min_score": min_score, "top_k": top_k,
        "pharmacophore_dim_n": pharmacophore_dim_n,
        "target_pocket_volume_angstrom3": target_pocket_volume_angstrom3,
    }
    r = client.post("/pharma/prefilter/upload", files=files, data=data)
    r.raise_for_status()
    upload_latency = time.perf_counter() - t0
    job_id = r.json()["job_id"]

    poll_t0 = time.perf_counter()
    deadline = poll_t0 + timeout_s
    job: Dict[str, Any] = {}
    poll_count = 0
    while time.perf_counter() < deadline:
        rr = client.get(f"/pharma/prefilter/jobs/{job_id}")
        rr.raise_for_status()
        job = rr.json()
        poll_count += 1
        if job.get("status") in ("completed", "failed"):
            break
        time.sleep(0.15)
    completion_latency = time.perf_counter() - poll_t0
    total_wall = time.perf_counter() - t0

    return {
        "job_id": job_id,
        "upload_latency_s": upload_latency,
        "completion_latency_s": completion_latency,
        "total_wall_s": total_wall,
        "poll_count": poll_count,
        "job": job,
    }


# ── 1. Scale benchmark (single client, increasing batch size) ────────────────

def run_scale_benchmark(client: httpx.Client) -> List[Dict[str, Any]]:
    sizes = [100, 1_000, 7_832]  # 7_832 = full real Tox21 file (max real size < 10k limit)
    results = []
    for n in sizes:
        csv_bytes, actual_n = load_tox21_subset(n)
        r = upload_and_wait(client, csv_bytes, f"tox21_{actual_n}.csv")
        job = r["job"]
        row = {
            "requested_n": n,
            "actual_n": actual_n,
            "upload_latency_s": round(r["upload_latency_s"], 4),
            "completion_latency_s": round(r["completion_latency_s"], 4),
            "total_wall_s": round(r["total_wall_s"], 4),
            "throughput_compounds_per_sec": round(actual_n / r["total_wall_s"], 2),
            "status": job.get("status"),
            "total_input": job.get("total_input"),
            "stage0_survivors": job.get("stage0_survivors"),
            "stage1_survivors": job.get("stage1_survivors"),
            "total_retained": job.get("total_retained"),
        }
        print(f"[scale] n={actual_n:>6}  wall={row['total_wall_s']:>8.3f}s  "
              f"throughput={row['throughput_compounds_per_sec']:>10.1f} cmpd/s  "
              f"funnel={row['stage0_survivors']}/{row['stage1_survivors']}/{row['total_retained']}")
        results.append(row)
    return results


# ── 2. Concurrent load benchmark ──────────────────────────────────────────────

def _worker(cookies: httpx.Cookies, batch_bytes: bytes, batch_name: str) -> Dict[str, Any]:
    client = _client_from_cookies(cookies)
    try:
        r = upload_and_wait(client, batch_bytes, batch_name)
        return {
            "total_wall_s": r["total_wall_s"],
            "upload_latency_s": r["upload_latency_s"],
            "status": r["job"].get("status"),
            "error": r["job"].get("error"),
        }
    except Exception as exc:  # noqa: BLE001 -- load test must record failures, not crash
        return {"total_wall_s": None, "upload_latency_s": None, "status": "exception", "error": str(exc)}
    finally:
        client.close()


def run_concurrency_benchmark(client: httpx.Client, batch_size: int = 200) -> List[Dict[str, Any]]:
    csv_bytes, actual_n = load_tox21_subset(batch_size)
    cookies = client.cookies
    # K-276 (14.09.2026, Dissertation Recommendation §9.5): extended past
    # the original ceiling of 20 to empirically locate the real saturation
    # point of a single production worker process, not just confirm it
    # keeps working at the previously-tested level.
    concurrency_levels = [1, 5, 10, 20, 40, 60]
    results = []
    for c in concurrency_levels:
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=c) as pool:
            futures = [pool.submit(_worker, cookies, csv_bytes, f"load_{c}_{i}.csv") for i in range(c)]
            worker_results = [f.result() for f in as_completed(futures)]
        wall = time.perf_counter() - t0

        latencies = [w["total_wall_s"] for w in worker_results if w["total_wall_s"] is not None]
        errors = [w for w in worker_results if w["status"] not in ("completed",)]
        row = {
            "concurrency": c,
            "batch_size": actual_n,
            "total_jobs": c,
            "failed_jobs": len(errors),
            "wall_clock_s": round(wall, 3),
            "aggregate_throughput_compounds_per_sec": round((c * actual_n) / wall, 2),
            "p50_latency_s": round(statistics.median(latencies), 3) if latencies else None,
            "p90_latency_s": round(sorted(latencies)[int(len(latencies) * 0.9)], 3) if latencies else None,
            "max_latency_s": round(max(latencies), 3) if latencies else None,
        }
        print(f"[load] concurrency={c:>3}  jobs={c:>3}  failed={row['failed_jobs']:>2}  "
              f"wall={row['wall_clock_s']:>8.3f}s  agg_throughput={row['aggregate_throughput_compounds_per_sec']:>9.1f} cmpd/s  "
              f"p50={row['p50_latency_s']}s p90={row['p90_latency_s']}s max={row['max_latency_s']}s")
        results.append(row)
    return results


# ── 3. Correctness / quality checks ───────────────────────────────────────────

_KNOWN_DRUGS = [
    ("aspirin", "CC(=O)Oc1ccccc1C(=O)O"),
    ("caffeine", "Cn1cnc2c1c(=O)n(C)c(=O)n2C"),
    ("ibuprofen", "CC(C)Cc1ccc(cc1)C(C)C(=O)O"),
    ("metformin", "CN(C)C(=N)N=C(N)N"),
    ("penicillin_g", "CC1(C)S[C@@H]2[C@H](NC(=O)Cc3ccccc3)C(=O)N2[C@H]1C(=O)O"),
    ("gefitinib", "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1"),
    # K-276 (14.09.2026, audit/findings/K.md, Dissertation Recommendation
    # §9.6): panel expanded 6->14 real approved drugs -- the 4 additions
    # below (paracetamol/warfarin/atorvastatin/nicotine) were already
    # live-verified elsewhere this session (K-272/K-273/K-274/K-276 real
    # E2E checks against this same deployed container); the 4 new ones
    # (lidocaine/diphenhydramine/naproxen/diazepam) are standard, widely-
    # documented structures, not novel/uncertain SMILES.
    ("paracetamol", "CC(=O)Nc1ccc(O)cc1"),
    ("warfarin", "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O"),
    ("atorvastatin", "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O"),
    ("nicotine", "CN1CCC[C@H]1c1cccnc1"),
    ("lidocaine", "CCN(CC)CC(=O)Nc1c(C)cccc1C"),
    ("diphenhydramine", "CN(C)CCOC(c1ccccc1)c1ccccc1"),
    ("naproxen", "COc1ccc2cc(C(C)C(=O)O)ccc2c1"),
    ("diazepam", "CN1c2ccc(Cl)cc2C(=NCC1=O)c1ccccc1"),
]


def run_known_drug_panel(client: httpx.Client) -> Dict[str, Any]:
    lines = ["id,smiles"] + [f"{name},{smi}" for name, smi in _KNOWN_DRUGS]
    csv_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    r = upload_and_wait(client, csv_bytes, "known_drugs.csv", min_score=0.0)
    job = r["job"]
    retained_ids = {row["compound_id"] for row in job.get("results", [])}
    panel = {
        name: {
            "reached_stage0_and_1": name in retained_ids or job.get("stage0_survivors", 0) > 0,
            "in_final_results": name in retained_ids,
        }
        for name, _ in _KNOWN_DRUGS
    }
    return {
        "total_input": job.get("total_input"),
        "stage0_survivors": job.get("stage0_survivors"),
        "stage1_survivors": job.get("stage1_survivors"),
        "total_retained": job.get("total_retained"),
        "per_drug_in_final_results": {name: (name in retained_ids) for name, _ in _KNOWN_DRUGS},
    }


def run_determinism_check(client: httpx.Client, n: int = 200) -> Dict[str, Any]:
    csv_bytes, actual_n = load_tox21_subset(n)
    r1 = upload_and_wait(client, csv_bytes, "determinism_1.csv")
    r2 = upload_and_wait(client, csv_bytes, "determinism_2.csv")
    j1, j2 = r1["job"], r2["job"]

    def _signature(job):
        return [
            (row["compound_id"], round(row["score_p"], 9), round(row["delta_g_kcal_mol"], 9) if row.get("delta_g_kcal_mol") is not None else None)
            for row in sorted(job.get("results", []), key=lambda r: r["compound_id"])
        ]

    sig1, sig2 = _signature(j1), _signature(j2)
    return {
        "n": actual_n,
        "run1_funnel": (j1.get("stage0_survivors"), j1.get("stage1_survivors"), j1.get("total_retained")),
        "run2_funnel": (j2.get("stage0_survivors"), j2.get("stage1_survivors"), j2.get("total_retained")),
        "funnels_identical": (j1.get("stage0_survivors"), j1.get("stage1_survivors"), j1.get("total_retained"))
                             == (j2.get("stage0_survivors"), j2.get("stage1_survivors"), j2.get("total_retained")),
        "result_signatures_identical": sig1 == sig2,
    }


def run_funnel_monotonicity_check(scale_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    violations = []
    for row in scale_results:
        s0, s1, ret = row["stage0_survivors"], row["stage1_survivors"], row["total_retained"]
        if not (row["total_input"] >= s0 >= s1 >= ret >= 0):
            violations.append(row["requested_n"])
    return {"checked_runs": len(scale_results), "violations": violations, "all_monotonic": len(violations) == 0}


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 78)
    print("Batch Grover Pre-Filter -- REAL end-to-end + load + correctness benchmark")
    print("=" * 78)

    client = _new_authenticated_client()

    print("\n--- 1. Scale benchmark (real Tox21 compounds, full HTTP+DB+cascade) ---")
    scale_results = run_scale_benchmark(client)

    print("\n--- 2. Concurrent load benchmark ---")
    load_results = run_concurrency_benchmark(client, batch_size=200)

    print("\n--- 3. Correctness: funnel monotonicity ---")
    monotonicity = run_funnel_monotonicity_check(scale_results)
    print(json.dumps(monotonicity, indent=2))

    print("\n--- 4. Correctness: determinism (same input, 2 runs) ---")
    determinism = run_determinism_check(client)
    print(json.dumps(determinism, indent=2))

    print("\n--- 5. Quality: known real-drug panel ---")
    drug_panel = run_known_drug_panel(client)
    print(json.dumps(drug_panel, indent=2))

    out = {
        "scale_benchmark": scale_results,
        "concurrency_benchmark": load_results,
        "funnel_monotonicity": monotonicity,
        "determinism_check": determinism,
        "known_drug_panel": drug_panel,
    }
    out_path = _RESULTS_DIR / "RESULTS.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved full results to {out_path}")


if __name__ == "__main__":
    main()
