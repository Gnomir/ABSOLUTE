# Testing Strategy

Full detail: `docs/TESTING.md` (imported into `CLAUDE.md`) — this
page is the medicine-scoped summary.

## Python path — always the project venv

```bash
PYTHON=".venv/Scripts/python.exe"   # never bare `python`, never Python311
export PYTHONIOENCODING=utf-8       # mandatory on Windows
export TEST_MODE=true               # prevents double WASM JIT init
```

## Running medicine-relevant test files

```bash
TEST_MODE=true PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest \
  tests/unit/test_pharma_discovery.py \
  tests/unit/test_genomics_pipeline.py \
  tests/unit/test_universal_cascade.py \
  tests/unit/test_compliance.py \
  tests/unit/test_engine_settings.py \
  tests/unit/test_license_checker.py \
  tests/unit/test_auth_endpoints.py \
  --tb=short -q
```

## Known pre-existing, unrelated failures

`tests/unit/test_license_checker.py` has 3 failures that predate any
recent change and are unrelated to medicine: two assert `/api/v1/
defense` is a quantum endpoint (the `defense`/military route was
split into a private repo, 2026-07-30 civilian split — see
`docs/ROADMAP_PHASES.md` Фаза 4 note), one asserts a disabled-
validator 503 that doesn't reproduce in the current `TEST_MODE`
bypass path. Confirmed via `git stash` before attributing any new
failure to a change — do this before assuming *your* edit broke
something in this file.

## The class of bug unit tests reliably miss here

Three real production bugs this session (K-171/172/173) were all
**middleware-level** (license gating) or **cross-function signature**
(missing `tier` arg) issues invisible to unit tests that mock the
functions in question. `test_engine_settings.py` had 69 passing tests
while the feature was 100% broken for every real account — every
test mocked `_get_mode_from_redis`/`_set_mode_in_redis` themselves.
**A green unit suite is not evidence a feature works** — the fourth,
mandatory level is a live curl against the real Docker container with
a real JWT and no license key (see `WORK_DISCIPLINE.md`'s four-level
checklist). Do this for any change touching auth/license/tier logic.

## Live 4-level verification (WORK_DISCIPLINE.md)

1. **Core/algorithm** — `pytest` on real data.
2. **API** — live curl on the real container (`docker cp` the fixed
   file in + `docker restart`, then re-curl).
3. **SDK/CLI** — real client call, if applicable.
4. **Site/UI** — grep the frontend for the call site + a real click
   in the browser (`mcp__claude-in-chrome__*` tools).

"Done" without naming which of the 4 levels were actually checked is
not an acceptable status in this project.
