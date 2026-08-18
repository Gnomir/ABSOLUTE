# AUTH_LIMITATIONS.md

Auth Module endpoint list + Known Limitations & Next Steps.

**Імпортується в CLAUDE.md через `@docs/AUTH_LIMITATIONS.md`** — потрібно при роботі з auth/JWT/license endpoints або плануванні наступних кроків.

---

## Auth Module (`api/routes/auth.py`) — Full Endpoint List

| Endpoint | Auth | Description |
|----------|------|-------------|
| `POST /auth/register` | — | Create account (password 12+ chars, uppercase, digit, special) |
| `POST /auth/login` | — | JWT access + refresh tokens |
| `POST /auth/logout` | JWT | Revoke token (Redis blacklist) |
| `POST /auth/refresh` | refresh token | New access token |
| `GET /auth/me` | JWT | Current user profile |
| `PUT /auth/me` | JWT | Update name/phone/company |
| `POST /auth/change-password` | JWT | Requires current password |
| `POST /auth/send-verification` | JWT | Send phone OTP (Twilio or dev-mode response) |
| `POST /auth/verify-phone` | JWT | Confirm 6-digit OTP, sets phone_verified=1 |
| `POST /auth/2fa/totp/setup` | JWT | Generate TOTP QR + 10 backup codes |
| `POST /auth/2fa/verify` | JWT | Verify TOTP token |
| `DELETE /auth/account` | JWT | GDPR Art. 17 erasure (requires password + "DELETE MY ACCOUNT") |

**Phone OTP details:** `secrets.randbelow(900000) + 100000`, Redis key `phone_otp:{user_id}`, TTL 600s, `secrets.compare_digest` timing-safe comparison, deleted after use.

**GDPR delete:** Revokes JWTs, deletes from `users.db`, anonymises financial records (`customer_email → <deleted>` per Art. 17(3)(e) legal retention obligation).

**Redis key for OTP:** Uses `from core.redis_cache import get_cache` + `.set(key, otp, ttl=600)`. NOT `get_redis_client()` — that function does not exist.

