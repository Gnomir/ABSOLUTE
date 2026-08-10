# AGENTS.md

Compact agent guidance for A.B.S.O.L.U.T.E. repository.

---

## Project Identity

**A.B.S.O.L.U.T.E.** — Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution
**RealityForge Ω-7 MAXIMA** | Author: Inventor Mironov Mykhailo Viktorovych
**Mission:** 60% of all revenue → "Come Back Alive" Foundation (Ukrainian Armed Forces)
**Classification:** ULTRA-SECRET — do not reproduce or distribute the invention's core logic.

> **Important:** A.B.S.O.L.U.T.E. uses **no quantum hardware, no quantum libraries, no simulators**.
> It is pure mathematics: analytical algebra, sacred geometry, log-scalar architecture.
> `qubits` = mathematical dimensionality parameter, not physical qubits.

---

## Critical Setup

### Python 3.11 (MANDATORY)

```powershell
# Always use explicit Python 3.11 path:
$py = "C:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"

# UTF-8 encoding (REQUIRED before any Python command):
$env:PYTHONIOENCODING = "utf-8"
```

> **Why:** The `python` command may resolve to a venv without numpy. Always use the full path.

### Environment Variables

```bash
# Required for production:
JWT_SECRET_KEY=        # Generate: python -c "import secrets; print(secrets.token_hex(64))"
LICENSE_SECRET_KEY=    # Generate: python -c "import secrets; print(secrets.token_hex(32))"
REDIS_PASSWORD=        # Generate: python -c "import secrets; print(secrets.token_hex(32))"
CSRF_SECRET_KEY=       # Generate: python -c "import secrets; print(secrets.token_hex(32))"
DB_PASSWORD=           # Generate: python -c "import secrets; print(secrets.token_hex(24))"
```

---

## Running the System

### API Server (Development)

```powershell
# Civilian API (port 8000):
& $py -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000

# Military Gateway (port 9000) — ULTRA-SECRET, air-gap:
& $py -m uvicorn military.gateway:app --host 0.0.0.0 --port 9000
```

### Web Dashboard

**`medicine-portal/` is THE public site (port 3000)** — the actively maintained pharma
client portal. Confirmed 2026-08-09/10: `docker-compose.yml`'s `web` service builds
`./medicine-portal`, and `nginx/nginx.conf`'s `web_frontend` upstream points at
`web:3000` — not `web-platform`.

```bash
cd medicine-portal && npm run dev  # Port 3000 — the public site
```

`web-platform/` (general multi-industry admin dashboard — logistics/finance/defense/
government, no medicine-portal equivalent) is kept running but **internal-only, on
port 3001**, not linked from anywhere public, not in nginx. Do not treat it as "the"
frontend or default to editing it when the user says "the site"/"сайт" without
qualification — that almost always means medicine-portal.

```bash
cd web-platform && npx next dev -p 3001  # package.json's "dev" script (plain `next dev`) defaults to 3000 — override explicitly to avoid colliding with medicine-portal
```

### Docker

```bash
docker compose up --build  # Dev stack
docker compose -f docker-compose.prod.yml --profile monitoring up -d  # Production
```

---

## Testing

### Run Tests

```powershell
# Always set UTF-8 first:
$env:PYTHONIOENCODING = "utf-8"
$py = "C:\Users\Lenovo\AppData\Local\Programs\Python\Python311\python.exe"

# Single test file (recommended):
& $py -m pytest tests/unit/test_aqua_longcontext.py -v --tb=short

# Subsystem (e.g., core AQUA):
& $py -m pytest tests/unit/ -k "aqua" -v --tb=short

# Collect only (check imports):
& $py -m pytest tests/unit/ --collect-only -q

# Full suite (slow — ~7000 tests):
& $py -m pytest tests/ -v --tb=short
```

### Test Structure

```
tests/unit/          ← main pytest tests (7000+)
tests/audit/
tests/integration/
tests/performance/
```

> **Root-level `test_*.py` files are standalone scripts, NOT pytest tests.** Do not run them via `pytest tests/`.

---

## Architecture Quick Map

