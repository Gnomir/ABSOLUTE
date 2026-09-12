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

**2FA TOTP:**
- Setup generates a `pyotp` secret + 10 backup codes (`XXXX-XXXX`, bcrypt-hashed like passwords), rendered as a **server-side QR PNG** (`qrcode` lib, base64 data URI) — the raw secret never leaves the server. This deliberately differs from `license_server/two_factor_auth.py::setup_totp()`, which posts the provisioning URI (containing the secret) to the third-party `api.qrserver.com`.
- The secret is held pending in Redis (`totp_pending:{user_id}`, TTL 600s) until confirmed with a real code — only then persisted to `users.two_factor_secret` / `two_factor_enabled` / `backup_codes_hash`.
- `POST /auth/2fa/verify` accepts either a live TOTP code or a backup code (single-use, burned on redemption).
- **Not implemented:** `medicine-portal/lib/services/auth-service.ts` also declares `sendSMSCode`/`verifySMSCode` → `auth/2fa/sms/send|verify` — no backend exists for these; frontend calls to those two 404.
- **Not wired in:** `POST /auth/login` does not check `two_factor_enabled` and does not gate on 2FA — `medicine-portal`'s `/2fa/verify` page calls verify using the already-issued session cookie (post-login step-up), not a pre-auth challenge.

**Пастка (`api/gateway.py`):** `load_dotenv()` must run at the very top of the file, before any `api.*`/`core.*`/`config.*` import — `api.db.database` computes `DATABASE_URL` at **module import time**, so a later `load_dotenv()` call leaves `AsyncSessionLocal` permanently locked to the SQLite dev fallback (`data/realityforge.db`) regardless of a correctly configured `.env`. `jwt_auth.py::_pg_connect()` re-reads env vars per-call and is unaffected by this ordering.

**Пастка (regression tests for SQL-backed endpoints):** assert on the real SQL column names sent (e.g. `tests/unit/test_auth_endpoints.py::TestChangePasswordEndpoint`), not just that a mocked `execute()` was called — a mock that accepts any SQL text stays green even when the query filters on a column that doesn't exist on the table. **Ordering invariant in `delete-account`:** DB erasure runs before JWT revocation / Redis OTP clearing, so a DB failure never leaves a user logged out with destroyed OTP state while the account row is still live.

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
- `docs/ІСТИНА/for-admin/INCIDENT_RUNBOOKS.md` — 9 runbooks (RB-001..RB-009)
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

✅ **Completed — holomisha Digital Specnaz agents:**
- 13 agents (incl. HARDWARE_GUARDIAN), 47/47 tests passing
- DualCoreEngine: `verify_zero/memory/logic/loop` return flat dicts with correct `verification_type`
- LinearMathCoordinator: strong refs (not weakrefs), `bool()` wrappers on all numpy comparisons

✅ **Completed — Blockchain: Reproducibility Receipt Anchoring:**
- Real deployment on Polygon Amoy testnet (chain ID 80002) — `ReceiptRegistry` contract at
  `0x49a2d660c6525a0Ac1DdB711D29dFFCCFd492d91`, real MATIC/POL, `POLYGON_RPC_URL`/
  `POLYGON_PRIVATE_KEY`/`RECEIPT_REGISTRY_CONTRACT` all configured in `.env`
- `license_server/receipt_registry.py` — gas estimation via `fn.estimate_gas()` + 20% headroom
  (a hardcoded gas limit reverts on a fresh EIP-2200 write)
- Opt-in anchoring wired into `api/routes/pharma_discovery.py` (reproducibility receipts, not
  license verification — see the still-pending item below, a separate contract/feature)

⏳ **Remaining — requires user credentials/action:**
- SSL certificates: `nginx/certs/` empty — needs `certbot + domain` (user action)
- Blockchain Polygon — **on-chain license verification** (a DIFFERENT contract/feature from the
  reproducibility receipt anchoring above — `api/middleware/license_checker.py`,
  `license_server/blockchain_registry.py`, `scripts/deploy_blockchain.py`): code ready, needs its
  own `LICENSE_REGISTRY_CONTRACT` deployment (same wallet/RPC as above could be reused, but this
  is a separate deploy — not done)
- Telegram Bot deploy: code ready — needs `TELEGRAM_BOT_TOKEN` in `.env`
- Docker VHDX maintenance (compaction, move to another drive) — see `ENVIRONMENT.md` Docker Maintenance section

⏳ **Remaining — legal/business (not technical):**
- Privacy Policy document
- Data Processing Agreement (DPA)
- Data retention policy for telemetry

---

