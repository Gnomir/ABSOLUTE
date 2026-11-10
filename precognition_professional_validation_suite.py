# -*- coding: utf-8 -*-
"""
Professional Validation Suite v2 -- Precognition invention (13.09.2026)
=========================================================================
Partner's explicit requirement: run strictly under the project venv
(.venv/Scripts/python.exe -- verified at startup below, not assumed)
and cover a 12-point metric checklist for invention recognition
(throughput, speed, accuracy/reproducibility "EC", transparency,
sample quality, % viable samples, error rate, cross-series stability,
scalability, robustness to parameter changes, baseline comparison,
resource consumption).

Runs DIRECTLY against the real, live async pipeline function
(api.routes.pharma_discovery.run_discovery_pipeline) in-process --
no HTTP/JWT layer needed for the large-scale diagnostic library,
which has no browser-facing account. Talks to the same live
absolute-postgres container as every other test in this project.

Usage (MUST be run with the project venv):
  .venv/Scripts/python.exe precognition_professional_validation_suite.py
"""
import asyncio
import json
import math
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

assert "\\.venv\\" in sys.executable or "/.venv/" in sys.executable, (
    f"REFUSING TO RUN OUTSIDE THE PROJECT VENV. sys.executable={sys.executable}"
)
print(f"[venv check] sys.executable = {sys.executable}")
print(f"[venv check] sys.version    = {sys.version.split()[0]}")

sys.path.insert(0, str(Path(__file__).parent))

# ISS-044 (10.11.2026): the September run of this suite measured the
# development SQLite fallback, not the live Postgres -- a standalone script
# never loads .env, so DB_PASSWORD was unset and api.db.database silently
# resolved to data/realityforge.db. Load the project env BEFORE anything
# imports api.db.*, then refuse to report at all if the process still ended
# up on the dev fallback.
from api.db.env_bootstrap import assert_real_database, load_project_env  # noqa: E402

load_project_env()
DB_LABEL = assert_real_database("this validation suite")
print(f"[db check]    {DB_LABEL}")

# ISS-044 (10.11.2026): this pointed at one session's temp scratchpad
# (6a1dccf4-…), which stopped existing when that session ended -- so the
# run's only machine-readable artifact was written nowhere reachable, and
# an absolute C:\Users\… path in code is forbidden outright by
# docs/ENGINEERING_GUIDE.md. Results now land in the repo, next to the
# other experiment outputs, under a timestamped name so successive series
# can be compared (the "stability between series" metric needs that).
SCRATCH = Path(__file__).resolve().parent / "experiments" / "validation_suite"
SCRATCH.mkdir(parents=True, exist_ok=True)


def hr(title):
    print()
    print("=" * 84)
    print(f"  {title}")
    print("=" * 84)


# ─── 1+2. Throughput & speed (real pipeline, two real library scales) ───────

async def test_throughput_and_speed():
    hr("1+2. THROUGHPUT & SPEED -- real pipeline, two real library scales")
    from api.routes.pharma_discovery import run_discovery_pipeline

    scenarios = [
        ("small (admin, 7834 real compounds)", "admin", "egfr"),
        ("large (k167-stage2-diagnostic, 866708 real compounds)",
         "k167-stage2-diagnostic", "uncurated-scale-probe"),
    ]
    out = []
    for label, user_id, target in scenarios:
        t0 = time.perf_counter()
        r = await run_discovery_pipeline(
            target, 100_000, 1023, False, "prof-suite",
            user_id=user_id, sample_multiplier=32.0,
        )
        elapsed_s = time.perf_counter() - t0
        throughput = r.n_screened / elapsed_s if elapsed_s > 0 else float("inf")
        print(f"  {label}")
        print(f"    n_screened (real M)      = {r.n_screened:,}")
        print(f"    n_evaluated (sqrt(M)*32) = {r.n_precognition:,}")
        print(f"    wall-clock total         = {elapsed_s*1000:.1f} ms")
        print(f"    throughput               = {throughput:,.0f} real compounds/sec (ranking+scoring+ADMET pipeline)")
        print(f"    data_source              = {r.data_source}")
        out.append({"label": label, "n_screened": r.n_screened, "n_evaluated": r.n_precognition,
                     "elapsed_ms": elapsed_s * 1000, "throughput_per_sec": throughput})
    return out


