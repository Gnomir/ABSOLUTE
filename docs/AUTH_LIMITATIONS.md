# AUTH_LIMITATIONS.md

Auth Module endpoint list + current capabilities and known gaps.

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

**Phone OTP:** `secrets.randbelow(900000) + 100000`, Redis key `phone_otp:{user_id}`, TTL 600s, `secrets.compare_digest` timing-safe comparison, deleted after use. Uses `from core.redis_cache import get_cache` + `.set(key, otp, ttl=600)` — not `get_redis_client()` (that function does not exist).

**GDPR delete:** Revokes JWTs, deletes from `users.db`, anonymises financial records (`customer_email → <deleted>` per Art. 17(3)(e) legal retention obligation). Ordering invariant: DB erasure runs before JWT revocation / Redis OTP clearing, so a DB failure never leaves a user logged out with destroyed OTP state while the account row is still live.

**2FA TOTP:**
- Setup generates a `pyotp` secret + 10 backup codes (`XXXX-XXXX`, bcrypt-hashed like passwords), rendered as a **server-side QR PNG** (`qrcode` lib, base64 data URI) — the raw secret never leaves the server. This deliberately differs from `license_server/two_factor_auth.py::setup_totp()`, which posts the provisioning URI (containing the secret) to the third-party `api.qrserver.com`.
- The secret is held pending in Redis (`totp_pending:{user_id}`, TTL 600s) until confirmed with a real code — only then persisted to `users.two_factor_secret` / `two_factor_enabled` / `backup_codes_hash`.
- `POST /auth/2fa/verify` accepts either a live TOTP code or a backup code (single-use, burned on redemption).
- **Not implemented:** `medicine-portal/lib/services/auth-service.ts` also declares `sendSMSCode`/`verifySMSCode` → `auth/2fa/sms/send|verify` — no backend exists for these; frontend calls to those two 404.
- **Not wired in:** `POST /auth/login` does not check `two_factor_enabled` and does not gate on 2FA — `medicine-portal`'s `/2fa/verify` page calls verify using the already-issued session cookie (post-login step-up), not a pre-auth challenge.

**Operational notes:**
- `api/gateway.py`: `load_dotenv()` must run at the very top of the file, before any `api.*`/`core.*`/`config.*` import — `api.db.database` computes `DATABASE_URL` at **module import time**, so a later `load_dotenv()` call leaves `AsyncSessionLocal` permanently locked to the SQLite dev fallback (`data/realityforge.db`) regardless of a correctly configured `.env`. `jwt_auth.py::_pg_connect()` re-reads env vars per-call and is unaffected by this ordering.
- Regression tests for SQL-backed endpoints must assert on the real SQL column names sent (e.g. `tests/unit/test_auth_endpoints.py::TestChangePasswordEndpoint`), not just that a mocked `execute()` was called — a mock that accepts any SQL text stays green even when the query filters on a column that doesn't exist on the table.

---

## Current Capabilities

**Core Platform:** six industry modules (logistics, finance, defense, pharma, government, chemistry); JWT authentication (HS256, bcrypt+SHA3-512) + Redis token revocation; rate limiting (Redis sliding window + in-memory fallback); three-engine routing (Rust/WASM/Python) + circuit breaker; benchmark verification endpoints; phone verification (OTP via Twilio or dev-mode); GDPR Art. 17 account deletion; 2FA TOTP (QR code + backup codes).

**Security Hardening:** trusted-proxy IP extraction (`utils/validators.py::get_real_client_ip`); license key brute-force protection (20/5min → 429 + Retry-After); CSRF protection (Redis-backed, multi-worker safe); JWT algorithm confusion prevention (HS256 locked, no `alg=none`); all SQL queries parameterized (no injection); non-root Docker user (`appuser` UID 1000); security headers (CSP, HSTS, X-Frame-Options); RLS (PostgreSQL row-level security).

