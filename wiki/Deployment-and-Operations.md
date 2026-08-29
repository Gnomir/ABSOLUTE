# Deployment & Operations

## Dev vs. production compose — they are not the same shape

`docker-compose.yml` (dev): `api`, `web` (medicine-portal),
`web-platform` (legacy admin, port 3001), `postgres`, `pgbouncer`,
`redis`, `holomisha`.

`docker-compose.prod.yml` (production): `api-gateway`,
`license-server`, `postgres`, `redis`, `prometheus`, `alertmanager`,
`grafana`, `web` (medicine-portal — **still the only frontend**),
`holomisha`, `nginx`. **No `web-platform` service at all** — it has
never been part of the production deployment shape. Do not assume
anything documented as "in web-platform" is reachable in prod.

## Required production env vars

```bash
JWT_SECRET_KEY=            # secrets.token_hex(64)
LICENSE_SECRET_KEY=        # secrets.token_hex(32)
CREDENTIAL_ENCRYPTION_KEY= # BYOK client LLM keys (AES-256)
CSRF_SECRET_KEY=           # secrets.token_hex(32)
REDIS_PASSWORD=            # secrets.token_hex(32)
DB_PASSWORD=               # secrets.token_hex(24)
ALLOWED_ORIGINS=           # e.g. https://your-domain.com
PYTHONIOENCODING=utf-8     # always
```

App starts without Redis/JWT_SECRET_KEY (dev graceful degradation) —
production refuses to start with default/empty values.

## Docker maintenance

```bash
docker system df                 # usage breakdown
docker builder prune -f          # safe — clears build cache
```

VHDX compaction (when C: is low): stop Docker fully, `wsl --shutdown`,
`Optimize-VHD -Path <vhdx> -Mode Full` via Hyper-V PowerShell module.
Full sequence in `docs/ENVIRONMENT.md`.

## Rust/native extension rebuild (MSVC, current toolchain)

```bash
cd core/omega_core_src
cargo build --target wasm32-unknown-unknown --release
cp target/wasm32-unknown-unknown/release/omega_core.wasm ../omega_core.wasm

cd core/native_extension
VIRTUAL_ENV="D:\A.B.S.O.L.U.T.E\.venv" "D:\A.B.S.O.L.U.T.E\.venv\Scripts\python.exe" \
  -m maturin develop --release --target x86_64-pc-windows-msvc
cp .venv/Lib/site-packages/omega_core_native/omega_core_native.cp311-win_amd64.pyd \
   omega_core_native.pyd
```

MinGW/GNU toolchain is no longer installed on this machine — MSVC
Build Tools 2022 is the live path (see `docs/ENVIRONMENT.md` for the
now-obsolete GNU fallback, kept for reference only).

## Hot-patching a running container (used throughout K-171/172/173)

For a fast live-verify loop without a full rebuild:

```bash
docker cp api/middleware/license_checker.py absolute-api:/app/api/middleware/license_checker.py
docker restart absolute-api
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/health   # wait for 200
```

This is for verification during development only — the real fix
still needs to land in the image via a normal rebuild for it to
survive a redeploy.
