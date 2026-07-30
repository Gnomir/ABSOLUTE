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

⏳ **Remaining — requires user credentials/action:**
- SSL certificates: `nginx/certs/` empty — needs `certbot + domain` (user action)
- Blockchain Polygon: code ready — needs `POLYGON_RPC_URL`, `POLYGON_PRIVATE_KEY`, `LICENSE_REGISTRY_CONTRACT`
- Telegram Bot deploy: code ready — needs `TELEGRAM_BOT_TOKEN` in `.env`
- Docker VHDX: ✅ compacted 54.5 → 6.88 GB (2026-05-09, Optimize-VHD); optionally move to E: via Docker Desktop → Settings → Resources

⏳ **Remaining — legal/business (not technical):**
- Privacy Policy document
- Data Processing Agreement (DPA)
- Data retention policy for telemetry

---

