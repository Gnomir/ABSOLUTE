# -*- coding: utf-8 -*-
"""
Critical Test Suite: Precognition sqrt(N) invention
=====================================================
Runs the full battery the partner asked for (12.09.2026) to support
docs/papers/PAPER_PRECOGNITION_INVENTION_2026.md: performance/speed,
transparency, reproducibility, sample quality / diversity, cascade
efficiency. Every number here comes from a live run against real code
and (where noted) the real admin compound_library (7834 rows) via the
running absolute-api/absolute-postgres containers -- nothing here is
synthesized for the report.

Requires: absolute-api + absolute-postgres containers up, admin/
Admin123! test account, admin_library.csv exported via:
  docker exec absolute-postgres psql -U absolute -d absolute -t -A -F',' \
    -c "SELECT id, smiles, mw, logp, hbd, hba FROM compound_library \
        WHERE user_id='admin' ORDER BY id;" > admin_library.csv
"""
import csv
import json
import math
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

CSV_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    r"C:/Users/Lenovo/AppData/Local/Temp/claude/D--A-B-S-O-L-U-T-E/"
    r"6a1dccf4-f145-43c7-861a-2d36a07bf7a5/scratchpad/admin_library.csv"
)


def hr(title):
    print()
    print("=" * 80)
    print(f"  {title}")
    print("=" * 80)


# ─── Test 1: O(1) oracle scaling ────────────────────────────────────────────

def test_oracle_o1_scaling():
    hr("TEST 1 -- Oracle O(1) scaling (cos^2(2*eps*theta) formula)")
    from api.routes._engine_shared import _amplitude

    ns = [10, 53, 100, 1000, 1023, 10_000, 1_000_000, 5_000_000_000, 10**12]
    print(f"{'qubits (N)':>14} | {'regime':>18} | {'avg us/call':>12} | {'engine':>10}")
    print("-" * 66)
    timings = []
    for n in ns:
        for _ in range(50):
            _amplitude(n)  # warmup
        t0 = time.perf_counter()
        iters = 2000
        for _ in range(iters):
            prob, x, y, engine = _amplitude(n)
        elapsed_us = (time.perf_counter() - t0) / iters * 1e6
        timings.append(elapsed_us)
        regime = "I exact" if n <= 53 else ("II log-scaled" if n <= 1023 else "III saturate->1")
        print(f"{n:>14,} | {regime:>18} | {elapsed_us:>12.3f} | {engine:>10}")

    spread = max(timings) / min(timings)
    print()
    print(f"Timing spread across {ns[0]:,}..{ns[-1]:,} (12 orders of magnitude): "
          f"{spread:.1f}x")
    print("Interpretation: O(1) means CONSTANT time regardless of N -- a large "
          "spread here would falsify the claim. A small, bounded spread "
          "(engine dispatch/branch overhead, not N-dependent growth) supports it.")
    return {"ns": ns, "timings_us": timings, "spread_x": spread}


# ─── Test 2: reproducibility (live, against the running container) ─────────