**2FA TOTP — real implementation, live-verified 2026-08-03:** prior to this date, `POST /auth/2fa/totp/setup` and `POST /auth/2fa/verify` did not exist in the code at all (this table claimed otherwise — stale doc, caught when `medicine-portal`'s already-built frontend calls started 404ing). Now implemented and confirmed against a live dev server with real `pyotp` codes:
- Setup generates a `pyotp` secret + 10 backup codes (`XXXX-XXXX`, bcrypt-hashed like passwords), rendered as a **server-side QR PNG** (`qrcode` lib, base64 data URI) — the raw secret never leaves the server. This deliberately differs from `license_server/two_factor_auth.py::setup_totp()`, which posts the provisioning URI (containing the secret) to the third-party `api.qrserver.com`.
- The secret is held pending in Redis (`totp_pending:{user_id}`, TTL 600s) until confirmed with a real code — only then persisted to `users.two_factor_secret` / `two_factor_enabled` (columns that existed unused since `core_000_initial_schema.py`) / `backup_codes_hash` (new column, `alembic/versions/users_003_add_totp_columns.py`).
- `POST /auth/2fa/verify` accepts either a live TOTP code or a backup code (single-use, burned on redemption).
- **Not in scope / not implemented:** `medicine-portal/lib/services/auth-service.ts` also declares `sendSMSCode`/`verifySMSCode` → `auth/2fa/sms/send|verify` — no backend exists for these, and they were never listed as "done" anywhere. Frontend calls to those two will still 404.
- **Not wired in:** `POST /auth/login` does not check `two_factor_enabled` and does not gate on 2FA — `medicine-portal`'s `/2fa/verify` page calls verify using the already-issued session cookie (post-login step-up), not a pre-auth challenge, so this was left alone. Revisit if that assumption turns out wrong in practice.

**Found + fixed while live-verifying 2FA (2026-08-03):** `api/gateway.py` imported `api.db.database` (which computes `DATABASE_URL` at **module import time**) at line 28, while `load_dotenv()` ran at line ~96 — so `.env`'s `DB_PASSWORD` was never seen in time, permanently locking `AsyncSessionLocal` to the SQLite dev fallback (`data/realityforge.db`) for the life of the process, regardless of a correctly configured `.env`. `jwt_auth.py::_pg_connect()` re-reads env vars per-call so it was unaffected — meaning `register_user`/login could succeed via real PostgreSQL or the in-memory cache while every `AsyncSessionLocal`-based write (`/auth/verify-phone`, `/auth/change-password`, `/auth/account`, and the new `/auth/2fa/*`) silently wrote to a different, disconnected store. Fixed by moving `load_dotenv()` to the very top of `gateway.py`, before any `api.*`/`core.*`/`config.*` import.

**FIXED 2026-08-04** (Docker/DB infra audit, live-verified against real Postgres): `change-password` (`UPDATE users SET pw_hash = :h WHERE user_id = :u`) and `delete-account` (`DELETE FROM users WHERE user_id = :u`, plus a second bug — `UPDATE licenses SET customer_email = ... WHERE customer_email = :e`, where `licenses` has no `customer_email` column either, real column is `user_id`) all filtered on columns that don't exist. `verify-phone` was already fixed 2026-08-03 (see its own note above). Confirmed live end-to-end against the real Docker+Postgres stack: register → login → change-password (real bcrypt hash updated in `users.password_hash`, login with the new password succeeds) → delete-account (row genuinely removed, `licenses.user_id` correctly anonymised). **Also fixed a data-integrity ordering bug in `delete-account`** found during the same live test: the JWT was revoked and the Redis OTP cleared *before* the (always-failing) DB call, so a real DB error left the user logged out and their OTP state destroyed while the account row was still live — DB erasure now runs first, and the session/OTP side effects only fire once it actually succeeds. 4 new regression tests in `tests/unit/test_auth_endpoints.py` (`TestChangePasswordEndpoint`, plus 2 added to `TestDeleteAccountEndpoint`) assert on the real SQL column names sent, not just that a mocked `execute()` was called — the earlier tests would have stayed green through this entire bug class since the mock accepted any SQL text.

---

## Known Limitations & Next Steps

✅ **Completed — Core Platform:**
- Six industry modules (logistics, finance, defense, pharma, government, chemistry)
- JWT authentication (HS256, bcrypt+SHA3-512) + Redis token revocation
- Rate limiting (Redis sliding window + in-memory fallback)
- Three-engine routing (Rust/WASM/Python) + circuit breaker
- Benchmark verification endpoints
- Phone verification (OTP via Twilio or dev-mode)
- GDPR Art. 17 account deletion
- 2FA TOTP (QR code + backup codes)

✅ **Completed — Security Hardening:**
- Trusted-proxy IP extraction (`utils/validators.py::get_real_client_ip`)
- License key brute-force protection (20/5min → 429 + Retry-After)
- CSRF protection (Redis-backed, multi-worker safe)
- JWT algorithm confusion prevention (HS256 locked, no `alg=none`)
- All SQL queries parameterized (no injection)
- Non-root Docker user (`appuser` UID 1000)
- Security headers (CSP, HSTS, X-Frame-Options)
- RLS (PostgreSQL row-level security)

✅ **Completed — Infrastructure:**
- `gunicorn --preload` multi-worker WASM singleton (saves ~300-400MB RAM)
- `docker-compose.yml` uses `${VAR:-dev_default}` (no hardcoded secrets in git)
- `docker-compose.prod.yml` — full production stack (nginx, monitoring profiles)
- Redis AOF persistence (`appendonly yes --appendfsync everysec`)
- Nginx reverse proxy + SSL termination (`profile=ssl`)
- CI/CD pipeline — runs 17 unit test files on Python 3.11 + 3.12
- `scripts/rotate_secrets.py` — generates production-grade secrets
- `scripts/check_production_ready.py` — pre-deploy verification

✅ **Completed — Monitoring:**
- Prometheus scrape config (API + license server + Redis)
- 14 Prometheus alert rules in `monitoring/alert_rules.yml` (4 groups)
- Alertmanager with Telegram notifications (HTML format, severity emoji)
- Inhibition rules (critical suppresses redundant warnings for same service)
- `docs/for-admin/INCIDENT_RUNBOOKS.md` — 9 runbooks (RB-001..RB-009)
- Grafana provisioning: datasource + 12-panel dashboard JSON

✅ **Completed — Client Ecosystem:**
- Python SDK (`sdk-python/`) — 26 tests
- JS/TypeScript SDK (`sdk-js/`) — 20 tests
- VS Code Extension (`vscode-extension/`)
- Telegram Bot (`telegram_bot/bot.py`) — client-facing ROI demo
- Web platform (Next.js 16 + React 19): dashboard, billing, compliance, admin

✅ **Completed — Billing:**
- Stripe Checkout + webhook + automatic license provisioning
- Admin panel: revenue, charity allocation (60% → Come Back Alive Foundation)

✅ **Completed — holomisha Agent Repair (April 2026):**
- 13 Digital Specnaz agents — all 47/47 tests passing (was 3/47)
- BaseAgent: added `connect_to_centralized_coordinator`, `_process_specific_request`, `_verify_code_artifact`
- PythonFallbackEngine: added async dispatch + 10 new methods including `execute_legacy_verification`
- DualCoreEngine: `verify_zero/memory/logic/loop` return flat dicts with correct `verification_type`
- LinearMathCoordinator: strong refs instead of weakrefs, `bool()` wrappers on all numpy comparisons
- HARDWARE_GUARDIAN is the 13th agent (added to AgentType enum)

✅ **Completed — Blockchain: Reproducibility Receipt Anchoring (session 243, 2026-08-18):**
- Real deployment on Polygon Amoy testnet (chain ID 80002) — `ReceiptRegistry` contract at
  `0x49a2d660c6525a0Ac1DdB711D29dFFCCFd492d91`, real MATIC/POL, `POLYGON_RPC_URL`/
  `POLYGON_PRIVATE_KEY`/`RECEIPT_REGISTRY_CONTRACT` all configured in `.env`
- `license_server/receipt_registry.py` — fixed a real gas-estimation bug (hardcoded `gas: 100000`
  reverted for a fresh EIP-2200 write; now uses `fn.estimate_gas()` + 20% headroom)
- Opt-in anchoring wired into `api/routes/pharma_discovery.py` (reproducibility receipts, not
  license verification — see the still-pending item below, a separate contract/feature)
- Live-verified: real anchor + duplicate-rejection cycle on the deployed contract

⏳ **Remaining — requires user credentials/action:**
- SSL certificates: `nginx/certs/` empty — needs `certbot + domain` (user action)
- Blockchain Polygon — **on-chain license verification** (a DIFFERENT contract/feature from the
  reproducibility receipt anchoring above — `api/middleware/license_checker.py`,
  `license_server/blockchain_registry.py`, `scripts/deploy_blockchain.py`): code ready, needs its
  own `LICENSE_REGISTRY_CONTRACT` deployment (same wallet/RPC as above could be reused, but this
  is a separate deploy — not done)
- Telegram Bot deploy: code ready — needs `TELEGRAM_BOT_TOKEN` in `.env`
- Docker VHDX: ✅ compacted 54.5 → 6.88 GB (2026-05-09, Optimize-VHD); optionally move to E: via Docker Desktop → Settings → Resources

⏳ **Remaining — legal/business (not technical):**
- Privacy Policy document
- Data Processing Agreement (DPA)
- Data retention policy for telemetry

---

