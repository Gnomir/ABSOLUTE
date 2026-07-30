# CORE_GLOSSARY.md — Canonical Vocabulary & Integration Contract

**Status:** Companion document to `core/CORE_FREEZE_CERTIFICATE.md`. That certificate says
*what* is frozen and hashed. This document says *what the words mean* and *how anything
outside `core/` is allowed to talk to it* — so future integration work has zero ambiguity
about intent, and the kind of cross-domain confusion found in session 222 (chemistry.py
and pharma.py using the same `VITAEngine` with two different, undocumented lifecycle
patterns; the MCP server's `sys.path` ordering silently resolving `core/utils/` as the
top-level `utils` package) cannot recur silently.

**This is a living contract, not prose.** If a term, invariant, or rule here is ever
violated by real code, that is a bug in the code (or in this document, if the document
is wrong) — file it as such, don't let the two silently drift apart.

---

## 1. Canonical Terminology

| Term | Meaning | Defined in |
|------|---------|------------|
| **N** (or `n`, `qubits`) | Dimensionality of the search space — a **pure mathematical parameter**, NOT a physical qubit. This system uses no quantum hardware, no simulators. | Project-wide convention (see root `CLAUDE.md`) |
| **θ (theta)** | Grover rotation angle for dimensionality N: `θ = arcsin(√(M/2^N))` (M = number of marked targets, default 1) | `core/log_scalar_regime.py::compute_theta_dispatch` |
| **k_raw** | Continuous (unrounded) optimal iteration count: `k_raw = π/(4θ) − 0.5` | `core/utils/grover_math.py::compute_k_raw` |
| **k\*** | Rounded optimal iteration count: `k* = round(k_raw)` | `core/utils/grover_math.py::compute_optimal_iterations` |
| **ε (epsilon)** | Rounding residual: `ε = k* − k_raw ∈ [−0.5, 0.5]` — NOT an error term, a geometric phase deviation | `core/utils/grover_math.py::compute_epsilon` |
| **P (amplitude / probability)** | `P = cos²(2εθ)` — the closed-form identity replacing iterative Grover simulation. `P ∈ [0, 1]` always. | `core/utils/grover_math.py::compute_amplitude_stable` |
| **Mantissa Horizon** | The integer `N` at which `k_raw(N)` first exceeds float64's mantissa capacity (2^53), i.e. `N ≥ 2·(55 − log₂π) ≈ 106.697` → the canonical integer is **107**. Beyond this, θ underflows to exactly 0 and P is analytically 1.0 — not "unstable," *proven*. | `core/poincare_disk_metric.py::MANTISSA_HORIZON_N` — **the single source of truth**; everything else imports this integer, nothing else redefines it |
| **R(N)** | Poincaré-disk hyperbolic distance from center: `R(N) = tanh(log₂(N+1)/10)`. Smoothly compactifies N→∞ to R→1.0 (the "Computational Event Horizon") with no discontinuity, unlike a hard threshold. | `core/poincare_disk_metric.py::PoincareDiskMetric` |
| **Regime I / EXACT** | N ≤ 53 — full float64 `arcsin`, no approximation needed | `core/log_scalar_regime.py::NumericalRegime` |
| **Regime II / LOG_SCALAR** | 54 ≤ N ≤ 1023 — θ always computable per Theorem 1, but via log-space arithmetic to avoid cancellation | same |
| **Regime III / CERTAINTY** | N > 1023 — θ underflows to 0 in float64; P = 1.0 is the *proven* answer, not a fallback guess | same |
| **Tier 1 / `rust_native`** | Engine-dispatch (not math-regime) tier: N < 107 → Rust Native SIMD | `core/poincare_disk_metric.py::regime_classification` |
| **Tier 2 / `asymptotic`** | 107 ≤ N ≤ 1023 → Asymptotic Crossover | same |
| **Tier 3 / `wasm_log_scalar`** | 1024 ≤ N ≤ 5×10⁹ → WASM Log-Scalar engine | same |
| **Tier 4 / `wasm_unlimited`** | N > 5×10⁹ → WASM Unlimited Sovereign (BigDecimal, arbitrary N up to 18 quintillion+) | same |

**Critical distinction (do not conflate — a 2026-07-25 audit found and fixed exactly this
conflation, see `docs/SESSIONS_ARCHIVE.md`):** the 3-tier **math regime** (Regime I/II/III,
"is θ computable in float64 or does it underflow") and the 4-tier **engine dispatch**
(Tier 1-4, "which hardware backend runs this call") are TWO DIFFERENT CLASSIFICATIONS that
happen to share similar-sounding boundaries. `compute_theta_dispatch()` implements the
3-tier math regime. `PoincareDiskMetric.regime_classification()` implements the 4-tier
engine dispatch. Never assume a function using one applies to the other.