def test_reproducibility_live():
    hr("TEST 2 -- Reproducibility (3x identical live calls, real container)")
    import urllib.request

    base = "http://localhost:8000/api/v1"
    login_req = urllib.request.Request(
        f"{base}/auth/login", method="POST",
        data=json.dumps({"user_id": "admin", "password": "Admin123!"}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(login_req) as resp:
        cookie = resp.headers.get("Set-Cookie", "")
        cookies = "; ".join(c.split(";")[0] for c in resp.headers.get_all("Set-Cookie"))

    results = []
    for i in range(3):
        req = urllib.request.Request(
            f"{base}/pharma/discovery/screen", method="POST",
            data=json.dumps({"n_compounds": 100000, "target": "EGFR",
                              "use_real_library": True}).encode(),
            headers={"Content-Type": "application/json", "Cookie": cookies},
        )
        with urllib.request.urlopen(req) as resp:
            d = json.loads(resp.read())
        results.append(d)
        print(f"  Run {i+1}: n_evaluated={d['n_evaluated']}, "
              f"savings_pct={d['savings_pct']}, "
              f"best={d['best_compound']['compound_id']}, "
              f"best_score={d['best_compound']['score']}, "
              f"decimal_hash={d['precision_proof']['proof_hash'][:16]}...")

    same_n = len({r["n_evaluated"] for r in results}) == 1
    same_best = len({r["best_compound"]["compound_id"] for r in results}) == 1
    same_score = len({r["best_compound"]["score"] for r in results}) == 1
    same_proof = len({r["precision_proof"]["proof_hash"] for r in results}) == 1
    print()
    print(f"  Same n_evaluated across 3 runs:  {same_n}")
    print(f"  Same best_compound across 3 runs: {same_best}")
    print(f"  Same score across 3 runs:         {same_score}")
    print(f"  Same precision_proof hash:        {same_proof}")
    return {"deterministic": same_n and same_best and same_score and same_proof,
            "runs": [{"n_evaluated": r["n_evaluated"], "savings_pct": r["savings_pct"],
                      "best_id": r["best_compound"]["compound_id"]} for r in results]}


# ─── Test 3: transparency -- granular stage timing breakdown ───────────────

def test_transparency_stage_breakdown(live_json_path):
    hr("TEST 3 -- Transparency: which stage actually gets the sqrt(N) reduction")
    d = json.loads(Path(live_json_path).read_text(encoding="utf-8"))
    st = d["stage_times_ms"]
    total = d["total_time_ms"]
    print(f"  data_source field present: {'data_source' in d} -> '{d.get('data_source')}'")
    print(f"  n_screened (real library, full M): {d['n_screened']}")
    print(f"  n_evaluated (Precognition-selected, sqrt(M)*mult): {d['n_evaluated']}")
    print()
    print(f"  {'stage':>16} | {'ms':>10} | {'% of total':>10} | honest complexity")
    print("  " + "-" * 70)
    labels = {
        "amplitude_ms": "O(1) -- independent of M, confirmed by Test 1",
        "precognition_ms": "O(M) -- Tanimoto-scores ALL n_screened, THEN truncates to sqrt(M)*mult",
        "scoring_ms": "O(sqrt(M)*D) -- runs only on the truncated set",
        "holomisha_ms": "O(sqrt(M)) -- verification on truncated set",
        "admet_ms": "O(sqrt(M)*D) -- ADMET runs only on the truncated set",
        "certification_ms": "O(1) -- fixed-size certificate payload",
    }
    for k, v in st.items():
        pct = v / total * 100
        print(f"  {k:>16} | {v:>10.3f} | {pct:>9.2f}% | {labels.get(k, '')}")
    print()
    print(f"  TOTAL: {total:.3f} ms")
    print()
    print("  Honest conclusion: the sqrt(N) reduction demonstrably saves compute "
          "on the ADMET/scoring stages (which would cost O(M*D) on all "
          f"{d['n_screened']} compounds instead of O(sqrt(M)*D) on "
          f"{d['n_evaluated']}), but the target-similarity RANKING stage itself "
          "('precognition_ms' in this response) still touches every one of the "
          f"{d['n_screened']} real compounds -- it is O(M), not O(sqrt(M)). This "
          "is consistent with the pipeline's own documented complexity table "
          "(module docstring: 'Scoring: O(sqrt(M)*D)' -- scoring specifically, "
          "not the ranking step that selects the sqrt(M) subset) but had never "
          "been measured and reported at this granularity before.")
    return {"stage_times_ms": st, "total_time_ms": total,
            "ranking_pct_of_total": st["precognition_ms"] / total * 100}


# ─── Test 4: compound sample quality (Lipinski) + selection-bias check ──────

_LIPINSKI = lambda mw, logp, hbd, hba: (mw <= 500 and logp <= 5 and hbd <= 5 and hba <= 10)


def load_real_library():
    rows = []
    with open(CSV_PATH, encoding="utf-8") as f:
        for line in csv.reader(f):
            if len(line) < 6:
                continue
            rid, smiles, mw, logp, hbd, hba = line[:6]
            try:
                rows.append({
                    "id": int(rid), "smiles": smiles,
                    "mw": float(mw), "logp": float(logp),
                    "hbd": int(hbd), "hba": int(hba),
                })
            except ValueError:
                continue
    return rows


def test_sample_quality(live_json_path):
    hr("TEST 4 -- Compound sample quality: Lipinski compliance, full library vs. samples")
    rows = load_real_library()
    n_total = len(rows)
    full_compliant = sum(1 for r in rows if _LIPINSKI(r["mw"], r["logp"], r["hbd"], r["hba"]))
    full_pct = full_compliant / n_total * 100
    full_mean_mw = statistics.mean(r["mw"] for r in rows)
    full_mean_logp = statistics.mean(r["logp"] for r in rows)
    print(f"  Full real admin library: N={n_total}")
    print(f"    Lipinski-compliant: {full_compliant}/{n_total} = {full_pct:.2f}%")
    print(f"    mean MW={full_mean_mw:.2f}, mean logP={full_mean_logp:.3f}")

    # Sample A: target-aware ranked top-K (live API result, K-260 mode) --
    # NOT designed to be representative, designed to be the best-similarity
    # shortlist. Bias here is EXPECTED and not a defect.
    d = json.loads(Path(live_json_path).read_text(encoding="utf-8"))
    leads = d["lead_compounds"]
    ranked_compliant = sum(1 for c in leads if c["lipinski_compliant"])
    ranked_pct = ranked_compliant / len(leads) * 100
    ranked_mean_mw = statistics.mean(c["mw"] for c in leads)
    ranked_mean_logp = statistics.mean(c["logp"] for c in leads)
    print()
    print(f"  Target-ranked Precognition sample (top {len(leads)} by Tanimoto "
          f"similarity to EGFR):")
    print(f"    Lipinski-compliant: {ranked_compliant}/{len(leads)} = {ranked_pct:.2f}%")
    print(f"    mean MW={ranked_mean_mw:.2f}, mean logP={ranked_mean_logp:.3f}")
    print(f"    Delta vs full library: {ranked_pct - full_pct:+.2f} pct points "
          f"Lipinski, {ranked_mean_mw - full_mean_mw:+.2f} Da MW")
    print("    Honest interpretation: this mode is a SIMILARITY SHORTLIST, not a "
          "representative sample -- a shift here is expected (it ranks by "
          "chemical similarity to a real drug target, not by drug-likeness) "
          "and is not evidence of a flaw.")

    # Sample B: pure phi-equidistant representative sample (core/
    # precognition_sampling.py) -- THIS mode's actual design goal is
    # representativeness, so it SHOULD match the full-library distribution.
    from core.precognition_sampling import precognition_sample_size, phi_equidistant_indices
    k = precognition_sample_size(n_total)
    idx = phi_equidistant_indices(n_total, k)
    phi_sample = [rows[i] for i in idx]
    phi_compliant = sum(1 for r in phi_sample if _LIPINSKI(r["mw"], r["logp"], r["hbd"], r["hba"]))
    phi_pct = phi_compliant / len(phi_sample) * 100
    phi_mean_mw = statistics.mean(r["mw"] for r in phi_sample)
    phi_mean_logp = statistics.mean(r["logp"] for r in phi_sample)
    print()
    print(f"  phi-equidistant representative sample (core/precognition_sampling.py, "
          f"k=sqrt(N)={k}):")
    print(f"    Lipinski-compliant: {phi_compliant}/{k} = {phi_pct:.2f}%")
    print(f"    mean MW={phi_mean_mw:.2f}, mean logP={phi_mean_logp:.3f}")
    print(f"    Delta vs full library: {phi_pct - full_pct:+.2f} pct points "
          f"Lipinski, {phi_mean_mw - full_mean_mw:+.2f} Da MW")
    print("    Honest interpretation: this mode IS designed to be representative "
          "-- a small delta here (unlike Sample A) is the actual claim being "
          "tested, not a coincidence.")

    return {
        "n_total": n_total, "full_lipinski_pct": full_pct,
        "ranked_sample_pct": ranked_pct, "ranked_delta": ranked_pct - full_pct,
        "phi_sample_pct": phi_pct, "phi_delta": phi_pct - full_pct,
    }


# ─── Test 5: anti-aliasing on the REAL library's row order ──────────────────

def test_anti_aliasing_real():
    hr("TEST 5 -- Anti-aliasing: phi-equidistant vs naive-stride on the REAL library order")
    from core.precognition_sampling import precognition_sample_size, phi_equidistant_indices
    rows = load_real_library()
    n_total = len(rows)
    k = precognition_sample_size(n_total)

    phi_idx = phi_equidistant_indices(n_total, k)
    stride = max(1, n_total // k)
    naive_idx = list(range(0, n_total, stride))[:k]

    def coverage_uniformity(idx_list, n_total, buckets=20):
        counts = [0] * buckets
        for i in idx_list:
            b = min(buckets - 1, i * buckets // n_total)
            counts[b] += 1
        return counts

    phi_cov = coverage_uniformity(phi_idx, n_total)
    naive_cov = coverage_uniformity(naive_idx, n_total)
    expected_per_bucket = k / 20

    def spread_score(counts):
        return statistics.pstdev(counts) / expected_per_bucket

    print(f"  N={n_total:,}, k=sqrt(N)={k}")
    print(f"  Expected count/bucket (20 buckets) if uniform: {expected_per_bucket:.1f}")
    print(f"  phi-equidistant coverage per bucket:  {phi_cov}")
    print(f"  naive fixed-stride coverage per bucket: {naive_cov}")
    print(f"  phi relative spread (lower=more uniform):   {spread_score(phi_cov):.3f}")
    print(f"  naive relative spread (lower=more uniform): {spread_score(naive_cov):.3f}")
    return {"phi_coverage": phi_cov, "naive_coverage": naive_cov,
            "phi_spread": spread_score(phi_cov), "naive_spread": spread_score(naive_cov)}


if __name__ == "__main__":
    live_json = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(
        r"C:/Users/Lenovo/AppData/Local/Temp/claude/D--A-B-S-O-L-U-T-E/"
        r"6a1dccf4-f145-43c7-861a-2d36a07bf7a5/scratchpad/discovery_egfr.json"
    )
    out = {}
    out["oracle_o1"] = test_oracle_o1_scaling()
    out["reproducibility"] = test_reproducibility_live()
    out["transparency"] = test_transparency_stage_breakdown(live_json)
    out["sample_quality"] = test_sample_quality(live_json)
    out["anti_aliasing"] = test_anti_aliasing_real()

    hr("ALL TESTS COMPLETE")
    out_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(
        r"C:/Users/Lenovo/AppData/Local/Temp/claude/D--A-B-S-O-L-U-T-E/"
        r"6a1dccf4-f145-43c7-861a-2d36a07bf7a5/scratchpad/critical_test_results.json"
    )
    out_path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"Full machine-readable results written to: {out_path}")