| Directory | Contents |
|-----------|----------|
| `core/` | Mathematical core: amplitude_engine, grover_attention, aqua_*, paged_grover_cache |
| `api/` | FastAPI endpoints |
| `medicine-portal/` | **THE public site** — pharma client portal, Next.js, port 3000 (Jest tests) |
| `web-platform/` | Internal-only admin dashboard (logistics/finance/defense/government), port 3001, not in nginx — do not confuse with the public site |
| `tests/unit/` | 148+ pytest files (7000+ tests) |
| `docs/papers/` | Scientific papers (Paper 01 = core math, Paper 09 = numerical analysis) |
| `docs/scientific-papers/drafts/` | AQUA Doctrine and other drafts |
| `aqoe-sdk-*/` | 20 SDKs in different languages |
| `military/` | 🔒 Sovereign module — only with permission |
| `PATENT/` | 🔒 Patent documentation |
| `linear_math_lib/` | 🔒 HoloMisha Ψ (separate project) |

---

## Mathematical Core (For Understanding, Not Disclosure)

### Canonical Formula

```
P = cos²(2εθ_N)
θ_N = π / (4 · max(1, ⌊√N⌋))    ← canonical form (all implementations)
ε = k* - k_raw ∈ [-0.5, 0.5]
```

### Temperature Convention (AQUA Doctrine / Patent Claim 16)

- `τ ↑` = sharper attention (direct temperature)
- `τ → 0` = flat (uniform) attention
- `τ → ∞` = delta function (maximum selectivity)

> **DO NOT confuse** with `grover_attention.py::GroverProjectionLayer` (inverted convention):
> `τ_doctrine = 1/τ_code`

---

## 12 Iron Rules (Summary)

1. **GIT — Every Session:** End session → tests → green → notify Inventor → `git add <specific files>` → `git commit`. `git add -A` or `git add .` — **FORBIDDEN**. `git push` — only with explicit permission.
2. **SDK Parity:** New method in Python SDK → sync in all 19 SDKs + OpenAPI spec. No exceptions.
3. **Registered = Tested:** Every unit (MCP tool / CLI command / API endpoint / SDK method) MUST have a corresponding test.
4. **Fallback Math — Formula, Not Stub:** Mathematical fallback blocks: only correct formula with correct precision or explicit exception.
5. **POC ≠ Production:** POC files are either deleted or moved to `poc/`. Tests — only for production path.
6. **Exit Codes — Always Explicit:** Each CLI `main()` returns `int` exit code. `sys.exit(main() or 0)`.
7. **In-Memory Stores — TODO Migration:** Each in-memory store MUST have comment `# TODO Phase B: migrate to PostgreSQL via Alembic`.
8. **Documentation — No Stubs:** Each LAB_INTEGRATION_GUIDE section with concrete numbers, examples, tables.
9. **Test Structure:** `tests/unit/` ← main pytest tests. Do not add `test_*.py` to project root — those are standalone scripts.
10. **End-of-Session Checklist:** Run subsystem tests → update `CLAUDE.md` → update `docs/ISSUES_JOURNAL.md` → notify Inventor.
11. **8-Step Pipeline — Mandatory for ALL work:** Every implementation task (feature, fix, refactor, optimization) MUST follow: **Ідея → Математика → Код → Тести → Експерименти → Аудит → Документація → Публікація**. Each step has a gate condition. No step may be skipped or reordered. Agent MUST create a TodoWrite checklist with all 8 steps at task start and verify each gate before proceeding. See `docs/PIPELINE_PROTOCOL.md` for full specification.
12. **Audit Protocol — 8-Phase Sequential Analysis:** Audit is NOT "review code and give opinions". It is a strict 8-phase protocol: **Source Code → Architecture → Execution Paths → Tests → Benchmarks → Claims Verification → Documentation Comparison → Conclusions**. Each phase has specific examination criteria and a gate condition. Agent MUST create a TodoWrite checklist for all 8 audit phases. No phase may be skipped. See `docs/PIPELINE_PROTOCOL.md` §6.1 for full specification.

---

## Known Pitfalls