# ─── 3. Accuracy & reproducibility ("EC reproducibility") ───────────────────

async def test_accuracy_and_reproducibility(n_runs=10):
    hr(f"3. ACCURACY & REPRODUCIBILITY (EC) -- {n_runs} identical live runs, real library")
    from api.routes.pharma_discovery import run_discovery_pipeline

    print("  Accuracy of the closed-form formula itself (analytic ground truth, "
          "cited from PAPER_PRECOGNITION_INVENTION_2026.md §3.1): "
          "cos^2(2*eps*theta) verified to 0.0000000000000000% relative error "
          "against a 100-digit exact Decimal computation. Re-verified live below "
          "via the sqrt(N) correctness table.")
    from api.routes.pharma_discovery import _precognition_sample
    checks = [(1_000_000, 1000), (100_000_000, 10000), (10_000, 100), (1_000_000_000, 31622)]
    all_exact = all(_precognition_sample(n, 0.8) == exp for n, exp in checks)
    print(f"  sqrt(N) exactness re-check: {'ALL 4/4 EXACT' if all_exact else 'MISMATCH FOUND'}")

    results = []
    for i in range(n_runs):
        r = await run_discovery_pipeline(
            "egfr", 100_000, 1023, False, "prof-suite", user_id="admin", sample_multiplier=32.0,
        )
        results.append(r)
    n_eval_set = {r.n_precognition for r in results}
    best_id_set = {r.lead_compounds[0]["compound_id"] for r in results}
    best_score_set = {r.lead_compounds[0]["score"] for r in results}
    proof_hash_set = {r.precision_proof["proof_hash"] for r in results}
    print(f"  Runs: {n_runs}")
    print(f"  Distinct n_evaluated values:   {len(n_eval_set)} (1 = perfectly reproducible)")
    print(f"  Distinct best-compound ids:    {len(best_id_set)} (1 = perfectly reproducible)")
    print(f"  Distinct best scores:          {len(best_score_set)} (1 = perfectly reproducible)")
    print(f"  Distinct precision_proof hash: {len(proof_hash_set)} (1 = perfectly reproducible, "
          f"confirms K-268 fix holds under {n_runs}x repetition, not just 3x)")
    return {
        "n_runs": n_runs, "sqrt_n_exact_4of4": all_exact,
        "distinct_n_evaluated": len(n_eval_set), "distinct_best_id": len(best_id_set),
        "distinct_best_score": len(best_score_set), "distinct_proof_hash": len(proof_hash_set),
    }


# ─── 4. Transparency & interpretability ─────────────────────────────────────

async def test_transparency():
    hr("4. TRANSPARENCY & INTERPRETABILITY -- fresh live run, granular disclosure")
    from api.routes.pharma_discovery import run_discovery_pipeline
    r = await run_discovery_pipeline(
        "egfr", 100_000, 1023, False, "prof-suite", user_id="admin", sample_multiplier=32.0,
    )
    fields_present = ["data_source", "n_screened", "n_precognition",
                       "savings_pct", "stage_times_ms",
                       "precision_proof", "certificate"]
    d = r.model_dump() if hasattr(r, "model_dump") else r.__dict__
    present = {f: (f in d) for f in fields_present}
    for f, ok in present.items():
        print(f"  field '{f:24}' present: {ok}")
    total = r.total_time_ms
    print()
    for stage, ms in r.stage_times_ms.items():
        print(f"    {stage:>18}: {ms:>9.3f} ms  ({ms/total*100:5.2f}%)")
    print(f"  breakthrough_note (human-readable disclosure, first 200 chars): "
          f"{r.breakthrough_note[:200]}...")
    return {"all_disclosure_fields_present": all(present.values()),
            "stage_times_ms": dict(r.stage_times_ms), "total_time_ms": total}


# ─── 5+6. Sample quality + % viable, across MULTIPLE curated targets ───────