---

## 2. The Core's Public Contract

The frozen files (per `core/CORE_FREEZE_CERTIFICATE.md`) and the exact public surface any
integration is allowed to call:

| File | Public contract (call these) | Internal (do NOT call directly — `_`-prefixed or undocumented) |
|------|-------------------------------|------------------------------------------------------------|
| `core/log_scalar_regime.py` | `compute_theta_dispatch`, `compute_phase_pipeline`, `compute_p_success`, `compute_p_fail`, `compute_p_fail_log2`, `compute_gradient`, `verify_boundary_continuity`, `compute_theta_high_precision`, `compute_p_success_high_precision`, `NumericalRegime`, `EXACT_THRESHOLD`, `LOG_SCALE_THRESHOLD`, `FRAC_PI_4` | `_horner_arcsin_sqrt_over_sqrt`, `_regime1_exact_theta`, `_regime2_log_scalar_theta`, `_regime3_certainty_theta` |
| `core/utils/grover_math.py` | `compute_grover_theta`, `compute_phase_deviation`, `compute_k_raw`, `compute_optimal_iterations`, `compute_amplitude_stable`, `compute_grover_gradient`, `compute_epsilon`, `compute_amplitude_direct`, `compute_amplitude`, `validate_theta`, `compute_theta_simple` | (none currently — keep it that way) |
| `core/poincare_disk_metric.py` | `PoincareDiskMetric` (`.hyperbolic_radius`, `.regime_classification`), `MANTISSA_HORIZON_N` | `._cache` (LRU cache — implementation detail, size/eviction policy may change without notice) |
| `core/cross_engine_consensus.py` | `probe_cross_engine_consensus`, `EngineResult`, `ConsensusResult`, `CrossEngineReport` | `_probe_python_engine`, `_probe_wasm_engine`, `_probe_rust_engine` |
| `core/native_extension/src/lib.rs` | `OmegaNativeEngine` (via the compiled `.pyd`) | Rust-internal helpers not exposed via PyO3 |
| `engines/wasm_bridge.py` | `WASMBridgeEngine` | `wasmtime`-internal plumbing |

**Rule: if it starts with `_`, or isn't in the left column above, it is an implementation
detail.** It can change between sessions without a version bump. Build against the public
contract only.

---

## 3. Invariants That Must ALWAYS Hold

These are the properties `core/CORE_FREEZE_CERTIFICATE.md`'s re-verification step
(`scripts/verify_paper_spec.py`, `scripts/verify_paper09_tables.py`,
`scripts/run_i8_consensus.py`) checks. Any change to a frozen file that breaks one of
these is not a stylistic difference — it is a regression, full stop.

1. **`P ∈ [0, 1]`** for every N, every ε, every engine. No exceptions, no engine-specific tolerance beyond documented float precision.
2. **Cross-engine consensus:** Python, Rust, and WASM must agree on `P` within `max_divergence = 0.00e+00` (bit-identical) for the same `(N, ε)` input, for all three regimes.
3. **No NaN, no Inf, ever escapes a public function.** If an internal computation would produce one, the function must route to the analytically-correct fallback (e.g. Regime III → P=1.0) instead of propagating the invalid float.
4. **Monotonic overflow safety:** `k_raw(N)` must never silently wrap, truncate, or produce a wrong-signed result as N grows — the Mantissa Horizon boundary exists precisely so `k_raw` is *provably* representable below it and *provably* replaced by the certainty shortcut above it. There is no N for which this guarantee doesn't hold.
5. **`MANTISSA_HORIZON_N` has exactly one definition** (`core/poincare_disk_metric.py`). Any other file needing this integer imports it from there — it must never be re-derived, re-hardcoded, or rounded differently (a real 2026-07-25 bug: `api/routes/_engine_shared.py` had independently hardcoded `106`, one integer short of the correct `107`).
6. **Determinism:** the same `(N, ε)` input always produces the same `P` output, on the same engine, forever. No hidden randomness, no time-of-day dependence, no cache-poisoning across calls.

---

## 4. Integration Rules — How to Build ABOVE the Core Without Breaking It

These rules exist because every one of them maps to a real bug found in this codebase.

1. **Dependency direction is one-way: consumer → core, never core → consumer.**
   `core/*.py` must never `import` anything from `api/`, `engines/` (except the compiled
   native extensions it legitimately wraps), domain modules, or third-party web/DB/queue
   libraries (FastAPI, SQLAlchemy, Stripe, Redis clients, etc.). Confirmed clean as of
   session 222 (`grep -rl fastapi core/*.py` → zero matches) — keep it that way. This
   matches the precedent already set in `D:\CORE\aqoe_engine\router.py`'s own comment:
   *"Dropped on purpose: FastAPI request..."* — if you want the core reachable over HTTP,
   write a **separate thin adapter file outside `core/`** that imports FROM core and wraps
   it (exactly as `D:\CORE\aqoe_engine\router.py` does) — never add the web framework
   import inside a frozen file itself.

