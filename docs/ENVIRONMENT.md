# ENVIRONMENT.md

Environment requirements, common commands, Docker maintenance, critical env vars.

**Імпортується в CLAUDE.md через `@docs/ENVIRONMENT.md`** — обов'язково при будь-якій роботі з кодом/тестами/збіркою.

---

## Environment Requirements (Critical)

**Windows 10 + Python 3.11 + UTF-8 encoding mandatory.** Without `PYTHONIOENCODING=utf-8`, file I/O fails:

```bash
# PowerShell:
$env:PYTHONIOENCODING = "utf-8"

# CMD:
set PYTHONIOENCODING=utf-8

# Bash:
export PYTHONIOENCODING=utf-8
```

Then prefix ALL Python commands with this setting.

**Rust build environment (Windows, MSVC):** MSVC Build Tools 2022
(VC.Tools.x86.x64), targets `wasm32-unknown-unknown` +
`x86_64-pc-windows-msvc`.

```bash
# Перекомпілювати WASM (host-тулчейн не важливий для wasm32-unknown-unknown):
cd core/omega_core_src
cargo build --target wasm32-unknown-unknown --release
cp target/wasm32-unknown-unknown/release/omega_core.wasm ../omega_core.wasm

# Перекомпілювати Native Extension (.pyd) — той самий проєктний venv, MSVC target:
cd core/native_extension
VIRTUAL_ENV="D:\A.B.S.O.L.U.T.E\.venv" "D:\A.B.S.O.L.U.T.E\.venv\Scripts\python.exe" \
  -m maturin develop --release --target x86_64-pc-windows-msvc
# maturin встановлює редагований пакет у .venv/Lib/site-packages/omega_core_native/ —
# але імпорт резолвиться на кореневий omega_core_native.pyd (sys.path пріоритет), тож скопіюйте:
cp .venv/Lib/site-packages/omega_core_native/omega_core_native.cp311-win_amd64.pyd \
   omega_core_native.pyd
```

---

## Common Commands

```bash
# Run verified test suite (828 tests, A.B.S.O.L.U.T.E. core)
PYTHONIOENCODING=utf-8 python -m pytest \
  tests/unit/test_wasm_bridge.py tests/performance/test_speed.py \
  tests/unit/test_industry_modules.py tests/unit/test_government_module.py \
  tests/unit/test_admin_module.py tests/unit/test_compute_api.py \
  tests/unit/test_billing_phase5.py tests/unit/test_auth_endpoints.py \
  tests/unit/test_license_endpoints.py tests/unit/test_roi_endpoints.py \
  tests/unit/test_benchmark.py tests/unit/test_batch_endpoints.py \
  tests/unit/test_engine_shared.py tests/unit/test_optimize_endpoints.py \
  tests/unit/test_demo_endpoints.py tests/unit/test_ai_training.py \
  tests/unit/test_synergy_bridge.py tests/unit/test_adjoint_state.py \
  tests/unit/test_math_bridge.py tests/unit/test_service_auth.py \
  tests/unit/test_holomisha_client.py tests/unit/test_license_v2.py \
  tests/unit/test_synergy_cert_db.py tests/unit/test_grover_approx.py \
  --tb=short -q

# Run core subset only (fast, ~2 min)
PYTHONIOENCODING=utf-8 python -m pytest \
  tests/unit/test_wasm_bridge.py tests/performance/test_speed.py \
  tests/unit/test_industry_modules.py tests/unit/test_government_module.py \
  --tb=short -q

# Run a single test file
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_auth_endpoints.py -v

# Run a single test class or method
PYTHONIOENCODING=utf-8 python -m pytest tests/unit/test_industry_modules.py::TestLogisticsModule::test_import -v

# Start API server (development)
PYTHONIOENCODING=utf-8 python -m uvicorn api.gateway:app --reload --host 0.0.0.0 --port 8000

# Verify module imports
PYTHONIOENCODING=utf-8 python -c "from api.routes import government; print('OK')"

# Docker production build (gunicorn --preload for WASM singleton)
docker build -f Dockerfile.prod -t realityforge-absolute .
docker run -p 8000:8000 --env-file .env realityforge-absolute

# --- Docker Maintenance ---

# Show disk usage breakdown (images / build cache / volumes)
docker system df

# Remove ALL build cache (safe — rebuilt on next build; saves 10-15 GB regularly)
docker builder prune -f

# Remove a specific unused image (e.g. old tagged build)
docker rmi absolute-web-new:latest

# Compact docker_data.vhdx (run when C: drive is low; requires Docker Desktop stopped)
# Location: D:\Users\Lenovo\AppData\Local\Docker\wsl\disk\docker_data.vhdx
# Step 1 — stop Docker completely (PowerShell as Admin):
#   Stop-Process -Name "Docker Desktop","com.docker.backend","com.docker.build" -Force -EA SilentlyContinue
#   Stop-Service "WslService" -Force -EA SilentlyContinue
#   wsl --shutdown
# Step 2 — compact via PowerShell Hyper-V (faster, no diskpart issues):
#   Import-Module Hyper-V
#   Optimize-VHD -Path "D:\Users\Lenovo\AppData\Local\Docker\wsl\disk\docker_data.vhdx" -Mode Full
# Step 3 — restart:
#   Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
# Typical result: multi-GB reduction (e.g. 54.5 GB -> 6.88 GB)
# Note: diskpart approach (attach vdisk readonly + compact vdisk) also works but
#   requires WslService stopped first; Optimize-VHD is more reliable.

# Move Docker VHDX from C: to D: (one-time, via Docker Desktop settings)
# Docker Desktop → Settings → Resources → Disk image location → change to D:\Docker\

# --- Incident (04.10.2026): Docker hung overnight, root cause + fix ---
# Symptom: `docker version`/`docker ps` returned "500 Internal Server
# Error" on the dockerDesktopLinuxEngine pipe — Docker Desktop's own GUI/
# backend process stayed alive and responsive, but the actual container
# engine inside the WSL2 VM did not.
# Root cause (confirmed via Windows System event log, NOT guessed):
#   Get-WinEvent -FilterHashtable @{LogName='System';Id=2004} -- a
#   Resource-Exhaustion-Detector event fired at the time, showing
#   vmmemWSL (the WSL2 VM backing Docker Desktop) at ~7.9 GB -- this
#   machine has only ~15.7 GB total RAM and NO ~/.wslconfig, so WSL2 used
#   its uncapped default ceiling (~50% of host RAM). A concurrent heavy
#   python.exe (pytest/docker-build run, ~2.8 GB) pushed the system into
#   a low-virtual-memory state, and the VM became unresponsive to the
#   Docker engine API from then on -- not a Docker software bug.
# Fix applied: C:\Users\Lenovo\.wslconfig
#   [wsl2]
#   memory=6GB
#   swap=2GB
# then `wsl --shutdown` (kills all running containers -- recreate them
# after) to make the cap take effect. Verified: `wsl -d docker-desktop --
# free -h` now shows ~5.8 GB total inside the VM, host still had ~3 GB
# free RAM headroom afterward with 7 absolute-* containers running.
# Known side-effect of `wsl --shutdown` with containers already running:
# Docker Desktop auto-restarts the same containers against the new VM,
# but their host<->container port-forward sockets can stay stale (TCP
# connect succeeds, HTTP request gets "Empty reply from server" even
# though the app answers 200 from inside its own container). Fix per
# affected container: `docker restart <name>` (not docker-compose up --
# that alone does not re-register a stale port proxy).