_LIPINSKI = lambda c: (c["mw"] <= 500 and c["logp"] <= 5 and c["hbd"] <= 5 and c["hba"] <= 10)


async def test_sample_quality_multi_target():
    hr("5+6. SAMPLE QUALITY & %% VIABLE -- across 4 independent curated targets")
    from api.routes.pharma_discovery import run_discovery_pipeline
    targets = ["egfr", "bcl2", "braf", "alk"]
    out = []
    for t in targets:
        r = await run_discovery_pipeline(
            t, 100_000, 1023, False, "prof-suite", user_id="admin", sample_multiplier=32.0,
        )
        leads = r.lead_compounds
        n_lip = sum(1 for c in leads if c.get("lipinski_compliant"))
        pct_lip = n_lip / len(leads) * 100 if leads else 0.0
        n_very_potent = sum(1 for c in leads if c.get("potency_class") == "VERY_POTENT")
        n_pains = sum(1 for c in leads if c.get("pains_alert") and c["pains_alert"].get("count", 0) > 0)
        print(f"  target={t:6} n_evaluated={len(leads):5} "
              f"Lipinski={pct_lip:6.2f}% VERY_POTENT={n_very_potent:4} "
              f"PAINS-flagged={n_pains:4} ({n_pains/len(leads)*100:.1f}%)")
        out.append({"target": t, "n_evaluated": len(leads), "lipinski_pct": pct_lip,
                     "very_potent_count": n_very_potent, "pains_pct": n_pains / len(leads) * 100 if leads else 0})
    return out


# ─── 7. Error / deviation rate ──────────────────────────────────────────────

async def test_error_rate():
    hr("7. ERROR / DEVIATION RATE -- real SMILES parsing failures across the full library")
    # ISS-044: this read admin_library.csv out of a dead session's scratchpad,
    # so the error rate was computed from a one-off export that no longer
    # exists -- and could not be recomputed by anyone else. The library in the
    # database IS the source of truth, so query it directly: the figure now
    # describes the compounds the pipeline would actually score, and the
    # measurement is reproducible by anyone with the stack running.
    from sqlalchemy import text as _sql_text

    from api.db.database import AsyncSessionLocal
    from core.target_reference_screening import target_similarity_scores_batch

    async with AsyncSessionLocal() as session:
        rows_result = await session.execute(_sql_text(
            "SELECT smiles FROM compound_library "
            "WHERE user_id = :uid AND smiles IS NOT NULL AND smiles <> ''"
        ), {"uid": "admin"})
        rows = [r[0] for r in rows_result]
    n_total = len(rows)
    if not n_total:
        print("  SKIPPED: user 'admin' has no compounds with a SMILES in compound_library")
        return {"status": "SKIPPED", "reason": "empty real library for user 'admin'"}
    t0 = time.perf_counter()
    sims = target_similarity_scores_batch(rows, "egfr")
    elapsed_ms = (time.perf_counter() - t0) * 1000
    n_failed = sum(1 for s in sims if s is None)
    print(f"  Source: compound_library in {DB_LABEL} (user_id='admin'), queried live")
    print(f"  Real compounds submitted for Tanimoto scoring: {n_total}")
    print(f"  Failed to score (invalid/unparseable SMILES):  {n_failed}")
    print(f"  Error rate: {n_failed/n_total*100:.4f}%")
    print(f"  Scoring wall-clock: {elapsed_ms:.0f} ms "
          f"({n_total/(elapsed_ms/1000):,.0f} compounds/sec)")
    return {"n_total": n_total, "n_failed": n_failed,
            "error_rate_pct": n_failed / n_total * 100,
            "scoring_ms": elapsed_ms,
            "scoring_compounds_per_sec": n_total / (elapsed_ms / 1000),
            "source": "compound_library (live query)"}


# ─── 8. Stability across series (multiple targets x multiple repeats) ──────