2. **Never let two domains share a stateful engine instance with two different lifecycle
   patterns without documenting both, explicitly, next to each other.** The bug: session
   222 found `api/routes/chemistry.py` holding ONE persistent singleton `VITAEngine`
   (cache accumulates for the process lifetime) while `api/routes/pharma.py` built a
   FRESH `VITAEngine()` per request (cache always empty) — and only the pharma side had
   test coverage, so a regression that only manifested under the singleton+cache pattern
   had nothing to catch it. **Fixed in session 222** by introducing
   `engines/chemistry_adapter.py::ChemistryEngineAdapter` (owns the singleton+cache
   policy, justified there: chemistry inputs are small, public, well-known formulas —
   no confidentiality risk from sharing a cache) and
   `engines/pharma_adapter.py::PharmaEngineAdapter` (owns the fresh-instance-per-call
   policy, justified there: pharma inputs — protein sequences, candidate compounds — can
   be proprietary per customer, so a shared cache would be a cross-tenant leak). Neither
   route file constructs `VITAEngine` directly anymore; each imports only its own domain
   adapter. **Rule going forward:** if a stateful object must be shared across domains,
   give each domain its own adapter module that owns and documents ONE lifecycle policy,
   with a test asserting that specific policy (see `tests/unit/test_engine_adapters.py`)
   — never let the lifecycle choice live as ad hoc code inside a route handler.

3. **A bare top-level import name must never collide with a subpackage name inside
   `core/`.** The bug: `core/utils/` (subpackage) and `utils/` (top-level package) share
   the trailing name `utils`. When `core/` ends up ahead of the project root in
   `sys.path` (as it did for the MCP server's test collection — pytest's own rootdir
   auto-insertion combined with conftest.py's `if p not in sys.path` idempotency guard
   silently produced the wrong order), a bare `import utils` can resolve to `core/utils/`
   instead of the real top-level package, re-executing `core/utils/__init__.py` under a
   second module name while a frozen module is still mid-initialization → "cannot import
   name ... from partially initialized module". Fixed in `conftest.py` (session 222) by
   force-ordering `sys.path` unconditionally instead of trusting `not in sys.path` checks.
   **Rule going forward:** never introduce a new top-level-importable name that collides
   with an existing `core/<name>/` subpackage; when in doubt, use the fully-qualified
   `core.X` form rather than a bare name that depends on search order.

4. **Frozen-file changes are rare, deliberate, and always re-verified — never a side
   effect of unrelated work.** If a genuine defect is found inside a frozen file (as
   opposed to something reachable by changing an integration outside `core/`), fix it in
   an isolated, clearly-labeled change, re-run the three verification scripts named in
   `CORE_FREEZE_CERTIFICATE.md`, and update the certificate's hashes. Do not fold a
   frozen-file edit into an unrelated feature/bugfix commit.

5. **The core does not know its callers exist.** No `if caller == "pharma"` branches, no
   feature flags keyed to a specific domain, no configuration that only makes sense for
   one integration. If a domain needs different behavior, that difference belongs in the
   domain's own adapter code, not inside `core/`.

---

## 5. What "No Bugs" Actually Means Here (Calibration, Not Slogan)

No architecture makes an absolute, permanent zero-bug guarantee possible — that claim
would not survive contact with a compiler, let alone a full-stack system with 100+
integrations. What this glossary + the freeze certificate together DO make true:

- **Every invariant in §3 is either provably true by construction (e.g. Regime III → P=1.0
  is a proven identity, not a guess) or continuously re-verified by an automated check**
  (cross-engine consensus, boundary continuity tests). A violation of §3 is always
  detectable — it cannot silently ship.
- **Entire bug classes become structurally impossible**, not just less likely: a solver
  built the way `core/cardinality_swap_solver.py` was (session 221 — swap moves that
  preserve Σx=K by construction) cannot return an infeasible result, full stop, not "rarely."
- **What remains possible:** bugs in code ABOVE the core (domain logic, integration
  lifecycle mistakes like the VITAEngine case, sys.path/environment issues) — which is
  exactly why §4's integration rules exist. The core being bug-resistant does not make the
  200+ files built on top of it bug-resistant automatically; that discipline has to be
  applied at every layer, which is the whole point of writing this document down instead
  of relying on memory.

---

*Companion to `core/CORE_FREEZE_CERTIFICATE.md`. Author: ORACLE — Projection Optimization
Theory. Written session 222, 2026-07-30, in direct response to the Inventor's question:
"чи концепция [заморожене, незалежне ядро] має право на життя" — yes, with the
calibration above.*