# Run holomisha Digital Specnaz agent tests (47 tests, separate server directory)
cd D:\A.B.S.O.L.U.T.E\holomisha\server && PYTHONIOENCODING=utf-8 python -m pytest \
  test_digital_specnaz.py \
  tests/test_linear_coordinator.py \
  tests/test_enhanced_coordinator.py \
  tests/test_enhanced_agents.py \
  tests/test_enhanced_dual_core_engine.py \
  --tb=short -q

# Generate production secrets before first deploy
python scripts/rotate_secrets.py

# Production readiness check
python scripts/check_production_ready.py
```

**API endpoints after startup:**
- `http://localhost:8000/docs` — Swagger UI
- `http://localhost:8000/health` — Health + system status
- `http://localhost:8000/metrics` — Prometheus metrics

---

## Critical Environment Variables

```bash
# Required for production (must be non-empty — app refuses to start with defaults):
JWT_SECRET_KEY=           # Generate: python -c "import secrets; print(secrets.token_hex(64))"
LICENSE_SECRET_KEY=       # Generate: python -c "import secrets; print(secrets.token_hex(32))"
CREDENTIAL_ENCRYPTION_KEY= # BYOK client LLM keys (AES-256). Generate: python -c "import secrets; print(secrets.token_hex(32))"
CSRF_SECRET_KEY=          # Generate: python -c "import secrets; print(secrets.token_hex(32))"
REDIS_PASSWORD=           # Generate: python -c "import secrets; print(secrets.token_hex(32))"
DB_PASSWORD=              # Generate: python -c "import secrets; print(secrets.token_hex(24))"
ALLOWED_ORIGINS=          # e.g. https://your-domain.com

# Required for monitoring (optional but needed for Telegram alerts):
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALERT_CHAT_ID=

# Optional integrations:
POLYGON_RPC_URL=          # Blockchain license registry
POLYGON_PRIVATE_KEY=
LICENSE_REGISTRY_CONTRACT=
TWILIO_ACCOUNT_SID=       # SMS OTP (phone verification)
TWILIO_AUTH_TOKEN=
TWILIO_VERIFY_SERVICE_SID=

# Always required:
PYTHONIOENCODING=utf-8    # Windows 10 mandatory
```

**Graceful degradation:** The app starts without Redis/JWT_SECRET_KEY but issues warnings and uses in-memory fallbacks. This is intentional for development.

**dev docker-compose.yml uses `${VAR:-dev_default}` pattern** — zero-friction local dev, but real `.env` values override. Never commit `.env` to git.

---