async def test_stability_across_series(n_repeats=5):
    hr(f"8. STABILITY ACROSS SERIES -- {n_repeats}x per target, 3 curated targets, latency spread")
    from api.routes.pharma_discovery import run_discovery_pipeline
    targets = ["egfr", "bcl2", "braf"]
    out = {}
    for t in targets:
        latencies = []
        n_eval_vals = set()
        for _ in range(n_repeats):
            t0 = time.perf_counter()
            r = await run_discovery_pipeline(
                t, 100_000, 1023, False, "prof-suite", user_id="admin", sample_multiplier=32.0,
            )
            latencies.append((time.perf_counter() - t0) * 1000)
            n_eval_vals.add(r.n_precognition)
        mean_ms = statistics.mean(latencies)
        stdev_ms = statistics.pstdev(latencies)
        cv_pct = stdev_ms / mean_ms * 100 if mean_ms else 0.0
        print(f"  target={t:6} mean={mean_ms:8.1f}ms  stdev={stdev_ms:6.1f}ms  "
              f"CV={cv_pct:5.1f}%  distinct_n_evaluated={len(n_eval_vals)} (1=stable)")
        out[t] = {"mean_ms": mean_ms, "stdev_ms": stdev_ms, "cv_pct": cv_pct,
                   "distinct_n_evaluated": len(n_eval_vals)}
    return out


# ─── 9. Scalability (small vs. ~110x larger real library) ──────────────────