**Infrastructure:** gunicorn, 4 uvicorn workers, each performing its own independent WASM engine init -- ~1.85GB RAM at idle, under the container's 4GB limit. `--preload` was REMOVED on 2026-08-22: sharing the WASM JIT by copy-on-write fork is not fork-safe and produced a reproducible post-fork deadlock on every worker's first request (~300-400MB of RAM is the measured price of not having it -- see `docs/ARCHITECTURE.md` and the comment block in `Dockerfile.prod`); `docker-compose.yml` uses `${VAR:-dev_default}` (no hardcoded secrets in git); `docker-compose.prod.yml` — full production stack (nginx, monitoring profiles); Redis AOF persistence (`appendonly yes --appendfsync everysec`); nginx reverse proxy + SSL termination (`profile=ssl`); CI/CD pipeline (Python 3.11 + 3.12); `scripts/rotate_secrets.py` — generates production-grade secrets; `scripts/check_production_ready.py` — pre-deploy verification.

**Monitoring:** Prometheus scrape config (API + license server + Redis); 14 Prometheus alert rules in `monitoring/alert_rules.yml` (4 groups); Alertmanager with Telegram notifications (HTML format, severity emoji); inhibition rules (critical suppresses redundant warnings for same service); `docs/ІСТИНА/for-admin/INCIDENT_RUNBOOKS.md` — 9 runbooks (RB-001..RB-009); Grafana provisioning (datasource + 12-panel dashboard JSON).

**Client Ecosystem:** Python SDK (`sdk-python/`); JS/TypeScript SDK (`sdk-js/`); VS Code Extension (`vscode-extension/`); Telegram Bot (`telegram_bot/bot.py`, client-facing ROI demo); web platform (Next.js 16 + React 19): dashboard, billing, compliance, admin.

**Billing:** Stripe Checkout + webhook + automatic license provisioning; admin panel with revenue and charity allocation (60% → Come Back Alive Foundation).

**holomisha Digital Specnaz agents:** 13 agents (incl. HARDWARE_GUARDIAN). `DualCoreEngine`: `verify_zero/memory/logic/loop` return flat dicts with correct `verification_type`. `LinearMathCoordinator`: strong refs (not weakrefs), `bool()` wrappers on all numpy comparisons.

**Blockchain — Reproducibility Receipt Anchoring:** real deployment on Polygon Amoy testnet (chain ID 80002) — `ReceiptRegistry` contract at `0x49a2d660c6525a0Ac1DdB711D29dFFCCFd492d91`, real MATIC/POL, `POLYGON_RPC_URL`/`POLYGON_PRIVATE_KEY`/`RECEIPT_REGISTRY_CONTRACT` all configured in `.env`. `license_server/receipt_registry.py` — gas estimation via `fn.estimate_gas()` + 20% headroom (a hardcoded gas limit reverts on a fresh EIP-2200 write). Opt-in anchoring wired into `api/routes/pharma_discovery.py` (reproducibility receipts, not license verification — a separate contract/feature, see Known Gaps below).

---

## Known Gaps

**Requires user credentials/action:**
- SSL certificates: `nginx/certs/` empty — needs `certbot + domain` (user action).
- Blockchain Polygon — **on-chain license verification** (a DIFFERENT contract/feature from the reproducibility receipt anchoring above — `api/middleware/license_checker.py`, `license_server/blockchain_registry.py`, `scripts/deploy_blockchain.py`): code ready, needs its own `LICENSE_REGISTRY_CONTRACT` deployment (same wallet/RPC as above could be reused, but this is a separate deploy — not done).
- Telegram Bot deploy: code ready — needs `TELEGRAM_BOT_TOKEN` in `.env`.
- Docker VHDX maintenance (compaction, move to another drive) — see `ENVIRONMENT.md` Docker Maintenance section.

**Legal/business (not technical):**
- Privacy Policy document.
- Data Processing Agreement (DPA).
- Data retention policy for telemetry.
