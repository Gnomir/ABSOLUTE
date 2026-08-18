# Load Test — Pharma Concurrency (2026-08-03)

## Context

`tests/load/locustfile.py` (Sprint 7) existed but had never actually been run: `locust` was not a declared dependency in any `requirements*.txt`, no results had ever been recorded (`tests/load/results/` didn't exist), and neither this file nor the duplicate `tests/performance/load_test_locust.py` covered pharma/chemistry — the one domain where `engines/pharma_adapter.py::PharmaEngineAdapter.new_engine()` deliberately creates a **fresh `VITAEngine` per request, with no shared cache** (session 222, cross-tenant confidentiality rationale). That is the worst-case concurrency path in the API and had never been measured under load.

This pass: added `locust>=2.x` to `requirements.txt`/`requirements.docker.txt`, added a `PharmaUser` class to `tests/load/locustfile.py` hitting `POST /pharma/screen-smiles`, `POST /pharma/vqe`, and `POST /pharma-chem/lookup`, and actually ran it.

## Environment (read before trusting any number below)

- Single dev laptop (the same 8-core/16GB machine referenced in `docs/ARCHITECTURE.md`'s benchmark notes), **not** a production multi-worker gunicorn cluster.
- Single `uvicorn` dev process, `TEST_MODE=true` — **rate limiting disabled entirely** (`api/middleware/rate_limiter.py` sets all tiers to 1M/min under `TEST_MODE`). This measures raw per-request engine latency under concurrency, not "how the app behaves once the rate limiter kicks in."
- 20 concurrent users, spawn rate 5/s, 60s duration: `locust -f tests/load/locustfile.py --host=http://127.0.0.1:8127 --headless -u 20 -r 5 -t 60s --csv=tests/load/results/run_20260803_040121`.
- Raw CSVs: `tests/load/results/run_20260803_040121_{stats,stats_history,failures,exceptions}.csv`.

**This is not directly comparable to `docs/reports/EXTENDED_LOAD_TEST_REPORT.md`** (Phase 2, 30 mixed users, rate limiting *active*, 43.3% overall success by design). That report measured `/pharma/screen` (887ms mean) and `/chemistry` (845ms mean) — different endpoints, different rate-limit config. Numbers below are a new, first-ever baseline for the `screen-smiles`/`vqe`/`pharma-chem/lookup` path specifically, not an update to that report.

## Results — PharmaUser scenario (0% failures on all three)

| Endpoint | Requests | Mean | Median | Min | Max | P95 (aggregate) |
|---|---|---|---|---|---|---|
| `POST /pharma-chem/lookup` | 16 | **328 ms** | 20 ms | 15 ms | **1417 ms** | ~1100-1400 ms |
| `POST /pharma/vqe` | 10 | 105 ms | 11 ms | 9 ms | 488 ms | ~490 ms |
| `POST /pharma/screen-smiles` | 15 | 40 ms | 11 ms | 8 ms | 438 ms | ~440 ms |

**`/pharma-chem/lookup` is the clear outlier** — mean 3-8x higher than the other two pharma endpoints, and the only one that triggered the locustfile's `SLOW [POST]` listener (>1000ms) repeatedly (4 times in 60s, at 20 concurrent users). This is consistent with the "no shared cache, fresh engine every call" design: median (20ms) is low, but the tail is long and heavy, meaning some fraction of concurrent requests pay a real, uncached engine-init cost. `screen-smiles` and `vqe` show the same skewed shape (median far below mean) but far less severely.

**Read as a signal, not a verdict:** 10-16 requests per endpoint in a 60s window at 20 users is enough to *see* the tail-latency pattern, not enough to certify a P99 with confidence. A longer run (5+ min, higher concurrency) would be needed before treating `/pharma-chem/lookup`'s ~1.4s max as a hard ceiling.

## Aggregate (all scenarios, informational only)

Total 369 requests, 42 failures (11.38%), avg 75ms, P95 440ms, 6.1 RPS. The Sprint 7 target of >500 RPS is calibrated for a production multi-worker deployment, not this single dev process — not a meaningful comparison here.

## Found, NOT fixed — pre-existing, unrelated to the pharma scope of this pass

All in `SDKUser`/`AuthenticatedUser`/`AdminUser` classes that already existed in this locustfile before today, surfaced only because this was the first time it was ever actually run:

- `POST /api/v1/sdk/report` — 18/18 failed, `403 Forbidden`.
- `POST /api/v1/sdk/error` — 5/5 failed, `403 Forbidden`.
- `POST /api/v1/sdk/heartbeat` — 9 failed with `"License invalid"`.
- `GET /api/v1/billing/subscription` — 8/8 failed, `HTTP 500`.
- `GET /api/v1/admin/health` — 2/2 `HTTP 404` (path may have moved).

Not investigated or fixed this pass — flagging for a deliberate look, not silently expanding scope beyond the pharma-concurrency question this pass was scoped to answer.

## Verification

`tests/load/results/run_20260803_040121_stats.csv` contains the real per-endpoint numbers this table was built from (not estimates).

## Correction (2026-08-04) — the root-cause attribution above was wrong

The class docstring and this report's §context both blame `/pharma-chem/lookup`'s tail latency on the same "fresh `VITAEngine` per request, no shared cache" design as `engines/pharma_adapter.py::PharmaEngineAdapter` (session 222). **That's incorrect for this specific endpoint.** `api/routes/pharma_chem.py::_get_engine()` is a process-wide singleton (`global _vita_engine` + `threading.Lock`) — the same pattern as `chemistry.py`, not `PharmaEngineAdapter`. `pharma_chem.py` never imports `PharmaEngineAdapter` at all.

**Real cause, confirmed live:** `api/utils/molecule_resolver.py::resolve()` makes 1-2 sequential real HTTP calls to the external PubChem API (name→CID, then CID→properties) on a cache miss (Redis, 24h TTL, in-memory per-process fallback). Live-verified on a never-before-queried molecule:
```
Call 1 (cold cache, Sulfamethoxazole): 1.480s
Call 2 (same query, warm cache):       0.013s   (~115x faster)
```
Not a bug — expected, bounded third-party API latency with already-correct caching. The original report measured the effect correctly but attributed it to the wrong module/pattern without checking which engine-lifecycle code the endpoint actually uses.

**Concurrency, tested for the first time (2026-08-04):** 15 truly parallel requests (bash job control, real separate processes — not a sequential loop) to `/pharma-chem/lookup`, mixing repeated molecules (4× Aspirin, 4× Ibuprofen — forced concurrent access to the *same* cache key) with 7 unique nonexistent names (forced concurrent cache-miss path). All 4 concurrent Aspirin responses returned byte-identical `cid=2244`; all 4 Ibuprofen returned byte-identical `cid=3672` — zero race conditions, zero cache corruption, zero deadlock. Full detail: `docs/reports/МЕДИЦИНА_ПОВНИЙ_НАУКОВИЙ_РЕФЕРАТ_2026.md` §15.