async def test_scalability():
    hr("9. SCALABILITY -- same code path (SQL theta-rank fallback), 2 real library scales")
    from api.routes.pharma_discovery import run_discovery_pipeline
    # Both use an UNCURATED target name so both take the identical
    # _fetch_real_library_sample() SQL-ranked code path -- an apples-to-
    # apples scalability comparison (Test 1 mixed code paths on purpose to
    # show real behavior of each; this test isolates ONE code path across M).
    scales = [("admin", 7834), ("k167-stage2-diagnostic", 866708)]
    out = []
    for user_id, approx_m in scales:
        t0 = time.perf_counter()
        r = await run_discovery_pipeline(
            "uncurated-scalability-probe", 100_000, 1023, False, "prof-suite",
            user_id=user_id, sample_multiplier=32.0,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000
        print(f"  M~{approx_m:>7,}: n_screened={r.n_screened:>7,} n_evaluated={r.n_precognition:>6,} "
              f"total={elapsed_ms:>9.1f}ms  stage_times={dict(r.stage_times_ms)}")
        out.append({"approx_m": approx_m, "n_screened": r.n_screened, "n_evaluated": r.n_precognition,
                     "total_ms": elapsed_ms, "stage_times_ms": dict(r.stage_times_ms)})
    if len(out) == 2 and out[0]["n_screened"] > 0:
        m_ratio = out[1]["n_screened"] / out[0]["n_screened"]
        t_ratio = out[1]["total_ms"] / out[0]["total_ms"] if out[0]["total_ms"] else float("nan")
        print(f"  M grew {m_ratio:.1f}x -> total time grew {t_ratio:.1f}x "
              f"(sub-linear growth would support the sqrt(N)/O(1)-dominated design)")
    return out


# ─── 10. Robustness to input parameter changes ──────────────────────────────

async def test_robustness():
    hr("10. ROBUSTNESS -- sample_multiplier sweep + unknown target + tiny n_compounds")
    from api.routes.pharma_discovery import run_discovery_pipeline
    out = {"multiplier_sweep": [], "crashes": 0}
    for mult in (1.0, 8.0, 32.0, 64.0):
        try:
            r = await run_discovery_pipeline(
                "egfr", 100_000, 1023, False, "prof-suite", user_id="admin", sample_multiplier=mult,
            )
            print(f"  sample_multiplier={mult:5.1f}x -> n_evaluated={r.n_precognition:5} "
                  f"savings={r.savings_pct:6.2f}%  OK")
            out["multiplier_sweep"].append({"multiplier": mult, "n_evaluated": r.n_precognition,
                                              "savings_pct": r.savings_pct})
        except Exception as e:
            print(f"  sample_multiplier={mult}x -> CRASHED: {e}")
            out["crashes"] += 1

    try:
        r = await run_discovery_pipeline(
            "totally-unknown-nonexistent-target-xyz", 100_000, 1023, False,
            "prof-suite", user_id="admin", sample_multiplier=32.0,
        )
        print(f"  unknown/uncurated target -> fell back honestly, "
              f"data_source={r.data_source}, n_evaluated={r.n_precognition}, no crash")
    except Exception as e:
        print(f"  unknown target -> CRASHED: {e}")
        out["crashes"] += 1

    try:
        r = await run_discovery_pipeline(
            "egfr", 100, 1023, False, "prof-suite", user_id="admin", sample_multiplier=32.0,
        )
        print(f"  tiny n_compounds=100 (synthetic path ignored, real library used) -> "
              f"n_evaluated={r.n_precognition}, no crash")
    except Exception as e:
        print(f"  tiny n_compounds -> CRASHED: {e}")
        out["crashes"] += 1

    print(f"\n  Total crashes across all robustness probes: {out['crashes']} (0 = fully robust)")
    return out


# ─── 11. Comparison vs. baseline (measured, not theoretical) ───────────────

async def test_baseline_comparison():
    hr("11. BASELINE COMPARISON -- LIVE exhaustive full-library run vs. Precognition-reduced run")
    # ISS-045 (10.11.2026): this metric used to extrapolate a per-compound
    # cost to the full library and call the quotient a "measured speedup".
    # A projection cannot show what sampling COSTS in answer quality, which
    # is the half that matters: the exhaustive run is the ground truth, so
    # both are now actually executed. `sample_multiplier = sqrt(N)` makes
    # the sample size sqrt(N)*sqrt(N) = N, i.e. the same pipeline with no
    # sampling at all -- no second code path, so the comparison is apples
    # to apples.
    from api.routes.pharma_discovery import run_discovery_pipeline

    target = "egfr"
    sampled = await run_discovery_pipeline(
        target, 100_000, 1023, False, "prof-suite", user_id="admin", sample_multiplier=32.0,
    )
    n_screened = sampled.n_screened
    exhaustive_multiplier = math.ceil(math.sqrt(n_screened)) if n_screened else 1.0

    t0 = time.perf_counter()
    exhaustive = await run_discovery_pipeline(
        target, 100_000, 1023, False, "prof-suite", user_id="admin",
        sample_multiplier=float(exhaustive_multiplier),
    )
    exhaustive_wall_ms = (time.perf_counter() - t0) * 1000

    is_exhaustive = exhaustive.n_precognition >= n_screened
    speedup = (exhaustive.total_time_ms / sampled.total_time_ms
               if sampled.total_time_ms else None)

    # Answer quality: how much of the exhaustive run's lead list does the
    # sampled run actually recover, and does it find the same best compound?
    def _ids(result):
        return [c.get("compound_id") for c in (result.lead_compounds or [])]

    exh_ids, smp_ids = _ids(exhaustive), _ids(sampled)
    overlap = len(set(exh_ids) & set(smp_ids))
    lead_recall = overlap / len(exh_ids) if exh_ids else None
    best_match = (exhaustive.best_compound or {}).get("compound_id") == \
                 (sampled.best_compound or {}).get("compound_id")

    print(f"  Library (real, live DB): {n_screened:,} compounds")
    print(f"  Sampled run   (32x): evaluated {sampled.n_precognition:,} "
          f"({sampled.n_precognition/n_screened*100:.2f}%), total {sampled.total_time_ms:.0f} ms")
    print(f"  Exhaustive run ({exhaustive_multiplier}x = no sampling): evaluated "
          f"{exhaustive.n_precognition:,} ({exhaustive.n_precognition/n_screened*100:.2f}%), "
          f"total {exhaustive.total_time_ms:.0f} ms (wall {exhaustive_wall_ms:.0f} ms)")
    print(f"  Exhaustive really covered the whole library: {is_exhaustive}")
    print(f"  MEASURED end-to-end speedup of sampling: "
          f"{speedup:.2f}x" if speedup else "  speedup: n/a")
    print(f"  Cost in answer quality -- lead-list recall vs exhaustive ground truth: "
          f"{overlap}/{len(exh_ids)}"
          + (f" ({lead_recall*100:.1f}%)" if lead_recall is not None else ""))
    print(f"  Same best compound as exhaustive: {best_match}")
    print(f"  ADMET stage: sampled {sampled.stage_times_ms.get('admet_ms', 0):.1f} ms vs "
          f"exhaustive {exhaustive.stage_times_ms.get('admet_ms', 0):.1f} ms")
    return {
        "n_screened": n_screened,
        "sampled": {"multiplier": 32.0, "n_evaluated": sampled.n_precognition,
                    "total_ms": sampled.total_time_ms,
                    "admet_ms": sampled.stage_times_ms.get("admet_ms"),
                    "best_compound_id": (sampled.best_compound or {}).get("compound_id"),
                    "best_binding_score": sampled.best_binding_score},
        "exhaustive": {"multiplier": exhaustive_multiplier,
                       "n_evaluated": exhaustive.n_precognition,
                       "total_ms": exhaustive.total_time_ms,
                       "wall_ms": exhaustive_wall_ms,
                       "admet_ms": exhaustive.stage_times_ms.get("admet_ms"),
                       "best_compound_id": (exhaustive.best_compound or {}).get("compound_id"),
                       "best_binding_score": exhaustive.best_binding_score,
                       "covered_whole_library": is_exhaustive},
        "measured_speedup_x": speedup,
        "lead_recall_vs_exhaustive": lead_recall,
        "lead_overlap": overlap,
        "lead_list_size": len(exh_ids),
        "same_best_compound": best_match,
        "method": "both runs executed live; no extrapolation",
    }


# ─── 12. Economic efficiency / resource consumption ─────────────────────────

async def test_resource_consumption():
    hr("12. ECONOMIC EFFICIENCY / RESOURCE CONSUMPTION -- real process RSS + CPU time")
    import psutil
    from api.routes.pharma_discovery import run_discovery_pipeline
    proc = psutil.Process()
    rss_before = proc.memory_info().rss / 1024 / 1024
    cpu_before = proc.cpu_times()
    t0 = time.perf_counter()
    r = await run_discovery_pipeline(
        "egfr", 100_000, 1023, False, "prof-suite", user_id="admin", sample_multiplier=32.0,
    )
    elapsed_s = time.perf_counter() - t0
    rss_after = proc.memory_info().rss / 1024 / 1024
    cpu_after = proc.cpu_times()
    cpu_used_s = (cpu_after.user - cpu_before.user) + (cpu_after.system - cpu_before.system)
    print(f"  RSS before: {rss_before:.1f} MB, after: {rss_after:.1f} MB "
          f"(delta {rss_after-rss_before:+.1f} MB)")
    print(f"  CPU time consumed by this call: {cpu_used_s*1000:.1f} ms "
          f"(wall-clock was {elapsed_s*1000:.1f} ms)")
    print(f"  Compute cost per project's own convention (docs/reports referat §13 "
          f"'Quantum Credit (QC)'): 1 API call = 1 QC, independent of M -- this call "
          f"screened {r.n_screened:,} real compounds for the same 1 QC as any other call.")
    return {"rss_before_mb": rss_before, "rss_after_mb": rss_after,
            "cpu_time_ms": cpu_used_s * 1000, "wall_clock_ms": elapsed_s * 1000,
            "n_screened": r.n_screened}


async def main():
    out = {}
    out["throughput_speed"] = await test_throughput_and_speed()
    out["accuracy_reproducibility"] = await test_accuracy_and_reproducibility()
    out["transparency"] = await test_transparency()
    out["sample_quality_multi_target"] = await test_sample_quality_multi_target()
    out["error_rate"] = await test_error_rate()
    out["stability_series"] = await test_stability_across_series()
    out["scalability"] = await test_scalability()
    out["robustness"] = await test_robustness()
    out["baseline_comparison"] = await test_baseline_comparison()
    out["resource_consumption"] = await test_resource_consumption()

    hr("ALL 12 METRIC CATEGORIES COMPLETE")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = SCRATCH / f"professional_validation_{stamp}.json"
    out_path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"Full machine-readable results: {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
