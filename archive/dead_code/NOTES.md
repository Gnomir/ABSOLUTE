# archive/dead_code — notes

## 2026-08-29 — 5 files, part of the web-platform code-reference audit
(`audit/findings/K.md`, K-174)

Found via a full-repo `grep -rl "web-platform"`, read individually,
theoretical-repurposing pass applied per partner's request. These 5
were judged low-value / already superseded and moved here rather than
deleted, per `docs/AGENT_ONBOARDING_PIPELINE.md` Етап 6 (archive,
don't silently delete):

- **`rebuild_and_test.ps1`** — one-off Docker rebuild+log-tail script
  from a past "infinite redirect loop" debugging session. Mislabeled
  even at the time (`Write-Host "Rebuilding web-platform container"`
  while the actual command, `docker-compose build web`, targets the
  `web` service — which is medicine-portal, not web-platform). Job is
  done; the bug it was chasing is long fixed.
- **`catalog_all_components.py`** — generic repo-wide directory/LOC
  cataloging script, `web-platform/` was one entry among many
  (sdk-js, sdk-python, alembic, scripts, config, monitoring, business
  — no `medicine-portal/` entry either). Not part of any documented
  pipeline (`docs/TESTING.md`), no ongoing use found.
- **`fix_overview_references.py`** — hardcoded, hand-written one-time
  find/replace for exactly 2 named `web-platform` files (`/overview`
  → `/dashboard`). No reusable logic, no medicine-portal equivalent
  possible (paths are hardcoded to files that only ever existed in
  web-platform).
- **`test_redirect_loop_fix.py`** — superseded, not just archived.
  The concern it checked (a concurrent-401 redirect-loop guard,
  `_isRedirecting` in `api-client.ts`) is real and still live — but
  in `medicine-portal/lib/api-client.ts` now, which had zero test
  coverage for it. Rewritten as a proper regression test in
  `medicine-portal/lib/api-client.test.ts` (verified live, 8/8
  passing) instead of a one-off root script pointed at the old app.
- **`tests/test_admin_ai_training_page.tsx`** (→
  `archive/dead_code/tests/`) — fully orphaned: imports
  `@reduxjs/toolkit` + `react-router-dom` (neither app in this repo
  uses either — both are Next.js App Router), and there is no root
  `package.json`/`vitest.config` anywhere that could ever run it.
  Never executable as committed.

**Not touched, on purpose:**
- `scripts/rotate_secrets.py::update_web_env()` — still correctly
  rotates secrets for the still-running (if legacy, dev-only)
  `web-platform` service; medicine-portal has no client-side secrets
  of its own to rotate (auth is httpOnly-cookie based against the
  Python `api` backend, confirmed via `docker-compose.yml`'s `web`
  service env vars — no `NEXTAUTH_SECRET`/`JWT_SECRET_KEY` there).
  Revisit only once web-platform is actually decommissioned.
- `tests/integration/test_user_activation_flow.py` — mostly real
  backend `/admin/users/*` endpoint tests, kept. Exactly one method
  (`test_frontend_activation_flow_simulation`) greps a web-platform
  frontend file and has no medicine-portal equivalent (medicine-portal
  has no admin/users page) — left as a harmless, accurate no-op
  rather than deleted from an otherwise-valuable file.
- `tests/unit/test_enterprise_features.py::TestMonitoringDashboard` —
  not archived, **fixed in place**: all 10 references to
  `web-platform/monitoring/grafana-dashboard.json` repointed to
  `monitoring/grafana/dashboards/absolute_overview.json` (confirmed
  byte-identical duplicate; the root-level path is the one actually
  mounted by `docker-compose.prod.yml`'s Grafana provisioning).