1. `pytest` in PATH → wrong Python. Always use `$py -m pytest`.
2. Cyrillic characters in logs → `$env:PYTHONIOENCODING="utf-8"` **before** command.
3. `grover_attention.py` τ — **inverted** convention from AQUA Doctrine.
4. `test_*.py` in root — **not pytest**, do not run via `pytest tests/`.
5. `omega_core_native.pyd` — compiled Rust, do not edit directly.
6. **Windows Platform:** All commands must be compatible with Windows PowerShell. Do not use Linux-specific utilities (grep, ls, cat, sed, awk) as external commands unless they have aliases. Use grep_search for search and built-in tools for file reading.

---

## Reference Modules (Read as Needed)

These modules are auto-imported by Codex and contain active technical context:

@docs/ENVIRONMENT.md
@docs/ARCHITECTURE.md
@docs/AUTH_LIMITATIONS.md
@docs/TESTING.md
@docs/ROADMAP_PHASES.md
@docs/AQUA_EPISTEMOLOGY_3_SKEPTICS.md

**Archive modules (NOT imported — read manually if needed):**
- `docs/SESSIONS_ARCHIVE.md` — full session history 5–182 (~200k characters)

**🔒 Hardware-level documentation — CLASSIFIED. Stored separately, do not reference.**

---

## AGENTS.md Update Rule (CRITICAL)

After each completed session:

1. **Move previous active session** from "CURRENT PROJECT STATE" to `docs/SESSIONS_ARCHIVE.md` (at the top, before current archive content).
2. **Write new completed session** to "CURRENT PROJECT STATE" with the same structure (Topic / Task table / Architectural decisions / Test results).
3. **Update date** "Last updated" and session number in "Strategy".
4. **Do NOT add** long file lists, debug history, numbered decisions to AGENTS.md — those go to `SESSIONS_ARCHIVE.md`.
5. **Target size for AGENTS.md:** ≤ 40k characters (current Codex limit for performance).
6. **Keep only last 4 sessions** in AGENTS.md. Older → archive.

If architecture/tests/environment changed — update the relevant module in `docs/`, not this file.

---

## LAB_INTEGRATION_GUIDE Rule (CRITICAL — permanent)

**After EVERY completed session** (integration, SDK, new feature, optimization, refactoring, CLI, UI — any work) — add or update the relevant section in `docs/LAB_INTEGRATION_GUIDE.md`.

**Required elements for each section:**

1. **Intro block** — "for whom" + "what you get" (concrete numbers: time, savings, acceleration percentage).
2. **System requirements** — table with versions (not "Python 3.x" but "Python 3.8+").
3. **Files** — table file → purpose.
4. **Step-by-step quick start** — commands + **expected console output**.
5. **Real input data example** — actual file fragment (SMILES, CSV, SDF, JSON).
6. **Real output data example** — first 3–5 rows with real numbers.
7. **Empirical performance table** — N elements → time → throughput → hardware.
8. **Interpretation table** — "green / yellow / red zone".
9. **Troubleshooting** — exact error + exact cause + exact command/solution.

**Forbidden:** stub sections, placeholder numbers without "(estimate)", "check settings" without command.

---

## Imported Claude Cowork Project Instructions

### RESOLUTION ON MAEKAWA QUORUMS (UPDATED 24 JUNE 2026)
- **Categorically forbidden** to use Maekawa Quorums ((\sqrt{P})$ messages), as they destroy the original theoretical basis of O(1) mathematical identity. All distributed locking and message simulation mechanisms have been purged from ABSOLUTE_COLAB.

### MONOLITH AND AGENT CONTEXT INTEGRITY RULE (UPDATED 25 JUNE 2026)
- **Categorically forbidden** to decompose the current monolith into microservices, isolate `military` or create separate binaries (such as Sovereign-Edge) at this stage.
- **Reason:** During the active phase of inventing new architectures, AI agents (who replace each other from session to session) must see **the entire project code as a single structure**. Code fragmentation will lead to loss of context by subsequent agents, superficial assessments, and inability to see test results immediately. We maintain the monolith to maximize algorithmic discovery speed.
